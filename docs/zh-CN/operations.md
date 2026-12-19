# 运维、故障恢复与升级

[English (default)](../en/operations.md) | 简体中文

## 1. 日常 SOP

1. 上电前检查电源、Hub 供电与接线；确认中央控制器挂载 `/mnt/dualshare` 且 UUID 正确。
2. `systemctl status dualshare`；在主机端执行 `status` 确认端口槽位与角色。
3. 双机同时使用时优先操作不同文件；覆盖同名文件必须先取得远端 SHA-256 作为版本前提。
4. 每日将 U 盘内容备份到另一独立介质；本系统不是备份系统。
5. 每周检查审计日志 `/var/log/dualshare-audit.jsonl`（按端口记录认证、拒绝、写操作）与 U 盘剩余空间。
6. 安全弹出：所有客户端停止传输 → `sudo systemctl stop dualshare` → `sync; sudo umount /mnt/dualshare` → 确认卸载后拔盘；换盘必须更新 `volume_uuid` 并重新挂载。

## 2. 故障恢复

| 现象 | 处理 |
|---|---|
| 单台电脑掉线 | 控制器自动回收该端口在途上传（删除暂存、释放占位）；重连后重新完整上传（不支持断点续传） |
| 控制器异常重启 | 启动时清理 `.dsxn-incoming` 中残留普通文件；事件序号归零，客户端需重新全量列目录；先检查 U 盘内容完整性 |
| U 盘突然断开 | 每次请求前复核挂载点与卷 UUID，不符即报错；**禁止**把新盘或系统目录当旧盘继续写 |
| 服务启动失败 | 检查 `findmnt /mnt/dualshare`、`blkid` 的 UUID 与 `/etc/dualshare/server.json`、串口设备路径与 `dialout` 权限、`journalctl -u dualshare` |
| 认证失败 | 检查是否接错端口或拿错 `Pn.key`；不要为恢复功能关闭 HMAC 校验 |
| 响应超时/丢包 | 检查 RTS/CTS 接线、3.3V 电平、460800 波特率、线束长度；重新插拔后再试 |
| 文件冲突 | 重新 `stat` 获取最新 SHA-256，人工确认后以新版本前提重新上传；旧版本不会被静默覆盖 |

严禁：直接格式化 U 盘作为「修复」；绕过 UUID 校验；修改源码关闭 MAC/seq 检查；使用超出密钥权限的全局 `chmod 666`。

## 3. 升级与回滚（手工流程，无自动更新器）

1. 维护窗口内先备份 U 盘与 `/etc/dualshare/server.json`（密钥单独保管）。
2. 更新前在测试目录运行 `python -m unittest discover -s tests -v` 与 `python -m dualshare.demo`。
3. 停止服务 → 替换 `/opt/dualshare/dualshare` 代码（源：`src/dualshare/`） → `systemctl restart dualshare`。
4. 固件升级：断开所有主机，保留旧 UF2；按一台 → 两台 → 多台逐步升级；本仓库不含签名固件体系。
5. 回滚：恢复旧源码目录并重启服务；确认旧版本 `DSXN/1` 互通（本仓库未改协议线格式）。

## 4. 运维安全

- `/etc/dualshare/server.json` 权限 0600 且仅 `dualshare` 用户/组可读；密钥泄露时重新生成并重新配对全部端口。
- `pi-zero2-offline-config.txt` 仅通过 `dtoverlay` 禁用 Wi-Fi/蓝牙功能，芯片仍物理存在；高等级需求须从 BOM 层选用无射频硬件。
- 定期在测试盘上演练：断开一台主机、拔掉 U 盘、服务重启、错误密钥与重复请求。
