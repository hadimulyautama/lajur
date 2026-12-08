from pg59_fixture import *
from app import biaya_berulang59_startup as c
rows=[]
with connect()as db:
 for i,(q,p,e)in enumerate(c.catalogue_checks()):
  a=db.execute(q,p).fetchone()[0];rows.append(dict(check=i,ok=a==e,expected=e,actual=a))
 summary=dict(status='PASS'if all(r['ok']for r in rows)else'FAIL_BASELINE_CATALOGUE',postgres=db.execute('SELECT version()').fetchone()[0],registry_count=db.execute('SELECT count(*) FROM lajur.migrasi_modul').fetchone()[0],checks=rows)
 (OUT/'baseline-checks.json').write_text(json.dumps(summary,indent=2)+'\n')
 print(json.dumps(dict(status=summary['status'],checks=len(rows),failed=[r['check']for r in rows if not r['ok']])))
