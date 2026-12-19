# 安装、接线与运行

[English (default)](../en/installation.md) | 简体中文

> 仅使用**已完整备份的测试 U 盘**；任何情况下都不要让脚本自动格式化或 `fsck` 修复客户盘。

## 1. 采购（X2 低成本 P0 验证，价格为上游参考量级而非报价）

| 代号 | 配件 | 数量 | 要求 |
|---|---|---:|---|
| U1 | 离线 Linux 主机 / Raspberry Pi Zero 2 W 等 | 1 | 有可用 USB Host/OTG；推荐无无线型号或从 BOM 剔除无线芯片 |
| U2/U3 | Raspberry Pi Pico（RP2040，非 Pico W） | 2 | 官方或兼容板，USB CDC 可枚举，GPIO0–3 可用 |
| B1/B2 | USB-TTL 转换器 FT232RL / CP2102N 等 | 2 | **必须引出 TX/RX/GND/RTS/CTS，3.3V 电平** |
| H1 | 自供电 USB Hub（≥4 口） | 1 | 避免向主板反灌 VBUS |
| S1/P1 | microSD ≥16GB + 可靠电源 | 1+1 | 可靠品牌；电源匹配控制器 |
| D1 | 测试 U 盘 | 1 | 已备份；exFAT（推荐）/ FAT32 / ext4 |
| C1/E1 | 短线束、杜邦线、绝缘外壳、扎带 | 若干 | 短线、应力释放、防短路 |

预算量级：约 ¥145–705（取决于是否已有 Linux 主机，未含税/运费/工时）。这不是认证量产 BOM。

厂商参考资料（上游提供）：

- RP2040：https://www.raspberrypi.com/products/rp2040/specifications/
- Pico SDK：https://github.com/raspberrypi/pico-examples
- Windows CDC 驱动：https://learn.microsoft.com/en-us/windows-hardware/drivers/usbcon/usb-driver-installation-based-on-compatible-ids
- FTDI RTS/CTS：https://www.ftdichip.com/Support/Knowledgebase/an232b_04flowctl.htm

## 2. 接线

每台电脑一套 Pico + USB-UART：

```text
电脑 USB ──> Pico USB（仅作 USB Device，从电脑取电）
Pico GPIO0 (UART0 TX) ──> USB-UART RXD
Pico GPIO1 (UART0 RX) <── USB-UART TXD
Pico GPIO2 (CTS)      <── USB-UART RTS
Pico GPIO3 (RTS)      ──> USB-UART CTS
Pico GND              ─── USB-UART GND
USB-UART A USB ──┐
USB-UART B USB ──┼──> 自供电 USB Hub ──> Linux 控制器 OTG/Host
测试 U 盘         ──┘
```

**接线红线**

1. USB-UART 模块必须真正引出 RTS/CTS；只有 TX/RX/GND 的模块不具备硬件流控。
2. 板间信号只允许 **3.3V TTL**；严禁把 RS-232 ±12V 直接接 Pico。
3. Pico 由电脑 USB 供电，USB-UART 由中央 Hub 供电；**严禁把两侧 5V/VBUS 相连**。
4. 共地不等于电气隔离；如客户要求隔离，需另行设计隔离电源/数字隔离器与 ESD/EMC。
5. 一路 Pico 只接一台电脑；不得用被动分线把两台电脑并到同一 D+/D-。
6. 线束不是合规成品电路；量产需正式原理图/PCB、CC/ESD/防反灌设计。

## 3. 固件

`firmware/pico_cdc_uart/` 为上游参考源码（USB CDC ACM ↔ UART0 字节桥，默认 460800 8N1，硬件 RTS/CTS）。

**本仓库未在本环境编译或烧录该固件。** 编译步骤见 `firmware/pico_cdc_uart/BUILD.md`，需要官方 Pico SDK、TinyUSB 子模块、CMake 与 ARM GNU 工具链；`pico_sdk_import.cmake` 需从所用 SDK 版本复制到该目录。开发用 VID/PID（`0xCAFE`）与固定序列号不得用于量产。

## 4. 控制器系统与挂载

