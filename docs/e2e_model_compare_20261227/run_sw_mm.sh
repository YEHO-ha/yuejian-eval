#!/bin/bash
export PYTHONPATH=/tmp/yj_soft/soft_inst:/data/audio/yehaochuan/v84libs51:/data/audio/yehaochuan/v84libs
export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
cd /tmp/yj_soft
python3 _sw_model_compare.py > SOFT_MM_run.log 2>&1
echo "MM_EXIT=$?"
tail -30 SOFT_MM_run.log
echo "=== SOFT_MM ==="
ls -la SOFT_MM
