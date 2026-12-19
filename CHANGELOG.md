# Changelog

## v1.1.0 — 开源强化版（2026-12-18，基线 v1.0-EVK 2026-11-13）

本版本对 `DualShare_XN_PureUSB_Enterprise_EVK_v1_2026-11-13`（v1.0-EVK）做开源化整理与缺陷修复，
**线协议 DSXN/1 不变**，既有 v1.0-EVK 客户端与服务端可直接互通。

### Fixed

- **`store.upload_begin` 目录目标**：原实现对已存在目录调用 `upload_begin(path='dir', expected=None)` 会成功
  分配暂存句柄与占位（`_etag` 对目录返回 `None`），随后 `upload_finish` 在 `os.replace` 处失败并留下句柄。
  现改为冲突拒绝（`destination is not a regular file`），且不产生任何暂存状态。
- **`store.upload_finish` 失败清理**：哈希/大小不符、版本冲突或 `os.replace` 失败时原实现保留
  `active` / `reservations` 与打开的暂存文件，直到客户端显式 `upload_abort` 或端口断开。现任何失败路径
  都会关闭并删除暂存文件、释放占位，另一主机可立即重试。
- **跨平台文件名安全**：新建路径（`mkdir`、`rename` 目标、`upload_begin` 目标）拒绝 Windows 保留设备名
  （`CON`/`PRN`/`AUX`/`NUL`/`COM1-9`/`LPT1-9`，含扩展名形式如 `nul.txt`）、尾随点或空格、`<>:"|?*` 与控制字符，
  避免 Windows 客户端无法打开/删除共享卷上的文件。只读访问已存在的历史文件不受影响。
- **`client.upload(overwrite=True)`**：远端文件不存在时原实现因 `stat` 抛 `not found` 直接失败；
  现在视为新建文件。远端已存在但仍用 `expected` 做乐观版本校验。
- **`session.hello`**：非法的 `hello`（如非法 nonce）原实现在校验前就调用 `abort_actor`，会误中断同端口
  在途上传；现在先校验 nonce 再回收。合法的 `hello` 仍按协议释放旧连接遗留的上传。
- **`session` 序号校验**：布尔 `True` 在 Python 中与整数 `1` 相等，原检查可被 `seq: true` 绕过；
  现在显式拒绝布尔值。
- **`server.validate_config`**：补齐 `volume_mount` / `volume_uuid`、端口槽位与设备唯一性、槽位合法性、
  密钥 hex 校验、波特率类型与范围；`main` 对坏配置给出明确 CLI 错误而非回溯异常。
- **`server.worker` 坏帧重同步**：超长/无换行帧被 `readline(MAX_LINE+1)` 截断后，排空该行剩余字节
  （有界）再返回错误，避免后续帧错位。
- **`session` 异常收敛**：单请求的存储/OS 异常统一转为签名错误响应，不终止端口线程。
- **测试可移植性**：上游 `test_empty_upload` 使用仍处于打开状态的 `NamedTemporaryFile`，在 Windows 上
  必然 `PermissionError`；现改用 `mkstemp` 并关闭后上传。

### Added

- `dualshare.demo`：无硬件三主机端到端演示（并发独立上传、同名创建竞争、版本冲突、只读拒绝、事件增量）。
- `tests/test_hardening.py`：针对上述修复的回归测试（共 14 项，含配置校验、坏帧排空、协议 ASCII 严格性）。
- `docs/ANALYSIS.md`：最新版本判定、四套资料对比、审计发现（F1–F9）与修复证据。
- 完整的开源工程文档：README、CHANGELOG、`docs/ARCHITECTURE.md`、`docs/INSTALL.md`、`docs/SECURITY.md`、
  `docs/ACCEPTANCE.md`、`docs/OPERATIONS.md`、`docs/ROADMAP-AND-GEN2.md`。
- `docs/` 中吸收自上游 EVK 的采购/接线/验收/合规结论，并统一修订为当前目录结构。

### Changed

- `pyproject.toml`：版本 1.1.0，`requires-python >=3.8`（实测 3.8.8），补 GUI 入口 `dualshare-usb-gui`。
- `configs/dualshare.service` 与安装脚本适配单目录结构（`/opt/dualshare`，不再嵌套 `software/`）。
- `protocol.decode` 拒绝非 ASCII 帧；`protocol.encode` 仍输出 ASCII（`ensure_ascii=True`）保持兼容。
- `client.py` 移除 Python 3.8 不支持的赋值表达式写法，去除未使用导入。

### Unchanged boundaries

- 仍是**低速 P0 参考实现**（460800 baud UART）；不是高速盘替代品。
- 真实 Pico 固件编译/烧录、真实双电脑 USB 链路、PCB/EMC/安规/量产认证**未执行**。
- HMAC 不加密文件内容；无人类账号认证、无速率限制、无固件签名/安全启动。
