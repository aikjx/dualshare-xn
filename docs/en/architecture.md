# Architecture and Protocol (DSXN/1)

English (default) | [简体中文](../zh-CN/architecture.md)

## 1. Topology

```text
 PC A ─ USB CDC ACM ─ Pico A ─ UART 3.3V RTS/CTS ─ USB-UART A ─┐
                                                               ├─ Linux controller (single volume owner)
 PC B ─ USB CDC ACM ─ Pico B ─ UART 3.3V RTS/CTS ─ USB-UART B ─┤     ├─ /mnt/dualshare  (USB drive mounted by UUID)
                                                               │     └─ /var/log/dualshare-audit.jsonl
 More PCs (config limit 16) … ──────────────────────────────────┘
```

- There is no transparent USB bridge between hosts; each computer sees only its own CDC/ACM serial device.
- The controller process creates no network socket (`server.py` does not import `socket`; the sample systemd unit sets `RestrictAddressFamilies=AF_UNIX`).
- Only the controller mounts the USB drive; all file operations go through `dualshare.server` serialization/checks.

## 2. Module Responsibilities

| Module | Responsibility |
|---|---|
| `src/dualshare/protocol.py` | DSXN/1 framing (single-line ASCII JSON ≤4096 B, must end with `\n`), `proof/verify/with_mac` (HMAC-SHA256), `CHUNK=768` |
| `src/dualshare/session.py` | One `Session` per physical port: `hello`/`auth` handshake, role `ro|rw`, MAC verification, strict `seq`, op dispatch, audit |
| `src/dualshare/store.py` | Single-owner volume store: path sandbox, paginated list, `stat`, `mkdir`, `rename`, soft delete, chunked upload/atomic replace, download, event queue |
| `src/dualshare/server.py` | Loads and validates `server.json`; one serial thread per port; mount/UUID verification; audit JSONL writer; bad-frame drain; `--test-dir` requires explicit env gate |
| `src/dualshare/client.py` | `DeviceClient` (handshake, signed calls, chunked upload/download, paginated `list_all`) + CLI subcommands |
| `src/dualshare/gui.py` | tkinter file manager: connect, list, upload, download, mkdir, trash, 3-second poll of `changes` |
| `src/dualshare/demo.py` | Hardware-free in-memory link demo (3 simulated hosts) |

## 3. Frames and Sessions

- **Request/response frame**: `{"args":{...},"id":"<hex>","mac":"<hex64>","op":"<name>","seq":N}\n` (keys sorted, `ensure_ascii=True`).
- **Handshake**:
  1. Client → `{"id":..., "op":"hello", "nonce":"<32 hex>"}`; server generates 16-byte random `server_nonce`, sets `tag = slot + "|" + client_nonce + "|" + server_nonce`, returns `{nonce, slot, protocol:"DSXN/1"}` (hello response is unsigned).
  2. Client → `{"id":..., "op":"auth", "proof": HMAC(key, "AUTH|" + json({"tag": tag}))}`; server checks with `compare_digest` and replies with `mac = HMAC(key, "RESP|" + tag | json(result))`.
  3. Every later request carries `mac = HMAC(key, "REQ|" + tag | json(req without mac))`; `seq` must equal previous +1; all responses are signed with `RESP|tag`.
- **MAC input**: `tag + "|"` + `json.dumps(payload, sort_keys=True, separators=(',',':'), ensure_ascii=True)`, HMAC-SHA256, key = 32-byte hex.
- **Roles**: `ro` rejects `mkdir/rename/remove/upload_*`; `status/list/stat/download/changes` allowed.
- **New connection semantics**: a well-formed `hello` calls `store.abort_actor(slot)` to reclaim an in-flight upload left by a previous connection on that port; a malformed `hello` never aborts anything.

## 4. Operations

