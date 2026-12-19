# DualShare XN — 纯 USB 多主机共享存储

**开源强化版 v1.2.1** · [English](README.md)（默认） | 简体中文

> 多台电脑各用一根 USB 线接入自己的 USB CDC 设备，中央 Linux 控制器**独占**管理 U 盘；
> 所有电脑访问**同一棵树**，并发上传/下载/改名/建目录/软删除，并通过事件序号增量轮询同步。
> **没有 USB 网卡、没有 IP、没有 SMB、没有 RNDIS/NCM、没有物理切换开关。**

本仓库是上游 **DualShare XN PureUSB Enterprise EVK v1.0-EVK**（MIT，2026-11-13）的开源化、可审计与缺陷修复版本。
上游版本评估、与旧版本对比、代码审计发现（F1–F9）与修复证据见
[`docs/en/analysis.md`](docs/en/analysis.md)（English）与 [`docs/zh-CN/analysis.md`](docs/zh-CN/analysis.md)（中文）。

> **诚实边界（先读）**：这是可运行、可复现的**软件参考实现 / P0 原理样机**，不是已认证的工业产品。
> 真实 Pico 固件未在本仓库环境编译烧录；真实双电脑 USB 链路、PCB/EMC、安规与量产认证均**未完成**。
> HMAC 只保护帧完整性与来源，**不加密文件内容**；exFAT/FAT 在意外断电下不保证原子持久化。
> 详见 [`docs/zh-CN/security.md`](docs/zh-CN/security.md) 与 [`docs/zh-CN/acceptance.md`](docs/zh-CN/acceptance.md)。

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
python -m unittest discover -s tests -v     # 27 项测试（Windows 跳过 1 项 POSIX 冒号文件名用例）
python -m pip install -e .                  # 可选：可编辑安装以获得 CLI/演示入口
python -m dualshare.demo                    # 三主机并发/冲突/只读/事件增量 的无硬件端到端演示
```

真实串口客户端/控制器才会导入 `pyserial==3.5`（`requirements.txt`，本项目唯一第三方运行时依赖）；
核心、测试与演示只用标准库。未安装时也可从源码运行（`PYTHONPATH=src python -m dualshare.demo`；PowerShell：`$env:PYTHONPATH="src"`）。

---

## 3. 主机端与控制器端

控制器（已按 [`docs/zh-CN/installation.md`](docs/zh-CN/installation.md) 完成挂载、密钥绑定后）：

```sh
bash scripts/check_controller.sh
bash scripts/install_controller.sh check
sudo bash scripts/install_controller.sh apply
python3 scripts/provision_keys.py --ports 2 --out "$HOME/dsxn-pairing"
```

按实际设备修改 `server.json` 的 `volume_uuid`、`volume_mount` 与每端 `device`，放到 `/etc/dualshare/server.json`（0600），再 `sudo systemctl enable --now dualshare`。

主机端（每台电脑使用自己那根 USB 线上的 Pico 串口与自己的 `Pn.key`）：

```sh
python -m dualshare.client --port COM5 --key-file P1.key status
python -m dualshare.client --port COM5 --key-file P1.key ls
python -m dualshare.client --port COM5 --key-file P1.key mkdir docs
python -m dualshare.client --port COM5 --key-file P1.key upload .\report.pdf docs/report.pdf
python -m dualshare.client --port COM5 --key-file P1.key download docs/report.pdf .\report.pdf
python -m dualshare.client --port COM5 --key-file P1.key changes --since 0
python -m dualshare.gui                     # tkinter 桌面文件管理器（每 3 秒轮询 changes）
```

双机并发验收脚本（两台电脑使用同一 `--run-id`，仅用测试盘）：

```sh
python scripts/test_host_pair.py --port COM5 --key-file P1.key --name A --run-id TEST001
python scripts/test_host_pair.py --port COM6 --key-file P2.key --name B --run-id TEST001
```

---

## 4. 相对 v1.0-EVK 的强化

完整说明与证据见 [`CHANGELOG.zh-CN.md`](CHANGELOG.zh-CN.md)、[`docs/zh-CN/analysis.md`](docs/zh-CN/analysis.md)。

- 修复 `upload_begin` 接受已存在目录为目标并泄漏暂存句柄/占位的问题。
- 修复 `upload_finish` 失败（哈希/大小不符、版本冲突、替换失败）后占位与临时文件残留。
- 新增跨平台新建名校验：拒绝 Windows 保留设备名、尾随点/空格、`<>:"|?*` 与控制字符。
- 修复主机端 `upload(overwrite=True)` 在远端文件不存在时误报 `not found`。
- 修复畸形 `hello` 误中断同端口在途上传；`seq` 拒绝布尔值 `true`。
- 加固配置校验、端口线程异常收敛、超长坏帧有界排空重同步。
- 修复上游自带 `test_empty_upload` 在 Windows 上因 `NamedTemporaryFile` 文件锁失败。
- 新增无硬件端到端演示 `dualshare.demo` 与回归测试。

