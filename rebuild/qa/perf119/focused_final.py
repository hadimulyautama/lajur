"""Final writable-preview opt-out delta only; reuse existing metadata boundaries and benchmark."""
import io,json,runpy,unittest,hashlib,secrets,subprocess,time
from pathlib import Path
def run(ctx):
 from app import startup76,migration_ownership_core as core
 unit=runpy.run_path('/qa108/src/rebuild/tests/test_catalogue_epoch120.py')
 case=unit['Checks']('test_writable_preview_never_probes_global_change_marker')
 result=unittest.TextTestRunner(stream=io.StringIO()).run(unittest.TestSuite([case]))
 assert result.wasSuccessful(),str([(t.id(),e)for t,e in result.failures+result.errors])
 import native_pages
 state=native_pages.seed_documents(ctx);token=secrets.token_urlsafe(40);csrf=secrets.token_urlsafe(40);digest=lambda x:hashlib.sha256(x.encode()).hexdigest()
 with ctx['setup'].admin()as c:
  c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,now()+interval'2 hours')",(digest(token),state['role_actor'],ctx['company'],digest(csrf)))
  c.commit();before=startup76.facts(core,c,time.monotonic()+90)
 data=dict(passwords={},ca='',token=token,csrf=csrf,company=str(ctx['company']),urls=[],benchmark_urls=dict(shipping_edit='/penjualan/pengiriman/'+str(state['shipment'])+'/ubah'))
 p=subprocess.run(['/usr/local/bin/python','-B','/qa108/src/rebuild/qa/perf119/native_pages.py','--bench','/qa108/src','candidate'],input=json.dumps(data),text=True,capture_output=True,timeout=100)
 samples=[]
 for line in p.stdout.splitlines():
  if line.startswith('PERF119_BENCH='):
   samples.append(json.loads(line.split('=',1)[1]));print(line,flush=True)
 assert p.returncode==0,'Final preview HTTP delta failed: '+p.stderr[-900:]
 assert len(samples)==10 and all(x['valid']for x in samples)
 assert max(x['sql_calls']for x in samples)<73,'Explicit mutable opt-out did not remove marker probes'
 with ctx['setup'].admin()as c:startup76.same_facts(before,startup76.facts(core,c,time.monotonic()+90))
 print('PERF119_FOCUSED_RESULT='+json.dumps(dict(status='VERIFIED_FINAL_MUTABLE_PREVIEW_OPTOUT',delta_unit=1,http_requests=len(samples),sql_calls=sorted({x['sql_calls']for x in samples}),reused_benchmark_run=49786635015,reused_native_run=49785934107,reused_unit_run=49785967756,canonical_facts_unchanged=True,beta_changed=False,full_ci=False,limits=['Final changed writable-preview path only, no new p95 or before/after claim','Prior eligible readonly metadata token/cache semantics unchanged; exact matching scope reuses proof']),sort_keys=True),flush=True)
