"""Build immutable75 image resources only; never opens a database connection."""
import argparse,hashlib,json
from pathlib import Path
import pajak_pasangan75_bundle as b
from biaya69_bundle import registry_mismatch,check_condition
from migrasi_indeks_buku_besar import BASE_CATALOG,INDEX_READY
from app import financial_startup74 as before,pajak_pasangan_startup as after
SQL_SHA='04fafe45b12b86edf57c9c4f08219d1daa4aa21e3b587b3e126eb93428a68141'
def build(out):
 plan=b.plan();raw=b.beta_migration().encode();assert hashlib.sha256(raw).hexdigest()==SQL_SHA
 rows=[list(r)for r in plan.predecessor_map]
 def conditions(spec,expected):
  return [registry_mismatch(expected)]+[check_condition(q,p,e)for q,p,e in spec.catalogue_checks()]+[check_condition(BASE_CATALOG,None,before.CORE_AFTER),check_condition(INDEX_READY,None,True)]
 manifest=dict(version=1,sql_sha256=SQL_SHA,core_sha256='50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14',source_rows=rows,target_rows=rows+[[after.VERSION,b.CONTRACT_SHA]],source_conditions=conditions(before,rows),target_conditions=conditions(after,rows+[[after.VERSION,b.CONTRACT_SHA]]))
 out.mkdir(mode=0o755,parents=True,exist_ok=False)
 (out/'approved75.psql').write_bytes(raw)
 data=(json.dumps(manifest,sort_keys=True,separators=(',',':'))+'\n').encode();(out/'manifest.json').write_bytes(data)
 print(json.dumps(dict(sql_sha256=SQL_SHA,manifest_sha256=hashlib.sha256(data).hexdigest(),source_checks=len(manifest['source_conditions']),target_checks=len(manifest['target_conditions']))))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);build(p.parse_args().out)
