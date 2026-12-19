"""Regression tests for the v1.1.0 hardening fixes (latest EVK audit findings)."""
import base64
import hashlib
import os
import pathlib
import sys
import tempfile
import threading
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from dualshare import server
from dualshare.client import DeviceClient
from dualshare.demo import run as run_demo
from dualshare.protocol import ProtocolError, decode, encode, proof, with_mac
from dualshare.session import Session
from dualshare.store import Store, name_ok
from tests.test_protocol_store import KEY_A, KEY_B, MockWire

VALID_CONFIG = {
    'volume_mount': '/mnt/dualshare',
    'volume_uuid': '1234-ABCD',
    'audit_path': '/var/log/dualshare-audit.jsonl',
    'ports': [
        {'slot': 'P1', 'device': '/dev/serial/by-id/usb-A', 'baud': 460800, 'secret': '11' * 32, 'role': 'rw'},
        {'slot': 'P2', 'device': '/dev/serial/by-id/usb-B', 'baud': 460800, 'secret': '22' * 32, 'role': 'ro'},
    ],
}


class HardeningTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)
        self.store = Store(self.base, required_mount=False)
        self.a = DeviceClient(MockWire(Session(self.store, 'A', KEY_A)), KEY_A)
        self.b = DeviceClient(MockWire(Session(self.store, 'B', KEY_B)), KEY_B)

    def tearDown(self):
        self.store.abort_actor('A')
        self.store.abort_actor('B')
        self.store.abort_actor('R')
        self.tmp.cleanup()

    # F1: upload_begin used to accept an existing directory target and leak staging state.
    def test_upload_to_directory_rejected(self):
        self.a.call('mkdir', path='dir1')
        with self.assertRaises(ProtocolError) as ctx:
            self.a.call('upload_begin', path='dir1', expected=None)
        self.assertIn('not a regular file', str(ctx.exception))
        self.assertEqual(self.store.active, {})
        self.assertEqual(self.store.reservations, {})
        self.assertEqual(list((self.base / '.dsxn-incoming').iterdir()), [])

    # F2: failed upload_finish used to keep the reservation and staging file open.
    def test_failed_finish_releases_reservation(self):
        handle = self.a.call('upload_begin', path='z.bin', expected=None)['handle']
        self.a.call('upload_chunk', handle=handle, offset=0, data=base64.b64encode(b'zz').decode())
        with self.assertRaises(ProtocolError):
            self.a.call('upload_finish', handle=handle, size=3, sha256=hashlib.sha256(b'zz').hexdigest())
        self.assertEqual(self.store.active, {})
        self.assertEqual(self.store.reservations, {})
        self.assertEqual(list((self.base / '.dsxn-incoming').iterdir()), [])
        other = self.b.call('upload_begin', path='z.bin', expected=None)
        self.assertIn('handle', other)
        self.store.abort_actor('B')

    def test_finish_replace_failure_cleans_up(self):
        handle = self.a.call('upload_begin', path='blocked.bin', expected=None)['handle']
        self.a.call('upload_chunk', handle=handle, offset=0, data=base64.b64encode(b'data').decode())
        (self.base / 'blocked.bin').mkdir()
        with self.assertRaises(ProtocolError):
            self.a.call('upload_finish', handle=handle, size=4, sha256=hashlib.sha256(b'data').hexdigest())
        self.assertEqual(self.store.active, {})
        self.assertEqual(self.store.reservations, {})
        self.assertEqual(list((self.base / '.dsxn-incoming').iterdir()), [])

    # F3: portable file names (Windows reserved names, trailing dot/space, illegal chars).
    def test_name_portability_validator(self):
        for bad in ('CON', 'con.txt', 'nul', 'PRN ', 'COM1.log', 'lpt9', 'a.', 'b ',
                    'a:b', 'a*b', 'a?b', 'a<b', 'a>b', 'a|b', 'a"b', 'ctl\x01', '', '.', '..'):
            self.assertFalse(name_ok(bad), repr(bad))
        for good in ('normal.txt', '中文目录', 'a.b.c', '.hidden', 'x-y_z (1).dat', 'CONSOLE'):
            self.assertTrue(name_ok(good), repr(good))

    def test_reserved_names_rejected_for_new_paths(self):
        for bad in ('CON', 'nul.txt', 'a.', 'name:stream'):
            with self.assertRaises(ProtocolError, msg=repr(bad)):
                self.a.call('mkdir', path=bad)
            with self.assertRaises(ProtocolError, msg=repr(bad)):
                self.a.call('upload_begin', path=bad, expected=None)
        self.assertEqual(self.store.active, {})
        self.assertEqual(self.store.reservations, {})

    @unittest.skipIf(os.name == 'nt', 'colon file names cannot be created on Windows')
    def test_existing_legacy_name_still_readable(self):
        legacy = self.base / 'legacy:name.txt'
        legacy.write_bytes(b'old')
        self.assertTrue(self.a.call('stat', path='legacy:name.txt')['etag'])
        self.assertIn('legacy:name.txt', [e['name'] for e in self.a.list_all('.')['entries']])

    # F4: client.upload(overwrite=True) used to fail when the remote file did not exist.
    def test_client_overwrite_true_on_new_and_existing(self):
        src1 = self.base.parent / 'dxn-upload-1.bin'
        src2 = self.base.parent / 'dxn-upload-2.bin'
        src1.write_bytes(b'first-version')
        src2.write_bytes(b'second-version')
        try:
            r1 = self.a.upload(str(src1), 'fresh.bin', overwrite=True)
            self.assertEqual(r1['written'], len(b'first-version'))
            r2 = self.a.upload(str(src2), 'fresh.bin', overwrite=True)
            self.assertEqual(r2['written'], len(b'second-version'))
        finally:
            for p in (src1, src2):
                try:
                    p.unlink()
                except OSError:
                    pass
        self.assertEqual((self.base / 'fresh.bin').read_bytes(), b'second-version')

    # F5 (session): malformed hello must not abort an in-flight upload; bool seq rejected.
    def test_bad_hello_preserves_active_upload(self):
        session = Session(self.store, 'A', KEY_A)
        client = DeviceClient(MockWire(session), KEY_A)
        handle = client.call('upload_begin', path='inflight.bin', expected=None)['handle']
        self.assertIn(handle, self.store.active)
        reply = session.handle({'id': 'bad', 'op': 'hello', 'nonce': 'short'})
        self.assertFalse(reply['ok'])
        self.assertIn(handle, self.store.active)
        self.store.abort_actor('A')
        self.assertEqual(self.store.active, {})

    def test_valid_hello_releases_stale_upload(self):
        session = Session(self.store, 'A', KEY_A)
        client = DeviceClient(MockWire(session), KEY_A)
        client.call('upload_begin', path='stale.bin', expected=None)
        self.assertEqual(len(self.store.active), 1)
        reply = session.handle({'id': 'h', 'op': 'hello', 'nonce': 'a' * 32})
        self.assertTrue(reply['ok'])
        self.assertEqual(self.store.active, {})

    def test_bool_seq_and_invalid_request_type_rejected(self):
        secret = KEY_A
        session = Session(self.store, 'A', secret)
        n = 'b' * 32
        hello = session.handle({'id': 'h', 'op': 'hello', 'nonce': n})
        tag = 'A|' + n + '|' + hello['result']['nonce']
        auth = session.handle({'id': 'u', 'op': 'auth', 'proof': proof(secret, 'AUTH', {'tag': tag})})
        self.assertTrue(auth['ok'])
        req = with_mac(secret, 'REQ|' + tag, {'id': 'r', 'op': 'status', 'seq': True})
        res = session.handle(req)
        self.assertFalse(res['ok'])
        self.assertIn('sequence', res['error'])
        bad = session.handle(['not', 'an', 'object'])
        self.assertFalse(bad['ok'])

    # F6: config validation and framing helpers.
    def test_validate_config(self):
        server.validate_config(VALID_CONFIG)
        bad_cases = []
        c = dict(VALID_CONFIG); del c['ports']; bad_cases.append(c)
        c = dict(VALID_CONFIG); del c['volume_uuid']; bad_cases.append(c)
        c = dict(VALID_CONFIG); c['volume_mount'] = 'relative'; bad_cases.append(c)
        c = dict(VALID_CONFIG); c['ports'] = [dict(VALID_CONFIG['ports'][0]), dict(VALID_CONFIG['ports'][0])]; bad_cases.append(c)
        c = dict(VALID_CONFIG); c['ports'] = [dict(VALID_CONFIG['ports'][0], role='admin')]; bad_cases.append(c)
        c = dict(VALID_CONFIG); c['ports'] = [dict(VALID_CONFIG['ports'][0], secret='zz' * 32)]; bad_cases.append(c)
        c = dict(VALID_CONFIG); c['ports'] = [dict(VALID_CONFIG['ports'][0], device='/dev/sda')]; bad_cases.append(c)
        c = dict(VALID_CONFIG); c['ports'] = [dict(VALID_CONFIG['ports'][0], baud=True)]; bad_cases.append(c)
        c = dict(VALID_CONFIG); c['ports'] = [dict(VALID_CONFIG['ports'][0], slot='P1')] * 2; bad_cases.append(c)
        for idx, cfg in enumerate(bad_cases):
            with self.assertRaises(ValueError, msg='case %d' % idx):
                server.validate_config(cfg)

    def test_drain_after_bad_frame(self):
        class FakeLink:
            def __init__(self, chunks):
                self.chunks = list(chunks)

            def readline(self, n):
                return self.chunks.pop(0) if self.chunks else b''

        link = FakeLink([b'x' * 100, b'y' * 50 + b'\n'])
        self.assertEqual(server._drain_after_bad_frame(link), 151)
        self.assertEqual(link.chunks, [])

        link = FakeLink([b'a', b'b', b'c'])
        self.assertEqual(server._drain_after_bad_frame(link, max_frames=2), 2)
        self.assertEqual(link.chunks, [b'c'])

    # F7: protocol strictness and end-to-end demo.
    def test_non_ascii_frame_rejected(self):
        with self.assertRaises(ProtocolError):
            decode('{"x":"中"}\n'.encode('utf8'))
        raw = encode({'x': '中'})
        self.assertTrue(raw.isascii())
        self.assertEqual(decode(raw), {'x': '中'})

    def test_demo_end_to_end(self):
        result = run_demo()
        self.assertTrue(result['ok'])
        self.assertEqual(result['files'], ['A.dat', 'B.dat', 'sub', 'version.txt'])


if __name__ == '__main__':
    unittest.main()
