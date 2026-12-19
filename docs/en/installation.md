# Installation, Wiring and Operation

English (default) | [简体中文](../zh-CN/installation.md)

> Use only a **fully backed-up TEST USB drive**; never let any script auto-format or `fsck`-repair a customer drive.

## 1. Bill of Materials (Low-Cost X2 P0 Validation; Prices Are Upstream Estimates, Not Quotes)

| ID | Item | Qty | Requirement |
|---|---|---:|---|
| U1 | Offline Linux host / Raspberry Pi Zero 2 W, etc. | 1 | Usable USB Host/OTG; radio-free model preferred, or remove radio silicon at BOM |
| U2/U3 | Raspberry Pi Pico (RP2040, not Pico W) | 2 | Official or compatible board; USB CDC enumerates; GPIO0–3 available |
| B1/B2 | USB-TTL adapter FT232RL / CP2102N, etc. | 2 | **Must expose TX/RX/GND/RTS/CTS at 3.3V** |
| H1 | Self-powered USB Hub (≥4 ports) | 1 | Avoid backfeeding VBUS into the host board |
| S1/P1 | microSD ≥16GB + reliable PSU | 1+1 | Reliable brand; PSU matched to controller |
| D1 | Test USB drive | 1 | Backed up; exFAT (recommended) / FAT32 / ext4 |
| C1/E1 | Short cables, jumper wires, insulated enclosure, ties | several | Short runs, strain relief, short-circuit prevention |

Budget order: roughly ¥145–705 depending on whether a Linux host already exists (excluding tax/shipping/labor). This is not a certified production BOM.

Vendor references (from upstream):

- RP2040: https://www.raspberrypi.com/products/rp2040/specifications/
- Pico SDK: https://github.com/raspberrypi/pico-examples
- Windows CDC drivers: https://learn.microsoft.com/en-us/windows-hardware/drivers/usbcon/usb-driver-installation-based-on-compatible-ids
- FTDI RTS/CTS: https://www.ftdichip.com/Support/Knowledgebase/an232b_04flowctl.htm

## 2. Wiring

One Pico + USB-UART set per computer:

```text
PC USB ──> Pico USB (USB Device only; powered from PC)
Pico GPIO0 (UART0 TX) ──> USB-UART RXD
Pico GPIO1 (UART0 RX) <── USB-UART TXD
Pico GPIO2 (CTS)      <── USB-UART RTS
Pico GPIO3 (RTS)      ──> USB-UART CTS
Pico GND              ─── USB-UART GND
USB-UART A USB ──┐
USB-UART B USB ──┼──> Self-powered USB Hub ──> Linux controller OTG/Host
Test USB drive  ──┘
```

**Wiring red lines**

1. The USB-UART adapter must actually expose RTS/CTS; TX/RX/GND-only adapters have no hardware flow control.
2. Board-to-board signals must be **3.3V TTL only**; never connect RS-232 ±12V directly to Pico.
3. Pico is powered by the PC USB port; USB-UART is powered by the central Hub; **never connect the two 5V/VBUS rails**.
4. Common ground is not galvanic isolation; if the customer requires isolation, design isolated power/digital isolators and ESD/EMC separately.
5. One Pico connects to one computer only; never parallel two computers onto the same D+/D− with a passive splitter.
6. A cable harness is not a compliant finished circuit; production needs a formal schematic/PCB with CC/ESD/backfeed protection.

## 3. Firmware

`firmware/pico_cdc_uart/` contains the upstream reference source (USB CDC ACM ↔ UART0 byte bridge, default 460800 8N1, hardware RTS/CTS).

**This repository has not built or flashed the firmware in this environment.** Build steps are in `firmware/pico_cdc_uart/BUILD.md`; it needs the official Pico SDK, TinyUSB submodule, CMake and ARM GNU toolchain; copy `pico_sdk_import.cmake` from the SDK version in use into that directory. The development VID/PID (`0xCAFE`) and fixed serial number must not be used for production.

