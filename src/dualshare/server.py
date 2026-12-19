"""Serial-only gateway; each host port is a separately provisioned CDC-to-UART MCU.
Central USB disk is already mounted at the configured UUID; no network sockets.
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time

from .protocol import decode, encode, ProtocolError, MAX_LINE
from .session import Session
from .store import Store

MAX_BAD_FRAME_DRAIN = 16


def volume_check(path, expected_uuid):
    """Verify the exact mountpoint and UUID without requiring direct block reads.
    `findmnt` ordinarily obtains UUID from udev/libblkid metadata for non-root user.
    """
    def check():
        if not os.path.ismount(path) or not expected_uuid:
            return False
        uuid = subprocess.run(
            ['findmnt', '-n', '-o', 'UUID', '--target', str(path)],
            capture_output=True, text=True)
        if uuid.returncode == 0 and uuid.stdout.strip():
            return uuid.stdout.strip().lower() == expected_uuid.lower()
        source = subprocess.run(
            ['findmnt', '-n', '-o', 'SOURCE', '--target', str(path)],
            capture_output=True, text=True)
        if source.returncode != 0:
            return False
        expected_source = '/dev/disk/by-uuid/' + expected_uuid
        return (os.path.exists(expected_source) and
                os.path.realpath(source.stdout.strip()) == os.path.realpath(expected_source))
    return check


def validate_config(cfg):
    if not isinstance(cfg, dict):
        raise ValueError('config must be a JSON object')
    if not isinstance(cfg.get('volume_mount'), str) or not cfg['volume_mount'].startswith('/'):
        raise ValueError('volume_mount must be an absolute path')
    if not isinstance(cfg.get('volume_uuid'), str) or not cfg['volume_uuid'].strip():
        raise ValueError('volume_uuid is required')
    ports = cfg.get('ports')
    if not isinstance(ports, list) or not ports:
        raise ValueError('config needs ports')
    if len(ports) > 16:
        raise ValueError('must have 1..16 unique physical ports')
    for p in ports:
        if not isinstance(p, dict):
            raise ValueError('port entry must be an object')
        slot = p.get('slot')
        if not isinstance(slot, str) or not slot or len(slot) > 16:
            raise ValueError('invalid port slot')
        device = p.get('device')
        if not isinstance(device, str) or not (device.startswith('/dev/serial/by-id/') or device.startswith('/dev/ttyUSB')):
            raise ValueError('serial device must be USB-UART adapter')
        if p.get('role') not in ('ro', 'rw'):
            raise ValueError('invalid role or secret')
        secret = p.get('secret')
        if not isinstance(secret, str) or len(secret) != 64:
            raise ValueError('invalid role or secret')
        try:
            bytes.fromhex(secret)
        except ValueError:
            raise ValueError('invalid role or secret')
        baud = p.get('baud', 460800)
        if isinstance(baud, bool) or not isinstance(baud, int) or not 1200 <= baud <= 4000000:
            raise ValueError('invalid baud')
    if len(set(p['slot'] for p in ports)) != len(ports):
        raise ValueError('duplicate port slots')
    if len(set(p['device'] for p in ports)) != len(ports):
        raise ValueError('must have 1..16 unique physical ports')


def audit_factory(path):
    lock = threading.Lock()

    def audit(slot, action, resource):
        record = {'ts': int(time.time()), 'slot': slot, 'action': action, 'resource': resource[:200]}
        with lock:
            with open(path, 'a', encoding='utf8') as f:
                f.write(json.dumps(record, ensure_ascii=False) + '\n')
    return audit


def _drain_after_bad_frame(link, max_frames=MAX_BAD_FRAME_DRAIN):
    """Discard the remainder of an oversized/truncated line so the next frame resyncs."""
    drained = 0
    try:
        for _ in range(max_frames):
            rest = link.readline(MAX_LINE + 1)
            drained += len(rest)
            if not rest or rest.endswith(b'\n'):
                break
    except (OSError, RuntimeError, ValueError):
        pass
    return drained


def worker(port, store, audit, stop):
    try:
        import serial
    except ImportError as exc:
        raise RuntimeError('install pyserial on controller') from exc
    while not stop.is_set():
        try:
            with serial.Serial(port['device'], baudrate=port.get('baud', 460800), timeout=0.5,
                               write_timeout=3, exclusive=True, rtscts=True) as link:
                session = Session(store, port['slot'], port['secret'], audit, port['role'])
                while not stop.is_set():
                    raw = link.readline(MAX_LINE + 1)
                    if not raw:
                        continue
                    try:
                        req = decode(raw)
                        out = session.handle(req)
                    except ProtocolError as exc:
                        if not raw.endswith(b'\n'):
                            _drain_after_bad_frame(link)
                        out = {'id': '', 'ok': False, 'error': str(exc)}
                    link.write(encode(out))
        except (OSError, RuntimeError) as exc:
            print('PORT', port['slot'], 'disconnected/error:', exc, file=sys.stderr)
            store.abort_actor(port['slot'])
            stop.wait(2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', required=True)
    ap.add_argument('--test-dir', help='TEST ONLY: bypass real block-device mount and UUID check')
    args = ap.parse_args()
    try:
        with open(args.config, encoding='utf8') as f:
            cfg = json.load(f)
        validate_config(cfg)
    except (OSError, ValueError) as exc:
        ap.error('invalid config: %s' % exc)
    if not args.test_dir:
        root = cfg['volume_mount']
        checker = volume_check(root, cfg['volume_uuid'])
        store = Store(root, required_mount=True, volume_checker=checker)
    else:
        if not os.environ.get('DSXN_ALLOW_TEST_DIRECTORY') == 'YES':
            ap.error('--test-dir requires DSXN_ALLOW_TEST_DIRECTORY=YES')
        store = Store(args.test_dir, required_mount=False)
    try:
        import serial as _serial  # noqa: F401
    except ImportError:
        ap.error('pyserial is required on the controller: python -m pip install pyserial==3.5')
    audit = audit_factory(cfg.get('audit_path', '/var/log/dualshare-audit.jsonl'))
    stop = threading.Event()
    threads = []
    for port in cfg['ports']:
        t = threading.Thread(target=worker, args=(port, store, audit, stop), daemon=True, name=port['slot'])
        t.start()
        threads.append(t)
    print('DualShare XN serial-only gateway running:', ','.join(p['slot'] for p in cfg['ports']))
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        stop.set()
        for t in threads:
            t.join(timeout=3)


if __name__ == '__main__':
    main()
