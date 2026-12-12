"""Final75 source reuse plus PostgreSQL reader metadata delta only.
No Rust build, old posting suite, browser relay, or hosted connection.
"""
import hashlib,json,os,shutil,tempfile,traceback
from pathlib import Path
import native_bridge as h
import pajak_pasangan75_bundle as bundle
from app import verify_pilot,financial_startup74 as financial,pajak_pasangan_startup as pair
report={'scope':'final75 reader metadata verification and exact native evidence reuse','checks':[],'full_ci':False,'beta_writes':False}
def check(name,ok):
 assert ok,name
 report['checks'].append(dict(name=name,status='PASS'));print('PASS '+name,flush=True)
def main():
 cid,out,name=h.scope();out.mkdir()
 private=Path(tempfile.mkdtemp(prefix='ppn-reader-',dir=os.environ['RUNNER_TEMP']))
 h.report=report
 try:
  raw=Path(__file__).with_name('REUSED-NATIVE75.json').read_bytes()
  assert hashlib.sha256(raw).hexdigest()=='a1db59e804c2e53937baab89a2f541d3ad4fbb87e5bf4181e15144a93d56828b'
  old=json.loads(raw)
  assert old['status']=='VERIFIED_PPN75_STARTUP_SYSTEM_RUST_RESTORE_DELTA'and old['head']=='38d1e4d0feecee63dbe7c964af490475e4bc6c61'
  assert len(old['checks'])==21 and all(x['status']=='PASS'for x in old['checks'])and all(old['cleanup'].values())
  # Freeze the implementation tested by native Rust, and the whole UI.
  assert h.run(['git','diff','38d1e4d0feecee63dbe7c964af490475e4bc6c61','HEAD','--','backend','frontend','contracts','rebuild/app/pajak_pasangan.py','rebuild/app/pajak_pasangan_tampilan.py','rebuild/app/pajak_web.py','rebuild/app/web.py'])==''
  report['head']=h.run(['git','rev-parse','HEAD']).strip()
  report['reused_native']={'run':48981545473,'head':old['head'],'checks':21,'receipt_sha256':hashlib.sha256(raw).hexdigest(),'old_suites_rerun':False}
  plan=bundle.plan()
  assert old['source']['contract_sha256']==plan.contract_sha256 and old['source']['rendered_sha256']==plan.rendered_sha256
  assert hashlib.sha256(bundle.beta_migration().encode()).hexdigest()==old['atomic_installer_sha256']=='04fafe45b12b86edf57c9c4f08219d1daa4aa21e3b587b3e126eb93428a68141'
  check('sealed final75 source and atomic installer match tested native bytes',pair.RELEASE_SEALED)
  h.q=h.load_helper();q=h.q;q.passwords['postgres']=os.environ['FIXTURE_ADMIN_PASSWORD'];q.ca=h.tls(cid,private);q.install()
  baseline=q.fingerprint()
  with q.connect()as c:
   with c.transaction():
    c.execute(plan.rendered_sql);c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(plan.version,plan.contract_sha256))
  # Genuine admin Unix transport, without changing the verifier/socket guard.
  with q.connect(socket=True)as c:
   with c.transaction():
    c.execute('SET TRANSACTION READ ONLY')
    assert c.execute('SELECT inet_server_addr()IS NULL').fetchone()==(True,)
    verify_pilot.verify_company_bridge(c)
  check('database reader company/System metadata verifier accepts final75 on official socket',q.fingerprint()==baseline)
  with q.connect('lajur_pilot_identity')as c:
   check('sealed schema works while new catalogue writer disabled',financial.ready(c)and not pair.feature_ready(c))
  report.update(status='VERIFIED_FINAL75_READER_DELTA_NATIVE_REUSED',source_contract_sha256=plan.contract_sha256,rendered_sql_sha256=plan.rendered_sha256,
   limitations=['full listener-off startup wrapper is byte-identical existing code; not restarted in this fixture','restore proof is separate database in same cluster, not cross-cluster OID rebind','hosted browser/login smoke not run'])
 except BaseException as e:
  report.update(status='FAILED',error_type=type(e).__name__,error=str(e)[:600]);traceback.print_exc();raise
 finally:
  info=json.loads(h.run(['docker','inspect',cid]))[0];assert info['Name']==name
  h.run(['docker','rm','-f','-v',cid])
  shutil.rmtree(private)
  report['cleanup']={'owned_container_and_volume_removed':not h.run(['docker','ps','-aq','--filter','id='+cid]).strip(),'private_tls_removed':not private.exists(),'no_beta_connection':True}
  (out/'final75-reader.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
