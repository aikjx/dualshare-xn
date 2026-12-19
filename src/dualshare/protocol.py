"""DualShare XN USB-only serial link protocol, DSXN/1.

One ASCII JSON object per newline; fixed maximum frame (4096 bytes);
session nonces and HMAC-SHA256. The wire format is unchanged from the
v1.0-EVK reference so existing clients and controllers interoperate.
"""
import hashlib
import hmac
import json

MAX_LINE = 4096
CHUNK = 768


class ProtocolError(Exception):
    pass


def encode(obj):
    raw = json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode('ascii') + b'\n'
    if len(raw) > MAX_LINE:
        raise ProtocolError('frame exceeds 4096 bytes')
    return raw


def decode(raw):
    if not isinstance(raw, bytes) or len(raw) > MAX_LINE or not raw.endswith(b'\n'):
        raise ProtocolError('invalid frame size or delimiter')
    if not raw.isascii():
        raise ProtocolError('frame must be ASCII')
    try:
        obj = json.loads(raw.decode('ascii'))
    except (ValueError, UnicodeDecodeError) as exc:
        raise ProtocolError('invalid JSON') from exc
    if not isinstance(obj, dict):
        raise ProtocolError('frame must be JSON object')
    return obj


def proof(secret, tag, payload):
    data = (tag + '|').encode('ascii') + json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')
    return hmac.new(bytes.fromhex(secret), data, hashlib.sha256).hexdigest()


def verify(secret, tag, obj):
    obj = dict(obj)
    received = obj.pop('mac', None)
    return isinstance(received, str) and hmac.compare_digest(proof(secret, tag, obj), received)


def with_mac(secret, tag, obj):
    obj = dict(obj)
    obj['mac'] = proof(secret, tag, obj)
    return obj
