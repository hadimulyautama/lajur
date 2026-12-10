"""Fixture-only read-source extension; no financial posting or release approval.
The same owned baseline73 fixture is extended once; retries require reconciliation.
"""
from pathlib import Path
import argparse,hashlib,json,subprocess,sys
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74'
p=argparse.ArgumentParser();p.add_argument('mode',choices=['install','probe']);p.add_argument('--attempt',type=int,default=1);args=p.parse_args();assert 1<=args.attempt<=99
mfile=Q/'FIXTURE74-SOURCE73-asset1.json';m=json.loads(mfile.read_text());d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0]
assert meta['Config']['Labels']=={'lajur.fixture':'synthetic','lajur.operation':m['operation'],'lajur.owner':'root'}and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
def sql(s):
 x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=s,text=True,capture_output=True,timeout=120)
 if x.returncode:raise RuntimeError(x.stderr[-2200:])
 return x.stdout
snapshot="SELECT jsonb_build_object('journal',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'markers',(SELECT count(*)FROM lajur.migrasi_modul));"
if args.mode=='install':
 o=Q/('ASSET74-READ-INSTALL.json'if args.attempt==1 else f'ASSET74-READ-INSTALL-v{args.attempt}.json');assert not o.exists(),'Reconcile prior intent; never install twice';assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74'
 before=json.loads(sql('BEGIN READ ONLY;'+snapshot+'ROLLBACK;'))
 sys.path.insert(0,str(W/'rebuild/tools'));from financial74_bundle import fixture_migration
 core=fixture_migration();tail="COMMIT;\n\\echo LAJUR_SYNTHETIC_CANDIDATE74_COMMITTED\n";assert core.endswith(tail)
 fragments=[W/'backend/migrations'/n for n in ['0074_purchase_return_assets.sql','0074_purchase_return_asset_read.sql']]
 raw=core[:-len(tail)]+''.join(p.read_text()+'\n'for p in fragments)+"COMMIT;\n"
 r=dict(status='INTENT_ASSET_READ_ONLY_PROTOTYPE_INSTALL',operation=m['operation'],before=before,source_sha256=hashlib.sha256(raw.encode()).hexdigest(),fragments={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in fragments},financial_writes=False,beta_touched=False,full_ci=False,release_approved=False)
 o.write_text(json.dumps(r,indent=2)+'\n')
 x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=raw,text=True,capture_output=True,timeout=120)
 o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
 r.update(exit=x.returncode,after=json.loads(sql('BEGIN READ ONLY;'+snapshot+'ROLLBACK;')));r['journal_unchanged']=before['journal']==r['after']['journal']
 r['status']='PASS_INACTIVE_ASSET_READ_EXTENSION_INSTALLED'if x.returncode==0 and r['journal_unchanged']else'FAIL_STOP_RECONCILE_ASSET_READ_INSTALL'
 o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
 if x.returncode:print(x.stderr[-2400:]);raise SystemExit(x.returncode)
 assert r['journal_unchanged'];m.update(status='ACTIVE_INACTIVE_ASSET74_READ_PROTOTYPE',install_receipt=str(o));mfile.write_text(json.dumps(m,indent=2)+'\n');raise SystemExit(0)
