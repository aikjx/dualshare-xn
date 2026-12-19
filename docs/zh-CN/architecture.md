# 架构与协议（DSXN/1）

[English (default)](../en/architecture.md) | 简体中文

## 1. 拓扑

```text
 PC A ─ USB CDC ACM ─ Pico A ─ UART 3.3V RTS/CTS ─ USB-UART A ─┐
                                                               ├─ Linux 控制器（唯一卷所有者）
 PC B ─ USB CDC ACM ─ Pico B ─ UART 3.3V RTS/CTS ─ USB-UART B ─┤     ├─ /mnt/dualshare  (按 UUID 挂载 U 盘)
                                                               │     └─ /var/log/dualshare-audit.jsonl
 更多 PC（配置上限 16）… ───────────────────────────────────────┘
```

- 主机之间没有透明 USB 桥；每台电脑只看到自己的 CDC/ACM 串口设备。
- 控制器进程不创建任何网络 socket（`server.py` 不导入 `socket`；示例 systemd 单元设 `RestrictAddressFamilies=AF_UNIX`）。
- U 盘只有控制器挂载；所有文件操作经 `dualshare.server` 串行化/校验。

## 2. 模块职责

| 模块 | 职责 |
|---|---|
| `src/dualshare/protocol.py` | DSXN/1 帧编解码（ASCII JSON 单行、≤4096 B、必须以 `\n` 结束）、`proof/verify/with_mac`（HMAC-SHA256）、常量 `CHUNK=768` |
| `src/dualshare/session.py` | 每个物理端口一个 `Session`：`hello`/`auth` 握手、角色 `ro|rw`、签名校验、严格 `seq`、分发操作、审计 |
| `src/dualshare/store.py` | 单所有者卷存储：路径沙箱、分页列目录、`stat`、`mkdir`、`rename`、软删除、分块上传/原子替换、下载、事件队列 |
| `src/dualshare/server.py` | 读取 `server.json` 并校验；每端口起一个串口线程；挂载点/卷 UUID 校验；审计文件写入；坏帧排空；`--test-dir` 需显式环境变量 |
| `src/dualshare/client.py` | `DeviceClient`（握手、签名调用、分块上传/下载、分页 `list_all`）+ CLI 子命令 |
| `src/dualshare/gui.py` | tkinter 桌面文件管理器：连接、列目录、上传、下载、新建目录、回收站、3 秒轮询 `changes` |
| `src/dualshare/demo.py` | 无硬件内存链路演示（3 个模拟主机） |

## 3. 帧与会话

- **请求/响应帧**：`{"args":{...},"id":"<hex>","mac":"<hex64>","op":"<name>","seq":N}\n`（键排序输出，`ensure_ascii=True`）。
- **握手**：
  1. 客户端 → `{"id":..., "op":"hello", "nonce":"<32 hex>"}`；服务端生成 16 字节随机 `server_nonce`，`tag = slot + "|" + client_nonce + "|" + server_nonce`，返回 `{nonce, slot, protocol:"DSXN/1"}`（hello 响应不签名）。
  2. 客户端 → `{"id":..., "op":"auth", "proof": HMAC(key, "AUTH|" + json({"tag": tag}))}`；服务端 `compare_digest` 校验，成功后响应带 `mac = HMAC(key, "RESP|" + tag | json(result))`。
  3. 之后每个请求 `mac = HMAC(key, "REQ|" + tag | json(req 去掉 mac))`，`seq` 必须严格等于上一次 +1；响应均带 `RESP|tag` 签名。
- **签名材料**：`tag + "|"` + `json.dumps(payload, sort_keys=True, separators=(',',':'), ensure_ascii=True)`，HMAC-SHA256，密钥为 32 字节 hex。
- **角色**：`ro` 拒绝 `mkdir/rename/remove/upload_*`；`status/list/stat/download/changes` 允许。
- **新连接语义**：合法的 `hello` 会调用 `store.abort_actor(slot)` 回收该端口旧连接遗留的在途上传；畸形 `hello` 不做回收。

## 4. 操作表

