# Latest-Version Analysis and Open-Source Report

English (default) | [简体中文](../zh-CN/analysis.md)

Date: 2026-12-18  
Subject: All material related to "multi-USB / multi-computer real-time data sharing" in `C:\Users\mo\Downloads\96_代码副本`  
Output: this repository `dualshare-xn` v1.2.0 (open-source hardened edition based on the latest v1.0-EVK)

---

## 1. Material Inventory and "Latest Version" Determination

### 1.1 Related Archives in the Directory (by modification time)

| File | Modified | Size | Role |
|---|---|---:|---|
| `DualShare_X1_Engineering_Kit_v0.3.zip` | 2026-11-13 08:20 | 4,841,513 B | DualShare X1 engineering kit v0.3: Go controller + **USB NCM virtual NIC + HTTPS Web UI**; target hardware is dual USB-C Device ports + PCIe x1 independent USB Host |
| `DualShare_X1_CN_PCT_Patent_Drafts_2026-11-13.zip` | 2026-11-13 08:37 | 433,371 B | X1 China/PCT patent drafts (**unfiled, ungranted**, with FTO risk memo) |
| `DualShare_XN_OffShelf_Kit_V1.zip` | 2026-11-13 10:21 | 574,500 B | DualShare XN off-the-shelf kit v1.0: Raspberry Pi 4B + switch + 2×USB→RJ45 + **private SMB** (USB-Ethernet route) |
| `DualShare_XN_PureUSB_Enterprise_EVK_v1_2026-11-13 (1).zip` | **2026-11-13 11:21** | 819,730 B | **DualShare XN pure-USB enterprise validation kit v1.0-EVK**: Python server/CLI/GUI + USB CDC ACM ↔ UART serial links + Pico firmware source, **network completely removed** |

SHA-256 of the four DualShare archives (full values):

```text
0e8c0351fd0c0dd77e139e041eeba27cd1afd5b3ea127fa72c75f2b3ee76dc2b *DualShare_X1_Engineering_Kit_v0.3.zip
74587b8e37004cdfcbb7765190687dcdea90147a960cc3d0da2a8b7b475dd416 *DualShare_X1_CN_PCT_Patent_Drafts_2026-11-13.zip
b46bacff3be19bd50d87e8fb48225acd2e790db21c080c87fdedea75781bf07d *DualShare_XN_OffShelf_Kit_V1.zip
2b87e99de2803775dbb2a7ed46f5b0c8260fe7fdd84596c36391d64fd88c89b4 *DualShare_XN_PureUSB_Enterprise_EVK_v1_2026-11-13 (1).zip
```

> The `(1)` in the filename is a download-copy naming artifact; there is no duplicate without `(1)` in the directory, so no content merge was performed.

### 1.2 Conclusion

**Latest version = `DualShare_XN_PureUSB_Enterprise_EVK_v1_2026-11-13` (v1.0-EVK, 2026-11-13 11:21).**

Rationale:

1. It is later than the X1 engineering kit (08:20), X1 patent drafts (08:37) and XN off-the-shelf kit (10:21), and is the last-modified DualShare artifact;
2. Architecturally it is the final XN form: the release notes state it keeps multi-host file-level consistency while **removing network dependency**, using USB CDC ACM + UART for two or more independent hosts;
3. The directory also contains later `src.zip` (2026-12-16) and unrelated packages (`ip-compliance-*`, `nexus_*`, `ProgramVault_*`, `Cloudflare-Static-Deploy-v1.zip`), which are respectively an `aibot_common` RPA script set, IP compliance scanning, quant research/sales OS, a CNC/PLC program vault, and a static site deployment. They are **unrelated to multi-USB multi-host data sharing** and excluded; `ProgramVault_*` belongs to a separate existing synthesis project.

### 1.3 Comparison of the Four DualShare Editions

