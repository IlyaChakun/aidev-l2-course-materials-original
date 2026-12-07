#!/usr/bin/env bash
# M5 lecture demos in one command.
#
#   ./m5-demo.sh 1          demo 1: start the Temporal server if needed, reset, open the Web UI, then step by step
#   ./m5-demo.sh 2          demo 2: continues the run of demo 1, step by step
#   ./m5-demo.sh 1 recorded demo 1 (or 2) from the recorded run r11: no server, no key, same story
#   ./m5-demo.sh rehearse   demos 1 and 2 end to end with no key presses; prints PASS or where it stopped
#   ./m5-demo.sh up         only start the server, reset the demo and open the Web UI
#   ./m5-demo.sh status     server, worker and ticket-302 state
#   ./m5-demo.sh reset      kill the worker, end ticket-302, clear the journal and the outbox
#   ./m5-demo.sh down       reset and stop the server this script started
#
# Step by step: Enter runs the shown command, s skips it, q quits.
# No OpenAI key or no network: DEMO_SCRIPTED=1 ./m5-demo.sh 1   (two canned model replies, no cost)
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
export STS="${STS:-$(cd "$REPO/.." && pwd)/Smart-Technical-Support}"
export PY="$HERE/.venv/bin/python"
AGENT="$HERE/01-temporal-agent"
JOURNAL="$AGENT/journal.log"
DB="$HOME/m5-temporal.db"
SERVER_LOG="$HOME/m5-temporal-server.log"
SERVER_PID="$HOME/m5-temporal-server.pid"
UI="http://localhost:8233/namespaces/default/workflows/ticket-302"

say()  { printf '\033[36m==>\033[0m %s\n' "$*"; }
fail() { printf '\033[31mFAIL:\033[0m %s\n' "$*" >&2; exit 1; }

need() {
  command -v temporal >/dev/null || fail "Temporal CLI not found: brew install temporal"
  [ -x "$PY" ] || fail "no demo venv: cd $HERE && uv venv .venv --python 3.13 && uv pip install --python .venv/bin/python temporalio==1.37.0 openai==3.63.0"
}

server_running() { temporal operator cluster health >/dev/null 2>&1; }

server_up() {
  if server_running; then say "Temporal server already running (localhost:7233, Web UI localhost:8233)"; return; fi
  say "starting the Temporal dev server (state in $DB, log in $SERVER_LOG)"
  nohup temporal server start-dev --db-filename "$DB" >"$SERVER_LOG" 2>&1 &
  echo $! >"$SERVER_PID"
  for _ in $(seq 1 40); do server_running && { say "server is up"; return; }; sleep 0.5; done
  fail "the server did not start in 20 s; see $SERVER_LOG"
}

load_env() {
  # Same rule as present.py: KEY=VALUE lines from the stand's .env; an empty OPENAI_BASE_URL is dropped by activities.py.
  if [ -f "$STS/.env" ]; then
    while IFS='=' read -r k v; do
      [[ -z "$k" || "$k" == \#* ]] && continue
      export "${k// /}=${v}"
    done <"$STS/.env"
  fi
  if [ -z "${DEMO_SCRIPTED:-}" ] && [ -z "${OPENAI_API_KEY:-}" ]; then
    fail "no OPENAI_API_KEY in $STS/.env; run with DEMO_SCRIPTED=1 for canned replies"
  fi
  [ -n "${DEMO_SCRIPTED:-}" ] && say "DEMO_SCRIPTED=1: canned model replies, no key, no cost" || true
}

agent() { (cd "$AGENT" && "$PY" agent.py "$@"); }

reset_demo() { agent reset; }

open_ui() { say "Web UI: $UI"; [ -z "${NO_OPEN:-}" ] && command -v open >/dev/null && open "$UI" || true; }

wait_for() {  # wait_for <regex> <seconds> <what>
  for _ in $(seq 1 "$2"); do grep -Eq "$1" "$JOURNAL" 2>/dev/null && return 0; sleep 1; done
  fail "waited $2 s for: $3"
}

rehearse() {
  need; server_up; load_env; reset_demo
  say "demo 1: worker, start, kill during lookup_payments, new worker"
  agent worker-bg; agent start
  wait_for 'lookup_payments +attempt=1 +start' 30 "lookup_payments attempt 1"
  agent kill-worker; agent worker-bg
  wait_for 'lookup_payments +attempt=2 +start' 30 "lookup_payments attempt 2 after the kill"
  wait_for 'asks=propose_refund' 60 "turn 2 asks propose_refund"
  agent status
  [ "$(grep -Ec 'llm_step +attempt=1 +start +turn=1' "$JOURNAL")" = 1 ] || fail "turn 1 was asked more than once"
  say "demo 2: approve with no worker, crash after the write, healthy worker"
  agent kill-worker; agent approve
  agent worker-bg --crash-after-write
  wait_for 'update_ticket +attempt=1 +WROTE' 40 "the first write"
  sleep 2; agent worker-bg
  wait_for 'update_ticket +attempt=2 +skip' 40 "attempt 2 skips by its key"
  agent outbox; agent result
  echo; cat "$JOURNAL"
  say "PASS: one turn-1 call, lookup_payments retried, one write. Reset before the lecture: ./m5-demo.sh reset"
}

status() {
  server_running && say "server: up" || say "server: down"
  [ -f "$AGENT/worker.pid" ] && kill -0 "$(cat "$AGENT/worker.pid")" 2>/dev/null \
    && say "worker: pid $(cat "$AGENT/worker.pid")" || say "worker: none"
  server_running && { agent status 2>/dev/null || say "ticket-302: not running or no worker to answer the query"; } || true
}

down() {
  server_running && reset_demo || true
  if [ -f "$SERVER_PID" ] && kill -0 "$(cat "$SERVER_PID")" 2>/dev/null; then
    kill "$(cat "$SERVER_PID")"; rm -f "$SERVER_PID"; say "server stopped"
  else
    say "no server started by this script (stop yours with Ctrl+C in its terminal)"
  fi
}

if [[ "${1:-}" =~ ^[12]$ && "${2:-}" == recorded ]]; then
  exec python3 "$HERE/present.py" "$AGENT/steps-recorded-$1.txt"
fi

case "${1:-help}" in
  1)        need; server_up; load_env; reset_demo; open_ui
            python3 "$HERE/present.py" "$AGENT/steps-kill.txt" ;;
  2)        need; server_up; load_env
            python3 "$HERE/present.py" "$AGENT/steps-approve.txt" ;;
  rehearse) rehearse ;;
  up)       need; server_up; reset_demo; open_ui ;;
  status)   need; status ;;
  reset)    need; reset_demo ;;
  down)     need; down ;;
  *)        sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//' ;;
esac
