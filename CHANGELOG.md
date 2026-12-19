# Changelog

English (default) | [简体中文](CHANGELOG.zh-CN.md)

All notable changes to this project are documented here. Format loosely follows Keep a Changelog;
versions follow Semantic Versioning for the software reference implementation.

## v1.2.1 — Publication Cleanup and Repository Hygiene (2026-12-19)

Documentation and repository-presentation release; **no protocol, storage, or test behavior
changes** (wire protocol DSXN/1 unchanged, 27-test suite unchanged).

### Changed

- Removed workstation-specific path and directory references from all documentation; provenance now
  refers only to the public upstream release name and archive SHA-256.
- Corrected documentation consistency: three-edition comparison wording, version references, and the
  Chinese acceptance `compileall` command (`src tests scripts`).
- Clarified dependency wording: `pyserial==3.5` is the only third-party runtime dependency and is
  imported only by real serial client/controller code.

### Added

- `SUPPORT.md` (support scope and issue routing), `.gitattributes` (LF normalization) and
  `.editorconfig` (UTF-8/LF editor defaults); linked from `docs/README.md` and the README layout.

### Unchanged boundaries

- Software-level L0 evidence only; real hardware, firmware build/flash, PCB/EMC, safety and
  production certification remain unverified/not done.

## v1.2.0 — Enterprise Layout and Bilingual Documentation (2026-12-18)

Repository engineering release; **wire protocol DSXN/1 unchanged**.

### Changed

- Moved the Python package to a `src/` layout (`src/dualshare/`) and updated `pyproject.toml`
  (`[tool.setuptools] package-dir`, `[tool.setuptools.packages.find] where = ["src"]`), CLI entry points,
  project metadata and URLs. Version bumped to `1.2.0`.
- Tests and `scripts/test_host_pair.py` add `src/` to `sys.path`; the controller installer copies
  `src/dualshare/` to `/opt/dualshare/dualshare`.
- Reorganized documentation into `docs/en/` (English, default) and `docs/zh-CN/` (Chinese translation) with
  matching English topic filenames (`analysis`, `architecture`, `installation`, `security`, `acceptance`,
  `operations`, `roadmap-and-gen2`).
- Made English the default documentation language: `README.md` is English with a link to `README.zh-CN.md`;
  added bilingual `CHANGELOG.zh-CN.md` and `CONTRIBUTING.zh-CN.md`.
- Updated the project index entry to the new version and layout.

### Added

- Community/governance files: `CONTRIBUTING.md`, `CONTRIBUTING.zh-CN.md`, `SECURITY.md` (root GitHub
  security policy), `CODE_OF_CONDUCT.md`.
- `.github/` automation and templates: CI workflow (tests, demo, compile, shell syntax, docs links across
  Ubuntu/Windows/macOS, Python 3.8/3.12), issue forms, pull-request template.
- `scripts/check_docs_links.py`: local Markdown link checker used by CI.

### Unchanged boundaries

- No protocol, cryptographic, or storage-behavior changes; software-level L0 evidence remains valid.
- Still a low-speed P0 reference implementation; real hardware, firmware build/flash, PCB/EMC, safety and
  production certification are not done.

## v1.1.0 — Open-Source Hardened Edition (2026-12-18; baseline v1.0-EVK 2026-11-13)

Open-source cleanup and defect fixes on top of `DualShare_XN_PureUSB_Enterprise_EVK_v1_2026-11-13`
(v1.0-EVK). **Wire protocol DSXN/1 unchanged**; existing v1.0-EVK clients and controller interoperate
directly.

### Fixed

- **`store.upload_begin` directory target**: previously `upload_begin(path='dir', expected=None)` against
  an existing directory succeeded, allocating a staging handle and reservation (`_etag` returns `None` for a
  directory), then `upload_finish` failed at `os.replace` leaving handles behind. Now rejected as a conflict
  (`destination is not a regular file`) without creating any staging state.
