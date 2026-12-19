#!/usr/bin/env python3
"""Generate one unique 256-bit secret per physical port. Run on trusted controller."""
import argparse
import json
import pathlib
import secrets


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--ports', type=int, default=2)
    p.add_argument('--out', default='provisioned')
    p.add_argument('--devices', nargs='*', help='controller-side USB-UART /dev/serial/by-id paths')
    a = p.parse_args()
    if not 2 <= a.ports <= 16:
        p.error('ports must be 2..16')
    if a.devices and len(a.devices) != a.ports:
        p.error('one --devices name per port required')
    folder = pathlib.Path(a.out).resolve()
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    config = {'volume_mount': '/mnt/dualshare', 'volume_uuid': 'CHANGE-TO-REAL-UUID',
              'audit_path': '/var/log/dualshare-audit.jsonl', 'ports': []}
    for i in range(a.ports):
        slot = 'P%d' % (i + 1)
        secret = secrets.token_hex(32)
        filename = folder / (slot + '.key')
        filename.write_text(secret + '\n')
        try:
            filename.chmod(0o600)
        except OSError:
            pass
        config['ports'].append({
            'slot': slot,
            'device': a.devices[i] if a.devices else '/dev/serial/by-id/REPLACE_' + slot,
            'baud': 460800,
            'secret': secret,
            'role': 'rw',
        })
    server_cfg = folder / 'server.json'
    server_cfg.write_text(json.dumps(config, indent=2))
    try:
        server_cfg.chmod(0o600)
    except OSError:
        pass
    print('Provisioned', a.ports, 'ports in', folder)
    print('SECURITY: distribute Pn.key ONLY to its designated host; keep server.json on controller.')


if __name__ == '__main__':
    main()
