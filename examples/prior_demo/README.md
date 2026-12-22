# prior_demo — binary-mode prior adjustment

Down-weight `p(insufficient)` to run a tristate model in binary (supports/refutes) mode.

```bash
python tools/prior_adjust.py --probs examples/prior_demo/probs.jsonl --insuff-prior 1.0
python tools/prior_adjust.py --probs examples/prior_demo/probs.jsonl --insuff-prior 0.1
```

At prior 1.0 sample "b" stays `insufficient`; at 0.1 it flips to `refutes` (p_ins*0.1=0.05 < 0.3).
Toy demo only; controlled synthetic. See V8 r102: binary prior ~+1.8pp on relation but destroys truncated-evidence insuff detection → use per scenario.