- **`store.upload_finish` failure cleanup**: previously hash/size mismatch, version conflict or `os.replace`
  failure retained `active` / `reservations` and the open staging file until an explicit `upload_abort` or
  port disconnect. Now every failure path closes and deletes staging and releases the reservation so another
  host can retry immediately.
- **Cross-platform filename safety**: new paths (`mkdir`, `rename` destination, `upload_begin` destination)
  reject Windows reserved device names (`CON`/`PRN`/`AUX`/`NUL`/`COM1-9`/`LPT1-9`, including extension
  forms such as `nul.txt`), trailing dot or space, `<>:"|?*`, and control characters, preventing files that
  Windows clients cannot open or delete. Read-only access to existing legacy files is unaffected.
- **`client.upload(overwrite=True)`**: previously failed when the remote file did not exist because `stat`
  raised `not found`; now treated as a new file. Existing remote files still use `expected` for optimistic
  version checking.
- **`session.hello`**: an invalid `hello` (e.g. bad nonce) previously called `abort_actor` before validation
  and could abort an in-flight upload on the same port; now nonce is validated before reclaiming. A valid
  `hello` still releases uploads left by an old connection per protocol.
- **`session` sequence validation**: Python `True == 1` let `seq: true` pass the original check; booleans are
  now explicitly rejected.
- **`server.validate_config`**: added validation for `volume_mount` / `volume_uuid`, unique slots and
  devices, valid slot strings, hex secrets, and baud type/range; `main` now reports bad config via a clear CLI
  error instead of a traceback.
- **`server.worker` bad-frame resync**: after an oversized/no-newline frame is truncated by
  `readline(MAX_LINE+1)`, drain the rest of that line (bounded) before returning the error to avoid
  subsequent frame misalignment.
- **`session` exception containment**: per-request storage/OS exceptions are uniformly converted to signed
  error responses without terminating the port thread.
- **Test portability**: upstream `test_empty_upload` used a still-open `NamedTemporaryFile`, which always
  raises `PermissionError` on Windows; now uses `mkstemp`, closed before upload.

### Added

- `dualshare.demo`: hardware-free three-host end-to-end demo (concurrent independent uploads, same-name
  creation race, version conflict, read-only rejection, incremental events).
- `tests/test_hardening.py`: regression tests for the fixes above (14 items including config validation,
  bad-frame drain, protocol ASCII strictness).
- `docs/en/analysis.md` and `docs/zh-CN/analysis.md`: upstream release evaluation, three-edition comparison,
  audit findings (F1–F9) and fix evidence.
- Complete open-source documentation: README, CHANGELOG, `architecture`, `installation`, `security`,
  `acceptance`, `operations`, `roadmap-and-gen2` (bilingual).
- Procurement/wiring/acceptance/compliance conclusions adapted from the upstream EVK into the new layout.

### Changed

- `pyproject.toml`: version 1.1.0, `requires-python >=3.8` (tested on 3.8.8), added GUI entry point
  `dualshare-usb-gui`.
- `configs/dualshare.service` and installer adapted to a single-directory layout (`/opt/dualshare`, no
  nested `software/`).
- `protocol.decode` rejects non-ASCII frames; `protocol.encode` remains ASCII (`ensure_ascii=True`) for
  compatibility.
- `client.py` removed assignment expressions unsupported by Python 3.8 and unused imports.

### Unchanged boundaries

- Still a **low-speed P0 reference implementation** (460800 baud UART), not a high-speed disk replacement.
- Real Pico firmware build/flash, real two-computer USB links, PCB/EMC, safety and production certification
  are **not executed**.
- HMAC does not encrypt file contents; no human identity, no rate limiting, no signed firmware/secure boot.

## v1.0-EVK — Upstream Baseline (2026-11-13)

Upstream `DualShare_XN_PureUSB_Enterprise_EVK_v1_2026-11-13` (MIT): Python serial server/CLI/GUI, HMAC
sessions, single-owner volume store, Pico CDC↔UART firmware source, EVK documentation. See
`docs/en/analysis.md` for comparison with the earlier X1 and XN OffShelf editions.
