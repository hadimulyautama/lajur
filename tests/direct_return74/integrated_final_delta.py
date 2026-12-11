"""Owned installed31 -> final32 delta rehearsal; no business or permission writes.
Read receipts before retry. Full73 installation is a separate final release gate.
"""
from pathlib import Path
import sys,json,hashlib,subprocess,argparse
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';sys.path[:0]=[str(W/'rebuild/tools'),str(W/'rebuild')]
import financial74_source as source
from app import financial_startup74 as gate,payment_correction_startup73 as prior
from migrasi_indeks_buku_besar import BASE_CATALOG
pa=argparse.ArgumentParser();pa.add_argument('mode',choices=['probe','seal-probe','apply']);args=pa.parse_args()
m=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION'
old_module='3e51b41a26c652db0e6ebb906d1d6e1eab29841a7dfbff2dc92e2110ebdfd30a'
old_guard=(Q/'ASSET74-GUARD-AMBIGUOUS-ALIAS-BEFORE.sql').read_text();new_guard=(W/'backend/migrations/0074_purchase_return_asset_guards.sql').read_text()
assert hashlib.sha256(old_guard.encode()).hexdigest()=='c1afe3ef446f20cd44f5d84ee15e9c950f48ad875610f087d454b4c387fb9e3a'
a,old_rows,tail=old_guard.split('$payload_return74$');new_rows=json.loads(new_guard.split('$payload_return74$')[1]);old_rows=json.loads(old_rows);changed=[]
for old,new in zip(old_rows,new_rows):
 assert old['signature']==new['signature']
 if old!=new:
  assert old['signature'].startswith('lajur.simpan_nonstok_kandidat(')
  assert old['old']==new['old'] and old['semantic_attributes']==new['semantic_attributes']
  expected=old['new'].replace('event_nonstok_kandidat src WHERE(src.perusahaan_id,src.perolehan_id,src.id,src.jenis)','event_nonstok_kandidat return_source74 WHERE(return_source74.perusahaan_id,return_source74.perolehan_id,return_source74.id,return_source74.jenis)')
  assert new['new']==expected
  row=dict(new,old=old['new'],old_sha256=hashlib.sha256(old['new'].encode()).hexdigest());changed.append(row)
assert len(changed)==1
alias=a+'$payload_return74$'+json.dumps(changed,ensure_ascii=False)+'$payload_return74$'+tail.split('DO $view_asset74$')[0]
dp=(W/'backend/migrations/0074_dp_budget_bridge.sql').read_text();assert hashlib.sha256(dp.encode()).hexdigest()=='c59a0859f41e2cdb582b8548f44bfb93542379dc6936aee6228bf18658d0492c'
delta=alias+'\n'+dp;_,input_sha,_,rows=source.probe_source();assert len(source.FRAGMENTS)==32
registry='';module=input_sha
if args.mode!='probe':
 receipt=json.loads(source.PIN_PATH.read_text());assert receipt['source_input_sha256']==input_sha
 raw,pair,_,rows=source.assembled(purpose='fixture');module=pair[1]
 registry=source.registry(rows,receipt['pins']).replace('CREATE FUNCTION lajur.registri_inti_keuangan74()', 'CREATE OR REPLACE FUNCTION lajur.registri_inti_keuangan74()')
 # This delta must not touch privileges; registry body is unchanged, only fixed map.
 registry=registry[:registry.index('REVOKE ALL')]+registry[registry.index('CREATE OR REPLACE FUNCTION lajur.registri_koreksi_pembayaran73()'):]
 assert 'GRANT 'not in registry and 'REVOKE 'not in registry
 if args.mode=='apply':assert gate.MIGRATION_SHA==module
