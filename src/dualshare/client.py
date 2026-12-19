"""Host PC portable CLI: USB CDC ACM only. No TCP/IP, sockets or network adapter."""
import argparse
import base64
import hashlib
import json
import os
import pathlib
import secrets
from .protocol import encode, decode, proof, with_mac, verify, CHUNK, ProtocolError


class DeviceClient:
    def __init__(self, link, secret):
        self.link = link
        self.secret = secret
        self.tag = None
        self.seq = 0
        self.login()

    def wire(self, req):
        self.link.write(encode(req))
        response = decode(self.link.readline(4097))
        if response.get('id') != req['id']:
            raise ProtocolError('mismatched response id')
        return response

    def login(self):
        rid = secrets.token_hex(8)
        cn = secrets.token_hex(16)
        hello = self.wire({'id': rid, 'op': 'hello', 'nonce': cn})
        if not hello.get('ok'):
            raise ProtocolError(hello.get('error', 'hello failed'))
        result = hello['result']
        self.tag = result['slot'] + '|' + cn + '|' + result['nonce']
        sig = proof(self.secret, 'AUTH', {'tag': self.tag})
        response = self.wire({'id': secrets.token_hex(8), 'op': 'auth', 'proof': sig})
        if not response.get('ok') or not verify(self.secret, 'RESP|' + self.tag, response):
            raise ProtocolError('authentication failed or response tampered')

    def call(self, op, **args):
        self.seq += 1
        req = with_mac(self.secret, 'REQ|' + self.tag, {'id': secrets.token_hex(8), 'op': op, 'args': args, 'seq': self.seq})
        response = self.wire(req)
        if not verify(self.secret, 'RESP|' + self.tag, response):
            raise ProtocolError('bad server response MAC')
        if not response.get('ok'):
            raise ProtocolError(response.get('error', 'operation failed'))
        return response['result']

    def list_all(self, path='.'):
        all_entries = []
        start = 0
        event_seq = 0
        while True:
            page = self.call('list', path=path, start=start)
            all_entries.extend(page['entries'])
            event_seq = page['event_seq']
            if page['next'] is None:
                break
            if not isinstance(page['next'], int) or page['next'] <= start:
                raise ProtocolError('pagination did not advance')
            start = page['next']
        return {'entries': all_entries, 'event_seq': event_seq}

    def upload(self, local, remote, overwrite=False):
        p = pathlib.Path(local)
        expected = None
        if overwrite:
            try:
                expected = self.call('stat', path=remote)['etag']
            except ProtocolError as exc:
                if 'not found' not in str(exc):
                    raise
                expected = None
        handle = self.call('upload_begin', path=remote, expected=expected)['handle']
        h = hashlib.sha256()
        size = 0
        try:
            with p.open('rb') as f:
                while True:
                    block = f.read(CHUNK)
                    if not block:
                        break
                    result = self.call('upload_chunk', handle=handle, offset=size, data=base64.b64encode(block).decode('ascii'))
                    size = result['next']
                    h.update(block)
            return self.call('upload_finish', handle=handle, size=size, sha256=h.hexdigest())
        except Exception:
            try:
                self.call('upload_abort', handle=handle)
            except Exception:
                pass
            raise

    def download(self, remote, local):
        # Save a local temp file, then verify remote SHA-256 against original stat.
        before = self.call('stat', path=remote)
        if before['directory']:
            raise ProtocolError('cannot download directory')
        p = pathlib.Path(local)
        tmp = p.with_name(p.name + '.dualshare-part')
        h = hashlib.sha256()
        offset = 0
        with tmp.open('wb') as f:
            while offset < before['bytes']:
                chunk = self.call('download', path=remote, offset=offset)
                data = base64.b64decode(chunk['data'], validate=True)
                if not data:
                    raise ProtocolError('unexpected EOF')
                f.write(data)
                h.update(data)
                offset += len(data)
            f.flush()
            os.fsync(f.fileno())
        after = self.call('stat', path=remote)
        if before['etag'] != after['etag'] or h.hexdigest() != before['etag'] or offset != before['bytes']:
            raise ProtocolError('download integrity mismatch / concurrent modification; .dualshare-part retained')
        os.replace(tmp, p)
        return {'bytes': offset, 'sha256': h.hexdigest()}


def _read_secret(path):
    secret = pathlib.Path(path).read_text().strip()
    if len(secret) != 64:
        raise ValueError('key file must contain 64 hex chars (32-byte key)')
    try:
        bytes.fromhex(secret)
    except ValueError as exc:
        raise ValueError('key file must contain 64 hex chars (32-byte key)') from exc
    return secret


def main():
    ap = argparse.ArgumentParser(description='DualShare XN USB-only CLI; USB serial COM port')
    ap.add_argument('--port', required=True, help='COM5 or /dev/ttyACM0')
    ap.add_argument('--key-file', required=True, help='a file containing 64 hex chars secret')
    ap.add_argument('--baud', type=int, default=460800)
    sub = ap.add_subparsers(dest='action', required=True)
    sub.add_parser('status')
    ls = sub.add_parser('ls')
    ls.add_argument('path', nargs='?', default='.')
    st = sub.add_parser('stat')
    st.add_argument('path')
    md = sub.add_parser('mkdir')
    md.add_argument('path')
    rn = sub.add_parser('rename')
    rn.add_argument('src')
    rn.add_argument('dst')
    rm = sub.add_parser('trash')
    rm.add_argument('path')
    up = sub.add_parser('upload')
    up.add_argument('local')
    up.add_argument('remote')
    up.add_argument('--overwrite', action='store_true')
    dn = sub.add_parser('download')
    dn.add_argument('remote')
    dn.add_argument('local')
    ev = sub.add_parser('changes')
    ev.add_argument('--since', type=int, default=0)
    args = ap.parse_args()
    try:
        import serial
    except ImportError:
        ap.error('Install pyserial: python -m pip install pyserial==3.5')
    try:
        secret = _read_secret(args.key_file)
    except (OSError, ValueError) as exc:
        ap.error(str(exc))
    with serial.Serial(args.port, args.baud, timeout=8, write_timeout=8) as port:
        client = DeviceClient(port, secret)
        if args.action == 'status':
            result = client.call('status')
        elif args.action == 'ls':
            result = client.list_all(args.path)
        elif args.action == 'stat':
            result = client.call('stat', path=args.path)
        elif args.action == 'mkdir':
            result = client.call('mkdir', path=args.path)
        elif args.action == 'rename':
            result = client.call('rename', src=args.src, dst=args.dst)
        elif args.action == 'trash':
            result = client.call('remove', path=args.path)
        elif args.action == 'upload':
            result = client.upload(args.local, args.remote, args.overwrite)
        elif args.action == 'download':
            result = client.download(args.remote, args.local)
        else:
            result = client.call('changes', since=args.since)
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