| `op` | `args` | 结果 | 角色 |
|---|---|---|---|
| `status` | — | `{slot, role, event_seq, online}` | 只读 |
| `list` | `path?`（默认 `.`）、`start?`（默认 0） | `{entries:[{name,directory,bytes,mtime}], next, event_seq}`，页大小 4 | 只读 |
| `stat` | `path` | `{directory, bytes, etag}`，`etag` = 普通文件 SHA-256 | 只读 |
| `download` | `path`, `offset` | `{offset, data(base64 ≤768B), eof, size}` | 只读 |
| `changes` | `since?`（默认 0） | `{events(≤2 条), current, history_gap}` | 只读 |
| `mkdir` | `path` | `{created: true}` | rw |
| `rename` | `src`, `dst` | `{renamed: true}`；目标存在或占用时报冲突 | rw |
| `remove` | `path` | `{trashed: true}`；移入 `.dsxn-trash/<24hex>_<name>` | rw |
| `upload_begin` | `path`, `expected?` | `{handle, offset:0, chunk_bytes:768}` | rw |
| `upload_chunk` | `handle`, `offset`, `data` | `{next}`；offset 必须等于累计字节，块长 1..768 | rw |
| `upload_finish` | `handle`, `size`, `sha256` | `{written, sha256}`；校验通过且目标未变才替换 | rw |
| `upload_abort` | `handle` | `{aborted: true}` | rw |

未知操作、参数缺失或类型错误均返回签名错误响应（`{id, ok:false, error, mac}`）。

## 5. 存储与安全不变量

1. **路径沙箱**：拒绝空路径、绝对路径、反斜杠、NUL、`.`/`..`/空段、超过 500 字节或 32 段的路径、首段为 `.dsxn-incoming` / `.dsxn-trash`、任一段为符号链接、解析后逃逸根目录。
2. **跨平台新建名校验**：`mkdir`、`rename` 目标、`upload_begin` 目标额外要求每段满足 `name_ok`：无控制字符、无 `<>:"|?*`、不以点/空格结尾、非 Windows 保留设备名（`CON/PRN/AUX/NUL/COM1-9/LPT1-9`，按首个 `.` 前名称比较）。读取既有文件仍宽松以兼容历史介质。
3. **卷身份**：生产模式 `Store(root, required_mount=True, volume_checker=...)`；每次 `_ready()` 检查挂载点与 UUID；`--test-dir` 仅供测试且要求 `DSXN_ALLOW_TEST_DIRECTORY=YES`。
4. **上传**：暂存在 `.dsxn-incoming/<handle>`（`O_EXCL` 创建）；`expected` 为 None 仅允许新建，`expected` 为 hex 时必须等于当前目标 SHA-256；`upload_finish` 先核对累计长度、整文件 SHA-256、当前目标 `etag`，再 `flush` + `fsync` + `os.replace`（同卷原子替换）+ 目录 `fsync`（不支持则忽略）。**任一失败路径都释放占位并删除暂存**。
5. **并发**：`store.lock`（RLock）保护元数据/上传状态；不同路径上传可交错执行；同路径由 `reservations` 互斥；`rename/mkdir/remove` 全局互斥。外部进程直接修改挂载卷不在协议保护内（控制器应独占挂载点）。
6. **下载一致性**：服务端按 `offset` 读块；客户端先 `stat` 取 `etag`，下载完再 `stat`，只有 `etag` 未变且长度/SHA-256 一致才把 `.dualshare-part` 替换为最终文件。
7. **事件**：写操作追加 `{n, event, path, actor, at}`；`event_seq` 单调递增；队列上限 1024，`changes` 检测 `history_gap`。
8. **审计**：`auth_success/auth_rejected/mac_rejected/mkdir/rename/remove/upload_finish` 以 JSON Lines 追加到 `audit_path`（`resource` 截断 200 字符）。

## 6. 持久化与恢复

- 服务启动时清理 `.dsxn-incoming` 中遗留的普通文件（不删除目录/符号链接）。
- 服务启动时若未挂载或 UUID 不符则 `Store` 初始化失败，拒绝在所有情况下写入。
- 运行中断开某主机串口：服务端回收该端口 `actor` 的在途上传；其他端口不受影响。
- 控制器异常重启后事件序号归零，客户端需重新全量列目录。
