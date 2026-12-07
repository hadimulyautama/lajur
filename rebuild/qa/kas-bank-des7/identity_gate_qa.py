"""Controlled principal installation negatives on pristine candidate clone only."""
import sys,json
from pathlib import Path
sys.path.insert(0,'/candidate/rebuild/qa/kas-bank-des7')
from readiness_rehearsal import OUT,snap,setup
import candidate_gate as gate
import psycopg
checks=[]
def admin():return psycopg.connect(host='/var/run/postgresql',port=5434,dbname='sales56_fixture',user='postgres',autocommit=True)
def identity():
 with psycopg.connect(host='/var/run/postgresql',port=5434,dbname='sales56_fixture',user='lajur_pilot_identity')as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');c.execute('SET LOCAL search_path=pg_catalog');return gate.identity(c)
def snapshot():
 with admin()as c:
  with c.transaction():c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');setup(c);return snap(c,148)['tables']
def ok(v,label):
 if not v:raise AssertionError(label)
 checks.append(label)
def main():
 if(OUT/'identity-qa-intent.json').exists():raise RuntimeError('Intent exists; inspect restoration before continuation')
 with admin()as c:
  before=snapshot();rows=c.execute("SELECT role_name,role_oid,pengguna_id,perusahaan_id FROM lajur.prinsipal WHERE role_name IN('lajur_pilot_a','lajur_pilot_b')ORDER BY role_name").fetchall();a,b=rows
  (OUT/'identity-qa-intent.json').write_text(json.dumps(dict(scope='candidate5434 current principal negatives; no historical OID edits',original=rows),default=str))
  ok(identity(),'baseline_human_system_identity_valid')
  try:
   c.execute('DELETE FROM lajur.prinsipal WHERE role_name=%s',(b[0],));ok(not identity(),'missing_b_binding_rejected')
  finally:c.execute('INSERT INTO lajur.prinsipal(role_name,role_oid,pengguna_id,perusahaan_id)VALUES(%s,%s,%s,%s)',b)
  existed=c.execute('SELECT 1 FROM lajur.keanggotaan WHERE pengguna_id=%s AND perusahaan_id=%s',(b[2],a[3])).fetchone()
  try:
   if not existed:c.execute("INSERT INTO lajur.keanggotaan VALUES(%s,%s,'admin',true)",(b[2],a[3]))
   c.execute('UPDATE lajur.prinsipal SET perusahaan_id=%s WHERE role_name=%s',(a[3],b[0]));ok(not identity(),'a_b_same_company_rejected')
  finally:
   c.execute('UPDATE lajur.prinsipal SET perusahaan_id=%s WHERE role_name=%s',(b[3],b[0]))
   if not existed:c.execute('DELETE FROM lajur.keanggotaan WHERE pengguna_id=%s AND perusahaan_id=%s',(b[2],a[3]))
  try:
   c.execute('UPDATE lajur.prinsipal SET role_oid=99999999 WHERE role_name=%s',(b[0],));ok(not identity(),'actual_oid_drift_rejected')
  finally:c.execute('UPDATE lajur.prinsipal SET role_oid=%s WHERE role_name=%s',(b[1],b[0]))
  try:
   c.execute("UPDATE lajur.keanggotaan SET peran='viewer'WHERE pengguna_id=%s AND perusahaan_id=%s",(b[2],b[3]));ok(identity(),'inactive_business_privilege_not_installation_drift')
  finally:c.execute("UPDATE lajur.keanggotaan SET peran='admin'WHERE pengguna_id=%s AND perusahaan_id=%s",(b[2],b[3]))
  ok(identity()and snapshot()==before,'principals_and_all148_tables_restored_exact')
 report=dict(status='PASS_IDENTITY_INSTALLATION_NEGATIVES',checks=len(checks),details=checks,historical_oid_changed=False)
 (OUT/'identity-gate-result.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
if __name__=='__main__':main()