| Dimension | X1 v0.3 | XN OffShelf v1 | XN PureUSB v1.0-EVK (latest) |
|---|---|---|---|
| Host→controller physical link | USB-C Device, controller exposes **USB NCM NIC** | USB→RJ45 NIC + gigabit switch | **USB CDC ACM serial** (Pico) + 3.3V UART |
| What the host sees | Virtual NIC + HTTPS Web UI / SMB | SMB network share | USB serial port (COM / ttyACM), **no network interface** |
| Controller implementation | Go single binary, embedded HTML/JS | Raspberry Pi OS + Samba + dnsmasq | Python standard library (`dualshare` package), no HTML |
| Auth/session | Admin password session + CSRF cookie | Samba local users + SMB3 | **Per-port independent 256-bit key** + dual-nonce handshake + per-frame HMAC-SHA256 + strict `seq` |
| Concurrency model | ETag/If-Match, same-file serialization, global metadata lock | Samba file locks | Same-file path reservation serialization, concurrent different files, SHA-256 optimistic version check, chunk staging then atomic replace |
| Change notification | SSE | Natural file-manager refresh | Client polling of `changes(since)` incremental events + GUI 3-second poll |
| Path safety | `openat` + `O_NOFOLLOW` + Windows reserved-name check | Samba mount guard | Python per-segment symlink checks, escape checks, private-dir protection (this repo adds Windows reserved-name validation) |
| Transfer granularity/speed | HTTP stream, theoretically fast (not measured) | Gigabit SMB (not measured) | 768 B Base64 chunks, 460800 baud, ~46 kB/s theoretical, lower in practice |
| Hardware validation | Software P0 passing; real dual UDC/PCIe/EMC untested | Container unit tests + script syntax; no real hardware | Container 13 simulation tests pass; firmware build/flash, two-PC USB, real drive mount untested |

Conclusion: the latest edition trades throughput for eliminating the network stack, using per-port keys and a serial frame protocol for **IP-free, SMB-free, NCM/RNDIS-free pure-USB multi-host file sharing**. It fits the literal goal of "multi-USB multi-computer real-time data sharing" but is only suitable for small files and control-plane data.

---

## 2. Latest-Version Architecture Summary

```text
Host A ─ CDC ACM ─ Pico A ─ UART(RTS/CTS) ─ USB-UART A ─┐
                                                         ├─ Linux controller (dualshare.server) ─ USB drive (sole owner)
Host B ─ CDC ACM ─ Pico B ─ UART(RTS/CTS) ─ USB-UART B ─┘        │
                                                         └─ /var/log/dualshare-audit.jsonl (per-port audit)
```

- **Protocol DSXN/1**: single-line ASCII JSON, frame cap 4096 B, chunk 768 B; `hello(nonce)` → `auth(proof)` → signed request/response; HMAC-SHA256 covers the full request object (`seq`, `args`, `id`) and response object.
- **Operations**: `status / list / stat / mkdir / rename / remove / download / upload_begin / upload_chunk / upload_finish / upload_abort / changes`; `ro` role rejects write ops.
- **Single-owner volume service**: controller checks mountpoint + `volume_uuid` (`findmnt`) at startup and **before every request**; the drive is never exposed to hosts as a block device.
- **Write flow**: `upload_begin(expected?)` → sequential `upload_chunk` → `upload_finish(size, sha256)`; staging at `.dsxn-incoming/<handle>`; after checksum and `etag == expected`, `fsync` + `os.replace` atomic replace; startup cleans leftover staging regular files; new handshake or disconnect reclaims that port's in-flight uploads.
- **Concurrency and versions**: different paths upload concurrently; same path is reserved; `expected` is the target SHA-256 (creation requires `None`); external modification causes a finish conflict while preserving newer bytes; `rename/mkdir/remove` use a global lock.
- **Soft delete**: `remove` moves to `.dsxn-trash/<random prefix>_<original name>`; listing/stat/access reject internal directories.
- **Change notification**: each write increments `event_seq` and appends an event (in-memory deque cap 1024, reset on restart); `changes(since)` returns `events` (max 2), `current`, and `history_gap`.
- **Client**: `DeviceClient` (shared by CLI and GUI) + `download` temp `.dualshare-part` dual-end SHA-256 verification, retained on failure.

