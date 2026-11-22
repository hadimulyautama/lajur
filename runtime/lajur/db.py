from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / ".local" / "lajur.sqlite3"


def uid() -> str:
    return str(uuid4())


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def connect(path: Path | str = DEFAULT_DB) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=10000")
    return conn


def initialize(path: Path | str = DEFAULT_DB) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Both SQLite sidecars and credential files are local/private.
    os.umask(0o077)
    with connect(path) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript((ROOT / "lajur" / "schema.sql").read_text())
        for migration in sorted((ROOT / "lajur" / "migrations").glob("*.sql")):
            conn.executescript(migration.read_text())
        conn.execute("INSERT OR IGNORE INTO schema_versions VALUES (1,?)", (now(),))


_command_connections: ContextVar[frozenset[int]] = ContextVar("command_connections", default=frozenset())


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[None]:
    nested = conn.in_transaction
    connections = _command_connections.get()
    root_command = id(conn) not in connections
    savepoint = "s_" + uuid4().hex
    conn.execute("SAVEPOINT " + savepoint if nested else "BEGIN IMMEDIATE")
    command_token = _command_connections.set(connections | {id(conn)})
    try:
        if root_command and (lock_writer := getattr(conn, "lock_company_writer", None)):
            lock_writer()
        # Registry/identity fixtures also use this transaction helper. Financial
        # policies apply only to a migrated ledger, never to those registries.
        ledger = (
            root_command
            and conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='budget_versions'"
            ).fetchone()
            is not None
        )
        boundary = (
            int(conn.execute("SELECT COALESCE(MAX(rowid),0) FROM journal_entries").fetchone()[0])
            if ledger
            else None
        )
        from . import budget_history

        observed_before = budget_history.before(conn) if ledger else None
        from . import goods_guards

        goods_before = goods_guards.before(conn) if ledger else None
        from .approvals import nonposting_before

        nonposting_boundary = nonposting_before(conn) if ledger else None
        yield
        if boundary is not None:
            goods_guards.guard_commit(conn, goods_before)
            from .budgets import guard_commit

            guard_commit(conn, boundary)
            from .approvals import guard_commit as guard_approval_commit

            guard_approval_commit(conn, boundary, nonposting_boundary)
            budget_history.capture(conn, observed_before)
        conn.execute("RELEASE SAVEPOINT " + savepoint if nested else "COMMIT")
    except BaseException as error:
        # The adapter closes a connection whose COMMIT result is unknown.
        # Do not issue ROLLBACK on it or replace the uncertainty with a new
        # error; only reconciliation can determine whether it committed.
        from .shared_ledger_scoped import CommitOutcomeUnknown
        if isinstance(error, CommitOutcomeUnknown):
            raise
        if nested:
            conn.execute("ROLLBACK TO SAVEPOINT " + savepoint)
            conn.execute("RELEASE SAVEPOINT " + savepoint)
        else:
            conn.execute("ROLLBACK")
        raise
    finally:
        _command_connections.reset(command_token)


def audit(
    conn: sqlite3.Connection,
    actor: str | None,
    action: str,
    entity: str,
    target: str,
    payload: dict[str, Any],
) -> None:
    conn.execute(
        "INSERT INTO audit_events(actor_id,action,entity_type,entity_id,payload_json,created_at) VALUES(?,?,?,?,?,?)",
        (actor, action, entity, target, json.dumps(payload, ensure_ascii=False, sort_keys=True), now()),
    )
