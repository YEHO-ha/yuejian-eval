# Security policy / 安全策略

## Reporting / 报告

请勿在公开 Issue 中粘贴密钥、凭证、个人数据、内部主机名或未修复的漏洞细节。
Do not post credentials, personal data, internal hostnames, or unfixed vulnerability
details in a public issue. Use the repository Security page's private reporting
flow when available; otherwise open a minimal issue asking for a private channel.

## Supported version

The `1.0.0b2` Beta is a pre-release. Security fixes apply to the current private
line only; older `0.x` wheels are retained for reproduction, not supported as
production services.

## Plugin execution boundary

- A SHA256 match proves file identity only; it is **not** a sandbox.
- Third-party plugins require explicit authorization (`allow_execution=True` or a
  trust-store entry with `approved: true`) and run in a separate worker process.
- The worker enforces a timeout and, on POSIX, CPU/address-space limits. Network
  sockets are blocked unless the policy explicitly allows network access.
- This is defense in depth, not a claim of complete OS isolation. A malicious
  process with the same OS user can still cause damage; do not run untrusted
  plugins on a machine with valuable local data.
- Unknown plugins, pickle checkpoints, and remote arbitrary model code are not
  executed by default. Image checkpoint loading uses `weights_only=True`.

## Secrets and data

The source tree contains no accounts, credentials, private endpoints, model
weights, or restricted raw datasets. Tests use synthetic fixtures or explicitly
licensed public samples. Do not commit `.env`, keys, cookies, or private paths.
