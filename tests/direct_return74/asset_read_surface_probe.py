"""Genuine-role read-surface/ACL test. No write, role switch, or access change.
Private metadata/table access is expected to fail; never work around that denial.
"""
from pathlib import Path
import json,subprocess,argparse
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-asset1.json').read_text());assert json.loads((Q/'ASSET74-READ-SURFACE-COMMIT.json').read_text())['status']=='PASS_COMMITTED_FIXTURE_READ_SURFACE';parser=argparse.ArgumentParser();parser.add_argument('--attempt',type=int,default=1);args=parser.parse_args();o=Q/('ASSET74-READ-SURFACE-GENUINE.json'if args.attempt==1 else f'ASSET74-READ-SURFACE-GENUINE-v{args.attempt}.json');assert not o.exists();d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''from pathlib import Path
import json,sys
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
a=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text());r=dict(status='RUNNING_GENUINE_ASSET_READ_SURFACE',roles=[],samples={},full_ci=False,beta_touched=False,membership_revocation_tested=False)
for role in['lajur_pilot_a','lajur_pilot_b']:
 with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=a['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem')as c:
  c.execute('SET TRANSACTION READ ONLY');who=c.execute('SELECT session_user,current_user,k.perusahaan_id::text,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())FROM lajur.konteks()k').fetchone();assert who[0]==who[1]==role and who[3]is True;t=who[2]
  def q(id=None,kind=None,account=None,page=1):return dict(company_id=t,id=id,document_kind=kind,account_kind=account,selected=None,q='',page=page,per_page=20,as_of=None)
  def read(kind,p):return c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',(kind,Jsonb(p))).fetchone()[0]
  view=c.execute('SELECT perusahaan_id::text,aset_id::text,biaya_perolehan,akumulasi_dilepas,nilai_buku_dilepas FROM lajur.retur_aset_efektif74 ORDER BY aset_id').fetchall();assert all(x[0]==t for x in view)
  if role=='lajur_pilot_a':assert len(view)==2 and all(x[4]==x[2]-x[3]for x in view)
  else:assert view==[]
  gains=read('choices',q(account='asset_gain_account'));eligible=c.execute("SELECT count(*)FROM lajur.rekening r WHERE r.perusahaan_id=%s AND r.aktif AND r.kategori='pendapatan'AND r.saldo_normal='kredit'AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE(ch.perusahaan_id,ch.induk_kode)=(r.perusahaan_id,r.kode)AND ch.aktif)",(t,)).fetchone()[0]
  if eligible==0:assert gains['items']==[]
  for choice in gains['items']:
   assert c.execute("SELECT count(*)FROM lajur.rekening WHERE perusahaan_id=%s AND kode=%s AND kategori='pendapatan'AND saldo_normal='kredit'AND aktif",(t,choice['value'])).fetchone()[0]==1
  rows=[];page=1
  while True:
   sources=read('sources',q(kind='return',page=page));assert len(sources['items'])<=20;rows+=sources['items']
   if not sources['pagination']['more']:break
   page+=1;assert page<=10
  assert len(rows)==len({x['document_id']for x in rows})
  if role=='lajur_pilot_a':
   asset_rows=[x for x in rows if x['kind']=='asset_invoice'];assert len(asset_rows)==14
   src=read('source',q('6aff64c8-c7c2-4238-8c3c-ff3659f0134d','return'));assert src['warehouse']is None and src['received_on']is None and all(x['asset']['asset_id']for x in src['items'])
   mixed=read('source',q('f362c744-f63c-42d2-8359-0c2a64c8d8d5','return'));assert any(x['tax']and x['tax']['treatment']=='aset'for x in mixed['items']);r['samples'].update(source_with_asset_identity=src,mixed_tax_source=mixed)
  else:
   try:
    with c.transaction():read('source',q('6aff64c8-c7c2-4238-8c3c-ff3659f0134d','return'))
    raise AssertionError('Foreign source exposed')
   except psycopg.Error as e:assert e.sqlstate=='P0002'
  denials=[]
  for label,sql,args in [('unit_table','SELECT count(*)FROM lajur.item_retur_aset74',()),('helper','SELECT lajur._aset_diretur74(%s,%s)',(t,'f84dc3a8-d6e7-46e2-0b40-c9ac7b9341ca'))]:
   try:
    with c.transaction():c.execute(sql,args)
    raise AssertionError('Private surface exposed')
   except psycopg.errors.InsufficientPrivilege:denials.append(label)
  r['roles'].append(dict(role=role,company=t,tls=True,view_rows=len(view),eligible_income_accounts=eligible,gain_choices=len(gains['items']),source_pages=page,sources=len(rows),private_denials=denials))
r['status']='PASS_GENUINE_ASSET_READ_SURFACE_TWO_TENANTS';print(json.dumps(r,default=str))
''';x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],text=True,capture_output=True,timeout=80);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
if x.returncode:r=dict(status='FAIL_GENUINE_ASSET_READ_SURFACE',exit=x.returncode,error=x.stderr[-2200:]);o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));raise SystemExit(x.returncode)
r=json.loads(x.stdout);o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k!='samples'}))
