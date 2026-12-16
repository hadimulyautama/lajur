"""Sales calculations may share-lock catalogue rows; never commit previews.

Use the original human principal on a separate repeatable-read snapshot. This
context is deliberately NOT the connection's committing context manager. A Save
always opens another default read-committed transaction and revalidates.
"""
from contextlib import contextmanager
from . import web
from .health_catalogue import HealthCatalogue,_key
from .metadata_catalogue import checks
from .public_probes116 import checks as public_checks
from psycopg.pq import TransactionStatus
import re


class _Preview:
    penjualan_preview = True

    def __init__(self, connection):
        self._connection = connection
        self._catalogue = HealthCatalogue(connection,checks()+public_checks())
        self._catalogue._global_catalogue_reuse_disabled = True
        self._reusable = True

    def execute(self, query, params=None, **kwargs):
        key=_key(query,params)
        if getattr(getattr(self._connection,'info',None),'transaction_status',None)!=TransactionStatus.INTRANS:
            self._reusable=False
        active=self._reusable
        if active and not kwargs and key in self._catalogue.allowed:
            try:
                from .public_probes116 import fill as public_fill
                from .catalogue_reads118 import fill,registries
                public_fill(self._catalogue,key)
                fill(self._catalogue,key)
                registries(self._catalogue,key)
                return self._catalogue.execute(query,params)
            except BaseException:
                self._catalogue.rows.clear()
                raise
        # Calculations can share-lock rows or use savepoints. Never cache their
        # results or carry metadata reuse over an unlisted operation.
        self._catalogue.rows.clear()
        if (not isinstance(query,str)or not re.match(r'^\s*(SELECT|WITH)\b',query,re.I)
                or ';'in query or 'set_config'in query.lower()):
            self._reusable=False
        try:return self._connection.execute(query,params,**kwargs)
        finally:self._catalogue.rows.clear()

    @contextmanager
    def transaction(self):
        # Savepoints retain RR isolation but must not retain a failed check.
        self._catalogue.rows.clear()
        try:
            with self._connection.transaction()as transaction:
                yield transaction
        finally:self._catalogue.rows.clear()


@contextmanager
def connection(session):
    conn = web._principal(session, preview_snapshot=True)
    wrapped=None
    try:
        wrapped=_Preview(conn)
        yield wrapped
    finally:
        if wrapped is not None:wrapped._catalogue.rows.clear()
        # Both successful calculation and exceptions are rolled back. Even if
        # rollback raises, close/discard: never return a dirty preview for Save.
        try:
            conn.rollback()
        finally:
            conn.close()