---

## 3. Upstream Baseline Reproduction

On Windows + Python 3.8.8, running the unmodified upstream v1.0-EVK `software/` tests:

```text
python -m unittest discover -s tests -v
Ran 13 tests in 0.688s
FAILED (errors=1)
ERROR test_empty_upload: PermissionError: [Errno 13] ... NamedTemporaryFile
```

- 12 pass; the only error is a **test portability defect on Windows**: `test_empty_upload` reopens by path a file still open via `tempfile.NamedTemporaryFile()`, which Windows locks (upstream verification report recorded 13 PASS in a Linux container).
- Upstream `release/VERIFICATION_REPORT.md` explicitly marks "real two PCs / Pico firmware build & flash / physical UART / real drive mount / N=4,8 / EMC / certification" as **NOT RUN**.

---

## 4. Code-Audit Findings (F1–F9)

Severity: High = can corrupt state or wrongly refuse; Medium = functional/cross-platform failure; Low = robustness/maintainability. "Probe" = actually executed against unmodified upstream code.

| ID | Severity | Finding | Evidence | Disposition in this round |
|---|---|---|---|---|
| F1 | High | `Store.upload_begin` accepted an **existing directory** as upload target: `_etag(dir)` returns `None`, so with `expected=None` it passed and later `upload_finish` necessarily failed at `os.replace(tmp, dir)`, holding the path reserved and a staging handle open | Probe: after `mkdir('dir1')`, `upload_begin(path='dir1')` returned a `handle`; `store.active` and `reservations` gained an entry | Fixed: `upload_begin` explicitly rejects non-regular-file targets without creating staging state; regression `test_upload_to_directory_rejected` |
| F2 | High | `Store.upload_finish` failure paths did not clean up: size/SHA-256 mismatch, version conflict, or replace failure left `active`, `reservations` and an open handle; only explicit `upload_abort` or port disconnect released them; on Windows the open handle also blocks cleanup | Probe: a wrong-size `upload_finish` left `reservations` containing `z.bin` and `dir1` | Fixed: all failure branches call `_cleanup`, closing/removing staging and releasing the reservation; regressions `test_failed_finish_releases_reservation`, `test_finish_replace_failure_cleans_up` |
| F3 | Medium | New paths lacked cross-platform filename validation: `CON`, `nul.txt`, `a.`, `x `, `a*b`, `a?b` etc. were accepted (X1 Go had `NameOK`; Python lacked it). Files written on Linux become unopenable/undeletable for Windows hosts | Probe: `mkdir('CON')`, `mkdir('a.')`, `mkdir('nul.txt')`, `mkdir('x ')` all succeeded | Fixed: `store.name_ok` + strict validation for new paths; reading existing legacy files stays permissive; regressions `test_name_portability_validator`, `test_reserved_names_rejected_for_new_paths`, `test_existing_legacy_name_still_readable` |
| F4 | Medium | `DeviceClient.upload(overwrite=True)` called `stat` for `etag`; when the remote file did not exist `stat` raised `StorageError: not found`, so uploading a new file after choosing "allow overwrite" in the GUI failed | Probe: `upload(..., overwrite=True)` to a new path raised `ProtocolError: StorageError: not found` | Fixed: only `not found` falls back to `expected=None` (creation); other errors still propagate; regression `test_client_overwrite_true_on_new_and_existing` |
| F5 | Medium | `Session.handle` called `store.abort_actor(slot)` **before** validating `hello` nonce, so a malformed `hello` aborted an in-flight upload on the same port; `seq` check used `isinstance(seq, int)`, and Python `True == 1` let `seq: true` pass the first frame | Confirmed by reading + new regression tests | Fixed: validate nonce before reclaiming; explicitly reject `bool` for `seq` (and `offset`/`start`/`size`/`since`); regressions `test_bad_hello_preserves_active_upload`, `test_valid_hello_releases_stale_upload`, `test_bool_seq_and_invalid_request_type_rejected` |
| F6 | Low | `server.validate_config` did not validate `volume_mount`/`volume_uuid`, non-empty slots, hex secrets, baud type; missing fields exited `main` with a `KeyError` traceback | Reading + regression test | Fixed with clear `ap.error` messages; regression `test_validate_config` |
| F7 | Low | Oversized/no-newline frame: after `readline(MAX_LINE+1)` truncation only one error was returned; the remainder of that line was parsed as subsequent frames, desynchronizing the serial stream | Reading | Fixed: `_drain_after_bad_frame` drains up to a bound until newline before returning the error; regression `test_drain_after_bad_frame` |
| F8 | Low | `test_empty_upload` failed on Windows due to `NamedTemporaryFile` locking (upstream baseline 12/13) | Baseline run | Test changed to `mkstemp`, closed before upload; now passes |
| F9 | Note (declared boundary) | Upstream-declared limits: HMAC does not encrypt contents; original session caught only selected exceptions, so others could kill the port thread; no per-session rate limiting / audit fsync; `changes` returns at most 2 events; `list` page size fixed at 4; `download` relies on before/after `etag` without holding a lock; TOCTOU depends on controller-exclusive mountpoint | Upstream `SECURITY` / `03_安全架构与威胁模型.md` and source | Single-request exceptions are now uniformly converted to error responses; the rest remain **declared boundaries** listed in §6 |

