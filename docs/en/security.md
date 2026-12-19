# Security Architecture and Threat Model

English (default) | [简体中文](../zh-CN/security.md)

## 1. Interfaces and Trust Boundary

- Host USB side exposes only **USB CDC ACM** (serial class); no USB Ethernet/NCM, RNDIS, SMB, Wi-Fi AP or TCP/IP addresses.
- Data path: host → USB CDC → RP2040 UART bridge → USB-UART → controller serial port → sole file service → USB drive.
- No transparent USB bridge between host A and B; each host reaches the unified file service only through its own port key.
- The controller process opens no network listener; the example systemd unit uses `RestrictAddressFamilies=AF_UNIX`, `NoNewPrivileges`, `ProtectSystem=strict`, `MemoryDenyWriteExecute`, etc.

## 2. Implemented (Software Layer)

1. One unique 256-bit random key per physical port; `hello` dual-nonce handshake then `auth` proof, followed by HMAC-SHA256 on every request/response.
2. Strictly increasing `seq` (rejects replay, reordering, booleans); distinct nonces make cross-session frame replay non-trivial.
3. Independent `ro`/`rw` role per port; operations audited per port.
4. Protocol uses only local serial; no network dependency (core uses the standard library, no sockets, no telemetry).
5. Path sandbox: rejects `..`, absolute paths, backslash, NUL, internal staging/trash dirs, and symlink escapes; new paths additionally validate cross-platform names (Windows reserved names, trailing dot/space, illegal characters).
6. Writes: strictly increasing chunk offset, chunk ≤768 B, strict Base64; whole-file SHA-256 + size check, optimistic version compare (`expected`), staging + same-volume atomic replace, `fsync`; failures clean staging and reservations.
7. Volume identity: production mode requires mountpoint + UUID match, re-checked before every request; swapped/unmounted drive is refused.
8. Download: client compares `etag` before/after `stat` + integrity check before atomic final replace.
9. Host disconnect: controller reclaims that port's in-flight upload; unknown/malformed requests return signed errors without killing the port thread; bad frames are drained with a bound to prevent desync.

## 3. Not Implemented / Do Not Overstate

- **No confidentiality**: HMAC does not encrypt file contents or serial plaintext; anyone able to probe the physical wiring can read serial data. Confidentiality requires audited AEAD session encryption and secure hardware.
- **No strong identity**: each port has one static key as a device-level credential; no user identity, MFA, key rotation/revocation tooling, rate limiting, or brute-force lockout. Key-file permissions are the host's responsibility.
- **Firmware not a trust anchor**: RP2040 reference firmware has no secure boot, signature verification, or tamper resistance; the Linux controller also has no read-only rootfs/TPM/measured boot/SBOM vulnerability scanning configured.
- **TOCTOU**: path checks and actual opens are not all implemented via `openat2`/dirfd; environments where untrusted local processes can modify the same mountpoint have a race window. The controller must own the mountpoint exclusively.
- **Power-loss atomicity**: exFAT/FAT32 do not guarantee atomic persistence in all cases; staging + `fsync` is no substitute for battery backup and power-loss testing.
- **Content hygiene**: no virus/ransomware scanning, no OEM program signature verification; offline does not mean safe.
- **Enterprise policy**: USB CDC may be blocked by DLP/device allowlists; customer IT must approve explicitly.
- **No third-party security assessment**: no penetration test, SAST/DAST, protocol fuzzing, or formal certification.
- **Known interface limits**: `changes` returns at most 2 events per call, in-memory queue caps at 1024, sequence resets on restart; fixed page size 4; no throughput/starvation/fairness stress tests.

## 4. Production Security Gates (Required Before Release)

- Lawfully allocated USB VID/PID, unique per-device serial numbers, unextractable per-port keys, pairing/revocation/rotation procedures.
- Signed firmware and secure boot, rollback protection, supply-chain integrity and SBOM.
- Per-port flow/capacity limits and rate limiting so one host cannot starve all ports.
- Permission model (multi-user isolation, admin audit, append-only logs with time traceability).
- N-host starvation, fairness, resource-exhaustion and timeout-retry performance tests.
- Physical isolation and failure-mode verification (ground potential difference, backfeed, ESD) where required.
- Target-market compliance assessment (EMC, safety, RoHS, radio regulations, USB-IF marks, etc.).
