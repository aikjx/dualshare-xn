# DualShare XN — Pure-USB Multi-Host Shared Storage

**Open-Source Hardened Edition v1.2.1** · English (default) | [简体中文](README.zh-CN.md)

> Multiple computers each connect over their own USB cable to a dedicated USB CDC device.
> A central Linux controller exclusively owns the USB drive. Every host works on the **same file tree** —
> concurrent uploads/downloads, directories, rename, soft delete — and synchronizes through incremental
> change polling. **No USB NIC, no IP, no SMB, no RNDIS/NCM, no physical switch.**

This repository is the open-source, auditable, hardened edition of the upstream
**DualShare XN PureUSB Enterprise EVK v1.0-EVK** (MIT, 2026-11-13). See
[`docs/en/analysis.md`](docs/en/analysis.md) for the upstream release evaluation, comparison with
earlier editions, code-audit findings (F1–F9), and fix evidence.

> **Honest boundary — read first.** This is a runnable **software reference implementation / P0 proof of concept**,
> not a certified industrial product. Real Pico firmware has not been compiled or flashed in this repository's
> environment; two-real-computer USB links, PCB/EMC, safety and mass-production certification are **not done**.
> HMAC protects frame integrity and origin, it does **not** encrypt file contents; exFAT/FAT gives no atomic
> power-loss guarantee. See [`docs/en/security.md`](docs/en/security.md) and
> [`docs/en/acceptance.md`](docs/en/acceptance.md).

---

## 1. Topology

```
PC A ─ USB ─ RP2040(A) ═(3.3V UART RTS/CTS)═ USB-UART-A ┐
                                                         ├─ Self-powered USB Hub ─ Linux controller ─ USB drive
PC B ─ USB ─ RP2040(B) ═(3.3V UART RTS/CTS)═ USB-UART-B ┘
```

- **Central controller**: offline Linux host / Raspberry Pi (Wi-Fi/Bluetooth disabled in software; note Pi Zero 2 W still has RF silicon physically).
- **Host interfaces**: one RP2040 (Pico, not Pico W) per computer, acting only as a USB CDC ↔ UART byte bridge; it never owns the drive or stores keys.
- **Internal link**: 3.3V USB-UART adapter exposing hardware RTS/CTS; default 460800 baud.
- **USB drive**: attached only to the controller's self-powered hub. Hosts must never mount the raw USB mass-storage block device.
- **Speed**: ~46 kB/s raw ceiling at 460800 8N1 (lower after JSON/Base64); suitable for small files and control-plane data, **not a high-speed disk replacement**.
- **Scale**: configuration supports 1–16 ports; real hardware scaling beyond 2 hosts is unverified.

---

## 2. Quick Start (no hardware required)

Requires Python 3.8+. Core logic and demo use only the standard library.

```sh
python -m unittest discover -s tests -v     # 27 tests (1 POSIX-only filename case skipped on Windows)
python -m pip install -e .                  # optional: editable install for CLI/demo
python -m dualshare.demo                    # hardware-free 3-host end-to-end demo
```

Real serial CLI/controller code imports `pyserial==3.5` (`requirements.txt`), the only third-party
runtime dependency; the core, tests and demo use only the standard library.

Install as a command-line tool (optional):

```sh
python -m pip install .
dualshare-usb-host --help
dualshare-usb-server --help
```

Without installing, run modules from source with `PYTHONPATH=src` (PowerShell: `$env:PYTHONPATH="src"`):

```sh
PYTHONPATH=src python -m dualshare.demo
PYTHONPATH=src python -m dualshare.client --help
```

---

## 3. Operating the Host and Controller

Controller (after completing mount and key provisioning per [`docs/en/installation.md`](docs/en/installation.md)):

```sh
bash scripts/check_controller.sh
bash scripts/install_controller.sh check
sudo bash scripts/install_controller.sh apply
python3 scripts/provision_keys.py --ports 2 --out "$HOME/dsxn-pairing"
```

Edit `volume_uuid`, `volume_mount` and each `device` in `server.json` for the real hardware, copy it to
`/etc/dualshare/server.json` (mode 0600), then `sudo systemctl enable --now dualshare`.

Each host uses its own Pico serial port and its own `Pn.key`:

```sh
python -m dualshare.client --port COM5 --key-file P1.key status
python -m dualshare.client --port COM5 --key-file P1.key ls
python -m dualshare.client --port COM5 --key-file P1.key mkdir docs
python -m dualshare.client --port COM5 --key-file P1.key upload ./report.pdf docs/report.pdf
python -m dualshare.client --port COM5 --key-file P1.key download docs/report.pdf ./report.pdf
python -m dualshare.client --port COM5 --key-file P1.key changes --since 0
python -m dualshare.gui                     # tkinter file manager polling changes every 3 s
```

Two-host acceptance script (same `--run-id` on both computers, test drive only):

```sh
python scripts/test_host_pair.py --port COM5 --key-file P1.key --name A --run-id TEST001
python scripts/test_host_pair.py --port COM6 --key-file P2.key --name B --run-id TEST001
```

