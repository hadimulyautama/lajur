"""Reuse exact metadata reads within one owned RR/read-only connection.

No SQL rewrite, global database-result cache, new privileges or cross-request
reuse. Unlisted reads pass through; transaction/session/cursor escape disables reuse.
"""
import re
from psycopg.pq import TransactionStatus
from .health_catalogue import HealthCatalogue
from .metadata_catalogue import checks


def _checks():
    from .public_probes116 import checks as public_checks
    return checks() + public_checks()


def _harmless(query,params=None):
    """An ordinary read, or a deadline that ends with this transaction.

    PostgreSQL refuses several commands in one parameterised statement, so a
    semicolon there can only be text, such as a function body being searched.
    """
    return (isinstance(query,str)and(';'not in query or bool(params))and'set_config'not in query.lower()
            and re.match(r"\s*(SELECT|WITH)\b|SET LOCAL (statement|lock)_timeout ?= ?'\d+m?s'$",query,re.I)is not None)


class _Cursor:
    """Row-factory cursors run ordinary reads; any other use disables reuse."""
    def __init__(self,snapshot,inner):self._snapshot,self._inner=snapshot,inner

    def __enter__(self):
        self._inner.__enter__()
        return self

    def __exit__(self,*args):return self._inner.__exit__(*args)

    def execute(self,query,params=None,**kwargs):
        if kwargs or not _harmless(query,params):self._snapshot._invalidate(permanent=True)
        try:self._inner.execute(query,params,**kwargs)
        except BaseException:
            self._snapshot._invalidate(permanent=True)
            raise
        return self

    def fetchone(self):return self._inner.fetchone()
    def fetchall(self):return self._inner.fetchall()
    def __iter__(self):return iter(self._inner)

    def __getattr__(self,name):
        self._snapshot._invalidate(permanent=True)
        return getattr(self._inner,name)


class _Savepoint:
    """A savepoint keeps the same RR/read-only snapshot, so its metadata too.

    A failed preview rolls back to the exact state at entry. Anything that left
    the outer transaction, or escaped it without an error, still disables reuse.
    """
    def __init__(self,snapshot,inner):self.snapshot,self.inner=snapshot,inner

    def __enter__(self):
        result=self.inner.__enter__()
        self.rows=dict(self.snapshot.rows)
        return result

    def __exit__(self,kind,error,trace):
        result=self.inner.__exit__(kind,error,trace)
        snapshot=self.snapshot
        if snapshot.connection.info.transaction_status!=TransactionStatus.INTRANS:
            snapshot._invalidate(permanent=True)
        elif kind is not None and snapshot._entered:
            snapshot.rows.clear();snapshot.rows.update(self.rows);snapshot._reusable=True
        return result


class ReadSnapshot(HealthCatalogue):
    """Created only after _principal establishes RR/read-only and tenant binding."""
    def __init__(self,connection):
        super().__init__(connection,_checks())
        self._entered=False
        self._reusable=True

    def _invalidate(self,*,permanent=False):
        self.rows.clear()
        if permanent:self._reusable=False

    def __enter__(self):
        if self._entered:raise RuntimeError('Read snapshot cannot be nested')
        self.connection.__enter__()
        self._entered=True
        return self

    def __exit__(self,*args):
        self._invalidate(permanent=True)
        self._entered=False
        return self.connection.__exit__(*args)

    def execute(self,query,params=None,**kwargs):
        from .health_catalogue import _key
        active=(self._entered and self._reusable
                and self.connection.info.transaction_status==TransactionStatus.INTRANS)
        if not active:
            self._invalidate(permanent=True)
            return self.connection.execute(query,params,**kwargs)
        key=_key(query,params)
        if kwargs or key not in self.allowed:
            # Ordinary data reads cannot change metadata in the established
            # RR/read-only transaction. They are never cached. Commands that
            # could cross the transaction/session boundary disable reuse.
            if kwargs or not _harmless(query,params):self._invalidate(permanent=True)
            try:return self.connection.execute(query,params,**kwargs)
            except BaseException:
                self._invalidate(permanent=True)
                raise
        try:
            from .public_probes116 import fill
            fill(self,key)
            from .catalogue_reads118 import fill as catalogue_fill, registries
            catalogue_fill(self,key)
            registries(self,key)
            return super().execute(query,params,**kwargs)
        except BaseException:
            self._invalidate(permanent=True)
            raise

    def cursor(self,*args,**kwargs):
        if self._entered and self._reusable and not args and set(kwargs)<={'row_factory'}:
            return _Cursor(self,self.connection.cursor(**kwargs))
        self._invalidate(permanent=True)
        return self.connection.cursor(*args,**kwargs)

    def transaction(self,*args,**kwargs):
        active=(self._entered and self._reusable
                and self.connection.info.transaction_status==TransactionStatus.INTRANS)
        inner=self.connection.transaction(*args,**kwargs)
        if active:return _Savepoint(self,inner)
        self._invalidate(permanent=True)
        return inner

    def commit(self):
        self._invalidate(permanent=True)
        return self.connection.commit()

    def rollback(self):
        self._invalidate(permanent=True)
        return self.connection.rollback()

    def close(self):
        self._invalidate(permanent=True)
        return self.connection.close()
