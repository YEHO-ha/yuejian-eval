# Error-log collection

If a command fails, collect only these non-secret files:

- The terminal output (copy/paste or redirect to a text file).
- `trial_out/trial_result.json` (if created).
- `pip show yuejian-eval` output and Python version.
- For wheel install failures: the exact `pip install` line and its full output.

Do **not** send model weights, private datasets, credentials, tokens, internal
server addresses, or full home-directory listings. `collect_logs.ps1` gathers
the safe text pieces into a folder for review.

```powershell
.\collect_logs.ps1 -OutDir trial_logs
```
