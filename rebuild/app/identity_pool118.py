"""Bounded identity-only read leases; no tenant, System or writer pooling.

Two physical connections per process at most. Each session and membership read
uses a fresh autocommit statement plus the existing LOGIN/expiry guard.
"""
import atexit
import hashlib
import os
import threading
import time
from contextlib import contextmanager
from psycopg.pq import TransactionStatus
from . import db

_LIMIT = 2
_WAIT_SECONDS = 3.0
_MAX_AGE = 60.0
_IDLE_SECONDS = 15.0
_CONDITION = threading.Condition()
_IDLE = []
_WAITERS = []
_ACTIVE = 0
_PID = os.getpid()

def _config_key():
    # Rotation, CA replacement and endpoint changes retire old idle leases.
    config = db.database(dict(os.environ))
    stat = os.stat(config.ca)
    raw = (config.host, config.nama, config.pengguna, config.sandi, config.ca,
           stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, id(db.identitas))
    return hashlib.sha256(repr(raw).encode()).digest()

def _usable(connection):
    return not connection.closed and connection.info.transaction_status == TransactionStatus.IDLE

def close_idle():
    global _IDLE
    with _CONDITION:
        items, _IDLE = _IDLE, []
    for connection, key, born, returned in items:
        connection.close()

def _wake_waiter():
    # Called under _CONDITION. Wake only the oldest registered borrower.
    # Per-waiter events avoid an all-thread wakeup on every short identity read.
    if _WAITERS:
        _WAITERS[0].set()

@contextmanager
def lease():
    global _ACTIVE
    # No inherited connection is used if a hosting model ever forks after reads.
    if os.getpid() != _PID:
        with db.identitas() as connection:
            connection.autocommit = True
            yield connection
        return
    key = _config_key()
    deadline = time.monotonic() + _WAIT_SECONDS
    connection = None
    born = None
    waiter = threading.Event()
    claimed = False
    try:
        with _CONDITION:
            _WAITERS.append(waiter)
        while True:
            with _CONDITION:
                now = time.monotonic()
                remaining = deadline - now
                if remaining <= 0:
                    raise TimeoutError('Pembacaan identitas sedang sibuk.')
                if _WAITERS[0] is waiter:
                    while _IDLE:
                        item = _IDLE.pop()
                        candidate, old_key, created, returned = item
                        if old_key == key and now - created < _MAX_AGE and now - returned < _IDLE_SECONDS and _usable(candidate):
                            connection, born = candidate, created
                            break
                        candidate.close()
                    if connection is not None or _ACTIVE < _LIMIT:
                        _ACTIVE += 1
                        claimed = True
                        _WAITERS.pop(0)
                        _wake_waiter()
                        break
                # Clear while holding the same lock as the notifier so a
                # return between unlocking and wait() cannot lose the wakeup.
                waiter.clear()
            waiter.wait(remaining)
        if connection is not None:
            try:
                if connection.execute('SELECT 1').fetchone() != (1,):
                    raise ValueError('Koneksi identitas tidak sah.')
            except Exception:
                connection.close()
                connection = None
        if connection is None:
            connection = db.identitas()
            born = time.monotonic()
            connection.autocommit = True
        if not _usable(connection):
            raise ValueError('Koneksi identitas belum siap.')
        yield connection
    except BaseException:
        if connection is not None:
            connection.close()
        raise
    else:
        try:
            reusable = _usable(connection) and time.monotonic() - born < _MAX_AGE and _config_key() == key
        except BaseException:
            connection.close()
            raise
        if reusable:
            with _CONDITION:
                _IDLE.append((connection, key, born, time.monotonic()))
        else:
            connection.close()
    finally:
        with _CONDITION:
            if waiter in _WAITERS:
                _WAITERS.remove(waiter)
            if claimed:
                _ACTIVE -= 1
            _wake_waiter()
atexit.register(close_idle)
