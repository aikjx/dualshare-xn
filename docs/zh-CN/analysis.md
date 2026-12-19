# 最新版本分析与开源化报告

[English (default)](../en/analysis.md) | 简体中文

日期：2026-12-18  
对象：`C:\Users\mo\Downloads\96_代码副本` 中与「多 USB / 多电脑实时数据打通」相关的全部资料  
产出：本仓库 `dualshare-xn` v1.1.0（基于最新版 v1.0-EVK 的开源强化版）

---

## 1. 资料盘点与「最新版本」判定

### 1.1 目录内相关压缩包（按修改时间排序）

| 文件 | 修改时间 | 大小 | 定位 |
|---|---|---:|---|
| `DualShare_X1_Engineering_Kit_v0.3.zip` | 2026-11-13 08:20 | 4,841,513 B | DualShare X1 工程交付包 v0.3：Go 控制器 + **USB NCM 虚拟网卡 + HTTPS Web UI**，目标硬件为双 USB-C Device 端口 + PCIe x1 独立 USB Host |
| `DualShare_X1_CN_PCT_Patent_Drafts_2026-11-13.zip` | 2026-11-13 08:37 | 433,371 B | X1 的中国/PCT 专利草案（**未提交、未授权**，附 FTO 风险备忘） |
| `DualShare_XN_OffShelf_Kit_V1.zip` | 2026-11-13 10:21 | 574,500 B | DualShare XN 现成件套件 v1.0：树莓派 4B + 交换机 + 双 USB→RJ45 + **私有 SMB**（USB-Ethernet 路线） |
| `DualShare_XN_PureUSB_Enterprise_EVK_v1_2026-11-13 (1).zip` | **2026-11-13 11:21** | 819,730 B | **DualShare XN 纯 USB 企业级验证套件 v1.0-EVK**：Python 服务端/CLI/GUI + USB CDC ACM ↔ UART 串口链路 + Pico 固件源码，**全面删除网络** |

四个 DualShare 包的 SHA-256（前 64 位完整值）：

```text
0e8c0351fd0c0dd77e139e041eeba27cd1afd5b3ea127fa72c75f2b3ee76dc2b *DualShare_X1_Engineering_Kit_v0.3.zip
74587b8e37004cdfcbb7765190687dcdea90147a960cc3d0da2a8b7b475dd416 *DualShare_X1_CN_PCT_Patent_Drafts_2026-11-13.zip
b46bacff3be19bd50d87e8fb48225acd2e790db21c080c87fdedea75781bf07d *DualShare_XN_OffShelf_Kit_V1.zip
2b87e99de2803775dbb2a7ed46f5b0c8260fe7fdd84596c36391d64fd88c89b4 *DualShare_XN_PureUSB_Enterprise_EVK_v1_2026-11-13 (1).zip
```

> 文件名中的 `(1)` 是下载副本命名；目录内没有同名不带 `(1)` 的另一份副本，未做内容合并。

### 1.2 判定结论

**最新版本 = `DualShare_XN_PureUSB_Enterprise_EVK_v1_2026-11-13`（v1.0-EVK，2026-11-13 11:21）。**

依据：

1. 时间上晚于 X1 工程包（08:20）、X1 专利草案（08:37）与 XN 现成件套件（10:21），是 DualShare 系列中最后修改的一份；
2. 架构上是 XN 系列的最终形态：release notes 明确「保留多主机文件级一致性能力，**全面删除网络依赖**，用 USB CDC ACM + UART 实现双/多独立主机通信」；
3. 目录内另有更晚的 `src.zip`（2026-12-16）及 `ip-compliance-*`、`nexus_*`、`ProgramVault_*`、`Cloudflare-Static-Deploy-v1.zip` 等，但分别为 `aibot_common` RPA 脚本集、IP 合规扫描、量化研究/销售 OS、CNC/PLC 程序保险箱与静态站点部署，**与多 USB 多电脑数据打通无关**，不纳入本项目；`ProgramVault_*` 属于既有独立合成项目，不在本轮范围。

### 1.3 四套 DualShare 资料对比

