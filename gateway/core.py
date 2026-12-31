"""Per-mapping ownership and bounded history. No platform dependencies."""
import base64
import secrets
import time
from collections import deque
from threading import Lock


class Fault(Exception):
    pass


def require(ok, code):
    if not ok:
        raise Fault(code)


def decode(data, encoding):
    try:
        if encoding == 'hex':
            result = bytes.fromhex(data)
        elif encoding == 'base64':
            result = base64.b64decode(data, validate=True)
        else:
            require(encoding in ('utf-8', 'gbk'), 'ENCODING')
            result = data.encode(encoding)
    except ValueError:
        raise Fault('INVALID_DATA')
    require(0 < len(result) <= 16384, 'SIZE')
    return result


class History:
    def __init__(self, size=16 << 20):
        self.buf = bytearray(size)
        self.end = 0
        self.epoch = secrets.token_hex(16)
        self.lock = Lock()
        self.times = deque(maxlen=65536)

    def append(self, data):
        n = len(self.buf)
        with self.lock:
            self.times.append((self.end, time.time_ns()))
            self.end += len(data)
            data = data[-n:]
            p = (self.end-len(data)) % n
            split = min(n-p, len(data))
            self.buf[p:p+split] = data[:split]
            self.buf[:len(data)-split] = data[split:]

    def read(self, cursor=None, epoch=None, limit=16384, encoding='base64', tail=False):
        require(1 <= limit <= 16384, 'SIZE')
        require(epoch in (None, self.epoch), 'STALE_EPOCH')
        with self.lock:
            n = len(self.buf)
            end = self.end
            oldest = max(0, end-n)
            if tail:
                cursor = max(oldest, end-limit)
            if cursor is None:
                cursor = oldest
            require(0 <= cursor <= end, 'CURSOR')
            start = max(oldest, cursor)
            count = min(limit, end-start)
            p = start % n
            raw = bytes(self.buf[p:p+count] + self.buf[:max(0,p+count-n)])
        if encoding == 'hex':
            value = raw.hex()
        elif encoding == 'base64':
            value = base64.b64encode(raw).decode()
        else:
            require(encoding in ('utf-8','gbk'), 'ENCODING')
            import codecs
            decoder = codecs.getincrementaldecoder(encoding)(errors='replace')
            value = decoder.decode(raw, final=False)
            count -= len(decoder.getstate()[0])
        return dict(data=value, epoch=self.epoch, oldest_seq=oldest, next_seq=start+count,
                    lost_bytes=start-cursor, truncated=start+count<end, end_seq=end)


class Link:
    def __init__(self, cfg, size=16 << 20):
        self.cfg = dict(cfg)
        self.rx = History(size)
        self.tx = Lock()
        self.audit = deque(maxlen=1024)
        self.port = None
        self.generation = self.sent = self.blocked = self.dropped = 0
        self.virtual = self.error = self.lease = None
        self.until = 0
        self.actual = {}

    def attach(self, port, actual):
        with self.tx:
            self.port = port
            self.actual = actual
            self.generation += 1
            self.lease = self.error = None

    def detach(self):
        with self.tx:
            self.port = self.lease = None
            self.actual = {}

    def active(self):
        return self.lease if time.monotonic() < self.until else None

    def reserve(self, seconds, previous=None):
        with self.tx:
            require(self.cfg.get('mode') in ('shared','lease'), 'READ_ONLY')
            require(self.port is not None, 'DISCONNECTED')
            require(1 <= seconds <= 120, 'DURATION')
            require(self.active() == previous, 'LEASE_CONFLICT')
            self.lease = previous or secrets.token_urlsafe(24)
            self.until = time.monotonic()+seconds
            return dict(lease_id=self.lease, seconds=seconds)

    def release(self, key):
        with self.tx:
            require(key and self.active() == key, 'LEASE_CONFLICT')
            self.lease = None

    def send(self, raw, source, key=None):
        gen = self.generation
        active = self.active()
        if not self.tx.acquire(timeout=0.5):
            self.blocked += len(raw)
            raise Fault('BUSY')
        try:
            mode = self.cfg.get('mode', 'read')
            if active != self.active() or (source == 'human' and active) or (
                source == 'ai' and (mode not in ('shared','lease') or
                (mode == 'lease' and not key) or key != active)):
                self.blocked += len(raw)
                raise Fault('TX_DENIED')
            require(self.port is not None and gen == self.generation, 'DISCONNECTED')
            start = self.rx.end
            try:
                count = self.port.write(raw)
            except Exception:
                self.error = 'TX_UNCERTAIN'
                self.audit.append((time.time_ns(), source, None))
                raise Fault(self.error)
            self.sent += count
            self.audit.append((time.time_ns(), source, count))
            return dict(written=count, complete=count==len(raw), cursor=start, epoch=self.rx.epoch)
        finally:
            self.tx.release()

    def status(self):
        return dict(**self.cfg, connected=self.port is not None, virtual=self.virtual,
                    generation=self.generation, rx=self.rx.end, tx=self.sent,
                    blocked=self.blocked, dropped=self.dropped, leased=bool(self.active()),
                    error=self.error, actual=self.actual, epoch=self.rx.epoch)
