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
            from .catalogue_projection111 import fill
            fill(self,key)
        if key not in self.rows:
            row=self.connection.execute(query,params).fetchone()
            if row is None:return _Row(None)
            self.rows[key]=row
        return _Row(self.rows[key])
