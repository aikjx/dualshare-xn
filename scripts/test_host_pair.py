"""Run on each of two actual computers; distinct --port and --key-file.
Both sides upload a random payload, retrieve the other side's file, validate SHA-256.
Use on a TEST USB drive only. Start both programs around the same time.
"""
import argparse
import os
import pathlib
import secrets
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from dualshare.client import DeviceClient


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--port', required=True)
    p.add_argument('--key-file', required=True)
    p.add_argument('--name', required=True, choices=['A', 'B'])
    p.add_argument('--bytes', type=int, default=32768)
    p.add_argument('--run-id', required=True, help='same unique run ID on both computers; avoids stale test files')
    a = p.parse_args()
    try:
        import serial
    except ImportError:
        p.error('Install pyserial: python -m pip install pyserial==3.5')
    peer = 'B' if a.name == 'A' else 'A'
    with tempfile.TemporaryDirectory() as td:
        local = pathlib.Path(td) / 'local.bin'
        data = os.urandom(a.bytes)
        local.write_bytes(data)
        with serial.Serial(a.port, 460800, timeout=12, write_timeout=12) as link:
            cli = DeviceClient(link, pathlib.Path(a.key_file).read_text().strip())
            cli.upload(local, '%s-%s-probe.bin' % (a.run_id, a.name))
            started = time.monotonic()
            while time.monotonic() - started < 90:
                try:
                    desc = cli.call('stat', path='%s-%s-probe.bin' % (a.run_id, peer))
                    if not desc['directory']:
                        break
                except Exception:
                    pass
                time.sleep(2)
            else:
                raise RuntimeError('Peer upload not visible; run both computers concurrently')
            out = pathlib.Path(td) / 'peer.bin'
            result = cli.download('%s-%s-probe.bin' % (a.run_id, peer), out)
            print('PASS', a.name, 'downloaded', result['bytes'], 'bytes from peer; SHA256', result['sha256'])


if __name__ == '__main__':
    main()
