"""Demo 1 of the M4 lecture: three routers on the same toy support graph, then a fan-out.

    $PY routers.py rule            # a function on state fields picks every hop: 0 LLM calls
    $PY routers.py classifier      # one gpt-4o-mini call classifies the request and picks the first hop
    $PY routers.py supervisor      # a gpt-4o-mini supervisor with tools picks every hop
    $PY routers.py supervisor --vague   # the first, ambiguous state summary: the turn cap has to stop it
    $PY routers.py fanout          # the Fact-checker sends one Send per claim: one superstep, a reducer joins
    $PY routers.py fanout --no-reducer   # the same without a reducer: the superstep fails

The workers (Classifier, Operator, Fact-checker) are scripted stubs with no model, so the only thing
that changes between the three runs is the router. Tickets: t1 a how-to question, t2 a draft the
Fact-checker disputes once, t3 the anchor ticket of the lecture (a double charge, decided by a human).
The key comes from Smart-Technical-Support/.env (OPENAI_API_KEY), as in the M3 demos.
"""
import operator
import os
import sys
import time
from pathlib import Path
from typing import Annotated, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, Send

TICKETS = {
    "t1": "How long does the invitation link stay valid when I add a new teammate?",
    "t2": "Can I add 4 extra seats on the Starter plan?",
    "t3": "My card was charged twice for this month's Team plan: two identical payments "
          "on the same day. Please refund the second payment to my card.",
}
# What the scripted workers return, per ticket.
CLASSES = {"t1": ("how_to", "normal"), "t2": ("how_to", "normal"), "t3": ("refund", "high")}
VERDICTS = {"t1": ["accept"], "t2": ["revise", "accept"], "t3": ["accept"]}
MAX_REVISIONS = 2
CALLS = {"llm": 0}


def load_env():
    env = Path(os.getenv("STS_ENV", Path(__file__).resolve().parents[4] / "Smart-Technical-Support/.env"))
    for line in env.read_text().splitlines() if env.exists() else []:
        k, _, v = line.partition("=")
        if k.strip() == "OPENAI_API_KEY" and v.strip():
            os.environ.setdefault("OPENAI_API_KEY", v.strip().strip('"'))


class State(TypedDict, total=False):
    ticket: str
    request: str
    classification: dict | None
    draft: str | None
    review: dict | None
    revisions: int
    next: str
    turns: Annotated[int, operator.add]  # supervisor turns, summed
    route: Annotated[list[str], operator.add]  # one entry per hop: "node (decider)"


# ---------- scripted workers: no model ----------
def classify(s: State) -> dict:
    cat, prio = CLASSES[s["ticket"]]
    return {"classification": {"category": cat, "priority": prio}}


def operator_node(s: State) -> dict:
    n = s.get("revisions", 0) + (1 if s.get("draft") else 0)
    return {"draft": f"draft v{n + 1}", "revisions": n}


def factchecker(s: State) -> dict:
    verdict = VERDICTS[s["ticket"]][min(s.get("revisions", 0), len(VERDICTS[s["ticket"]]) - 1)]
    return {"review": {"verdict": verdict}}


def submit(s: State) -> dict:
    return {}


def human(s: State) -> dict:
    return {}


# ---------- router A: a rule on state fields ----------
def rule(s: State) -> str:
    c = s.get("classification")
    if c is None:
        return "classify"
    if c["category"] == "refund":            # a refund is decided by a human
        return "human"
    if s.get("draft") is None:
        return "operator"
    r = s.get("review")
    if r is None or r.get("for") != s["draft"]:
        return "factchecker"
    if r["verdict"] == "accept":
        return "submit"
    return "human" if s["revisions"] >= MAX_REVISIONS else "operator"


# ---------- router B: one small-model call classifies, Command picks the first hop ----------
def llm():
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model="gpt-4o-mini", temperature=0, max_retries=5, timeout=30)


class Triage(TypedDict):
    category: Literal["how_to", "refund", "bug", "other"]
    priority: Literal["normal", "high"]


