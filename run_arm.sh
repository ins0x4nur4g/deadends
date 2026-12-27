#!/bin/bash
# Run one arm: starts the local llama.cpp server, runs the harness, stops the server.
# usage: ./run_arm.sh baseline|cold|warm [n_leads] [model]
set -u
ARM="${1:-baseline}"
N="${2:-10}"
MODEL="${3:-/workspace/meko/qwen3b.gguf}"
cd /workspace/visionpsy || exit 1
./llama-b13638/llama-server -m "$MODEL" -c 4096 -t 2 --port 8099 --host 127.0.0.1 > /tmp/llama-run.log 2>&1 &
SRV=$!
for i in $(seq 1 40); do
  sleep 1
  if curl -sf -m 2 http://127.0.0.1:8099/health >/dev/null 2>&1; then break; fi
done
cd /workspace/meko || exit 1
LLM_BACKEND=local python3 harness.py "$ARM" "$N"
RC=$?
kill $SRV 2>/dev/null
wait $SRV 2>/dev/null
exit $RC