| 维度 | X1 v0.3 | XN OffShelf v1 | XN PureUSB v1.0-EVK（最新） |
|---|---|---|---|
| 主机→控制器物理链路 | USB-C Device，控制器暴露 **USB NCM 网卡** | USB→RJ45 网卡 + 千兆交换机 | **USB CDC ACM 串口**（Pico）+ 3.3V UART |
| 主机看到的设备 | 虚拟网卡 + HTTPS Web UI / SMB | SMB 网络共享盘 | USB 串口（COM / ttyACM），**无网络接口** |
| 控制器实现 | Go 单二进制，HTML/JS 内嵌 | 树莓派 OS + Samba + dnsmasq | Python 标准库（`dualshare` 包），HTML 无 |
| 认证/会话 | 管理员口令会话 + CSRF Cookie | Samba 本地用户 + SMB3 | **每物理端口独立 256-bit 密钥** + 双 nonce 握手 + 逐帧 HMAC-SHA256 + 严格递增 seq |
| 并发模型 | ETag/If-Match、同文件串行、全局元数据锁 | Samba 文件锁 | 同文件按路径占位串行、不同文件并发、SHA-256 乐观版本校验、分块暂存后原子替换 |
| 变更通知 | SSE | 客户端文件管理器自然刷新 | 客户端轮询 `changes(since)` 增量事件 + GUI 每 3 秒轮询 |
| 路径安全 | `openat` + `O_NOFOLLOW` + Windows 保留名校验 | Samba 挂载守卫 | Python 逐段符号链接检查、逃逸校验、私有序目录保护（本轮补齐 Windows 保留名校验） |
| 传输粒度/速度 | HTTP 流，理论高速（实测未做） | 千兆 SMB（实测未做） | 768 B 分块 Base64，460800 baud，理论约 46 kB/s，实际更低 |
| 硬件验证状态 | 软件 P0 通过；真实双 UDC/PCIe/EMC 未测 | 容器单测 + 脚本语法；真机未测 | 容器 13 项模拟测试通过；固件实编/实烧、双电脑 USB、真实 U 盘挂载未测 |

结论：最新版选择「牺牲吞吐换掉全部网络栈」，用每端口密钥与串口帧协议实现**无 IP、无 SMB、无 NCM/RNDIS 的纯 USB 多主机文件共享**，更贴合「多 USB 多电脑实时数据打通」的字面目标；代价是只适合小文件与控制类数据。

---

## 2. 最新版架构摘要

```text
主机 A ─ CDC ACM ─ Pico A ─ UART(RTS/CTS) ─ USB-UART A ─┐
                                                       ├─ Linux 控制器(dualshare.server) ─ USB U 盘(唯一所有者)
主机 B ─ CDC ACM ─ Pico B ─ UART(RTS/CTS) ─ USB-UART B ─┘        │
                                                       └─ /var/log/dualshare-audit.jsonl（按端口审计）
```

- **协议 DSXN/1**：单行 ASCII JSON，帧上限 4096 字节，分块 768 字节；`hello(nonce)` → `auth(proof)` → 签名请求/响应；HMAC-SHA256 覆盖完整请求对象（含 `seq`、`args`、`id`）与响应对象。
- **操作集**：`status / list / stat / mkdir / rename / remove / download / upload_begin / upload_chunk / upload_finish / upload_abort / changes`；`ro` 角色禁写操作。
- **单所有者卷服务**：控制器启动时校验挂载点 + `volume_uuid`（`findmnt`），且**每次请求前**重新校验；U 盘绝不暴露给主机作为块设备。
- **写入流程**：`upload_begin(expected?)` → 顺序 `upload_chunk` → `upload_finish(size, sha256)`；暂存位于 `.dsxn-incoming/<handle>`，校验通过且当前目标 `etag == expected` 后 `fsync` + `os.replace` 原子替换；启动时清理残留暂存普通文件，端口新握手或断线时回收该端口在途上传。
- **并发与版本**：不同路径可同时上传；同路径用 `reservations` 占位；`expected` 为目标 SHA-256（新建必须 `None`），外部修改导致 `upload_finish` 冲突且保留新字节；`rename/mkdir/remove` 走全局互斥锁。
- **软删除**：`remove` 移动到 `.dsxn-trash/<随机前缀>_<原名>`；列表/统计/寻址均拒绝内部目录。
- **变更通知**：每次写操作递增 `event_seq` 并追加事件（内存 deque 上限 1024，重启后计数归零）；`changes(since)` 返回 `events`（最多 2 条）、`current` 与 `history_gap`。
- **客户端**：`DeviceClient`（CLI 与 GUI 共用）+ `download` 临时 `.dualshare-part` 双端 SHA-256 校验 + 失败保留现场。

