"""Final seven-file composition: benchmark only the changed shipping preview.
Native TLS/auth/Rust and other reader proofs remain separately bound and reused.
"""
import hashlib,json,math,os,secrets,shutil,subprocess,time
from pathlib import Path
def run(ctx):
 import native_pages
 import io,runpy,unittest
 unit=runpy.run_path('/qa108/src/rebuild/tests/test_bank_fresh_snapshot119.py')
 suite=unittest.defaultTestLoader.loadTestsFromTestCase(unit['Boundary']);result=unittest.TextTestRunner(stream=io.StringIO()).run(suite)
 print('PERF119_FRESH_GUARD_UNITS='+json.dumps(dict(tests=result.testsRun,successful=result.wasSuccessful(),failures=[test.id()for test,error in result.failures+result.errors])),flush=True)
 assert result.wasSuccessful(),'Fresh response guard unit delta failed'
 from app import startup76,migration_ownership_core as core
 root=Path('/qa108/src');base=Path('/qa119/base')
 manifest=json.loads((root/'rebuild/qa/perf119/baseline_manifest.json').read_text())
 assert manifest['base']=='1be3841dfd593ca3749d64b344afa81ea44a1a2e'
 def blob(path):
  raw=path.read_bytes();return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
 for path,expected in manifest['unchanged_app'].items():assert blob(root/path)==expected,path
 base.parent.mkdir(exist_ok=True);shutil.copytree(root,base)
 for path,expected in manifest['originals'].items():
  original=root/'rebuild/qa/perf119/baseline'/Path(path).name
  assert blob(original)==expected,path
  shutil.copyfile(original,base/path)
 assert not(root/'rebuild/app/catalogue_grouped119.py').exists()
 state=native_pages.seed_documents(ctx)
 token=secrets.token_urlsafe(40);csrf=secrets.token_urlsafe(40)
 other_token=secrets.token_urlsafe(40);other_csrf=secrets.token_urlsafe(40)
 other_actor=ctx['read']('lajur_pilot_b','SELECT pengguna_id FROM lajur.konteks()')[0]
 digest=lambda s:hashlib.sha256(s.encode()).hexdigest()
 with ctx['setup'].admin()as c:
  c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,now()+interval'2 hours')",(digest(token),state['role_actor'],ctx['company'],digest(csrf)))
  c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,now()+interval'2 hours')",(digest(other_token),other_actor,ctx['other'],digest(other_csrf)))
  before=startup76.facts(core,c,time.monotonic()+90)
 data=dict(passwords={},ca='',token=token,csrf=csrf,company=str(ctx['company']),urls=[],other_session=dict(token=other_token,csrf=other_csrf,company=str(ctx['other'])),extra_probe_urls=['/kas-bank/1110/rekonsiliasi/pilihan?sisi=bank','/biaya','/produk','/kontak'],benchmark_urls=dict(shipping_edit='/penjualan/pengiriman/'+str(state['shipment'])+'/ubah'))
 results=[];probes=[]
 for label,source in(('baseline','/qa119/base'),('candidate','/qa108/src'),('candidate','/qa108/src'),('baseline','/qa119/base')):
  process=subprocess.run(['/usr/local/bin/python','-B','/qa108/src/rebuild/qa/perf119/native_pages.py','--bench',source,label],input=json.dumps(data),text=True,capture_output=True,timeout=100)
  for line in process.stdout.splitlines():
   if line.startswith('PERF119_PRIME_HTTP='):
    probes.append(json.loads(line.split('=',1)[1]));print(line,flush=True)
   if line.startswith('PERF119_BENCH='):
    row=json.loads(line.split('=',1)[1]);results.append(row);print(line,flush=True)
  assert process.returncode==0,'Focused shipping benchmark failed: '+label
 assert len(probes)==20 and all(p['valid']for p in probes)
 for who in('a','b'):
  pair=[p for p in probes if p['scope']==who and'/rekonsiliasi/pilihan'in p['url']]
  assert len(pair)==4 and len({p['json_sha256']for p in pair})==1,'Bank JSON/RLS parity changed'
 summaries=[]
 for label in('baseline','candidate'):
  rows=[r for r in results if r['label']==label]
  assert len(rows)==20 and all(r['valid']for r in rows)
  def pct(field,q):
   v=sorted(r[field]for r in rows if r[field]is not None)
   return v[math.ceil(q*len(v))-1]if v else None
  summaries.append(dict(label=label,n=20,p50_ms=pct('ms',.5),p95_ms=pct('ms',.95),p99_ms=pct('ms',.99),max_ms=pct('ms',1),sql_calls=sorted(set(r['sql_calls']for r in rows)),connects=sorted(set(r['connects']for r in rows)),median_container_cpu_ms=pct('container_cpu_ms',.5),median_python_cpu_ms=pct('python_cpu_ms',.5)))
 with ctx['setup'].admin()as c:startup76.same_facts(before,startup76.facts(core,c,time.monotonic()+90))
 print('PERF119_FOCUSED_RESULT='+json.dumps(dict(status='VERIFIED_FINAL_READ_COMPOSITION',order='ABBA10',summaries=summaries,canonical_facts_unchanged=True,metadata_query_sql_exact118=True,early_metadata_prime=False,fresh_bank_read_snapshot=True,beta_changed=False,full_ci=False,limits=['OwnedPG18.7 .5CPU/500MB, ASGI HTTP with socket principal seam; not TLS latency','Native TLS/auth/Rust proofs49759532055 reused for unchanged implementation','Only changed shipping preview benchmark repeated after metadata query restoration','Server native-form fallback; no browser rendering claim']),sort_keys=True),flush=True)