Confirmed **correct behavior** (existing upstream, unchanged): path traversal/absolute/backslash/internal-dir/symlink rejection; read-only role write rejection; tampered request MAC rejected without side effects; same-name creation race has exactly one winner; version conflict keeps external bytes; disconnect reclaims that port's in-flight upload; recursive pagination covers 27 long Chinese filenames; no hidden network call (`server.py` imports no `socket`; systemd restricts `AF_UNIX`).

---

## 5. Open-Source Output and Verification

### 5.1 Code Changes

- Core: `src/dualshare/protocol.py`, `session.py`, `store.py`, `server.py`, `client.py`, `gui.py` (rewritten/cleaned + F1–F7 fixes) + new `src/dualshare/demo.py`, `src/dualshare/__init__.py` (v1.0-EVK lineage `DSXN/1`; v1.2.0 moved to `src/` layout).
- Tests: `tests/test_protocol_store.py` (ported 13, fixing F8), `tests/test_hardening.py` (14 regressions).
- Engineering: `scripts/` (`provision_keys.py`, `test_host_pair.py`, `check_controller.sh`, `install_controller.sh` adapted to `src/` layout and avoiding insecure permissive modes), `configs/` (systemd/udev/fstab/offline templates), `firmware/pico_cdc_uart/` (upstream source retained verbatim, not built), `pyproject.toml` (src layout + CLI entry points), `requirements.txt`, `LICENSE`, `.gitignore`, `.github/`.
- Documentation (English default + Chinese translation): `README.md` / `README.zh-CN.md`, `CHANGELOG.md` / `CHANGELOG.zh-CN.md`, `CONTRIBUTING.md` / `CONTRIBUTING.zh-CN.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`; topic docs in `docs/en/` and `docs/zh-CN/` for `analysis`, `architecture`, `installation`, `security`, `acceptance`, `operations`, `roadmap-and-gen2`.

### 5.2 Measured Record (local Windows, Python 3.8.8)

