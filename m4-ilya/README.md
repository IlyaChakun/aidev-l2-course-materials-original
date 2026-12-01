# M4 · From one agent to a system: lecture materials

The slides and the live demo from the M4 lecture session.

## What is here

| Path | What it is |
|---|---|
| [`slides/m4-lecture.html`](slides/m4-lecture.html) | **M4 lecture** deck: when a ticket needs an agent, where to split the work, topologies and delegation contracts, routing (rule, classifier, supervisor), fan-out with `Send` and reducers, subgraphs, failure handling and reliability, tracing. Opens in a browser with a double click |
| [`demo/01-three-routers/`](demo/01-three-routers/routers.py) | **Demo 1** (slide 24): one toy support graph, three routers pick the same routes at 0, 3 and 12 LLM calls; a fan-out with `Send` runs three checks in one superstep and fails without a reducer. `recorded/` holds the output of real runs as an offline fallback |
| [`demo/present.py`](demo/present.py) | Runs a step file one command per Enter |

Demo 2 (slide 32) runs on `Smart-Technical-Support/agent_v3` and is not part of this folder.

## Running the demo

See [`demo/README.md`](demo/README.md). The demo uses the venv of `Smart-Technical-Support/agent_v3`; `present.py` finds it when `Smart-Technical-Support` sits next to this repository, otherwise set `STS` or `PY`. From the repository root:

```bash
cd m4-ilya/demo
python3 present.py 01-three-routers/steps.txt
```

The `rule` and `fanout` steps run offline. The `classifier` and `supervisor` steps need `OPENAI_API_KEY` in `Smart-Technical-Support/.env` (or point `STS_ENV` at another `.env` file).

Keys go into `.env` files only. They are in `.gitignore`: never commit them and never paste them into a chat.
