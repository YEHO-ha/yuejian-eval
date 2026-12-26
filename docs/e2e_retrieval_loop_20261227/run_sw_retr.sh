#!/bin/bash
export PYTHONPATH=/tmp/yj_soft/soft_inst:/data/audio/yehaochuan/v84libs51:/data/audio/yehaochuan/v84libs
export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
cd /tmp/yj_soft
python3 _sw_retrieval_loop.py > SOFT_RETR_run.log 2>&1
echo "RETR_EXIT=$?"
tail -30 SOFT_RETR_run.log
echo "=== SOFT_RETR ==="
ls -la SOFT_RETR
