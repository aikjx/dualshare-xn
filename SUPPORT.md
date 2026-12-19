# Support

English (default) | [Documentation index](docs/README.md) · [简体中文文档](docs/zh-CN/)

DualShare XN is a community-maintained software reference implementation. Support is
best-effort and provided through public repository channels; no SLA, commercial support, or
certification is offered.

## Where to go

| Need | Channel |
|---|---|
| Usage, setup, or architecture questions | Open a GitHub Issue describing the question and your environment |
| Bug report | Open a GitHub Issue using the bug report form |
| Feature or documentation request | Open a GitHub Issue using the feature request form |
| Security vulnerability | **Do not open a public issue**; follow [`SECURITY.md`](SECURITY.md) |
| Hardware, compliance, patent, or FTO questions | Out of scope for repository support; see [`SECURITY.md`](SECURITY.md) and [`docs/en/roadmap-and-gen2.md`](docs/en/roadmap-and-gen2.md) |

## What to include in an issue

1. Repository version or commit (for example `v1.2.1`), OS and Python version;
2. Component involved (`protocol`, `session`, `store`, `server`, `client`, `gui`, `demo`, or scripts);
3. Minimal reproduction steps, expected behavior and actual behavior;
4. Sanitized error output or logs. **Never post keys, secrets, tokens, or third-party personal data.**

## Support boundaries

- The software-level L0 verification documented in [`docs/en/acceptance.md`](docs/en/acceptance.md)
  is the only executed verification; real two-host USB hardware, firmware build/flash, PCB/EMC,
  safety and production certification are not performed or supported by this repository.
- Issues are handled on a best-effort basis. Requests to weaken security invariants or path
  validation for convenience will not be accepted.