| Check | Command | Result |
|---|---|---|
| Unit + regression tests | `python -m unittest discover -s tests -v` | **27 items, OK (skipped=1)**; skipped is the POSIX colon filename test (Windows cannot create such files) |
| Hardware-free end-to-end demo | `python -m pip install -e .` then `python -m dualshare.demo` (or `PYTHONPATH=src python -m dualshare.demo`) | `ok=true`: concurrent independent uploads with matching SHA-256, same-name creation race with one winner, version conflict preserving newer bytes, read-only write rejection, `mkdir` event visible to peer, read-only listing matches |
| Bytecode compile | `python -m compileall -q src tests scripts` | Passed |
| Script syntax | `bash -n scripts/check_controller.sh scripts/install_controller.sh` | Passed |
| Module import | Import all `dualshare` submodules | Passed (`gui` only imports tkinter, does not open a window) |
| Real serial / firmware / two PCs | — | **Not executed** (no hardware, no Pico SDK toolchain) |

Note: local `go` is 1.16 and cannot rerun the X1 Go suite (requires Go 1.23); this round targets the latest Python project and did not modify X1 source.

---

## 6. Residual Risks and Unverified Items (Do Not Overstate)

1. **Full real-hardware chain unverified**: Pico firmware not built/flashed; whether FT232/CP2102N modules expose RTS/CTS untested; simultaneous dual-host enumeration, long-run concurrency, and real USB drives (exFAT/FAT32/ext4) not executed.
2. **Low speed**: 460800 baud, 768 B chunks + Base64 + JSON; effective throughput far below 46 kB/s; unsuitable for large files/video/production imaging.
3. **No confidentiality**: HMAC protects integrity and origin only; file contents and serial plaintext can be read by anyone able to probe the wiring; no AEAD session encryption.
4. **Weak authentication model**: one static 256-bit key file per port, no rotation/revocation tooling, no user identity, no MFA, no rate limiting or brute-force lockout; key-file security depends on host permissions.
5. **Power-loss atomicity**: staging + `fsync` + `os.replace` is best-effort; exFAT/FAT directory updates and cheap drive caches can still cause post-power-loss inconsistency; battery backup or on-site SOP required.
6. **TOCTOU**: per-segment `is_symlink` + `resolve` checks have a timing window before actual open; safety relies on "controller owns the mountpoint exclusively, no other local process writes the directory" (upstream-declared; not rewritten to `openat2`/dirfd).
7. **`changes` semantics**: in-memory event queue capped at 1024, at most 2 events per call; `event_seq` resets to zero after restart; polling is "near real-time", no millisecond guarantee or offline merge.
8. **Single volume / single controller**: one controller binds one mountpoint and one volume UUID; multi-drive/multi-controller registration is out of scope (upstream design boundary).
9. **Firmware and compliance**: sample VID/PID (`0xCAFE`) and fixed sample serial number are not production-ready; no secure boot, firmware signing, SBOM, EMC/ESD/safety/USB-IF certification; X1 patent drafts unfiled and ungranted, no FTO conclusion.
10. **Size/length limits**: no stress testing for huge directories or very long paths; `_path` limits paths to 500 bytes and 32 segments.

---

## 7. Why MIT and Material Trade-Offs

- The three relevant upstream packages (X1, XN OffShelf, XN PureUSB) all declare MIT; keeping the upstream copyright notice and `LICENSE` allows lawful rewrite/redistribution with no copyleft conflict. Licenses and SBOM obligations for third-party components (pico-sdk, TinyUSB, pyserial) are stated in `docs/en/roadmap-and-gen2.md`.
- **Not included in the repository**: upstream `docs/*.docx`, `*.pdf` binary manuals and `release/*.pyz` prebuilt artifacts, `SHA256SUMS.txt` (stale, points to old layout); engineering conclusions were rewritten into this repository's `docs/` and corrected for the new layout.
- Open-source boundary: this repository open-sources only the software reference implementation and documentation. Production PCB/Gerber, BOM quotes, certification reports and formal patent texts **do not exist in this repository**; do not claim certified or patented status based on this repository.
