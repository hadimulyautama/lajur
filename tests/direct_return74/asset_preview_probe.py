"""One fixture-only asset preview install and genuine-role proof.
Asset writes stay explicitly held in the canonical writer. No hosted access.
"""
from pathlib import Path
import argparse,hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';p=argparse.ArgumentParser();p.add_argument('mode',choices=['install','probe']);p.add_argument('--attempt',type=int,default=1);a=p.parse_args();assert 1<=a.attempt<=99
mfile=Q/'FIXTURE74-SOURCE73-asset1.json';m=json.loads(mfile.read_text());d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
def run(sql):return subprocess.run(d+['exec','-i','-u','postgres',m['container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=sql,text=True,capture_output=True,timeout=60)
snapshot="SELECT jsonb_build_object('tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'markers',(SELECT count(*)FROM lajur.migrasi_modul),'journal',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stops',(SELECT count(*)FROM lajur.audit_rencana_susut_kandidat WHERE aksi='hentikan'),'returns',(SELECT count(*)FROM lajur.dokumen_penyelesaian69 WHERE jenis='return'));"
def observe():
 x=run('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert x.returncode==0,x.stderr;return json.loads(x.stdout)
if a.mode=='install':
 assert m['status']=='ACTIVE_INACTIVE_ASSET74_READ_PROTOTYPE';o=Q/f'ASSET74-PREVIEW-INSTALL-v{a.attempt}.json';assert not o.exists()
 source=W/'backend/migrations/0074_purchase_return_assets.sql';plan=W/'backend/migrations/0074_purchase_return_asset_plan.sql';bridge=W/'backend/migrations/0074_purchase_return_asset_preview.sql';s=source.read_text();s=s[s.index('CREATE FUNCTION lajur._nilai_buku_retur_aset74'):].replace('CREATE FUNCTION lajur._nilai_buku_retur_aset74','CREATE OR REPLACE FUNCTION lajur._nilai_buku_retur_aset74',1)
 raw='BEGIN;SET LOCAL ROLE lajur_pilot_owner;\n'+s+'\n'+plan.read_text()+'\n'+bridge.read_text()+'\nCOMMIT;'
 r=dict(status='INTENT_ASSET_PREVIEW_ONLY',before=observe(),pins={x.name:hashlib.sha256(x.read_bytes()).hexdigest()for x in[source,plan,bridge]},source_sha256=hashlib.sha256(raw.encode()).hexdigest(),beta_touched=False,full_ci=False,release_approved=False);o.write_text(json.dumps(r,indent=2)+'\n');x=run(raw);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr);r.update(after=observe(),exit=x.returncode);r['business_unchanged']=r['before']==r['after'];r['status']='PASS_INACTIVE_ASSET_PREVIEW_INSTALLED_WRITER_HELD'if x.returncode==0 else'FAIL_STOP_RECONCILE_ASSET_PREVIEW_INSTALL';o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));assert r['business_unchanged']
 if x.returncode:print(x.stderr[:2000]);raise SystemExit(x.returncode)
 m['status']='ACTIVE_INACTIVE_ASSET74_PREVIEW_WRITER_HELD';m['preview_install_receipt']=str(o);mfile.write_text(json.dumps(m,indent=2)+'\n');raise SystemExit(0)
assert m['status']=='ACTIVE_INACTIVE_ASSET74_PREVIEW_WRITER_HELD';o=Q/f'ASSET74-PREVIEW-PROBE-v{a.attempt}.json';assert not o.exists()
child=r'''from pathlib import Path
import json,sys,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
a=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text())
def conn(role):return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=a['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3)
r=dict(status='RUNNING_GENUINE_ASSET_PREVIEW',previews=[],negative=[],posting_tested=False,api_browser_tested=False)
with conn('lajur_pilot_a')as c:
 who=c.execute("SELECT session_user,current_user,k.perusahaan_id::text,(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date::text,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())FROM lajur.konteks()k").fetchone();assert who[0]==who[1]=='lajur_pilot_a'and who[4]is True;t=who[2]
 def q(id=None,account=None):return dict(company_id=t,id=id,document_kind='return'if id else None,account_kind=account,selected=None,q='',page=1,per_page=20,as_of=None)
 credit=c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('choices',Jsonb(q(account='vendor_credit_account')))).fetchone()[0]['items'][0]['value']
 for id in ['39b5d42d-d82d-4aba-a111-5b9c23869788','6aff64c8-c7c2-4238-8c3c-ff3659f0134d','f362c744-f63c-42d2-8359-0c2a64c8d8d5','e80f0ad6-68d4-45a5-a179-52f653c65064']:
  source=c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('source',Jsonb(q(id)))).fetchone()[0]
  command=dict(company_id=t,request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,kind='return',action='create',source={k:source[k]for k in['kind','document_id','version_id','revision']},reason='',fingerprint=None,input=dict(kind='return',returned_on=who[3],vendor_credit_account=credit,gain_account='',credit_confirmed='sesuai_nilai_unit',reference='Bukti kredit unit sintetis',items=[dict(order_item_id=x['order_item_id'],quantity='1')for x in source['items']]))
  try:
   with c.transaction():value=c.execute('SELECT lajur.pratinjau_penyelesaian_pembelian69(%s)',(Jsonb(command),)).fetchone()[0]
   assert value['effect_kind']=='asset'and value['inventory_minor']is None
   assert int(value['total_minor'])==int(source['available_minor'])
   assert sum(int(j['debit_minor'])for j in value['journal'])==sum(int(j['credit_minor'])for j in value['journal'])
   assert all(int(i['credit_minor'])==int(i['value_minor'])+int(i['input_vat_minor'])for i in value['items'])
   r['previews'].append(dict(id=id,status='PASS',source=source,preview=value))
  except psycopg.Error as e:
   r['previews'].append(dict(id=id,status='HELD',sqlstate=e.sqlstate,message=e.diag.message_primary));continue
  for name,path,replacement in [('credit_confirmation','credit_confirmed',''),('fractional_unit',None,None)]:
   bad=json.loads(json.dumps(command))
   if path:bad['input'][path]=replacement
   else:bad['input']['items'][0]['quantity']='0.5'
   try:
    with c.transaction():c.execute('SELECT lajur.pratinjau_penyelesaian_pembelian69(%s)',(Jsonb(bad),))
    raise AssertionError('Malformed asset preview accepted')
   except psycopg.Error as e:assert e.sqlstate=='22023';r['negative'].append(dict(case=name,sqlstate=e.sqlstate))
  # One definite blocked write only, in a rollback transaction. No replays.
  if not r.get('writer_hold'):
   c.rollback();command['fingerprint']=value['fingerprint']
   try:
    c.execute('SELECT lajur.simpan_penyelesaian_pembelian69(%s)',(Jsonb(command),));raise AssertionError('Incomplete asset effect became writable')
   except psycopg.Error as e:
    assert e.sqlstate=='P0003'and 'masih menunggu integrasi'in e.diag.message_primary;r['writer_hold']=dict(sqlstate=e.sqlstate,message=e.diag.message_primary)
   finally:c.rollback()
 r['role']=who[0];r['tls']=True
r['status']='PASS_GENUINE_ASSET_PREVIEW_WITH_CANONICAL_WRITER_HELD'if len([x for x in r['previews']if x['status']=='PASS'])==4 else'FAIL_PREVIEW_HAS_HOLDS';print(json.dumps(r),flush=True);assert r['status'].startswith('PASS')
'''
before=observe();o.write_text(json.dumps(dict(status='INTENT_GENUINE_PREVIEW_PROBE',before=before),indent=2)+'\n');x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],text=True,capture_output=True,timeout=65);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr);r=json.loads(x.stdout)if x.returncode==0 else dict(status='FAIL_STOP_GENUINE_PREVIEW',exit=x.returncode,partial=json.loads(x.stdout)if x.stdout.strip()else None,error=x.stderr[-1800:]);r.update(before=before,after=observe(),full_ci=False,beta_touched=False);r['business_unchanged']=r['before']==r['after'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in['previews']}));assert r['business_unchanged'];raise SystemExit(x.returncode)
