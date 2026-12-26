#!/bin/bash
export PYTHONPATH=/tmp/yj_soft/soft_inst:/data/audio/yehaochuan/v84libs51:/data/audio/yehaochuan/v84libs
export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
cd /tmp/yj_soft
mkdir -p SOFT_E2E
rm -rf soft_inst
python3 -m pip install --no-deps --target soft_inst /tmp/yj_soft/soft/yuejian_eval-0.5.88-py3-none-any.whl > SOFT_E2E/install.log 2>&1
echo "INSTALL_EXIT=$?"
tail -3 SOFT_E2E/install.log
python3 e2e_real_forward.py > SOFT_E2E/e2e.log 2>&1
echo "E2E_EXIT=$?"
tail -40 SOFT_E2E/e2e.log
python3 -m yuejian_tools.service_pipeline --probs SOFT_E2E/probs.jsonl --html SOFT_E2E/report.html --out SOFT_E2E/report.json > SOFT_E2E/pipe.log 2>&1
echo "PIPE_EXIT=$?"
tail -14 SOFT_E2E/pipe.log
echo "=== SOFT_E2E ==="
ls -la SOFT_E2E
