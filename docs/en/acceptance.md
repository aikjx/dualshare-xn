# Acceptance Matrix and Test Evidence

English (default) | [简体中文](../zh-CN/acceptance.md)

## 1. Levels and Status

| Level | Scope | Current status |
|---|---|---|
| L0 | In-process Python simulated serial links (`unittest` + demo) | **Passing** (see §2) |
| L1 | Two real computers + 2 Pico + 2 USB-UART(RTS/CTS) + Linux + USB drive | **Not executed** |
| L2 | N=4/8 scaling, cross-OS combinations, concurrency performance and soak | **Not executed** |
| L3 | EVT PCB, ESD, EMC, environmental reliability and industrial certification | **Not executed** |

## 2. L0 Evidence (2026-12-18, Windows, Python 3.8.8)

- `python -m unittest discover -s tests -v` → **27 tests, OK (skipped=1)**; the skipped case is a POSIX colon-filename compatibility test (Windows cannot create such files).
- `python -m dualshare.demo` → `ok=true`, all 6 steps passed.
- `python -m compileall -q src tests scripts` → passed.
- `bash -n scripts/check_controller.sh scripts/install_controller.sh` → passed.
- Upstream baseline: same environment running v1.0-EVK bundled tests gave 12 passed / 1 failed (`test_empty_upload` Windows file-lock test defect; upstream Linux report logged 13 passed).

Invariants covered: handshake and wrong-key rejection, 16-byte tamper rejection, strict sequence and boolean rejection, read-only write rejection, path traversal/absolute/backslash/internal-dir/symlink rejection, Windows reserved names and trailing dot-space rejection, same-file creation race (one winner), concurrent different-file uploads, version conflict preserving external bytes, upload failure cleanup, directory target rejection, chunking/UUID/events/soft delete/rename/pagination, config validation, bad-frame drain, empty upload.

## 3. L1/L2 Field Acceptance Matrix (Requires On-Site Sign-Off and Evidence; None Executed)

| ID | Test | Method | Acceptance |
|---|---|---|---|
| T01 | PC A CDC enumeration | Windows/macOS/Linux USB enumeration | CDC serial port appears, not a network device |
| T02 | PC B CDC enumeration | Same | Both hosts online simultaneously without interference |
| T03 | Pico UART connectivity | Handshake and continuous requests | 10 minutes without frame errors |
| T04 | Host isolation | Cross-probe A/B | No end-to-end transparent data path |
| T05 | Drive identity | Mountpoint/UUID comparison | Wrong/unmounted drive refused |
| T06 | Independent auth | A/B use their own keys; cross-use | Each succeeds with own key; mismatch rejected and audited |
| T07 | Read-only role | `ro` port performs writes | All rejected |
| T08 | Directory read/write | Directories/large files/Unicode names | Contents SHA-256 match |
| T09 | Concurrent different-name upload | Both hosts run `test_host_pair.py` or GUI | Both files intact, no blocking |
| T10 | Same-name concurrent creation | Both upload the same non-existent path | One succeeds, one conflict |
| T11 | Same-name overwrite version | External modification during upload | Conflict, newer bytes preserved |
| T12 | Disconnect PC A | Unplug A while B keeps operating | B unaffected; A in-flight upload reclaimed |
| T13 | Disconnect PC B | Same in reverse | A unaffected |
| T14 | Line disturbance | Inject bad frames/lost bytes/truncated lines | Errors detected, no bad file committed, resync works |
| T15 | Sudden USB drive removal | Test drive only | Operations fail; re-verify volume after reconnect |
| T16 | Power-loss during write | Test drive power cut injection | No silent success; data-loss risk explicitly disclosed |
| T17 | Many files | 10k files / long Chinese directory names | Pagination correct, no crash |
| T18 | Large file | ≥1 GB | Checksum matches; record real low throughput honestly |
| T19 | 72-hour load | Mixed reads/writes | No unrecoverable service failure |
| T20 | Wrong key / replay | Brute handshake, repeated seq | Rejected with complete audit records |
| T21 | Physical safety | Wrong 5V wiring, short, ESD | Failures controllable, host not damaged |
| T22 | Thermal | Full load / specified temperature | Meets component derating |
| T23 | N=4/8 | Unique per-port keys and sustained traffic | Fairness and capacity metrics met |
| T24 | Factory repair | Batch/firmware/serial traceability | Reproducible, upgradeable, rollbackable |

## 4. Performance Baseline

- 460800 baud, 8N1: raw UART ceiling 46,080 B/s; effective throughput is lower with Base64 (+33%), JSON framing, and 768 B chunks.
- A 1 MB file takes >21 s at best (raw UART ceiling only, excluding protocol overhead); actual results must be measured and recorded.
- Do not claim MB/s-class or industrial high-speed storage performance; see `docs/en/roadmap-and-gen2.md` for higher-speed requirements.