协议仍为 **DSXN/1**（单行 ASCII JSON ≤4096 字节、768 字节分块、HMAC-SHA256、严格递增 `seq`），线格式未变，可与 v1.0-EVK 客户端/服务端互通。

---

## 5. 企业级目录结构

```text
.
├── README.md                  英文概览（默认）
├── README.zh-CN.md            中文概览
├── CHANGELOG.md               英文变更日志（默认）
├── CHANGELOG.zh-CN.md         中文变更日志
├── CONTRIBUTING.md            贡献指南（默认英文）
├── CONTRIBUTING.zh-CN.md      中文贡献指南
├── SECURITY.md                安全策略（英文入口）
├── SUPPORT.md                 支持范围与问题分流
├── CODE_OF_CONDUCT.md         行为准则
├── LICENSE                    MIT
├── .gitattributes             LF 行尾规范化
├── .editorconfig              编辑器编码/空白默认
├── pyproject.toml             打包配置（src 布局、CLI 入口）
├── requirements.txt           pyserial==3.5
├── src/
│   └── dualshare/             核心包（标准库；服务端无 socket）
│       ├── protocol.py        DSXN/1 帧编解码与 HMAC-SHA256
│       ├── session.py         每端口握手、认证、seq、角色
│       ├── store.py           单所有者卷存储与路径沙箱
│       ├── server.py          多串口网关与卷身份守卫
│       ├── client.py          主机 CLI 客户端
│       ├── gui.py             tkinter 桌面文件管理器
│       └── demo.py            无硬件端到端演示
├── tests/                     单元测试与加固回归测试
├── scripts/                   密钥生成、双机验收、预检、保守安装
├── configs/                   systemd 单元、udev 规则、fstab/离线模板
├── firmware/pico_cdc_uart/    RP2040 USB CDC ↔ UART 桥固件源码（未在此构建）
├── docs/
│   ├── README.md              文档总索引（默认英文）
│   ├── en/                    英文专题文档（默认）
│   └── zh-CN/                 中文专题文档
└── .github/                   CI 工作流、Issue/PR 模板
```

### 文档索引（默认 English）

| 文档 | 内容 |
|---|---|
| [`docs/zh-CN/analysis.md`](docs/zh-CN/analysis.md) | 上游版本评估、三种版本对比、审计发现 F1–F9、修复验证与遗留风险 |
| [`docs/zh-CN/architecture.md`](docs/zh-CN/architecture.md) | 架构、数据流、DSXN/1 帧格式、全部操作与不变量 |
| [`docs/zh-CN/installation.md`](docs/zh-CN/installation.md) | BOM/接线、控制端挂载与安装、密钥分发、客户端运行、安全弹出 |
| [`docs/zh-CN/security.md`](docs/zh-CN/security.md) | 威胁模型、已具备/未具备、生产安全门槛 |
| [`docs/zh-CN/acceptance.md`](docs/zh-CN/acceptance.md) | L0–L3 分级、T01–T24 实机放行矩阵、性能基线 |
| [`docs/zh-CN/operations.md`](docs/zh-CN/operations.md) | 日常 SOP、掉线/断电恢复、升级回滚 |
| [`docs/zh-CN/roadmap-and-gen2.md`](docs/zh-CN/roadmap-and-gen2.md) | 产品分型、量产电气/PCB 任务、性能与合规路线 |
| [English documentation](docs/en/analysis.md) | `docs/en/` 下的英文版本 |

---

## 6. 许可与来源

- 许可证：**MIT**（见 [`LICENSE`](LICENSE)）。保留上游版权声明：`Copyright (c) 2026 DualShare XN reference engineering contributors`。
- 上游来源：`DualShare_XN_PureUSB_Enterprise_EVK_v1_2026-11-13`（v1.0-EVK，MIT）。
- 第三方组件（Pico SDK / TinyUSB / pyserial）遵从各自许可证；量产前须完成 SBOM 与合规评估。
- 专利：上游 X1 专利草案未提交、未授权；本仓库不授予任何专利权，也不构成 FTO 结论。