| `op` | `args` | Result | Role |
|---|---|---|---|
| `status` | — | `{slot, role, event_seq, online}` | read |
| `list` | `path?` (default `.`), `start?` (default 0) | `{entries:[{name,directory,bytes,mtime}], next, event_seq}`, page size 4 | read |
| `stat` | `path` | `{directory, bytes, etag}`, `etag` = SHA-256 for regular files | read |
| `download` | `path`, `offset` | `{offset, data(base64 ≤768B), eof, size}` | read |
| `changes` | `since?` (default 0) | `{events(≤2 items), current, history_gap}` | read |
| `mkdir` | `path` | `{created: true}` | rw |
| `rename` | `src`, `dst` | `{renamed: true}`; conflict if destination exists or is reserved | rw |
| `remove` | `path` | `{trashed: true}`; moves to `.dsxn-trash/<24hex>_<name>` | rw |
| `upload_begin` | `path`, `expected?` | `{handle, offset:0, chunk_bytes:768}` | rw |
| `upload_chunk` | `handle`, `offset`, `data` | `{next}`; offset must equal accumulated bytes, chunk 1..768 | rw |
| `upload_finish` | `handle`, `size`, `sha256` | `{written, sha256}`; replaces only after integrity and target-version checks | rw |
| `upload_abort` | `handle` | `{aborted: true}` | rw |

Unknown ops, missing args, or type errors return signed error responses (`{id, ok:false, error, mac}`).

## 5. Storage and Security Invariants

1. **Path sandbox**: rejects empty path, absolute path, backslash, NUL, `.`/`..`/empty segments, paths >500 bytes or >32 segments, leading `.dsxn-incoming` / `.dsxn-trash`, any symlink segment, and resolved escapes outside root.
2. **Cross-platform new-name validation**: `mkdir`, `rename` destination, and `upload_begin` destination additionally require `name_ok` for every segment: no control chars, no `<>:"|?*`, no trailing dot/space, and not a Windows reserved device name (`CON/PRN/AUX/NUL/COM1-9/LPT1-9`, compared before the first `.`). Reading existing legacy files stays permissive.
3. **Volume identity**: production mode uses `Store(root, required_mount=True, volume_checker=...)`; every `_ready()` checks mountpoint and UUID; `--test-dir` is test-only and requires `DSXN_ALLOW_TEST_DIRECTORY=YES`.
4. **Upload**: staging under `.dsxn-incoming/<handle>` (created `O_EXCL`); `expected=None` allows creation only, hex `expected` must equal current target SHA-256; `upload_finish` verifies accumulated length, whole-file SHA-256, and current target `etag`, then `flush` + `fsync` + `os.replace` (same-volume atomic replace) + directory `fsync` (ignored if unsupported). **Every failure path releases the reservation and removes staging.**
5. **Concurrency**: `store.lock` (RLock) protects metadata/upload state; uploads to different paths interleave; same path is serialized by `reservations`; `rename/mkdir/remove` are globally exclusive. External processes writing directly to the mounted volume are outside the protocol (controller must own the mountpoint exclusively).
6. **Download consistency**: server reads chunks at `offset`; client takes `etag` from `stat` first, then re-checks `stat` after download; only if `etag` unchanged and length/SHA-256 match does it replace the final file from `.dualshare-part`.
7. **Events**: write ops append `{n, event, path, actor, at}`; `event_seq` is monotonic; queue cap 1024; `changes` reports `history_gap`.
8. **Audit**: `auth_success/auth_rejected/mac_rejected/mkdir/rename/remove/upload_finish` appended as JSON Lines to `audit_path` (`resource` truncated to 200 chars).

## 6. Persistence and Recovery

- On startup the service deletes leftover regular files in `.dsxn-incoming` (never directories/symlinks).
- On startup, if the volume is not mounted or UUID mismatches, `Store` initialization fails and refuses writes in all cases.
- When a host serial link disconnects, the server reclaims that port's `actor` in-flight uploads; other ports are unaffected.
- After a controller restart the event sequence resets to zero; clients must re-list the directory fully.