def triage(s: State) -> Command[Literal["human", "operator"]]:
    CALLS["llm"] += 1
    c = llm().with_structured_output(Triage).invoke(
        "Classify this support ticket. A refund or a charge dispute is category 'refund'.\n\n" + s["request"])
    nxt = "human" if c["category"] == "refund" else "operator"
    return Command(goto=nxt, update={"classification": dict(c), "route": [f"triage (classifier: {c['category']}, {c['priority']})"]})


# ---------- router C: a supervisor model whose tools name the next node ----------
SUPERVISOR = """You coordinate a support desk. Each turn, call exactly one tool.
Rules: a ticket is classified first. A refund or a charge dispute goes to a human (escalate).
Otherwise the Operator drafts, the Fact-checker checks every new draft, a draft the Fact-checker
returned with 'revise' goes back to the Operator, an accepted draft is submitted."""
TOOLS = {"ask_classifier": "classify", "ask_operator": "operator", "ask_factchecker": "factchecker",
         "submit": "submit", "escalate": "human"}


def tool_defs():
    def mk(name, doc):
        return {"type": "function", "function": {"name": name, "description": doc,
                                                 "parameters": {"type": "object", "properties": {}}}}
    return [mk("ask_classifier", "Classify the ticket: category and priority."),
            mk("ask_operator", "Ask the Operator for a draft answer, or a revision after objections."),
            mk("ask_factchecker", "Ask the Fact-checker to check the current draft."),
            mk("submit", "Store the accepted draft as the answer."),
            mk("escalate", "Hand the ticket to a human.")]


def summary(s: State) -> str:
    """What the supervisor sees: a summary built in code, never the workers' full text."""
    r, d = s.get("review"), s.get("draft")
    if d is None:
        check = "no draft yet"
    elif r is None or r.get("for") != d:
        check = f"{d} is NOT checked yet"
    else:
        check = f"{d} was checked: the Fact-checker said '{r['verdict']}'"
    return (f"Ticket: {s['request']}\nclassification: {s.get('classification') or 'not classified yet'}\n"
            f"draft: {check}\nrevisions used: {s.get('revisions', 0)} of {MAX_REVISIONS}")


def vague_summary(s: State) -> str:
    """The first version of summary(): it does not say whether the current draft was checked."""
    r = s.get("review")
    return (f"Ticket: {s['request']}\nclassification: {s.get('classification')}\n"
            f"draft: {s.get('draft')}\nreview: {r['verdict'] if r else 'none'}\n"
            f"revisions: {s.get('revisions', 0)} of {MAX_REVISIONS}")


MAX_TURNS = 10
VAGUE = "--vague" in sys.argv


def supervisor(s: State) -> dict:
    if s.get("turns", 0) >= MAX_TURNS:                             # a cap in code, not in the prompt
        return {"next": "human", "route": ["(turn cap: escalate)"]}
    CALLS["llm"] += 1
    m = llm().bind_tools(tool_defs(), tool_choice="required").invoke(
        [("system", SUPERVISOR), ("human", (vague_summary if VAGUE else summary)(s))])
    if not m.tool_calls or m.tool_calls[0]["name"] not in TOOLS:   # text or an unknown name
        return {"next": "human", "turns": 1, "route": ["(supervisor gave no valid call: escalate)"]}
    return {"next": TOOLS[m.tool_calls[0]["name"]], "turns": 1}


# ---------- one graph, three routers ----------
def tag(node):
    """Wrap a worker so it appends its name to the route."""
    def run(s: State) -> dict:
        out = dict(node(s))
        if node is factchecker:
            out["review"] = {**out["review"], "for": s["draft"]}
        out["route"] = [name_of[node]]
        return out
    return run


name_of = {classify: "classify", operator_node: "operator", factchecker: "factchecker",
           submit: "submit", human: "human"}


