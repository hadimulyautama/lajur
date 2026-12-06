"""Sales calculations may share-lock catalogue rows; never commit previews.

Use the original human principal on a separate repeatable-read snapshot. This
context is deliberately NOT the connection's committing context manager. A Save
always opens another default read-committed transaction and revalidates.
"""
from contextlib import contextmanager
from . import web


class _Preview:
    penjualan_preview = True

    def __init__(self, connection):
        self._connection = connection

    def execute(self, *args, **kwargs):
        return self._connection.execute(*args, **kwargs)

    def transaction(self):
        # Savepoints let eligibility report one rejected action independently.
        return self._connection.transaction()


@contextmanager
def connection(session):
    conn = web._principal(session, preview_snapshot=True)
    try:
        yield _Preview(conn)
    finally:
        # Both successful calculation and exceptions are rolled back. Even if
        # rollback raises, close/discard: never return a dirty preview for Save.
        try:
            conn.rollback()
        finally:
            conn.close()