---

## 4. Hardening Relative to v1.0-EVK

Full details and evidence: [`CHANGELOG.md`](CHANGELOG.md) and [`docs/en/analysis.md`](docs/en/analysis.md).

- Fixed `upload_begin` silently accepting an existing directory as target and leaking staging state / reservation.
- Fixed `upload_finish` failure paths leaving reservation and staging handles open; all failures now clean up.
- Added cross-platform new-name validation: rejects Windows reserved device names, trailing dot/space, and `<>:"|?*`/control characters.
- Fixed host `upload(overwrite=True)` failing with `not found` when the remote file does not exist.
- Fixed malformed `hello` aborting an in-flight upload on the same port; `seq` now rejects booleans (`true == 1`).
- Hardened config validation, serial worker exception containment, and bounded bad-frame draining to resynchronize.
- Fixed upstream Windows-only test failure (`NamedTemporaryFile` lock in `test_empty_upload`).
- Added `dualshare.demo` (hardware-free 3-host end-to-end demo) and regression tests.

Wire protocol remains **DSXN/1** (one ASCII JSON line ≤4096 bytes, 768-byte chunks, HMAC-SHA256,
strictly increasing `seq`); wire format is unchanged and interoperates with v1.0-EVK clients/controller.

---

## 5. Repository Layout (Enterprise)

```text
.
├── README.md                  English overview (default)
├── README.zh-CN.md            Chinese overview
├── CHANGELOG.md               English changelog (default)
├── CHANGELOG.zh-CN.md         Chinese changelog
├── CONTRIBUTING.md            Contribution guide (default English)
├── CONTRIBUTING.zh-CN.md      Chinese contribution guide
├── SECURITY.md                Security policy (English default; GitHub entry point)
├── SUPPORT.md                 Support scope and issue routing
├── CODE_OF_CONDUCT.md         Contributor Covenant
├── LICENSE                    MIT
├── .gitattributes             LF normalization
├── .editorconfig              Editor encoding/whitespace defaults
├── pyproject.toml             Packaging (src layout, CLI entry points)
├── requirements.txt           pyserial==3.5
├── src/
│   └── dualshare/             Core package (standard library; no sockets in server)
│       ├── protocol.py        DSXN/1 framing and HMAC-SHA256
│       ├── session.py         Per-port handshake, auth, seq, role enforcement
│       ├── store.py           Single-owner volume store and sandbox
│       ├── server.py          Multi-port serial gateway and volume guard
│       ├── client.py          Host CLI client
│       ├── gui.py             tkinter desktop file manager
│       └── demo.py            Hardware-free end-to-end demo
├── tests/                     Unit tests and hardening regression tests
├── scripts/                   Key provisioning, pair acceptance, preflight, installer
├── configs/                   systemd unit, udev rules, fstab/offline templates
├── firmware/pico_cdc_uart/    RP2040 USB CDC ↔ UART bridge source (not built here)
├── docs/
│   ├── README.md              Documentation index (English default)
│   ├── en/                    English documentation (default)
│   └── zh-CN/                 Chinese documentation (翻译)
└── .github/                   CI workflow, issue/PR templates
```

### Documentation (English default)

| Document | Contents |
|---|---|
| [`docs/en/analysis.md`](docs/en/analysis.md) | Upstream release evaluation, three-edition comparison, audit findings F1–F9, fix evidence, residual risks |
| [`docs/en/architecture.md`](docs/en/architecture.md) | Architecture, DSXN/1 frames, all operations, invariants, persistence |
| [`docs/en/installation.md`](docs/en/installation.md) | BOM/wiring, controller mount & install, provisioning, client usage, safe eject |
| [`docs/en/security.md`](docs/en/security.md) | Threat model, implemented vs missing controls, production security gates |
| [`docs/en/acceptance.md`](docs/en/acceptance.md) | L0–L3 levels, T01–T24 field test matrix, performance baseline |
| [`docs/en/operations.md`](docs/en/operations.md) | Daily SOP, disconnect/power-loss recovery, upgrade/rollback |
| [`docs/en/roadmap-and-gen2.md`](docs/en/roadmap-and-gen2.md) | SKU tiers, mass-production electrical/PCB tasks, performance & compliance roadmap |
| [中文文档索引](docs/README.md) | Chinese translations under `docs/zh-CN/` |

---

## 6. License & Provenance

- License: **MIT** (see [`LICENSE`](LICENSE)). Upstream copyright notice retained:
  `Copyright (c) 2026 DualShare XN reference engineering contributors`.
- Upstream source: `DualShare_XN_PureUSB_Enterprise_EVK_v1_2026-11-13` (v1.0-EVK, MIT).
- Third-party components (Pico SDK, TinyUSB, pyserial) follow their own licenses; complete SBOM and compliance
  assessment are required before production.
- Patents: the upstream X1 patent drafts are unfiled and ungranted. This repository grants no patent rights
  and makes no freedom-to-operate conclusion.
