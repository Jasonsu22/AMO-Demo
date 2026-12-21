#!/usr/bin/env bash
# Starts the online copy inside a codespace (run by .devcontainer each time it wakes up). Log: ~/amo.log
cd "$(dirname "$0")/.."
export AMO_ONLINE=1
if curl -fs http://127.0.0.1:8765/healthz >/dev/null; then echo "Amo is already running"; exit 0; fi
setsid nohup ~/amo-venv/bin/python -m uvicorn server.app:app --host 127.0.0.1 --port 8765 >~/amo.log 2>&1 </dev/null &
for _ in $(seq 40); do
  sleep 1
  if curl -fs http://127.0.0.1:8765/healthz >/dev/null; then echo "Amo is running on port 8765"; exit 0; fi
done
echo "Amo did not start:"; tail -5 ~/amo.log; exit 1