out=Q/('INTEGRATED74-FINAL-'+args.mode.upper()+'.json');assert not out.exists(),'Read previous outcome before retry'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0]
assert meta['Config']['Labels']=={'lajur.fixture':'synthetic','lajur.operation':m['operation'],'lajur.owner':'root'} and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
child=r"""from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
p=json.load(sys.stdin);out=Path('/var/lib/postgresql/return74-bootstrap/final74-'+p['mode']+'.json');assert not out.exists()
r=dict(status='INTENT_DELTA_'+p['mode'],source_input_sha256=p['input_sha'],module_sha256=p['module'],operation=p['operation'],delta_sha256=hashlib.sha256(p['delta'].encode()).hexdigest(),full_ci=False,beta_touched=False,release_approved=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
def facts(c):
 tables={}
 for(name,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  if name=='migrasi_modul':continue
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall()
  tables[name]=dict(count=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
 return dict(tables=tables,sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall())
def observe(c):return[c.execute(q,a).fetchone()[0]for q,a,e in p['checks']]
save()
try:
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)as c:
  assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,)
  assert c.execute("SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0074_inti_keuangan_retur_ppn'").fetchone()==(p['old_module'],)
  before=facts(c);old=observe(c);old_funcs=c.execute("SELECT md5(jsonb_agg(to_jsonb(x)ORDER BY x.oid)::text)FROM pg_proc x WHERE pronamespace='lajur'::regnamespace").fetchone()[0]
  with c.transaction(force_rollback=p['mode']!='apply'):
   c.execute("SET LOCAL statement_timeout='20s'");c.execute(p['delta'])
   if p['registry']:c.execute(p['registry'])
   c.execute('SET LOCAL ROLE lajur_pilot_owner');assert c.execute("UPDATE lajur.migrasi_modul SET sha256=%s WHERE versi='0074_inti_keuangan_retur_ppn'AND sha256=%s",(p['module'],p['old_module'])).rowcount==1
   c.execute('SET LOCAL ROLE postgres');assert facts(c)==before
   r['after_checks']=observe(c);r['catalogue']=c.execute(p['catalogue']).fetchone()[0];r['core']=c.execute(p['core']).fetchone()[0]
   r['pins']=dict(c.execute('SELECT x,lajur._pin_sumber_lot72(x)FROM unnest(%s::text[])x',(p['modules'],)).fetchall());r['pins']['_shared']=c.execute('SELECT lajur._pin_bersama_lot72()').fetchone()[0]
   if p['mode']=='apply':
    assert r['catalogue']==p['expected_catalogue']and r['core']==p['expected_core']
    assert r['after_checks']==p['expected_checks'] and r['pins']==p['expected_pins']
  assert facts(c)==before
  if p['mode']!='apply':
   assert observe(c)==old
   assert c.execute("SELECT md5(jsonb_agg(to_jsonb(x)ORDER BY x.oid)::text)FROM pg_proc x WHERE pronamespace='lajur'::regnamespace").fetchone()[0]==old_funcs
   assert c.execute("SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0074_inti_keuangan_retur_ppn'").fetchone()==(p['old_module'],)
  r.update(status='PASS_OWNED_FINAL_DELTA_'+p['mode'].upper(),all_business_rows_sequences_exact=True,rollback_functions_marker_exact=p['mode']!='apply',checks=[dict(query_sha256=hashlib.sha256(q.encode()).hexdigest(),before=e,after=r['after_checks'][i])for i,(q,a,e)in enumerate(p['checks'])]);save();print(json.dumps({k:v for k,v in r.items()if k not in ['after_checks','checks']}))
except BaseException as e:r.update(status='FAIL_STOP_RECONCILE_FINAL_DELTA',error_type=type(e).__name__,error=str(e));save();raise
"""
checks=list(prior.catalogue_checks());payload=dict(mode=args.mode,input_sha=input_sha,module=module,old_module=old_module,operation=m['operation'],delta=delta,registry=registry,checks=checks,catalogue=gate.CATALOG,core=BASE_CATALOG,modules=source.MODULES)
if args.mode=='apply':
 sealed=json.loads((Q/'INTEGRATED74-FINAL-SEAL-PROBE.json').read_text());assert sealed['status']=='PASS_OWNED_FINAL_DELTA_SEAL-PROBE'and sealed['module_sha256']==module
 payload.update(expected_catalogue=gate.EXPECTED,expected_core=gate.CORE_AFTER,expected_checks=sealed['after_checks'],expected_pins=sealed['pins'])
out.write_text(json.dumps(dict(status='INTENT_FINAL_DELTA',mode=args.mode,operation=m['operation']),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(payload),text=True,capture_output=True,timeout=115);out.with_suffix('.stdout.log').write_text(x.stdout);out.with_suffix('.stderr.log').write_text(x.stderr)
z=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/final74-'+args.mode+'.json'],text=True,capture_output=True,timeout=10);r=json.loads(z.stdout)if z.returncode==0 else dict(status='STOP_READBACK_REQUIRED',error=x.stderr[-1500:]);out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['after_checks','checks']}));raise SystemExit(x.returncode)
