"""Distinct unsealed AP reader prototype; never full combined-suite success.
Original failed combined assertions and all release gates remain unchanged.
"""
import json,os,sys,time,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
BRANCH='refs/heads/diag/ap119-read-native'
def probe(ctx):
 import hashlib
 from uuid import uuid4
 from psycopg import sql
 from psycopg.types.json import Jsonb
 import ap_improvement_read_bridge110 as bridge
 from month_preview_fixture110 import purchase
 setup,read,write,role,company,end,ready,M=(ctx[k]for k in('setup','read','write','role','company','end','ready','M'))
 checks=[];restored=False;changed=False;definition=None;metadata=None
 def check(name,v):assert v,name;checks.append(dict(name=name,status='PASS'))
 tables=['jurnal','baris_jurnal','peristiwa_stok','aset_register','revisi_penyesuaian_aset_kandidat','klaim_sumber_penyesuaian_aset_kandidat','alokasi_perbaikan_pembelian','pembalik_perbaikan_pembelian','pembayaran_pembelian']
 def facts():
  with setup.admin()as c:return {t:c.execute(sql.SQL("SELECT md5(coalesce(string_agg(row_to_json(x)::text,'|'ORDER BY row_to_json(x)::text),''))FROM lajur.{} x").format(sql.Identifier(t))).fetchone()[0]for t in tables}
 def restore():
  nonlocal restored
  with setup.admin()as c:
   c.execute('BEGIN');c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('SELECT pg_advisory_xact_lock(714602983771::bigint)');c.execute(definition.rstrip()+';');c.execute('COMMIT')
  restored=True
 try:
  # Financial prerequisites are legitimate public sources under the intact119
  # contract, before the deliberately unsealed reader prototype exists.
  unused=purchase(ctx['ctx'],40*M,ctx['parent']);event,key=uuid4(),uuid4();data=Jsonb(dict(bukti='Pembalik sumber uji pembaca utang'))
  fp=read(role,"SELECT encode(sha256(convert_to(lajur.pratinjau_keuangan_pembelian65(%s,%s,'balik',%s,%s)::text,'UTF8')),'hex')",(unused['doc'],event,data,unused['event']))[0]
  call=(unused['doc'],event,key,'balik',data,unused['event'],fp);write(role,'SELECT lajur.simpan_keuangan_pembelian65(%s,%s,%s,%s,%s,%s,%s)',call)
  baseline=facts();write(role,'SELECT lajur.simpan_keuangan_pembelian65(%s,%s,%s,%s,%s,%s,%s)',call);assert facts()==baseline
  original_rows=read(role,'SELECT coalesce(sum(sisa),0)FROM lajur.posisi_utang_aset65(%s)',(end,))[0]
  with setup.admin()as c:
   assert ready.ready(c)
   definition,metadata=c.execute("SELECT pg_get_functiondef(p.oid),to_jsonb(p)-ARRAY['prosrc','probin']FROM pg_proc p WHERE oid='lajur.posisi_utang_aset65(date)'::regprocedure").fetchone()
  check('exact current119 reproduces missing improvement100 despite canonical original and reversed source40',original_rows==600*M and ctx['observed']['ap_total']==str(680*M)and ctx['observed']['ledger']['2100']==-780*M)
  with setup.admin()as c:
   c.execute('BEGIN');c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('SELECT pg_advisory_xact_lock(714602983771::bigint)');c.execute(bridge.compose());c.execute('COMMIT');changed=True
  with ctx['connect'](role)as c:
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');rows=c.execute('SELECT *FROM lajur.posisi_utang_aset65(%s)',(end,)).fetchall();c.execute('ROLLBACK')
  by_doc={r[1]:r for r in rows};keys={(r[0],r[1],r[2])for r in rows}
  check('unchanged public AP signature reads normal600 adopted100 reversed40 netzero once each at same cutoff',len(rows)==len(keys)==3 and set(by_doc)=={ctx['acquired']['doc'],ctx['improvement']['doc'],unused['doc']}and by_doc[ctx['acquired']['doc']][10]==600*M and by_doc[ctx['improvement']['doc']][10]==100*M and by_doc[unused['doc']][8]==by_doc[unused['doc']][10]==0 and sum(r[10]for r in rows)+80*M==780*M)
  with ctx['connect']('lajur_pilot_b')as c:c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');foreign=c.execute('SELECT *FROM lajur.posisi_utang_aset65(%s)',(end,)).fetchall();c.execute('ROLLBACK')
  with setup.admin()as c:
   observed=c.execute("SELECT to_jsonb(p)-ARRAY['prosrc','probin']FROM pg_proc p WHERE oid='lajur.posisi_utang_aset65(date)'::regprocedure").fetchone()[0]
   stale=ready.ready(c)
  check('reader preserves OID ACL tenant boundary and financial rows while old compiled119 refuses changed metadata',foreign==[]and observed==metadata and facts()==baseline and stale is False)
  restore()
  with setup.admin()as c:
   body,attrs=c.execute("SELECT prosrc,to_jsonb(p)-ARRAY['prosrc','probin']FROM pg_proc p WHERE oid='lajur.posisi_utang_aset65(date)'::regprocedure").fetchone()
   check('restore exact reader revalidates119 without financial rollback and releases all connections',hashlib.sha256(body.encode()).hexdigest()==bridge.OLD_BODY_SHA and attrs==metadata and ready.ready(c)and facts()==baseline and c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]==0)
  print('NEXT110_AP119_PROTOTYPE_RESULT='+json.dumps(dict(status='VERIFIED_PRIVATE_AP_READER_CORRECTION_NOT_RESEALED_OR_MOUNTED',checks=checks,cutoff=str(end),unit='IDR thousands',old_asset_subledger=600,new_asset_subledger=700,direct_goods_subledger=80,canonical_ap=780,reversed_improvement=40,source=bridge.manifest(),original_function_restored=restored,beta_changed=False,full_ci=False,limits=['Original full combined119 suite still failed, not replaced by this diagnostic','Independent source reference/seal, installer/reader bindings and final combined verification required','No native RustHTTP/TLS or application AP startup acceptance while prototype unsealed','Mixed-unit invoice and VAT variants not claimed by this scoped test']),sort_keys=True),flush=True)
 except BaseException as e:print('NEXT110_AP119_PROTOTYPE_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:1600],passed=checks)),flush=True);raise
 finally:
  if changed and not restored:restore()
def inside():
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()and os.geteuid()!=0
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108','/qa108/src/rebuild/qa/next108']
 import native_combined119
 native_combined119.inside(probe)
def run(args,timeout=120):
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith(('NEXT110_AP119_PROTOTYPE_FAILURE=','NEXT110_COMBINED119_FAILURE='))),None)
  if detail:print(detail,flush=True)
  raise RuntimeError('Scoped AP119 command failed: '+args[0]+' '+r.stderr[-500:])
 return r.stdout
