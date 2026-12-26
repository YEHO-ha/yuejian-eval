#!/bin/bash
export PYTHONPATH=/tmp/yj_soft/soft_inst:/data/audio/yehaochuan/v84libs51:/data/audio/yehaochuan/v84libs
export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
cd /tmp/yj_soft
python3 _sw_pipeline_e2e.py > SOFT_PIPE_run.log 2>&1
echo "PIPE_EXIT=$?"
tail -40 SOFT_PIPE_run.log
echo "=== SOFT_PIPE ==="
ls -la SOFT_PIPE
