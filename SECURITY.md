# Security Policy

English (default) | [简体中文](docs/zh-CN/security.md)

## Supported Versions

| Version | Supported |
|---|---|
| 1.2.x | Yes |
| 1.1.x | Security fixes only |
| 1.0-EVK (upstream) | No (reference baseline) |

## Security Model Summary

- Data path is serial-only (USB CDC ACM ↔ UART); the core creates no network sockets.
- Per-port 256-bit HMAC-SHA256 keys, dual-nonce handshake, strict monotonic sequence numbers, and per-port
  `ro`/`rw` roles.
- Single-owner volume store with path sandbox, volume UUID verification, SHA-256 optimistic version checks,
  staged writes and atomic replace.

**Known boundaries** (do not treat as vulnerabilities without new impact): HMAC does not encrypt file
contents or serial plaintext; there is no per-user identity, MFA, rate limiting, or key rotation tooling; the
reference Pico firmware has no secure boot; exFAT/FAT provides no guaranteed power-loss atomicity; the design
assumes the controller exclusively owns the mounted volume. Full threat model:
[`docs/en/security.md`](docs/en/security.md) · [`docs/zh-CN/security.md`](docs/zh-CN/security.md).

This is a software reference implementation, not a certified industrial or safety product.

## Reporting a Vulnerability

Please **do not** open a public issue for security vulnerabilities. Use GitHub's private vulnerability
reporting on this repository (Security → Report a vulnerability / Security Advisories). If that channel is
unavailable, contact the maintainers through the repository's private contact channels and request a secure
channel before sharing details.

Include:

1. Affected version/commit and module (`protocol`, `session`, `store`, `server`, `client`, `gui`);
2. Preconditions (locals, physical access, serial port role, keys);
3. Reproduction steps or proof of concept (do not include real keys or third-party data);
4. Impact assessment and suggested mitigation if known.

We aim to acknowledge reports within 7 days and provide a remediation plan for confirmed issues. Please allow
coordinated disclosure before publishing details.

## Out of Scope

- Attacks that require the controller mountpoint to be writable by other local processes (outside the
  single-owner model);
- Physical-layer tampering/reading serial plaintext, where confidentiality was never claimed;
- Certification, regulatory, or patent/FTO questions (see `docs/en/roadmap-and-gen2.md`);
- Issues already documented as declared boundaries unless a new, materially worse impact is shown.
