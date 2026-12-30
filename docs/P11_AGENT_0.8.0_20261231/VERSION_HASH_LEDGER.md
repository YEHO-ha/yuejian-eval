# Version / SHA256 ledger (P10 → P11)

Policy: **never overwrite an existing artifact**. A content change gets a unique
version; the old file stays under `archive/<version>/<sha-prefix>/`. A version
label alone is not evidence — the SHA256 is the identity.

| Version | Artifact | Bytes | SHA256 | Status |
|---|---|---:|---|---|
| 0.7.0rc1 | `dist_p10/archive/0.7.0rc1/cf15f0ed/yuejian_eval-0.7.0rc1-py3-none-any.whl` | 1,169,232 | `cf15f0ed48c7f91edede7a7aa5e0126d3c6ea3a14b52909f3a73b67ddefc9631` | archived old |
| 0.7.0rc1 | `dist_p10/yuejian_eval-0.7.0rc1-py3-none-any.whl` | 1,176,499 | `5f04e89b5a6073bac74016e00d545df81d95acde72aa288a52f3c909dfa99a0e` | current P10 (same label, different bytes) |
| 0.8.0rc1 | `dist_p11/yuejian_eval-0.8.0rc1-py3-none-any.whl` | 1,196,088 | `b250cf1825a7707c12eb4c8067b82a6b0a4108cb2582afce4f1cca548013f212` | current P11 candidate |

The two `0.7.0rc1` files are both preserved because they are genuinely different
builds with the same label. This is exactly why the release must publish the
SHA256 alongside every wheel.