---

## 3. 上游基线复现

在 Windows + Python 3.8.8 上对**未修改**的上游 v1.0-EVK `software/` 运行其自带测试：

```text
python -m unittest discover -s tests -v
Ran 13 tests in 0.688s
FAILED (errors=1)
ERROR test_empty_upload: PermissionError: [Errno 13] ... NamedTemporaryFile
```

- 12 项通过；唯一错误是**测试自身在 Windows 上的可移植性缺陷**：`test_empty_upload` 用 `tempfile.NamedTemporaryFile()` 打开文件的同时用路径重新 `open()`，Windows 下被文件锁拒绝（上游验证报告在 Linux 容器中记录 13 项 PASS）。
- 上游 `release/VERIFICATION_REPORT.md` 中「真实双电脑/Pico 固件编译烧录/UART 实物/U 盘真实挂载/N=4、8/EMC/认证」均明确标注 **NOT RUN**。

---

## 4. 代码审计发现（F1–F9）

严重度：高 = 可导致状态损坏或误拒绝；中 = 功能错误/跨平台故障；低 = 健壮性或可维护性。  
「探针」= 在未修改的上游代码上实际运行验证过。

| 编号 | 严重度 | 发现 | 证据 | 本轮处置 |
|---|---|---|---|---|
| F1 | 高 | `Store.upload_begin` 可把**已存在的目录**当作上传目标：`_etag(dir)` 返回 `None`，`expected=None` 时通过检查，随后 `upload_finish` 在 `os.replace(tmp, dir)` 必败，期间占用目录路径并打开暂存文件 | 探针：`mkdir('dir1')` 后 `upload_begin(path='dir1')` 返回 `handle`，`store.active` 与 `reservations` 均多出一条 | 已修复：`upload_begin` 显式拒绝非普通文件目标，且不产生暂存状态；回归 `test_upload_to_directory_rejected` |
| F2 | 高 | `Store.upload_finish` 失败路径不清理：大小/SHA-256 不符、版本冲突或替换失败时 `active`、`reservations` 与打开句柄保留，只有显式 `upload_abort` 或端口断开才释放；Windows 上文件句柄还会阻止清理 | 探针：错 size 的 `upload_finish` 后 `reservations` 仍包含 `z.bin` 与 `dir1` | 已修复：所有失败分支调用 `_cleanup`，关闭并删除暂存、释放占位；回归 `test_failed_finish_releases_reservation`、`test_finish_replace_failure_cleans_up` |
| F3 | 中 | 新建路径未校验跨平台文件名：`CON`、`nul.txt`、`a.`、`x `、`a*b`、`a?b` 等被接受（X1 Go 版已有 `NameOK`；Python 版缺失）。U 盘在 Linux 上写入后，Windows 主机无法打开或删除这些名字 | 探针：`mkdir('CON')`、`mkdir('a.')`、`mkdir('nul.txt')`、`mkdir('x ')` 全部成功 | 已修复：`store.name_ok` + 新建路径严格校验；读取既有历史文件仍宽松；回归 `test_name_portability_validator`、`test_reserved_names_rejected_for_new_paths`、`test_existing_legacy_name_still_readable` |
| F4 | 中 | `DeviceClient.upload(overwrite=True)` 先 `stat` 取 `etag`；远端文件不存在时 `stat` 抛 `StorageError: not found`，导致 GUI 选择「允许覆盖」后上传新文件失败 | 探针：`upload(..., overwrite=True)` 到新路径报 `ProtocolError: StorageError: not found` | 已修复：仅 `not found` 时回退 `expected=None`（新建），其他错误照常抛出；回归 `test_client_overwrite_true_on_new_and_existing` |
| F5 | 中 | `Session.handle` 在 `hello` 中**先** `store.abort_actor(slot)` 再校验 nonce：一个畸形 `hello` 会中断同端口在途上传；另 `seq` 校验用 `isinstance(seq, int)`，Python 中 `True == 1` 可让 `seq: true` 通过第一帧 | 阅读 + 新回归测试复现 | 已修复：先校验 nonce 再回收；显式拒绝 `bool` 类型 `seq`（及 `offset`/`start`/`size`/`since`）；回归 `test_bad_hello_preserves_active_upload`、`test_valid_hello_releases_stale_upload`、`test_bool_seq_and_invalid_request_type_rejected` |
| F6 | 低 | `server.validate_config` 未校验 `volume_mount`/`volume_uuid`、槽位非空、密钥 hex、波特率类型；缺字段在 `main` 里以 `KeyError` 回溯退出 | 阅读 + 回归测试 | 已修复并给出明确 `ap.error` 信息；回归 `test_validate_config` |
| F7 | 低 | 超长/无换行坏帧：`readline(MAX_LINE+1)` 截断后仅回一条错误，该行剩余字节会被当成后续帧，导致串口流错位 | 阅读 | 已修复：`_drain_after_bad_frame` 有界排空直到换行，再回错误；回归 `test_drain_after_bad_frame` |
| F8 | 低 | `test_empty_upload` 在 Windows 因 `NamedTemporaryFile` 文件锁失败（上游基线 12/13） | 基线实跑 | 测试改为 `mkstemp` 后关闭再上传；复跑通过 |
| F9 | 提示（未改边界） | 协议/实现已自述的边界：HMAC 不加密文件内容；单请求异常原实现只捕获部分异常类型，其他异常可能终止端口线程；无会话速率限制/审计 fsync；每次 `changes` 最多返回 2 条事件；`list` 页大小固定 4 条；`download` 不持锁依赖前后 `etag` 比对；TOCTOU 依赖控制器独占挂载点 | 阅读上游 `SECURITY`/`03_安全架构与威胁模型.md` 与源码 | 单请求异常已收敛为统一错误响应；其余保留为**显式声明边界**，列入 §6 遗留风险 |

