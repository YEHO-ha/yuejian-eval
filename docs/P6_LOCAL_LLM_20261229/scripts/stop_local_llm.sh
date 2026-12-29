#!/bin/bash
# Stop only our local LLM server processes; never touches other GPU jobs.
set -euo pipefail
pkill -f '/local_llm_server.py' 2>/dev/null || true
sleep 1
echo "local LLM server stopped (if it was running)"