def host():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'and os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='push'and os.environ.get('GITHUB_REF')==BRANCH
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text());assert event['repository']['private']and event['repository']['full_name']=='hadimulyautama/lajur'and event['ref']==BRANCH
 assert event['after']==os.environ['GITHUB_SHA']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 rid,attempt=os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'];assert rid.isdigit()and attempt.isdigit();name='lajur-ap119-'+rid+'-'+attempt;started=False
 try:
  import secrets
  run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+rid,'--network','none','--cpus','.5','--memory','500000000','-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(32),'-e','POSTGRES_INITDB_ARGS=--auth-local=peer','--entrypoint','/usr/local/bin/docker-entrypoint.sh',os.environ['PERIOD_QA_IMAGE'],'postgres','-c','listen_addresses=','-c','unix_socket_permissions=0770']);started=True
  for _ in range(100):
   if subprocess.run(['docker','exec','--user','postgres',name,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True).returncode==0:break
   time.sleep(.1)
  else:raise TimeoutError('Owned AP119 startup')
  info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==rid and info['HostConfig']['NetworkMode']=='none'and not info['HostConfig']['PortBindings']and info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
  run(['docker','exec',name,'mkdir','-p','/qa108/src'])
  for part in('rebuild','backend','docs'):run(['docker','cp',str(ROOT/part),name+':/qa108/src/'+part])
  out=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+rid,'-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_ap119_probe.py','--inside'],600)
  lines=[x for x in out.splitlines()if x.startswith('NEXT110_AP119_PROTOTYPE_RESULT=')];assert len(lines)==1;print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==rid;run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip();print('OWNED_AP119_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur';rid,attempt=os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'];assert rid.isdigit()and attempt.isdigit();name='lajur-ap119-'+rid+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0];assert info['Config']['Labels']['lajur.qa.run']==rid;run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip();print('OWNED_AP119_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)
if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:assert not sys.argv[1:];host()
