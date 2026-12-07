# M5 · Stack choice and durable execution: lecture materials

The slides and the Temporal demo from the M5 lecture session.

## What is here

| Path | What it is |
|---|---|
| [`slides/m5-lecture.html`](slides/m5-lecture.html) | **M5 lecture** deck: how much code a framework should touch, the four layers of the stack, the seam and the ADR; why a long agent run fails differently from a web request, checkpoints vs durable engines, Temporal workflows, activities and replay, human approval as a signal, exactly-once as at-least-once plus an idempotent receiver, sagas; Temporal vs Camunda, the three schools of durability, how to choose. Opens in a browser with a double click |
| [`demo/01-temporal-agent/`](demo/01-temporal-agent/workflow.py) | **Demo 1** (slide 18) and **demo 2** (slide 21): ticket 302 as a Temporal workflow. Demo 1 kills the worker mid-run and shows that the paid model call is not made again; demo 2 approves with no worker alive and crashes right after the write, and the idempotency key keeps it to one write. `recorded/` holds a real run (r11, 2026-12-03) as an offline fallback |
| [`demo/m5-demo.sh`](demo/m5-demo.sh) | One command per demo: starts the Temporal server if needed, resets the demo, opens the Web UI, then runs the steps |
| [`demo/present.py`](demo/present.py) | Runs a step file one command per Enter |

## Running the demo

See [`demo/README.md`](demo/README.md). Short version, from the repository root:

```bash
brew install temporal
cd m5-ilya/demo
uv venv .venv --python 3.13 && uv pip install --python .venv/bin/python temporalio==1.37.0 openai==3.63.0
./m5-demo.sh 1            # demo 1
./m5-demo.sh 2            # demo 2, continues the run of demo 1
./m5-demo.sh 1 recorded   # no server, no key: the recorded run
```

The live demos need `OPENAI_API_KEY` in `Smart-Technical-Support/.env` (two calls of `gpt-4o-mini`, under a cent), or run them with `DEMO_SCRIPTED=1` for canned model replies.

Keys go into `.env` files only. They are in `.gitignore`: never commit them and never paste them into a chat.
