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

from dualshare.protocol import encode, decode, proof, with_mac, ProtocolError
from dualshare.store import Store, StorageError, Conflict
from dualshare.session import Session
from dualshare.client import DeviceClient

KEY_A = '11' * 32
KEY_B = '22' * 32


class MockWire:
    def __init__(self, session):
        self.session = session
        self.pending = b''
        self.lock = threading.Lock()

    def write(self, data):
        req = decode(data)
        with self.lock:
            self.pending = encode(self.session.handle(req))

    def readline(self, n=4097):
        with self.lock:
            return self.pending


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)
        self.store = Store(self.base, required_mount=False)
        self.a = DeviceClient(MockWire(Session(self.store, 'A', KEY_A)), KEY_A)
        self.b = DeviceClient(MockWire(Session(self.store, 'B', KEY_B)), KEY_B)

    def tearDown(self):
        self.store.abort_actor('A')
        self.store.abort_actor('B')
        self.tmp.cleanup()

    def test_handshake_and_mac(self):
        self.assertEqual(self.a.call('status')['slot'], 'A')
        self.assertEqual(self.b.call('status')['slot'], 'B')
        self.assertIn('event_seq', self.a.call('list'))
        with self.assertRaises(ProtocolError):
            DeviceClient(MockWire(Session(self.store, 'A', KEY_A)), KEY_B)

    def test_concurrent_independent_uploads(self):
        files = []
        handles = []
        for name in ('a', 'b'):
            fd, path = tempfile.mkstemp()
            os.write(fd, (name * 5000).encode())
            os.close(fd)
            files.append(path)
        failures = []

        def job(client, src, dst):
            try:
                client.upload(src, dst)
            except Exception as exc:
                failures.append(str(exc))

        threads = [
            threading.Thread(target=job, args=(self.a, files[0], 'A.dat')),
            threading.Thread(target=job, args=(self.b, files[1], 'B.dat')),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        for path in files:
            os.unlink(path)
        self.assertFalse(failures, failures)
        self.assertEqual((self.base / 'A.dat').read_bytes(), b'a' * 5000)
        self.assertEqual((self.base / 'B.dat').read_bytes(), b'b' * 5000)

    def test_same_file_creation_conflict(self):
        choices = []

        def job(client):
            try:
                client.call('upload_begin', path='same.txt', expected=None)
                choices.append('ok')
            except ProtocolError:
                choices.append('fail')

        t1 = threading.Thread(target=job, args=(self.a,))
        t2 = threading.Thread(target=job, args=(self.b,))
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        self.assertEqual(sorted(choices), ['fail', 'ok'])
        self.store.abort_actor('A')
        self.store.abort_actor('B')

    def test_version_conflict_and_integrity(self):
        p = self.base / 'abc.txt'
        p.write_bytes(b'original')
        good = self.a.call('stat', path='abc.txt')['etag']
        start = self.a.call('upload_begin', path='abc.txt', expected=good)
        handle = start['handle']
        self.a.call('upload_chunk', handle=handle, offset=0, data=base64.b64encode(b'updated').decode())
        p.write_bytes(b'external modification')
        with self.assertRaises(ProtocolError):
            self.a.call('upload_finish', handle=handle, size=7, sha256=hashlib.sha256(b'updated').hexdigest())
        self.assertEqual(p.read_bytes(), b'external modification')

    def test_path_traversal(self):
        for target in ('../escape', '/absolute', 'dir/../../escape', '.dsxn-incoming/x', 'foo\\bar'):
            with self.assertRaises(ProtocolError):
                self.a.call('stat', path=target)
        outside = self.base.parent / 'outside_sim'
        (self.base / 'escape-link').symlink_to(outside)
        with self.assertRaises(ProtocolError):
            self.a.call('stat', path='escape-link')

    def test_ro_permissions(self):
        reader = DeviceClient(MockWire(Session(self.store, 'RO', '33' * 32, role='ro')), '33' * 32)
        reader.call('list')
        with self.assertRaises(ProtocolError):
            reader.call('mkdir', path='forbidden')

    def test_download_hash_and_event(self):
        (self.base / 'item.txt').write_text('hello world', encoding='utf8')
        with tempfile.TemporaryDirectory() as td:
            dest = pathlib.Path(td) / 'out.txt'
            self.b.download('item.txt', dest)
            self.assertEqual(dest.read_text(encoding='utf8'), 'hello world')
        self.a.call('mkdir', path='docs')
        data = self.b.call('changes', since=0)
        self.assertTrue(any(x['path'] == 'docs' for x in data['events']))

    def test_empty_upload(self):
        fd, path = tempfile.mkstemp()
        os.close(fd)
        try:
            x = self.a.upload(path, 'empty.bin')
            self.assertEqual(x['written'], 0)
        finally:
            os.unlink(path)
        self.assertEqual((self.base / 'empty.bin').read_bytes(), b'')

    def test_frame_limits(self):
        with self.assertRaises(ProtocolError):
            encode({'big': 'z' * 5000})
        with self.assertRaises(ProtocolError):
            decode(b'not-json\n')

    def test_directory_pagination_many_long_names(self):
        for i in range(27):
            (self.base / (str(i) + '文件' * 18 + '.txt')).write_bytes(str(i).encode())
        listing = self.a.list_all('.')
        self.assertEqual(len(listing['entries']), 27)

    def test_upload_released_on_port_disconnection(self):
        self.a.call('upload_begin', path='stalled.txt')
        self.store.abort_actor('A')
        # Other host must not stay locked out after A disconnects.
        result = self.b.call('upload_begin', path='stalled.txt')
        self.assertIn('handle', result)
        self.store.abort_actor('B')

    def test_tampered_message_rejected(self):
        session = Session(self.store, 'C', '44' * 32)
        n = 'a' * 32
        reply = session.handle({'id': 'h', 'op': 'hello', 'nonce': n})
        tag = 'C|' + n + '|' + reply['result']['nonce']
        session.handle({'id': 'u', 'op': 'auth', 'proof': proof('44' * 32, 'AUTH', {'tag': tag})})
        req = with_mac('44' * 32, 'REQ|' + tag, {'id': 'x', 'op': 'mkdir', 'seq': 1, 'args': {'path': 'good'}})
        req['args']['path'] = 'hijacked'
        result = session.handle(req)
        self.assertFalse(result['ok'])
        self.assertFalse((self.base / 'hijacked').exists())

    def test_trash_and_rename(self):
        (self.base / 'old.txt').write_text('keep')
        self.a.call('rename', src='old.txt', dst='new.txt')
        self.a.call('remove', path='new.txt')
        self.assertFalse((self.base / 'new.txt').exists())
        self.assertEqual(len(list((self.base / '.dsxn-trash').iterdir())), 1)


if __name__ == '__main__':
    unittest.main()
