"""Request-local reuse of explicitly pinned catalogue checks in health only."""
import json

def _key(query,params):
    if not isinstance(query,str):return None
    try:return query,json.dumps(params,sort_keys=True,separators=(',',':'))
    except(TypeError,ValueError):return None

class _Row:
    def __init__(self,row):self.row=row
    def fetchone(self):
        row,self.row=self.row,None
        return row

class HealthCatalogue:
    """The caller opens one REPEATABLE READ, READ ONLY transaction first.

    Only exact public catalogue queries/parameters from the pinned manifest are
    eligible. Other SQL passes through; errors and missing rows are never cached.
    The instance and its rows belong to one connection and one health request.
    """
    def __init__(self,connection,checks):
        self.connection=connection
        self.allowed={_key(query,params)for query,params,_ in checks}
        self.allowed.discard(None)
        self.rows={}
    def __getattr__(self,name):return getattr(self.connection,name)
    def execute(self,query,params=None,**kwargs):
        key=_key(query,params)
        if kwargs or key not in self.allowed:
            return self.connection.execute(query,params,**kwargs)
        if key not in self.rows:
            row=self.connection.execute(query,params).fetchone()
            if row is None:return _Row(None)
            self.rows[key]=row
        return _Row(self.rows[key])

    def read_catalogues(self, checks):
        """Batch only pinned metadata, with the same request/snapshot boundary.

        SQL is generated from the supplied original predicates internally; the
        caller cannot associate an arbitrary query with cached predicate keys.
        Unknown predicates are read but never added to the request cache.
        """
        from .catalogue_batch95 import compile_batch
        checks=tuple(checks)
        keys=[_key(query,params)for query,params,_ in checks]
        eligible=all(key is not None and key in self.allowed for key in keys)
        if eligible and all(key in self.rows for key in keys):
            rows=[self.rows[key]for key in keys]
            if all(type(row)is tuple and len(row)==1 for row in rows):
                return tuple(row[0]for row in rows)
        query,params=compile_batch(checks)
        row=self.connection.execute(query,params).fetchone()
        if eligible and type(row)is tuple and len(row)==len(keys):
            for key,value in zip(keys,row):
                self.rows.setdefault(key,(value,))
        return row
