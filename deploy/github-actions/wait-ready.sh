#!/usr/bin/env bash
set -euo pipefail
for port in 8000 8001 8002 8003 5173; do
  healthy=0
  for attempt in $(seq 1 90); do
    if curl --max-time 4 -fsS "http://127.0.0.1:${port}/health" >/dev/null 2>&1; then
      healthy=1
      break
    fi
    sleep 2
  done
  if [ "$healthy" -ne 1 ]; then
    echo "service on port ${port} did not become healthy"
    exit 1
  fi
done
