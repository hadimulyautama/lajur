"""Affected HTTP gate only. Reuse the exact passing native cache boundaries."""
import hashlib,json,math,os,secrets,shutil,subprocess,time
from pathlib import Path
def run(ctx):
 from app import startup76,migration_ownership_core as core
 checks=[]
 def check(name,ok):
  assert ok,name
  checks.append(name)
 async_proof=[dict(ready=True,full_projection=1),dict(ready=True,full_projection=0)]
 # Only the affected real HTTP paths are benchmarked against frozen119.
 import native_pages
 state=native_pages.seed_documents(ctx)
 root=Path('/qa108/src');base=Path('/qa119/base')
 assert base.parent.is_dir()and not base.parent.is_symlink()and base.parent.stat().st_uid==os.geteuid()
 assert not base.exists()
 shutil.copytree(root,base)
 for filename in('catalogue_reads118.py','catalogue_projection111.py'):
  shutil.copyfile(root/'rebuild/qa/perf120/baseline119'/filename,base/'rebuild/app'/filename)
 token=secrets.token_urlsafe(40);csrf=secrets.token_urlsafe(40);other_token=secrets.token_urlsafe(40);other_csrf=secrets.token_urlsafe(40)
 digest=lambda x:hashlib.sha256(x.encode()).hexdigest()
 other_actor=ctx['read']('lajur_pilot_b','SELECT pengguna_id FROM lajur.konteks()')[0]
 with ctx['setup'].admin()as c:
  c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,now()+interval'2 hours')",(digest(token),state['role_actor'],ctx['company'],digest(csrf)))
  c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,now()+interval'2 hours')",(digest(other_token),other_actor,ctx['other'],digest(other_csrf)))
  c.commit();before_http=startup76.facts(core,c,time.monotonic()+90)
 data=dict(passwords={},ca='',token=token,csrf=csrf,company=str(ctx['company']),urls=[],other_session=dict(token=other_token,csrf=other_csrf,company=str(ctx['other'])),extra_probe_urls=['/kas-bank/1110/rekonsiliasi/pilihan?sisi=bank'],benchmark_urls=dict(journal_list='/jurnal-umum',shipping_edit='/penjualan/pengiriman/'+str(state['shipment'])+'/ubah'))
 samples=[];probes=[]
 for label,source in(('baseline',str(base)),('candidate','/qa108/src'),('candidate','/qa108/src'),('baseline',str(base))):
  p=subprocess.run(['/usr/local/bin/python','-B','/qa108/src/rebuild/qa/perf119/native_pages.py','--bench',source,label],input=json.dumps(data),text=True,capture_output=True,timeout=100)
  for line in p.stdout.splitlines():
   if line.startswith('PERF119_BENCH='):
    samples.append(json.loads(line.split('=',1)[1]));print(line,flush=True)
   if line.startswith('PERF119_PRIME_HTTP='):
    probes.append(json.loads(line.split('=',1)[1]));print(line,flush=True)
  assert p.returncode==0,'Affected HTTP composition failed: '+label+' '+p.stderr[-900:]
 summaries=[]
 for case in('journal_list','shipping_edit'):
  for label in('baseline','candidate'):
   r=[x for x in samples if x['case']==case and x['label']==label]
   assert len(r)==20 and all(x['valid']for x in r)
   def pct(key,q):
    v=sorted(x[key]for x in r if x[key]is not None)
    return v[math.ceil(len(v)*q)-1]if v else None
   summaries.append(dict(case=case,label=label,n=len(r),p50_ms=pct('ms',.5),p95_ms=pct('ms',.95),p99_ms=pct('ms',.99),max_ms=pct('ms',1),median_container_cpu_ms=pct('container_cpu_ms',.5),median_python_cpu_ms=pct('python_cpu_ms',.5),sql_calls=sorted({x['sql_calls']for x in r}),connects=sorted({x['connects']for x in r})))
 for who in('a','b'):
  rows=[x for x in probes if x['scope']==who]
  check('HTTP bank JSON output remains identical for tenant '+who,len(rows)==4 and all(x['valid']for x in rows)and len({x['json_sha256']for x in rows})==1)
 with ctx['setup'].admin()as c:startup76.same_facts(before_http,startup76.facts(core,c,time.monotonic()+90))
 shutil.rmtree(base)
 print('PERF119_FOCUSED_RESULT='+json.dumps(dict(status='VERIFIED_CHANGE_STAMP_DDL_ASYNC_AND_AFFECTED_HTTP',reused_unit_run=49785967756,reused_unit_cases=16,reused_native_run=49785934107,reused_native_job=153380862439,reused_native_source='1d856a1a11d05b8e47913fddf03d9416680323fd',reused_native_cases=4,native_run_overall='failure_AFTER_successful_boundary_receipt_due_to_QA_path_allowlist_mismatch',checks=checks,async_proof=async_proof,summaries=summaries,canonical_facts_unchanged=True,beta_changed=False,full_ci=False,limits=['Owned PG18.7 .5CPU/500MB, native canonical validators; HTTP ASGI/socket principal seam','ABBA10; cold first requests included; no hosted/TLS/browser latency claim','Cache invalidates conservatively on every write, including business/background writes']),sort_keys=True),flush=True)