def build(mode: str):
    g = StateGraph(State)
    workers = {"classify": classify, "operator": operator_node, "factchecker": factchecker,
               "submit": submit, "human": human}
    for name, fn in workers.items():
        if mode == "classifier" and name == "classify":
            continue
        g.add_node(name, tag(fn))
    g.add_edge("submit", END)
    g.add_edge("human", END)
    loop = ["operator", "factchecker"]
    if mode == "rule":
        g.add_conditional_edges(START, rule)
        for n in ["classify", *loop]:
            g.add_conditional_edges(n, rule)
    elif mode == "classifier":
        g.add_node("triage", triage)
        g.add_edge(START, "triage")
        for n in loop:
            g.add_conditional_edges(n, rule)
    else:
        g.add_node("supervisor", supervisor)
        g.add_edge(START, "supervisor")
        g.add_conditional_edges("supervisor", lambda s: s["next"])
        for n in ["classify", *loop]:
            g.add_edge(n, "supervisor")
    return g.compile()


DECIDES = {"rule": "a function on state fields, every hop",
           "classifier": "one model call picks the first hop (Command); conditional edges run the loop",
           "supervisor": "the supervisor model, every hop"}


def run_routers(mode: str):
    graph = build(mode)
    print(f"router: {mode}  ·  who picks the next node: {DECIDES[mode]}\n")
    total = 0
    for t, text in TICKETS.items():
        CALLS["llm"] = 0
        out = graph.invoke({"ticket": t, "request": text, "classification": None, "draft": None,
                            "review": None, "revisions": 0}, {"recursion_limit": 30})
        total += CALLS["llm"]
        print(f"{t}  {text[:60]}{'...' if len(text) > 60 else ''}")
        print("    " + "  >  ".join(out["route"]))
        print(f"    LLM calls for routing: {CALLS['llm']}\n")
    print(f"total LLM calls for routing: {total}")


# ---------- fan-out: one Send per claim, joined by a reducer ----------
CLAIMS = ["the invitation link is valid for 7 days", "Starter has 3 seats", "extra seats need the Team plan"]


def fanout(no_reducer: bool):
    results_type = list[dict] if no_reducer else Annotated[list[dict], operator.add]

    class Check(TypedDict, total=False):
        claims: list[str]
        results: results_type
        verdict: str

    class One(TypedDict):
        claim: str

    def extract(s: Check) -> dict:
        return {"claims": CLAIMS}

    def spread(s: Check) -> list[Send]:
        return [Send("verify", {"claim": c}) for c in s["claims"]]   # one task per claim

    def verify(s: One) -> dict:
        time.sleep(0.5)                                              # stands for one search + one model call
        return {"results": [{"claim": s["claim"], "supported": True}]}

    def decide(s: Check) -> dict:
        ok = all(r["supported"] for r in s["results"])
        return {"verdict": "accept" if ok else "revise"}

    g = StateGraph(Check)
    g.add_node("extract", extract)
    g.add_node("verify", verify)
    g.add_node("decide", decide)
    g.add_edge(START, "extract")
    g.add_conditional_edges("extract", spread, ["verify"])
    g.add_edge("verify", "decide")
    g.add_edge("decide", END)
    graph = g.compile()

    print(f"fan-out, results {'WITHOUT a reducer' if no_reducer else 'with the reducer operator.add'}\n")
    t0 = time.time()
    try:
        for step in graph.stream({"claims": []}, stream_mode="debug"):
            if step["type"] == "task_result":
                p = step["payload"]
                res = dict(p["result"]).get("results")
                what = f"  {res[0]['claim']}" if res else ""
                print(f"  superstep {step['step']}: {p['name']:<8} done at {time.time() - t0:.1f} s{what}")
        print(f"\n3 claims checked in {time.time() - t0:.1f} s (one check takes 0.5 s)")
    except Exception as e:
        print(f"\n  {type(e).__name__}: {str(e).splitlines()[0]}")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "rule"
    if mode == "fanout":
        fanout("--no-reducer" in sys.argv)
    elif mode in ("rule", "classifier", "supervisor"):
        if mode != "rule":
            load_env()
        run_routers(mode)
    else:
        sys.exit(__doc__)
