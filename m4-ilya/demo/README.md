# M4 lecture demos

| Folder | Slide | What it shows | Needs |
|---|---|---|---|
| [01-three-routers](01-three-routers/routers.py) | 24 (`s19`) | One toy support graph with scripted workers; a rule, a classifier and a supervisor model pick the same routes at 0, 3 and 12 LLM calls; a fan-out with `Send` runs three checks in one superstep and fails without a reducer | `rule` and `fanout`: nothing. `classifier` and `supervisor`: `OPENAI_API_KEY` from `Smart-Technical-Support/.env` (paid, under a cent per run) |
| demo 2 | 32 (`s30`) | `Smart-Technical-Support/agent_v3/runs/viewer.html`, offline | a browser |

The Python is the venv of `Smart-Technical-Support/agent_v3` (`langgraph` 1.2.15, `langchain-openai` 1.7.2). `present.py` finds it on its own when `Smart-Technical-Support` sits next to this repository; otherwise set `PY`:

```bash
export PY=~/Desktop/projects/ai-learning/Smart-Technical-Support/agent_v3/.venv/bin/python
python3 present.py 01-three-routers/steps.txt
```

Enter runs the shown command, `s` skips it, `q` quits. `01-three-routers/recorded/` holds the output of the 26.11.2026 runs: the offline fallback.
