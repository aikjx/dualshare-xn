"""Single-owner removable-volume file service. No network sockets.

Files are only accessed via paths under root; internal folders are private.
Mount/device identity checking is performed by the application launcher and
before every IO when a volume_checker is configured.
"""
import base64
import collections
import hashlib
import os
import pathlib
import secrets
import threading
import time

from .protocol import CHUNK

RESERVED = frozenset(('.dsxn-incoming', '.dsxn-trash'))
PAGE_SIZE = 4
MAX_NAME_BYTES = 500
MAX_COMPONENTS = 32
FORBIDDEN_CHARS = frozenset('<>:"|?*')
WINDOWS_DEVICE_NAMES = frozenset(
    ['CON', 'PRN', 'AUX', 'NUL']
    + ['COM%d' % i for i in range(1, 10)]
    + ['LPT%d' % i for i in range(1, 10)]
)


class StorageError(Exception):
    pass


class Conflict(StorageError):
    pass


def name_ok(segment):
    """Cross-platform safe single path segment (Windows/macOS/Linux)."""
    if not isinstance(segment, str) or not segment:
        return False
    if segment in ('.', '..'):
        return False
    if any(ord(c) < 32 or ord(c) == 127 for c in segment):
        return False
    if any(c in FORBIDDEN_CHARS for c in segment):
        return False
    if segment != segment.rstrip(' .'):
        return False
    if segment.split('.', 1)[0].upper() in WINDOWS_DEVICE_NAMES:
        return False
    return True