补充确认的**正确行为**（上游已有，未改动）：路径穿越/绝对路径/反斜杠/内部目录/符号链接被拒绝；只读角色写操作被拒；篡改请求 MAC 失败且不落地；同名创建竞争仅一胜；版本冲突保留外部新字节；连接断开回收该端口在途上传；递归分页覆盖 27 个长中文名；`_cleanup` 之外无隐藏网络调用（`server.py` 无 `socket` 导入，systemd 限制 `AF_UNIX`）。

---

## 5. 本轮开源化产出与验证

### 5.1 代码变更

- 核心：`src/dualshare/protocol.py`、`session.py`、`store.py`、`server.py`、`client.py`、`gui.py`（重写整理 + F1–F7 修复）+ 新增 `src/dualshare/demo.py`、`src/dualshare/__init__.py`（v1.1.0 起 `DSXN/1`；v1.2.0 迁入 `src/` 布局）。
- 测试：`tests/test_protocol_store.py`（移植 13 项并修复 F8）、`tests/test_hardening.py`（14 项回归）。
- 工程：`scripts/`（`provision_keys.py`、`test_host_pair.py`、`check_controller.sh`、`install_controller.sh` 适配 `src/` 布局并避免不安全的宽松权限）、`configs/`（systemd/udev/fstab/离线模板）、`firmware/pico_cdc_uart/`（上游源码原样保留，未编译）、`pyproject.toml`、`requirements.txt`、`LICENSE`、`.gitignore`。
- 文档：`README.md`（English default）/`README.zh-CN.md`、`CHANGELOG.md`/`CHANGELOG.zh-CN.md`、`CONTRIBUTING.md`/`CONTRIBUTING.zh-CN.md`、`SECURITY.md`；专题文档 `docs/en/`（English default）与 `docs/zh-CN/`（中文）各含 `analysis`、`architecture`、`installation`、`security`、`acceptance`、`operations`、`roadmap-and-gen2`。

### 5.2 实测记录（本机 Windows，Python 3.8.8）

