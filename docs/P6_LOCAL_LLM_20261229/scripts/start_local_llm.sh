#!/bin/bash
# Start a resident local OpenAI-compatible planning model.
# Usage: start_local_llm.sh /path/to/model 18080 qwen35-4b 4bit
set -euo pipefail
MODEL="${1:-/data/audio/yehaochuan/TTS-TraceBench/pretrained/Qwen3.5-4B}"
PORT="${2:-18080}"
MODEL_ID="${3:-qwen35-4b}"
QUANT="${4:-4bit}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="/tmp/yj_soft/qwen_compat:/tmp/yj_soft/qwen_quant/site:/data/audio/yehaochuan/benchlibs_tf55:/data/audio/yehaochuan/TTS-TraceBench/envs/torch260:${PYTHONPATH:-}"
export CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:-4}"
export YJ_MODEL="$MODEL"
export YJ_MODEL_ID="$MODEL_ID"
export YJ_PORT="$PORT"
export YJ_QUANT="$QUANT"
export YJ_SERVER_LOG="${YJ_SERVER_LOG:-/tmp/yj_soft/${MODEL_ID}_server_log.jsonl}"
mkdir -p /tmp/yj_soft
nohup /usr/bin/python3 -s "$ROOT/local_llm_server.py" > "/tmp/yj_soft/${MODEL_ID}_server.out" 2>&1 &
echo "pid=$! log=$YJ_SERVER_LOG"
for i in $(seq 1 90); do
  sleep 2
  if curl -fsS --max-time 2 "http://127.0.0.1:${PORT}/health" | grep -q '"loaded": true'; then
    echo "READY http://127.0.0.1:${PORT}/v1"
    exit 0
  fi
done
echo "not ready; see /tmp/yj_soft/${MODEL_ID}_server.out" >&2
exit 1
