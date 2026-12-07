"""Ticket 302 as a Temporal workflow: the agent loop is the workflow, every model call and tool is an activity.

    python agent.py worker-bg [--crash-after-write]   start a worker in the background (pid in worker.pid)
    python agent.py kill-worker [--during-lookup]     SIGKILL the worker: no cleanup, like a crashed pod;
                                                      --during-lookup warns if the lookup had already finished
    python agent.py start [WORKFLOW_ID]               start the run for ticket 302 (default id: ticket-302)
    python agent.py status [WORKFLOW_ID]              ask the run what it is doing (a query, answered by a worker)
    python agent.py approve [WORKFLOW_ID]             send the human approval (a signal; no worker needed)
    python agent.py journal [--wait REGEX] [--tail N] every activity attempt; --wait blocks until a line matches
    python agent.py journal --wait-lookup             wait for lookup_payments to start, then say how long is left to kill
    python agent.py outbox                            rows written by update_ticket
    python agent.py reset                             kill the worker, end a running ticket-302, remove journal, outbox, worker files

Needs `temporal server start-dev` on localhost:7233. Model: gpt-4o-mini with OPENAI_API_KEY;
DEMO_SCRIPTED=1 replays two canned model replies instead (no key, no cost).
"""
import asyncio
import datetime
import os
import re
import signal
import sqlite3
import subprocess
import sys
import time

from temporalio.client import Client
from temporalio.worker import Worker

from activities import HERE, JOURNAL, OUTBOX, llm_step, lookup_payments, update_ticket
from workflow import RefundTicket

PIDFILE = HERE / "worker.pid"
QUEUE = "m5-support"
TICKET = {
    "id": 302,
    "customer": "acme-team",
    "text": ("Charged twice this month. My card was charged twice for this month's Team plan: "
             "two identical payments on the same day. Please refund the second payment to my card."),
}


async def client() -> Client:
    return await Client.connect("localhost:7233")


async def run_worker() -> None:
    worker = Worker(await client(), task_queue=QUEUE, workflows=[RefundTicket],
                    activities=[llm_step, lookup_payments, update_ticket])
    print(f"worker pid {os.getpid()} polling {QUEUE}", flush=True)
    await worker.run()


def worker_alive() -> bool:
    if not PIDFILE.exists():
        return False
    try:
        os.kill(int(PIDFILE.read_text()), 0)
        return True
    except ProcessLookupError:
        return False


def worker_bg(crash_after_write: bool) -> None:
    if worker_alive():
        print(f"a worker is already running, pid {PIDFILE.read_text()}: one worker keeps the demo readable")
        return
    env = dict(os.environ, CRASH_AFTER_WRITE="1" if crash_after_write else "0")
    with open(HERE / "worker.log", "a") as out:
        p = subprocess.Popen([sys.executable, __file__, "worker"], cwd=HERE, env=env,
                             stdout=out, stderr=out, start_new_session=True)
    PIDFILE.write_text(str(p.pid))
    time.sleep(1.5)
    mode = " (dies right after its first ticket write)" if crash_after_write else ""
    print(f"worker started, pid {p.pid}{mode}")


LOOKUP_SECONDS = 15  # activities.lookup_payments sleeps this long
YELLOW, RED, BOLD, OFF = "\033[33m", "\033[31m", "\033[1m", "\033[0m"


def wait_for(pattern: str, timeout: int) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if JOURNAL.exists() and re.search(pattern, JOURNAL.read_text()):
            return True
        time.sleep(0.5)
    print(f"(waited {timeout} s: no journal line matching {pattern!r} yet)")
    return False


def journal(args: list) -> None:
    if "--wait-lookup" in args:
        if wait_for(r"lookup_payments +attempt=1 +start", 60):
            line = [l for l in JOURNAL.read_text().splitlines() if re.search(r"lookup_payments +attempt=1 +start", l)][0]
            started = datetime.datetime.combine(datetime.date.today(), datetime.time.fromisoformat(line[:8]))
            left = LOOKUP_SECONDS - int((datetime.datetime.now() - started).total_seconds())
            print(JOURNAL.read_text(), end="")
            print(f"{YELLOW}{BOLD}lookup_payments is running now: press Enter to kill the worker "
                  f"(about {max(left, 0)} s left before the lookup finishes){OFF}")
        return
    if "--wait" in args:
        wait_for(args[args.index("--wait") + 1], 60)
    lines = JOURNAL.read_text().splitlines(True) if JOURNAL.exists() else ["(empty)\n"]
    if "--tail" in args:
        lines = lines[-int(args[args.index("--tail") + 1]):]
    print("".join(lines), end="")


def kill_worker(during_lookup: bool = False) -> None:
    if not PIDFILE.exists():
        print("no worker.pid")
        return
    pid = int(PIDFILE.read_text())
    try:
        os.kill(pid, signal.SIGKILL)
        print(f"worker {pid} killed with SIGKILL")
    except ProcessLookupError:
        print(f"worker {pid} is already gone")
    PIDFILE.unlink()
    if during_lookup and JOURNAL.exists() and re.search(r"lookup_payments +attempt=1 +done", JOURNAL.read_text()):
        print(f"{RED}{BOLD}too late: lookup_payments had already finished, so no retry will show. "
              f"Run ./m5-demo.sh reset and demo 1 again, or switch to ./m5-demo.sh 1 recorded{OFF}")


async def main(cmd: str, args: list) -> None:
    wid = args[0] if args else "ticket-302"
    if cmd == "worker":
        await run_worker()
    elif cmd == "start":
        handle = await (await client()).start_workflow(RefundTicket.run, TICKET, id=wid, task_queue=QUEUE)
        print(f"started {handle.id}; open http://localhost:8233/namespaces/default/workflows/{handle.id}")
    elif cmd == "status":
        print(await (await client()).get_workflow_handle(wid).query(RefundTicket.status))
    elif cmd == "approve":
        await (await client()).get_workflow_handle(wid).signal(RefundTicket.approve, "finance-lead")
        print(f"approval signal sent to {wid}")
    elif cmd == "result":
        print(await (await client()).get_workflow_handle(wid).result())


if __name__ == "__main__":
    cmd, rest = (sys.argv[1] if len(sys.argv) > 1 else "help"), sys.argv[2:]
    if cmd == "worker-bg":
        worker_bg("--crash-after-write" in rest)
    elif cmd == "kill-worker":
        kill_worker("--during-lookup" in rest)
    elif cmd == "journal":
        journal(rest)
    elif cmd == "outbox":
        if OUTBOX.exists():
            for row in sqlite3.connect(OUTBOX).execute("select * from updates"):
                print(row)
        else:
            print("(no writes)")
    elif cmd == "reset":
        kill_worker()
        subprocess.run(["temporal", "workflow", "terminate", "-w", "ticket-302", "--reason", "demo reset"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for f in (JOURNAL, OUTBOX, PIDFILE, HERE / "worker.log"):
            f.unlink(missing_ok=True)
        print("reset: journal, outbox, worker files removed")
    elif cmd in ("worker", "start", "status", "approve", "result"):
        asyncio.run(main(cmd, rest))
    else:
        print(__doc__)
