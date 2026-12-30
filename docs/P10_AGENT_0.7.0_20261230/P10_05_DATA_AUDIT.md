# P10-05 real point-cloud data availability audit

- Checked at: 2026-12-30 19:42 (Asia/Shanghai), on the project server.
- Purpose: determine whether real 3DMatch/3DLoMatch point clouds or a legal registration dataset exist before claiming real point-cloud generalization.

Commands actually run:

```bash
find /data/audio/yehaochuan/TTS-TraceBench /data/audio/yehaochuan/v84work /tmp/yj_soft \
  -maxdepth 5 -type d \
  \( -iname "*3dmatch*" -o -iname "*3dlomatch*" -o -iname "*pointcloud*" -o -iname "*registration*" \) \
  2>/dev/null | head -50
```

Result: no matching directory was found (empty output).

Additional earlier checks:

```bash
find /data/audio/yehaochuan -maxdepth 4 -iname "*3dmatch*" 2>/dev/null | head -50
find /tmp -iname "*3dmatch*" 2>/dev/null | head -30
```

Both returned empty output.

Conclusion: the environment has no real 3DMatch/3DLoMatch point-cloud files usable for the required evaluation. P10-05 therefore remains `BLOCKED`. The metric implementation and its synthetic contract tests are preserved, but no synthetic or metadata-only result is reported as real generalization.