## 4. Controller System and Mounting

```sh
lsblk -f
sudo blkid
sudo mkdir -p /mnt/dualshare
# Add real UUID and real UID/GID to /etc/fstab, e.g. (exFAT):
# UUID=YOUR-UUID /mnt/dualshare exfat defaults,nofail,nodev,nosuid,noexec,uid=1001,gid=1001,umask=007 0 0
sudo mount /mnt/dualshare
findmnt /mnt/dualshare
```

- Recommended mount options include `nodev,nosuid,noexec`; if exFAT/FAT rejects some, ignore that error; ext4 uses standard permission options.
- The controller user must be able to read `/dev/serial/by-id/*` (usually add to the `dialout` group); do not use a global `chmod 666`.

## 5. Installing Software and Keys

From the repository root:

```sh
python3 -m pip install -r requirements.txt     # pyserial==3.5; or use a venv
bash scripts/check_controller.sh
bash scripts/install_controller.sh check
sudo bash scripts/install_controller.sh apply
python3 scripts/provision_keys.py --ports 2 --out "$HOME/dsxn-pairing"
```

`install_controller.sh apply` creates the `dualshare` system user, copies `src/dualshare/` to `/opt/dualshare/dualshare`, creates a venv, installs pyserial, installs the systemd unit, and creates an empty audit log; it does **not** modify fstab, touch the USB drive, or start the service.

Edit `~/dsxn-pairing/server.json`:

- `volume_uuid`: real USB partition UUID from `blkid`;
- `volume_mount`: e.g. `/mnt/dualshare`;
- `ports[].device`: controller-side `/dev/serial/by-id/...` (each of the two adapters must be uniquely identifiable);
- `ports[].secret`: generated randomly by `provision_keys.py`, distinct per port; distribute `Pn.key` **only to its designated computer**.

```sh
sudo cp "$HOME/dsxn-pairing/server.json" /etc/dualshare/server.json
sudo chown dualshare:dualshare /etc/dualshare/server.json
sudo chmod 600 /etc/dualshare/server.json
sudo systemctl daemon-reload
sudo systemctl enable --now dualshare
sudo systemctl status dualshare
```

## 6. Running the Client

On each computer install Python 3.8+, pyserial, and this package (`python -m pip install .` from the repository root; or run from the repo with `PYTHONPATH=src`). Use your own port and `Pn.key`:

```sh
python -m dualshare.client --port COM5 --key-file P1.key status
python -m dualshare.client --port COM5 --key-file P1.key ls
python -m dualshare.client --port COM5 --key-file P1.key upload ./a.txt docs/a.txt
python -m dualshare.client --port COM5 --key-file P1.key download docs/a.txt ./a.txt
python -m dualshare.client --port COM5 --key-file P1.key mkdir docs
python -m dualshare.client --port COM5 --key-file P1.key rename docs/a.txt docs/b.txt
python -m dualshare.client --port COM5 --key-file P1.key trash docs/b.txt
python -m dualshare.client --port COM5 --key-file P1.key changes --since 0
python -m dualshare.gui
```

Linux ports are usually `/dev/ttyACM0`; macOS `/dev/cu.usbmodem*`; Windows `COMx` in Device Manager.
The client is a **serial file client**, not a local OS drive letter; do not assume arbitrary desktop applications can open it as a disk.

## 7. Two-Host Concurrent Acceptance and Safe Eject

Run on each computer (same `--run-id`, start roughly together; test drive only):

```sh
python scripts/test_host_pair.py --port COM5 --key-file P1.key --name A --run-id TEST20261218
python scripts/test_host_pair.py --port COM6 --key-file P2.key --name B --run-id TEST20261218
```

Safe eject order:

1. Stop transfers and close handles on all clients;
2. `sudo systemctl stop dualshare`;
3. `sync; sudo umount /mnt/dualshare`; confirm unmounted before unplugging;
4. A different drive requires updating `volume_uuid` and remounting; never bypass UUID verification.