class Store:
    def __init__(self, root, required_mount=True, volume_checker=None):
        self.root = pathlib.Path(root).resolve(strict=True)
        self.required_mount = required_mount
        self.volume_checker = volume_checker
        self.lock = threading.RLock()
        self.active = {}
        self.reservations = {}
        self.events = collections.deque(maxlen=1024)
        self.event_seq = 0
        self._ready()
        stage = self.root / '.dsxn-incoming'
        if stage.is_symlink() or (self.root / '.dsxn-trash').is_symlink():
            raise StorageError('internal storage folder cannot be symbolic link')
        stage.mkdir(exist_ok=True)
        (self.root / '.dsxn-trash').mkdir(exist_ok=True)
        # Restart recovery: no active upload may exist at startup.
        # Only delete regular files from our private staging directory.
        for item in stage.iterdir():
            if item.is_file() and not item.is_symlink():
                item.unlink()

    def _ready(self):
        if self.required_mount and not os.path.ismount(self.root):
            raise StorageError('volume is not mounted at the expected root')
        if self.volume_checker and not self.volume_checker():
            raise StorageError('removable storage identity mismatch or unavailable')
        if not self.root.is_dir():
            raise StorageError('volume root not available')

    def _path(self, rel, exist=False, strict=False):
        if not isinstance(rel, str) or not rel or '\\' in rel or '\x00' in rel or rel.startswith('/'):
            raise StorageError('invalid path')
        if len(rel.encode('utf8')) > MAX_NAME_BYTES:
            raise StorageError('forbidden path')
        parts = pathlib.PurePosixPath(rel).parts
        if not parts or len(parts) > MAX_COMPONENTS or any(x in ('.', '..', '') for x in parts):
            raise StorageError('forbidden path')
        if parts[0] in RESERVED:
            raise StorageError('forbidden path')
        if strict and any(not name_ok(x) for x in parts):
            raise StorageError('file name is not portable across Windows/macOS/Linux')
        candidate = self.root
        for part in parts:
            candidate = candidate / part
            if candidate.is_symlink():
                raise StorageError('symbolic links are forbidden')
        try:
            candidate.resolve(strict=False).relative_to(self.root)
        except ValueError as exc:
            raise StorageError('path escapes volume') from exc
        if exist and not candidate.exists():
            raise StorageError('not found')
        return candidate

    @staticmethod
    def _digest(path):
        h = hashlib.sha256()
        with open(path, 'rb') as f:
            for block in iter(lambda: f.read(65536), b''):
                h.update(block)
        return h.hexdigest()

    def _etag(self, path):
        return self._digest(path) if path.exists() and path.is_file() else None

    def _event(self, kind, path, actor):
        self.event_seq += 1
        self.events.append({'n': self.event_seq, 'event': kind, 'path': path, 'actor': actor, 'at': int(time.time())})

    def list(self, path='.', actor='', start=0):
        self._ready()
        base = self.root if path in ('.', '') else self._path(path, True)
        if not base.is_dir():
            raise StorageError('not a directory')
        if isinstance(start, bool) or not isinstance(start, int) or start < 0:
            raise StorageError('invalid page offset')
        entries = []
        for p in sorted(base.iterdir()):
            if p.name in RESERVED or p.is_symlink():
                continue
            st = p.stat()
            entries.append({'name': p.name, 'directory': p.is_dir(), 'bytes': st.st_size if p.is_file() else 0, 'mtime': int(st.st_mtime)})
        page = entries[start:start + PAGE_SIZE]
        nxt = start + PAGE_SIZE if start + PAGE_SIZE < len(entries) else None
        return {'entries': page, 'next': nxt, 'event_seq': self.event_seq}

    def stat(self, path, actor=''):
        self._ready()
        p = self._path(path, True)
        return {'directory': p.is_dir(), 'bytes': p.stat().st_size if p.is_file() else 0, 'etag': self._etag(p) if p.is_file() else None}

    def mkdir(self, path, actor):
        self._ready()
        with self.lock:
            p = self._path(path, strict=True)
            p.mkdir(parents=False, exist_ok=False)
            self._event('mkdir', path, actor)
            return {'created': True}

    def rename(self, src, dst, actor):
        self._ready()
        with self.lock:
            s, d = self._path(src, True), self._path(dst, strict=True)
            if s in self.reservations or d in self.reservations or d.exists():
                raise Conflict('destination exists or path reserved')
            os.rename(s, d)
            self._event('rename', dst, actor)
            return {'renamed': True}

    def remove(self, path, actor):
        self._ready()
        with self.lock:
            p = self._path(path, True)
            if p in self.reservations:
                raise Conflict('being uploaded')
            dest = self.root / '.dsxn-trash' / (secrets.token_hex(12) + '_' + p.name)
            os.replace(p, dest)
            self._event('trash', path, actor)
            return {'trashed': True}

    def download(self, path, offset, actor):
        self._ready()
        p = self._path(path, True)
        if not p.is_file() or isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise StorageError('invalid file or offset')
        # Each response reads at the requested position. Client validates final SHA-256.
        with open(p, 'rb') as f:
            f.seek(offset)
            chunk = f.read(CHUNK)
        return {'offset': offset, 'data': base64.b64encode(chunk).decode('ascii'), 'eof': len(chunk) < CHUNK, 'size': p.stat().st_size}

    def upload_begin(self, path, actor, expected=None):
        self._ready()
        with self.lock:
            p = self._path(path, strict=True)
            if not p.parent.is_dir() or p in self.reservations:
                raise Conflict('destination invalid or busy')
            if p.exists() and not p.is_file():
                raise Conflict('destination is not a regular file')
            if expected is not None and not isinstance(expected, str):
                raise Conflict('version conflict')
            current = self._etag(p)
            if expected is None and current is not None:
                raise Conflict('destination exists; supply its SHA-256 to replace')
            if expected is not None and current != expected:
                raise Conflict('version conflict')
            handle = secrets.token_hex(16)
            tmp = self.root / '.dsxn-incoming' / handle
            f = open(tmp, 'xb')
            self.active[handle] = {
                'path': p, 'path_str': path, 'actor': actor, 'file': f, 'tmp': tmp,
                'hash': hashlib.sha256(), 'offset': 0, 'expected': expected,
            }
            self.reservations[p] = handle
            return {'handle': handle, 'offset': 0, 'chunk_bytes': CHUNK}

    def upload_chunk(self, handle, offset, data, actor):
        self._ready()
        with self.lock:
            entry = self.active.get(handle)
            if not entry or entry['actor'] != actor:
                raise StorageError('invalid upload handle')
            if isinstance(offset, bool) or not isinstance(offset, int) or offset != entry['offset']:
                raise Conflict('unexpected upload offset')
            try:
                raw = base64.b64decode(data, validate=True)
            except Exception as exc:
                raise StorageError('invalid base64') from exc
            if not 0 < len(raw) <= CHUNK:
                raise StorageError('invalid chunk length')
            entry['file'].write(raw)
            entry['hash'].update(raw)
            entry['offset'] += len(raw)
            return {'next': entry['offset']}

    def upload_finish(self, handle, size, digest, actor):
        self._ready()
        with self.lock:
            entry = self.active.get(handle)
            if not entry or entry['actor'] != actor:
                raise StorageError('invalid handle')
            if isinstance(size, bool) or not isinstance(size, int) or entry['offset'] != size or entry['hash'].hexdigest() != digest:
                self._cleanup(handle)
                raise Conflict('size or SHA-256 mismatch')
            try:
                if self._etag(entry['path']) != entry['expected']:
                    raise Conflict('file changed during upload')
                entry['file'].flush()
                os.fsync(entry['file'].fileno())
                entry['file'].close()
                os.replace(entry['tmp'], entry['path'])
            except Exception:
                self._cleanup(handle)
                raise
            # fsync directory where supported; removable FAT/exFAT still cannot guarantee powerfail atomicity.
            try:
                dfd = os.open(str(entry['path'].parent), os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
                try:
                    os.fsync(dfd)
                finally:
                    os.close(dfd)
            except OSError:
                pass
            self._cleanup(handle, close=False)
            self._event('upload', entry['path_str'], actor)
            return {'written': size, 'sha256': digest}

    def upload_abort(self, handle, actor):
        with self.lock:
            entry = self.active.get(handle)
            if not entry or entry['actor'] != actor:
                raise StorageError('invalid handle')
            self._cleanup(handle)
            return {'aborted': True}

    def _cleanup(self, handle, close=True):
        entry = self.active.pop(handle, None)
        if entry is None:
            return
        self.reservations.pop(entry['path'], None)
        if close:
            try:
                entry['file'].close()
            except OSError:
                pass
        try:
            entry['tmp'].unlink(missing_ok=True)
        except OSError:
            pass

    def abort_actor(self, actor):
        with self.lock:
            for handle, entry in list(self.active.items()):
                if entry['actor'] == actor:
                    self._cleanup(handle)

    def changes(self, since, actor):
        with self.lock:
            if isinstance(since, bool) or not isinstance(since, int) or since < 0:
                raise StorageError('invalid event sequence')
            return {
                'events': [x for x in self.events if x['n'] > since][:2],
                'current': self.event_seq,
                'history_gap': bool(self.events and since < self.events[0]['n'] - 1),
            }
