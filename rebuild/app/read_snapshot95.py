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
            read=(not kwargs and isinstance(query,str)
                  and re.match(r'^\s*(SELECT|WITH)\b',query,re.I)
                  and ';'not in query and 'set_config'not in query.lower())
            if not read:self._invalidate(permanent=True)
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
        self._invalidate(permanent=True)
        return self.connection.cursor(*args,**kwargs)

    def transaction(self,*args,**kwargs):
        self._invalidate(permanent=True)
        return self.connection.transaction(*args,**kwargs)

    def commit(self):
        self._invalidate(permanent=True)
        return self.connection.commit()

    def rollback(self):
        self._invalidate(permanent=True)
        return self.connection.rollback()

    def close(self):
        self._invalidate(permanent=True)
        return self.connection.close()
