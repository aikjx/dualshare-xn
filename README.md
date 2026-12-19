# DualShare XN — 纯 USB 多主机共享存储（开源强化版 v1.1.0）

> 多台电脑各用一根 USB 线接入自己的 USB CDC 设备，中央 Linux 控制器**独占**管理 U 盘；
> 所有电脑访问**同一棵树**，并发上传/下载/改名/建目录/软删除，并通过事件序号增量同步。
> **没有 USB 网卡、没有 IP、没有 SMB、没有 RNDIS/NCM、没有物理切换开关。**

本仓库是对下载目录 `C:\Users\mo\Downloads\96_代码副本` 中**时间最新**的
`DualShare_XN_PureUSB_Enterprise_EVK_v1_2026-11-13`（2026-11-13 11:21，v1.0-EVK）的
开源化、可审计与缺陷修复版本。原包为 MIT 许可；完整版本判定、与旧版本的对比、
代码审计发现与修复证据见 [`docs/ANALYSIS.md`](docs/ANALYSIS.md)。

> **诚实边界（先读）**：这是可运行、可复现的**软件参考实现 / P0 原理样机**，不是已认证的工业产品。
> 真实 Pico 固件未编译烧录、真实双电脑 USB 链路未实测、PCB/EMC/安规/量产认证未完成；
> HMAC 只保证帧完整性与来源，不加密文件内容；exFAT/FAT 在意外断电下不保证原子持久化。
> 详见 [`docs/SECURITY.md`](docs/SECURITY.md) 与 [`docs/ACCEPTANCE.md`](docs/ACCEPTANCE.md)。

---

## 1. 适用形态

```
电脑 A ─ USB ─ RP2040(A) ═(UART 3.3V RTS/CTS)═ USB-UART-A ┐
                                                            ├─ 自供电 USB Hub ─ Linux 控制器 ─ USB U 盘
电脑 B ─ USB ─ RP2040(B) ═(UART 3.3V RTS/CTS)═ USB-UART-B ┘
```

- **中央控制器**：离线 Linux 主机 / Raspberry Pi（运行时软件禁用 Wi-Fi/蓝牙；注：Pi Zero 2 W 芯片仍物理带射频）。
- **电脑接口**：每台电脑一块 RP2040（Pico，非 Pico W），只做 USB CDC ↔ UART 字节桥；不拥有 U 盘、不保存密钥。
- **内部链路**：支持硬件 RTS/CTS 的 3.3V USB-UART 模块；默认 460800 baud。
- **U 盘**：仅插在中央控制器的自供电 Hub 上；所有主机禁止直接挂载 U 盘原始块设备。
- **速度**：460800 baud 8N1 理论上限约 46 kB/s（JSON/Base64 后更低），适合小文件与控制流，**不是高速移动硬盘替代品**。
- **扩展**：配置支持 1–16 个端口；N>2 的真实硬件扩展未验证。

---

## 2. 快速体验（无需任何硬件）

需要 Python 3.8+，核心与演示只依赖标准库：

```sh
python -m unittest discover -s tests -v    # 27 项单元/回归测试（Windows 下跳过 1 项 POSIX 文件名用例）
python -m dualshare.demo                   # 三主机并发/冲突/只读/事件增量 的无硬件端到端演示
```

真实串口客户端/控制器需要 `pyserial==3.5`（`requirements.txt`）：

```sh
python -m pip install -r requirements.txt
```

安装为命令行工具（可选）：

```sh
python -m pip install .
dualshare-usb-host --help
dualshare-usb-server --help
```

---

## 3. 主机端与控制器端

控制器（已按 `docs/INSTALL.md` 完成挂载、密钥绑定后）：

```sh
bash scripts/check_controller.sh
bash scripts/install_controller.sh check
sudo bash scripts/install_controller.sh apply
python3 scripts/provision_keys.py --ports 2 --out "$HOME/dsxn-pairing"
```

按实际设备修改 `server.json` 的 `volume_uuid`、`volume_mount` 与每端 `device`，放到
`/etc/dualshare/server.json`（0600），再 `sudo systemctl enable --now dualshare`。

主机端（每台电脑使用自己那根 USB 线上的 Pico 串口与自己的 `Pn.key`）：

```sh
python -m dualshare.client --port COM5 --key-file P1.key status
python -m dualshare.client --port COM5 --key-file P1.key ls
python -m dualshare.client --port COM5 --key-file P1.key mkdir docs
python -m dualshare.client --port COM5 --key-file P1.key upload .\report.pdf docs/report.pdf
python -m dualshare.client --port COM5 --key-file P1.key download docs/report.pdf .\report.pdf
python -m dualshare.client --port COM5 --key-file P1.key changes --since 0
python -m dualshare.gui                     # tkinter 桌面文件管理器（轮询 changes 自动刷新）
```