```sh
lsblk -f
sudo blkid
sudo mkdir -p /mnt/dualshare
# 用真实 UUID 与真实 UID/GID 写入 /etc/fstab，例如（exFAT）：
# UUID=你的UUID /mnt/dualshare exfat defaults,nofail,nodev,nosuid,noexec,uid=1001,gid=1001,umask=007 0 0
sudo mount /mnt/dualshare
findmnt /mnt/dualshare
```

- 推荐挂载选项带 `nodev,nosuid,noexec`；exFAT/FAT 不支持时忽略报错，ext4 使用标准权限选项。
- 控制器用户必须能读取 `/dev/serial/by-id/*`（通常加入 `dialout` 组），不要设置全局 `chmod 666`。

## 5. 安装软件与密钥

```sh
python3 -m pip install -r requirements.txt     # pyserial==3.5；或直接用系统 venv
bash scripts/check_controller.sh
bash scripts/install_controller.sh check
sudo bash scripts/install_controller.sh apply
python3 scripts/provision_keys.py --ports 2 --out "$HOME/dsxn-pairing"
```

`install_controller.sh apply` 会：创建 `dualshare` 系统用户、复制 `src/dualshare/` 到 `/opt/dualshare/dualshare`、创建 venv 并安装 pyserial、安装 systemd 单元、创建空审计日志；**不修改 fstab、不碰 U 盘、不自动启动服务**。

编辑 `~/dsxn-pairing/server.json`：

- `volume_uuid`：`blkid` 查到的真实 U 盘分区 UUID；
- `volume_mount`：如 `/mnt/dualshare`；
- `ports[].device`：控制器侧 `/dev/serial/by-id/...`（两只适配器必须各自唯一可识别）；
- `ports[].secret`：由 `provision_keys.py` 随机生成，两端口不同；`Pn.key` **只分发给对应那台电脑**。

```sh
sudo cp "$HOME/dsxn-pairing/server.json" /etc/dualshare/server.json
sudo chown dualshare:dualshare /etc/dualshare/server.json
sudo chmod 600 /etc/dualshare/server.json
sudo systemctl daemon-reload
sudo systemctl enable --now dualshare
sudo systemctl status dualshare
```

## 6. 客户端运行

每台电脑安装 Python 3.8+、pyserial，并安装本包（在仓库根目录执行 `python -m pip install .`；或在仓库内以 `PYTHONPATH=src` 运行）。使用自己的端口与 `Pn.key`：

```sh
python -m dualshare.client --port COM5 --key-file P1.key status
python -m dualshare.client --port COM5 --key-file P1.key ls
python -m dualshare.client --port COM5 --key-file P1.key upload .\a.txt docs/a.txt
python -m dualshare.client --port COM5 --key-file P1.key download docs/a.txt .\a.txt
python -m dualshare.client --port COM5 --key-file P1.key mkdir docs
python -m dualshare.client --port COM5 --key-file P1.key rename docs/a.txt docs/b.txt
python -m dualshare.client --port COM5 --key-file P1.key trash docs/b.txt
python -m dualshare.client --port COM5 --key-file P1.key changes --since 0
python -m dualshare.gui
```

Linux 端口通常为 `/dev/ttyACM0`；macOS 为 `/dev/cu.usbmodem*`；Windows 为设备管理器中的 `COMx`。
客户端是**串口文件客户端**，不是系统本地盘符，不能假定任意桌面程序可把它当磁盘打开。

## 7. 双机并发验收与安全弹出

两台电脑各自执行（同一 `--run-id`，约同时启动；测试盘）：

```sh
python scripts/test_host_pair.py --port COM5 --key-file P1.key --name A --run-id TEST20261218
python scripts/test_host_pair.py --port COM6 --key-file P2.key --name B --run-id TEST20261218
```

安全弹出顺序：

1. 所有客户端停止传输、关闭句柄；
2. `sudo systemctl stop dualshare`；
3. `sync; sudo umount /mnt/dualshare`，确认已卸载后拔盘；
4. 换盘必须更新 `volume_uuid` 并重新挂载，禁止绕过 UUID 校验。
