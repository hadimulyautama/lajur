"""Native metadata permissions plus consumer gate replay on observed results.
All SQL is read-only in one genuine-app repeatable-read session. Replay never
supplies hardcoded success values and rejects any unobserved query.
"""
import json,sys,hashlib
from native_client import Client,ROOT
sys.path[:0]=[str(ROOT/'rebuild'),str(ROOT/'rebuild/tools')]
from app import supplier_money_startup71 as spec,advances_startup70 as old,aset_gate62 as assets,purchasing_startup69 as settlements
from biaya69_bundle import bind
class Row:
 def __init__(self,v):self.v=v
 def fetchone(self):return(self.v,)
class Observed:
 def __init__(self,values):self.values=values;self.used=[]
 def execute(self,q,p=None):
  k=hashlib.sha256(bind(q,p).encode()).hexdigest();self.used.append(k)
  if k not in self.values:raise AssertionError('Unobserved metadata query:'+k)
  return Row(self.values[k])
def main():
 c=Client();assert c.manifest['module'][1]==spec.MIGRATION_SHA and spec.pinned()
 raw=[(q,p)for q,p,e in spec.catalogue_checks()]+[(q,None)for q in [spec.FOOTPRINT,spec.AVAILABLE,old.FOOTPRINT,settlements.FOOTPRINT]]
 queries={hashlib.sha256(bind(q,p).encode()).hexdigest():bind(q,p)for q,p in raw}
 values=c.metadata_batch(list(queries.items()));conn=Observed(values)
 assert spec.ready(conn)and spec.installed(conn)and old.ready(conn)
 assert assets.system_catalogue(conn)==spec.SYSTEM_AFTER
 # The public consumer must never inspect the private module-marker table.
 assert hashlib.sha256(spec.STARTUP_FOOTPRINT.encode()).hexdigest()not in conn.used
 bad=dict(values);bad[hashlib.sha256(spec.CATALOG.encode()).hexdigest()]='0'*64
 assert not spec.ready(Observed(bad))
 try:spec.installed(Observed(bad));raise AssertionError('partial catalogue accepted')
 except ValueError:pass
 result={'status':'PASS_NATIVE_METADATA_AND_GATE_CONSUMERS','module':c.manifest['module'],'database':c.manifest['database'],'query_count':len(queries),'system':spec.SYSTEM_AFTER,'core':spec.CORE_AFTER,'queries':[{'sha256':k,'observed':v}for k,v in values.items()],'public_private_marker_query_used':False,'partial_catalogue_rejected':True,'financial_writes':False,'scope':'Native read permissions and observed-snapshot gate replay; HTTP process/startup not yet tested.'}
 out=ROOT/('docs/qa/paket-pemasok-lot71/NATIVE-READINESS-'+spec.MIGRATION_SHA[:12]+'.json');out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k]for k in ['status','query_count','public_private_marker_query_used','partial_catalogue_rejected','financial_writes']}))
if __name__=='__main__':main()