双机并发验收脚本（两台电脑使用同一 `--run-id`，仅用测试盘）：

```sh
python scripts/test_host_pair.py --port COM5 --key-file P1.key --name A --run-id TEST001
python scripts/test_host_pair.py --port COM6 --key-file P2.key --name B --run-id TEST001
```

---

## 4. 本开源强化版相对 v1.0-EVK 的改动

完整说明与证据见 [`CHANGELOG.md`](CHANGELOG.md) 与 [`docs/ANALYSIS.md`](docs/ANALYSIS.md)。摘要：

- **修复** `upload_begin` 接受已存在目录作目标并泄漏暂存句柄/占位的问题（改为显式拒绝并返回冲突）。
- **修复** `upload_finish` 失败（哈希/大小不符、替换失败）后占位与临时文件残留（失败即清理，可立即重试）。
- **修复** 跨平台文件名风险：新建路径拒绝 Windows 保留名（`CON`/`NUL`/`COM1`…）、尾随点/空格、`<>:"|?*` 与控制字符。
- **修复** 主机端 `upload(overwrite=True)` 在远端文件不存在时误报 `not found`。
- **修复** 畸形 `hello` 请求会误中断同端口在途上传；`seq` 拒绝布尔值 `True` 绕过 `seq == 1`。
- **加固** 配置校验（卷挂载点/卷 UUID/端口/密钥/波特率）、超长坏帧后的串口排空重同步、响应统一异常处理。
- **新增** 无硬件端到端演示 `dualshare.demo`、回归测试与完整分析/安装/安全/验收/运维文档。

协议仍为 **DSXN/1**（单行 ASCII JSON ≤4096 字节、768 字节分块、HMAC-SHA256、严格递增 seq），
线格式未变，可与 v1.0-EVK 客户端/服务端互通。

---

## 5. 目录结构

```text
dualshare/            核心包（标准库；服务端不创建任何网络 socket）
  protocol.py         DSXN/1 帧编解码与 HMAC-SHA256
  session.py          每物理端口认证会话：hello → auth → 签名请求/响应、seq、ro/rw
  store.py            单所有者卷文件服务：路径沙箱、分块暂存、SHA-256、乐观版本、回收站、事件
  server.py           多串口网关：配置校验、挂载/UUID 校验、审计日志、worker 循环
  client.py           主机 CLI 客户端（DeviceClient + argparse）
  gui.py              tkinter 桌面文件管理器（3 秒轮询 changes）
  demo.py             无硬件三主机端到端演示
tests/                单元测试与 v1.1.0 加固回归测试
scripts/              密钥生成、双机验收、控制器预检与保守安装脚本
configs/              systemd 服务、udev 规则模板、fstab 挂载模板、离线配置
firmware/             Pico RP2040 USB CDC ↔ UART 桥固件源码（未在本仓库环境编译/烧录）
docs/                 分析、架构、安装、安全、验收、运维、下一代方案
```

文档索引：

| 文档 | 内容 |
|---|---|
| [`docs/ANALYSIS.md`](docs/ANALYSIS.md) | **最新版本判定**、四套 DualShare 资料对比、代码审计发现（F1–F9）、修复证据与遗留风险 |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | 架构、数据流、DSXN/1 帧格式、全部操作与不变量 |
| [`docs/INSTALL.md`](docs/INSTALL.md) | BOM/接线、控制端挂载与安装、密钥分发、客户端运行、安全弹出 |
| [`docs/SECURITY.md`](docs/SECURITY.md) | 威胁模型、已具备/未具备、生产安全门槛 |
| [`docs/ACCEPTANCE.md`](docs/ACCEPTANCE.md) | L0–L3 分级、T01–T24 实机放行矩阵、性能基线 |
| [`docs/OPERATIONS.md`](docs/OPERATIONS.md) | 日常 SOP、掉线/断电恢复、升级回滚 |
| [`docs/ROADMAP-AND-GEN2.md`](docs/ROADMAP-AND-GEN2.md) | 产品分型、量产电气/PCB 任务、性能与合规路线 |

---

## 6. 许可与来源

- 许可证：**MIT**（见 [`LICENSE`](LICENSE)）。上游版权声明保留：`Copyright (c) 2026 DualShare XN reference engineering contributors`。
- 上游来源：`DualShare_XN_PureUSB_Enterprise_EVK_v1_2026-11-13`（2026-11-13，v1.0-EVK，MIT）。
- 第三方组件（Pico SDK / TinyUSB / pyserial）遵从各自许可证，见文档说明；量产前须自行完成 SBOM 与合规评估。
- 专利：资料中的 X1 专利文件仅为未提交、未授权的草案；本仓库不授予任何专利权，也不构成 FTO 结论。
