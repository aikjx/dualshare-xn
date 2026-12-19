"""Per-physical-port authenticated request processor; no TCP/IP stack.

Each controller-side USB-UART port owns one Session with a unique 256-bit
secret. Handshake: hello(client nonce) -> auth(tag proof) -> signed requests
with strictly increasing sequence numbers. Roles: ro / rw.
"""
import secrets
import threading

from .protocol import proof, verify, with_mac

WRITE_OPS = frozenset(('mkdir', 'rename', 'remove', 'upload_begin', 'upload_chunk', 'upload_finish', 'upload_abort'))


class Session:
    def __init__(self, store, slot, secret, audit=None, role='rw'):
        assert role in ('ro', 'rw')
        self.store = store
        self.slot = slot
        self.secret = secret
        self.role = role
        self.audit = audit or (lambda *args: None)
        self.client_nonce = None
        self.server_nonce = None
        self.tag = None
        self.authorized = False
        self.seq = 0
        self.lock = threading.Lock()

    def _out(self, request_id, ok, payload, sign=False):
        result = {'id': request_id, 'ok': ok}
        if ok:
            result['result'] = payload
        else:
            result['error'] = str(payload)[:160]
        if sign:
            result = with_mac(self.secret, 'RESP|' + self.tag, result)
        return result

    @staticmethod
    def _valid_nonce(value):
        return isinstance(value, str) and len(value) == 32 and all(c in '0123456789abcdef' for c in value)

    def handle(self, req):
        if not isinstance(req, dict):
            return self._out('', False, 'invalid request')
        with self.lock:
            rid = req.get('id')
            if not isinstance(rid, str) or len(rid) > 48:
                return self._out('', False, 'invalid request id')
            op = req.get('op')
            if op == 'hello':
                cn = req.get('nonce')
                if not self._valid_nonce(cn):
                    return self._out(rid, False, 'invalid nonce')
                # A well-formed hello starts a fresh session on this port and
                # releases any upload left behind by a previous connection.
                self.store.abort_actor(self.slot)
                self.client_nonce = cn
                self.server_nonce = secrets.token_hex(16)
                self.tag = self.slot + '|' + cn + '|' + self.server_nonce
                self.authorized = False
                self.seq = 0
                return self._out(rid, True, {'nonce': self.server_nonce, 'slot': self.slot, 'protocol': 'DSXN/1'})
            if op == 'auth':
                if not self.tag or not isinstance(req.get('proof'), str):
                    return self._out(rid, False, 'handshake required')
                correct = proof(self.secret, 'AUTH', {'tag': self.tag})
                if not secrets.compare_digest(correct, req['proof']):
                    self.audit(self.slot, 'auth_rejected', '')
                    return self._out(rid, False, 'authentication rejected')
                self.authorized = True
                self.audit(self.slot, 'auth_success', '')
                return self._out(rid, True, {'role': self.role}, sign=True)
            if not self.authorized:
                return self._out(rid, False, 'not authenticated')
            if not verify(self.secret, 'REQ|' + self.tag, req):
                self.audit(self.slot, 'mac_rejected', '')
                return self._out(rid, False, 'integrity verification failed')
            seq = req.get('seq')
            if isinstance(seq, bool) or not isinstance(seq, int) or seq != self.seq + 1:
                return self._out(rid, False, 'request sequence rejected', sign=True)
            self.seq = seq
            args = req.get('args', {})
            if not isinstance(args, dict):
                return self._out(rid, False, 'args must be object', sign=True)
            if self.role == 'ro' and op in WRITE_OPS:
                return self._out(rid, False, 'read-only role', sign=True)
            try:
                if op == 'status':
                    result = {'slot': self.slot, 'role': self.role, 'event_seq': self.store.event_seq, 'online': True}
                elif op == 'list':
                    result = self.store.list(args.get('path', '.'), self.slot, args.get('start', 0))
                elif op == 'stat':
                    result = self.store.stat(args['path'], self.slot)
                elif op == 'mkdir':
                    result = self.store.mkdir(args['path'], self.slot)
                elif op == 'rename':
                    result = self.store.rename(args['src'], args['dst'], self.slot)
                elif op == 'remove':
                    result = self.store.remove(args['path'], self.slot)
                elif op == 'download':
                    result = self.store.download(args['path'], args['offset'], self.slot)
                elif op == 'upload_begin':
                    result = self.store.upload_begin(args['path'], self.slot, args.get('expected'))
                elif op == 'upload_chunk':
                    result = self.store.upload_chunk(args['handle'], args['offset'], args['data'], self.slot)
                elif op == 'upload_finish':
                    result = self.store.upload_finish(args['handle'], args['size'], args['sha256'], self.slot)
                elif op == 'upload_abort':
                    result = self.store.upload_abort(args['handle'], self.slot)
                elif op == 'changes':
                    result = self.store.changes(args.get('since', 0), self.slot)
                else:
                    return self._out(rid, False, 'unknown operation', sign=True)
                if op in ('mkdir', 'rename', 'remove', 'upload_finish'):
                    self.audit(self.slot, op, str(args.get('path', args.get('dst', ''))))
                return self._out(rid, True, result, sign=True)
            except Exception as exc:  # storage / OS failures are reported, never crash the port thread
                return self._out(rid, False, type(exc).__name__ + ': ' + str(exc), sign=True)
