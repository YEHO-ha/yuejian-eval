#!/bin/bash
export PYTHONPATH=/tmp/yj_soft/soft_inst:/data/audio/yehaochuan/v84libs51:/data/audio/yehaochuan/v84libs
export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
cd /tmp/yj_soft
python3 _sw_highlight.py > SOFT_HL_run.log 2>&1
echo "HL_EXIT=$?"
tail -45 SOFT_HL_run.log
echo "=== SOFT_HL ==="
ls -la SOFT_HL
