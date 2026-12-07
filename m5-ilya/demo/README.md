# M5 lecture demos

One folder and `present.py`, which runs a step file one command per Enter (the same runner as M3 and M4).

| Folder | Slides | What it shows | Needs |
|---|---|---|---|
| [01-temporal-agent](01-temporal-agent/workflow.py) | demo 1 (slide 18), demo 2 (slide 21) | Ticket 302 as a Temporal workflow: the agent loop is the workflow, `llm_step`, `lookup_payments` and `update_ticket` are activities. Demo 1 kills the worker mid-run; demo 2 approves with no worker and crashes right after the write | `temporal server start-dev` running; `OPENAI_API_KEY` from `Smart-Technical-Support/.env` (two calls of gpt-4o-mini, under a cent) or `DEMO_SCRIPTED=1` |

The Python is this folder's `.venv` (Python 3.13, `temporalio` 1.37.0, `openai` 3.63.0), not committed. Create it once:

```bash
cd m5-ilya/demo
uv venv .venv --python 3.13 && uv pip install --python .venv/bin/python temporalio==1.37.0 openai==3.63.0
brew install temporal          # Temporal CLI 1.10.1, server 1.32.2, UI 2.56.4
```

One command (starts the Temporal server if needed, resets, opens the Web UI): `./m5-demo.sh 1`, `./m5-demo.sh 2`, `./m5-demo.sh 1 recorded`, `./m5-demo.sh rehearse`; `./m5-demo.sh` alone lists all commands. By hand, from this folder:

```bash
python3 present.py 01-temporal-agent/steps-kill.txt      # demo 1
python3 present.py 01-temporal-agent/steps-approve.txt   # demo 2, continues the same run
```

Enter runs the shown command, `s` skips it, `q` quits. `present.py` sets `PY` to `.venv/bin/python` and `STS` to the `Smart-Technical-Support` checkout next to this repository.

## How the Temporal stand is built

| File | Role | Rule it shows |
|---|---|---|
| `workflow.py` | `RefundTicket`: the loop (at most 4 turns), the 3-day wait for approval, the keyed write | deterministic: no I/O, no clock, no model call; the Python SDK's sandbox enforces part of it |
| `activities.py` | `llm_step` (one model call), `lookup_payments` (15 s, heartbeat every second), `update_ticket` (writes `outbox.sqlite` with the key `<workflow id>:update_ticket`) | everything non-deterministic; each activity appends its attempts to `journal.log` |
| `agent.py` | the command line: `worker-bg`, `kill-worker`, `start`, `status`, `approve`, `journal`, `outbox`, `result`, `reset` | one worker at a time; `kill-worker` sends SIGKILL |

Run artifacts (`journal.log`, `outbox.sqlite`, `worker.*`) are git-ignored; `agent.py reset` removes them and ends a running `ticket-302`. A recorded real run is in `01-temporal-agent/recorded/` (run r11, 2026-12-03).
