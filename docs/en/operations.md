# Operations, Failure Recovery and Upgrades

English (default) | [简体中文](../zh-CN/operations.md)

## 1. Daily SOP

1. Before power-on check power supplies, hub power and wiring; verify the controller mounts `/mnt/dualshare` and the UUID is correct.
2. `systemctl status dualshare`; on each host run `status` to confirm port slot and role.
3. When two hosts work concurrently, prefer different files; to overwrite a same-named file, first obtain the remote SHA-256 as the version precondition.
4. Back up the USB drive to another independent medium daily; this system is not a backup system.
5. Weekly: inspect `/var/log/dualshare-audit.jsonl` (per-port auth, rejection, write ops) and free space on the drive.
6. Safe eject: stop transfers on all clients → `sudo systemctl stop dualshare` → `sync; sudo umount /mnt/dualshare` → confirm unmounted and unplug; for a different drive, update `volume_uuid` and remount.

## 2. Failure Recovery

| Symptom | Action |
|---|---|
| One host disconnects | Controller automatically reclaims that port's in-flight uploads (removes staging, frees reservation); reconnect and re-upload fully (no resume support) |
| Controller restart after crash | Startup cleans leftover regular files in `.dsxn-incoming`; event sequence resets, clients must re-list; check drive contents first |
| USB drive suddenly unplugged | Mountpoint and volume UUID are re-checked before every request; mismatch errors out. **Never** let a new drive or system directory continue as the old volume |
| Service fails to start | Check `findmnt /mnt/dualshare`, `blkid` UUID vs `/etc/dualshare/server.json`, serial device path and `dialout` membership, `journalctl -u dualshare` |
| Authentication failure | Check whether the wrong port or wrong `Pn.key` is used; do not disable HMAC verification to "recover" |
| Timeouts / packet loss | Check RTS/CTS wiring, 3.3V levels, 460800 baud, cable length; replug and retry |
| File conflict | Re-run `stat` for the latest SHA-256, confirm manually, then re-upload with the new version precondition; old versions are never silently overwritten |

Never: format the drive as a "fix"; bypass UUID verification; modify source to disable MAC/seq checks; use a global `chmod 666` beyond key permissions.

## 3. Upgrade and Rollback (Manual Procedure, No Auto-Updater)

1. In a maintenance window, back up the drive and `/etc/dualshare/server.json` (keep keys separately).
2. Before upgrading, run `python -m unittest discover -s tests -v` and `python -m dualshare.demo` in a test directory.
3. Stop the service → replace `/opt/dualshare/dualshare` code (source: `src/dualshare/`) → `systemctl restart dualshare`.
4. Firmware upgrade: disconnect all hosts, keep old UF2; roll out one unit → two → more; this repository has no signed firmware system.
5. Rollback: restore old source directory and restart; confirm the old version is `DSXN/1` compatible (wire format unchanged in this repository).

## 4. Operational Security

- `/etc/dualshare/server.json` must be 0600 and readable only by user/group `dualshare`; on key leak, regenerate and re-pair every port.
- `pi-zero2-offline-config.txt` only disables Wi-Fi/Bluetooth functionality via `dtoverlay`; the silicon remains physically present. High-assurance needs require radio-free hardware at BOM level.
- Periodically rehearse on a test drive: disconnect one host, unplug the drive, restart the service, wrong key, and replayed request.
