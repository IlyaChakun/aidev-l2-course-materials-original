"""Activities: everything non-deterministic. Model calls, the payment provider, the ticket write, the clock, files."""
import asyncio
import json
import os
import sqlite3
import time
from pathlib import Path

from temporalio import activity

HERE = Path(__file__).resolve().parent
JOURNAL = HERE / "journal.log"
OUTBOX = HERE / "outbox.sqlite"
MODEL = "gpt-4o-mini"

TOOLS = [
    {"type": "function", "function": {
        "name": "lookup_payments", "description": "List this month's card payments of a customer.",
        "parameters": {"type": "object", "properties": {"customer": {"type": "string"}},
                       "required": ["customer"]}}},
    {"type": "function", "function": {
        "name": "propose_refund", "description": "Propose a refund; a human approves it before it happens.",
        "parameters": {"type": "object", "properties": {
            "payment_id": {"type": "string"}, "reply": {"type": "string"}},
            "required": ["payment_id", "reply"]}}},
]


def log(event: str, **fields) -> None:
    """Append one line to journal.log. Only activities call this: workflow code must not touch files."""
    info = activity.info()
    extra = " ".join(f"{k}={v}" for k, v in fields.items())
    line = f"{time.strftime('%H:%M:%S')}  {info.activity_type:<16} attempt={info.attempt}  {event:<6} {extra}"
    with JOURNAL.open("a") as f:
        f.write(line.rstrip() + "\n")



@activity.defn
async def llm_step(messages: list) -> dict:
    """One model call. Returns the assistant message as a plain dict (it goes into the event history)."""
    turn = sum(1 for m in messages if m["role"] == "assistant") + 1
    log("start", turn=turn)
    if os.environ.get("DEMO_SCRIPTED") == "1":
        await asyncio.sleep(1)
        if turn == 1:
            msg = {"role": "assistant", "content": None, "tool_calls": [{
                "id": "call_1", "type": "function", "function": {
                    "name": "lookup_payments", "arguments": json.dumps({"customer": "acme-team"})}}]}
        else:
            msg = {"role": "assistant", "content": None, "tool_calls": [{
                "id": "call_2", "type": "function", "function": {
                    "name": "propose_refund", "arguments": json.dumps({
                        "payment_id": "pay_8812",
                        "reply": "We found the duplicate payment and will refund it once approved."})}}]}
        tokens = "scripted"
    else:
        from openai import AsyncOpenAI
        if not os.environ.get("OPENAI_BASE_URL"):
            os.environ.pop("OPENAI_BASE_URL", None)   # an empty value in .env would break the client
        # max_retries=0: retries belong to the activity's retry policy, one layer instead of two
        resp = await AsyncOpenAI(max_retries=0).chat.completions.create(
            model=MODEL, temperature=0, messages=messages, tools=TOOLS)
        msg = resp.choices[0].message.model_dump(exclude_none=True)
        tokens = f"{resp.usage.prompt_tokens}+{resp.usage.completion_tokens}"
    calls = [c["function"]["name"] for c in msg.get("tool_calls", [])] or ["text"]
    log("done", asks=",".join(calls), tokens=tokens)
    return msg


@activity.defn
async def lookup_payments(customer: str) -> list:
    """A slow payment provider: 15 seconds, with a heartbeat every second so a dead worker is noticed."""
    log("start", customer=customer)
    for i in range(15):
        activity.heartbeat(i)
        await asyncio.sleep(1)
    rows = [{"id": "pay_8811", "amount": 49.0, "date": "2026-12-01", "plan": "Team"},
            {"id": "pay_8812", "amount": 49.0, "date": "2026-12-01", "plan": "Team"}]
    log("done", rows=len(rows))
    return rows


@activity.defn
async def update_ticket(request: dict) -> str:
    """The one write. The idempotency key is the workflow id plus the step name, so a retry finds it."""
    log("start", key=request["key"])
    db = sqlite3.connect(OUTBOX)
    db.execute("create table if not exists updates (key text primary key, ticket int, payment text, reply text)")
    if db.execute("select 1 from updates where key = ?", (request["key"],)).fetchone():
        log("skip", reason="key-already-written")
        return "already written"
    db.execute("insert into updates values (?, ?, ?, ?)",
               (request["key"], request["ticket"], request["payment_id"], request["reply"]))
    db.commit()
    if os.environ.get("CRASH_AFTER_WRITE") == "1" and activity.info().attempt == 1:
        log("WROTE", then="worker-dies-before-reporting")
        os._exit(137)
    log("done", wrote=request["payment_id"])
    return "written"


