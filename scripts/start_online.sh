#!/usr/bin/env bash
# Starts the online copy inside a codespace (run by .devcontainer each time it wakes up). Log: ~/amo.log
cd "$(dirname "$0")/.."
export AMO_ONLINE=1
# GitHub makes the link private again at every start. If data/public exists, make it public (the password
# stays). Repeated for a while, because the port may only be registered after this script.
if [ -f data/public ] && [ -n "$CODESPACE_NAME" ]; then
  setsid nohup bash -c 'for _ in $(seq 12); do timeout 20 gh codespace ports visibility 8765:public -c "$CODESPACE_NAME"; sleep 8; done' >~/amo-link.log 2>&1 </dev/null &
fi
if curl -fs http://127.0.0.1:8765/healthz >/dev/null; then echo "Amo is already running"; exit 0; fi
setsid nohup ~/amo-venv/bin/python -m uvicorn server.app:app --host 127.0.0.1 --port 8765 >~/amo.log 2>&1 </dev/null &
for _ in $(seq 40); do
  sleep 1
  if curl -fs http://127.0.0.1:8765/healthz >/dev/null; then echo "Amo is running on port 8765"; exit 0; fi
done
echo "Amo did not start:"; tail -5 ~/amo.log; exit 1
