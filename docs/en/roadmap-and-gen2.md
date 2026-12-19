# Product Tiers, Production Gates and Gen-2 Roadmap

English (default) | [简体中文](../zh-CN/roadmap-and-gen2.md)

> This document is engineering input and a roadmap, not evidence of a finished PCB, certification or production release.

## 1. SKU Tiers (Design Targets)

| SKU | Max hosts | Electrical architecture | Status |
|---|---:|---|---|
| X2-EVK | 2 | 2×Pico + 2×USB-UART(RTS/CTS) + Linux controller + Hub | Software L0 passing; hardware unverified |
| X4-Secure | 4 | Multi-port USB Device bridge/MCU + central single-host storage | Design target, no PCB |
| X8-Secure | 8 | Modular multi-port controller + isolated bus | Mid/long-term target |
| XN-Pro | Scalable | Per-port high-speed USB Device + high-speed bus arbitration | Long-term, no promised specs |

## 2. Production Hardware/Electrical Tasks (Must Be Delegated to Hardware Engineers)

1. Per host port: lawful USB Device/UFP architecture, USB-C CC/ESD/EMI, backfeed protection, hot-plug and overcurrent/short protection.
2. If galvanic isolation is required: isolated UART/CAN/high-speed digital coupling and isolated power with withstand voltage and creepage specified.
3. Central SoM selection: prefer no Wi-Fi/Bluetooth/Ethernet; include watchdog, power-loss detection and secure boot capability.
4. USB drive Host side: protected VBUS and plug detection; power budget for SSD inrush current.
5. Unique serial number per unit, programmable VID/PID, factory key injection, debug-port lock, factory/secure mode isolation.
6. Enclosure mis-plug labels: `PC1/PC2/…`, `USB DRIVE`, `POWER`; forbid PC-to-PC connection.
7. Complete schematic/ERC, PCB/DRC, Gerber/ODB++, pick-and-place, BOM/AVL, mechanical drawing, test points, DFM/DFT, fault tree.
8. Software production requirements: signed client installer, signed firmware and updates, trusted logs, permissions/audit, safe eject workflow, SBOM.

## 3. Performance and Next Generation

- P0 validates the pure-USB path at 460800 baud; 1 MB takes >21 s at best, suitable only for small files and control-plane data.
- MB/s-class needs a High-Speed/SuperSpeed USB Device controller + DMA/ring buffer + high-speed backplane/PCIe or a high-performance SoC with multiple physical controllers, re-addressing bus arbitration, isolation and throughput fairness.
- Trade-off versus the upstream X1 route: X1 uses USB NCM + HTTPS for throughput and browser file management but reintroduces virtual NIC/protocol-stack attack surface; XN PureUSB trades them away for zero network dependency. If both forms coexist, share one single-owner storage core and version/event semantics (or use SMB as the sole writer to avoid cross-protocol inconsistency).

## 4. Compliance and Intellectual Property

- Mainland China: assess applicable CCC, EMC, electrical safety, RoHS and labelling requirements; pure USB without network is not automatically exempt from all industry regulations.
- International: assess EU EMC/RoHS/CE, FCC Part 15, Japan VCCI/PSE, etc. (confirmed by labs per actual sales countries).
- USB: sample VID/PID `0xCAFE` is development-only; production must obtain lawful VID/PID and verify driver compatibility; USB-IF marks require licensing.
- Patents: the X1 CN/PCT drafts in `96_代码副本` are **unfiled and ungranted**; multi-host USB shared storage has prior art (e.g., US7627708B2, JP2006155067A). Do not describe the drafts as granted or as an FTO pass; obtain patent-agent search and assessment before commercial deployment.
- Third-party components: Pico SDK, TinyUSB, pyserial and Linux/distro components follow their own licenses; production needs SBOM, source disclosure and security update policy.

## 5. Release Gates (All Outstanding)

| Phase | Deliverable | Current status |
|---|---|---|
| SW/P0 | Software tests + real dual-host file consistency | Software L0 passing; hardware L1 not executed |
| EVT | Schematic/ERC, PCB, prototype assembly, dual-host enumeration | Not started |
| DVT | Mechanical/second hardware revision, 72h/power-loss/thermal/ESD/EMC pre-scan | Not started |
| PVT | 50–100 unit trial production, fixtures, yield and traceability | Not started |
| MP | Certification, AVL, FMEA closure, legal/security sign-off | Not started |

**Veto items**: mounting the wrong drive, silent data corruption, 5V backfeed, unauthorized host writes, unlicensed VID/PID, missing target-market certification or sign-off.