| 检查 | 命令 | 结果 |
|---|---|---|
| 单元 + 回归测试 | `python -m unittest discover -s tests -v` | **27 项，OK（skipped=1）**；跳过项为 POSIX 冒号文件名用例（Windows 无法创建该类文件） |
| 无硬件端到端演示 | `python -m pip install -e .` 后 `python -m dualshare.demo`（或 `PYTHONPATH=src python -m dualshare.demo`） | `ok=true`：并发独立上传 SHA-256 一致、同名创建竞争仅一胜、版本冲突保留新字节、只读拒绝写、`mkdir` 事件对端可见、只读列表一致 |
| 字节码编译 | `python -m compileall -q src tests scripts` | 通过 |
| 脚本语法 | `bash -n scripts/check_controller.sh scripts/install_controller.sh` | 通过 |
| 模块导入 | 导入 `dualshare` 全部子模块 | 通过（`gui` 仅导入 tkinter，不自动开窗） |
| 真实串口/固件/双机 | — | **未执行**（无硬件、无 Pico SDK 工具链） |

说明：本环境的 `go` 为 1.16，无法复跑 X1 Go 套件（其要求 Go 1.23）；本轮对象为最新版 Python 工程，未修改 X1 源码。

---

## 6. 遗留风险与未验证项（不可夸大）

1. **真实硬件全链路未验证**：Pico 固件未编译/烧录；FT232/CP2102N 模块 RTS/CTS 引脚是否引出未实测；两主机同时枚举、长时间并发、真实 U 盘（exFAT/FAT32/ext4）挂载均未执行。
2. **低速**：460800 baud、768 B 分块 + Base64 + JSON，理论有效吞吐远低于 46 kB/s；不适合大文件/视频/产线图像。
3. **无机密性**：HMAC 只保护完整性与来源，文件内容与串口明文可被物理接线探测读取；无 AEAD 会话加密。
4. **认证模型薄弱**：每端口一个静态 256-bit 密钥文件，无轮换/吊销工具、无人员身份、无 MFA、无速率限制/防暴力握手锁定；密钥文件安全依赖主机端权限。
5. **掉电原子性**：暂存 + `fsync` + `os.replace` 是 best-effort；exFAT/FAT 目录项更新与廉价 U 盘缓存仍可能造成掉电不一致，需电池备份或现场 SOP。
6. **TOCTOU**：逐段 `is_symlink` + `resolve` 检查与真实打开之间存在时间窗，安全依赖「控制器独占挂载点、无其他本地进程写同一目录」（上游已声明，未改为 `openat2`/dirfd 实现）。
7. **`changes` 语义**：内存事件队列上限 1024、每次最多返回 2 条；重启后 `event_seq` 归零；客户端以轮询实现「准实时」，不保证毫秒级或离线合并。
8. **单卷/单控制器**：一个控制器绑定一个挂载点与一个卷 UUID；多 U 盘/多控制器注册不在本版范围（属上游设计边界）。
9. **固件与合规**：开发 VID/PID（`0xCAFE`）与固定开发序列号不可量产；无安全启动、固件签名、SBOM、EMC/ESD/安规/USB-IF 认证；X1 专利草案未申请未授权，无 FTO 结论。
10. **数值/长度边界**：未做超大目录、超长路径压力测试；`_path` 限路径 500 字节、最多 32 段。

---

## 7. 为什么选 MIT 开源与资料取舍

- 上游三份相关包（X1、XN OffShelf、XN PureUSB）均声明 MIT；保留上游版权声明与 `LICENSE` 即可合法重写/再分发，无 copyleft 冲突。第三方组件（pico-sdk、TinyUSB、pyserial）许可证与 SBOM 义务在 `docs/zh-CN/roadmap-and-gen2.md` / `docs/en/roadmap-and-gen2.md` 声明。
- **未纳入仓库**：上游 `docs/*.docx`、`*.pdf` 二进制手册与 `release/*.pyz` 预打包产物、`SHA256SUMS.txt`（指向旧目录结构，已失效）；相关工程结论改写入本仓库 `docs/` 并按新目录校正。
- 开源边界：本仓库只开源软件参考实现与文档。量产所需 PCB/Gerber、BOM 询价、认证报告、专利正式文本均**不存在于本仓库**，不得据本仓库对外宣称已取得认证或专利。