assert m['status']=='ACTIVE_INACTIVE_ASSET74_READ_PROTOTYPE'
o=Q/f'ASSET74-READ-PROBE-v{args.attempt}.json';assert not o.exists(),'Read prior result first'
# IDs are inventory from the owned synthetic fixture only; each source is then
# requested through the existing public facade with genuine, TLS-authenticated roles.
ids=json.loads(sql("SELECT coalesce(jsonb_agg(jsonb_build_object('company',r.perusahaan_id,'id',r.id)),'[]')FROM lajur.tagihan_pembelian65 r WHERE r.jenis='aset';"))
child=r'''import json,sys
from pathlib import Path
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
ids=json.loads(sys.argv[1]);auth=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text())
def conn(role):return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3)
def query(t,id):return dict(company_id=t,id=id,document_kind='return',account_kind=None,selected=None,q='',page=1,per_page=20,as_of=None)
r=dict(status='RUNNING_GENUINE_ASSET_READ_ONLY_PROBE',sources=[],roles=[],posting_tested=False,api_browser_tested=False)
for role in ['lajur_pilot_a','lajur_pilot_b']:
 with conn(role)as c:
  c.execute('SET TRANSACTION READ ONLY');who=c.execute('SELECT session_user,current_user,k.perusahaan_id::text,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())FROM lajur.konteks()k').fetchone();assert who[0]==who[1]==role and who[3]is True
  t=who[2];r['roles'].append(dict(role=role,company=t,tls=True))
  for row in ids:
   try:
    with c.transaction():v=c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('source',Jsonb(query(t,row['id'])))).fetchone()[0]
    assert row['company']==t,'Cross-tenant source exposed'
    assert v['kind']=='asset_invoice'and v['document_id']==row['id']and v['warehouse']is None and v['received_on']is None
    assert v['items']and len({i['order_item_id']for i in v['items']})==len(v['items'])
    assert all(i['quantity']=='1'and i['remaining']=='1'for i in v['items'])
    total=sum(int(i['tax']['gross_minor'])if i['tax']else int(i['value_minor'])for i in v['items']);assert int(v['available_minor'])==total and v['can_create']is True
    r['sources'].append(dict(role=role,id=row['id'],status='PASS',units=len(v['items']),available=v['available_minor'],tax_treatments=[i['tax']['treatment']if i['tax']else'none'for i in v['items']]))
   except psycopg.Error as e:
    status='PASS_TENANT_DENIED'if row['company']!=t and e.sqlstate in['P0002','P0003']else'HELD'
    r['sources'].append(dict(role=role,id=row['id'],status=status,sqlstate=e.sqlstate,message=e.diag.message_primary))
  try:
   with c.transaction():c.execute('SELECT lajur._sumber_retur_aset74(%s,%s)',(t,Jsonb({})))
   raise AssertionError('Private helper exposed')
  except psycopg.errors.InsufficientPrivilege:r['roles'][-1]['private_helper_denied']=True
r['status']='PASS_GENUINE_ASSET_SOURCE_READS_WITH_EXPLICIT_HOLDS'if any(x['status']=='PASS'for x in r['sources'])else'FAIL_NO_POSITIVE_SOURCE'
print(json.dumps(r),flush=True)
assert any(x['status']=='PASS'for x in r['sources']),'No positive source proof'
assert not any(x['status']=='PASS'and x['role']=='lajur_pilot_b'for x in r['sources'])
r['status']='PASS_GENUINE_ASSET_SOURCE_READS_WITH_EXPLICIT_HOLDS'
'''
before=json.loads(sql('BEGIN READ ONLY;'+snapshot+'ROLLBACK;'));o.write_text(json.dumps(dict(status='INTENT_READ_ONLY_PROBE',before=before),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child,json.dumps(ids)],text=True,capture_output=True,timeout=100)
(Q/f'ASSET74-READ-PROBE-v{args.attempt}.stdout.log').write_text(x.stdout);(Q/f'ASSET74-READ-PROBE-v{args.attempt}.stderr.log').write_text(x.stderr)
after=json.loads(sql('BEGIN READ ONLY;'+snapshot+'ROLLBACK;'));r=json.loads(x.stdout)if x.returncode==0 else dict(status='FAIL_STOP_READ_ONLY_PROBE',exit=x.returncode,partial=json.loads(x.stdout)if x.stdout.strip()else None,stderr_tail=x.stderr[-1800:]);r.update(before=before,after=after,unchanged=before==after,full_ci=False,beta_touched=False);o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));assert before==after
raise SystemExit(x.returncode)
