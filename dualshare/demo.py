"""Hardware-free end-to-end demo: three simulated hosts share one volume.

Run: python -m dualshare.demo
Shows concurrent independent uploads, same-file creation conflict, version
conflict, read-only rejection and incremental change polling. No sockets.
"""
import base64
import hashlib
import json
import pathlib
import tempfile
import threading

from .client import DeviceClient
from .protocol import ProtocolError, decode, encode
from .session import Session
from .store import Store


class MemoryWire:
    """In-process stand-in for a CDC serial link (same framing as real port)."""

    def __init__(self, session):
        self.session = session
        self.pending = b''
        self.lock = threading.Lock()

    def write(self, data):
        with self.lock:
            self.pending = encode(self.session.handle(decode(data)))

    def readline(self, n=4097):
        with self.lock:
            return self.pending


def run():
    report = {'demo': 'dualshare-xn/1', 'steps': []}
    with tempfile.TemporaryDirectory() as td:
        base = pathlib.Path(td) / 'volume'
        base.mkdir()
        store = Store(base, required_mount=False)
        ka, kb, kr = '11' * 32, '22' * 32, '33' * 32
        a = DeviceClient(MemoryWire(Session(store, 'A', ka)), ka)
        b = DeviceClient(MemoryWire(Session(store, 'B', kb)), kb)
        r = DeviceClient(MemoryWire(Session(store, 'R', kr, role='ro')), kr)
        local = pathlib.Path(td) / 'host'
        local.mkdir()
        payloads = {'A.dat': b'a' * 5000, 'B.dat': b'b' * 5000}
        errors = []

        def upload_one(client, name):
            src = local / name
            src.write_bytes(payloads[name])
            try:
                client.upload(str(src), name)
            except Exception as exc:
                errors.append(str(exc))

        threads = [
            threading.Thread(target=upload_one, args=(a, 'A.dat')),
            threading.Thread(target=upload_one, args=(b, 'B.dat')),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        if errors:
            raise RuntimeError('concurrent upload failed: %s' % errors)
        for name, content in payloads.items():
            assert (base / name).read_bytes() == content
        report['steps'].append('concurrent independent uploads: 2 files SHA-256 OK')

        choices = []

        def race(client, tag):
            try:
                client.call('upload_begin', path='race.bin', expected=None)
                choices.append('ok')
            except ProtocolError:
                choices.append('conflict')

        t1 = threading.Thread(target=race, args=(a, 'A'))
        t2 = threading.Thread(target=race, args=(b, 'B'))
        t1.start(); t2.start(); t1.join(); t2.join()
        store.abort_actor('A')
        store.abort_actor('B')
        if sorted(choices) != ['conflict', 'ok']:
            raise RuntimeError('same-file creation race must yield one winner')
        report['steps'].append('same-file creation race: exactly one winner')

        (base / 'version.txt').write_bytes(b'v1')
        expected = a.call('stat', path='version.txt')['etag']
        h = a.call('upload_begin', path='version.txt', expected=expected)['handle']
        a.call('upload_chunk', handle=h, offset=0, data=base64.b64encode(b'v2').decode())
        (base / 'version.txt').write_bytes(b'external')
        try:
            a.call('upload_finish', handle=h, size=2, sha256=hashlib.sha256(b'v2').hexdigest())
            raise RuntimeError('version conflict expected')
        except ProtocolError:
            pass
        if (base / 'version.txt').read_bytes() != b'external':
            raise RuntimeError('conflicting upload must not overwrite newer bytes')
        report['steps'].append('version conflict: newer bytes preserved')

        try:
            r.call('mkdir', path='nope')
            raise RuntimeError('read-only role accepted mkdir')
        except ProtocolError:
            pass
        report['steps'].append('read-only role: write rejected')

        before = b.call('changes', since=0)['current']
        a.call('mkdir', path='sub')
        changes = b.call('changes', since=before)
        if not any(e['path'] == 'sub' for e in changes['events']):
            raise RuntimeError('incremental change event missing')
        report['steps'].append('change polling: mkdir event visible to peer')

        listing = r.list_all('.')
        names = sorted(e['name'] for e in listing['entries'])
        if names != ['A.dat', 'B.dat', 'sub', 'version.txt']:
            raise RuntimeError('unexpected listing: %s' % names)
        report['steps'].append('read-only listing: matches shared tree')
        report['ok'] = True
        report['files'] = names
        report['event_seq'] = store.event_seq
    return report


def main():
    print(json.dumps(run(), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
