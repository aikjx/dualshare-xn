# Contributing to DualShare XN

English (default) | [简体中文](CONTRIBUTING.zh-CN.md)

Thank you for improving DualShare XN. This is a security-sensitive offline storage reference project:
small, auditable changes are preferred over broad rewrites.

## 1. Development Setup

Requirements: Python 3.8+ (tested on 3.8.8; CI also runs 3.12). Core and tests need no third-party packages.

```sh
python -m unittest discover -s tests -v
python -m pip install -e .          # optional editable install
python -m dualshare.demo            # or: PYTHONPATH=src python -m dualshare.demo
python scripts/check_docs_links.py
```

Optional pre-commit checks:

```sh
python -m compileall -q src tests scripts
bash -n scripts/check_controller.sh scripts/install_controller.sh
```

## 2. Project Rules (Non-Negotiable Invariants)

1. **No network in the data path**: core modules must not import `socket`, `http`, or telemetry libraries.
2. **Single-owner volume**: hosts never receive raw block-device access; the controller owns the mountpoint.
3. **DSXN/1 compatibility**: do not change wire format or MAC inputs without a protocol version bump,
   migration note, and backward-compatibility tests.
4. **Fail closed**: path sandbox, volume UUID check, HMAC, strict `seq`, and cross-platform filename checks
   must reject on uncertainty. Never weaken assertions, allowlists, or baselines to make tests pass.
5. **Every behavior fix needs a regression test** (positive and negative if applicable). New protocol or
   security behavior requires a corresponding failure test.
6. **Honest boundaries**: do not describe software L0 tests as hardware/production certification, and do not
   claim patent grant or freedom to operate. Update `docs/en/analysis.md` / `docs/zh-CN/analysis.md` when
   findings or evidence change.
7. **Keep core standard-library-only**; `pyserial==3.5` stays an optional runtime dependency for real serial
   ports (already declared in `pyproject.toml`).

## 3. Documentation Style

- **English is the default language.** Edit `README.md` and `docs/en/*.md` first.
- Update the Chinese translation (`README.zh-CN.md`, `docs/zh-CN/*.md`, `CHANGELOG.zh-CN.md`) in the same
  change; keep file names and heading structure aligned.
- Use relative Markdown links; CI runs `scripts/check_docs_links.py`.
- Do not include hardware serial numbers, private keys, tokens, customer data, or vendor binaries.

## 4. Commit and Pull Request Conventions

- Use Conventional Commits with a scope and a concise Chinese description, e.g.
  `fix(store): 修复上传失败后占位残留` or `docs(readme): 补充英文默认说明`.
- Keep one logical change per commit; stage explicit paths (avoid blind `git add -A`).
- Fill in the pull-request template: summary, tests executed with real output, unverified boundaries, and any
  security impact.
- Never commit real keys (`*.key`), credentials, drive images, logs, or build artifacts; they are ignored by
  `.gitignore`.

## 5. Reporting Security Issues

Do not open a public issue for vulnerabilities. Follow [`SECURITY.md`](SECURITY.md) and use GitHub's private
vulnerability reporting for this repository.
