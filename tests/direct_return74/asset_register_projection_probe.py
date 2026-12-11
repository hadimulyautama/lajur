"""Genuine-role bounded SQL + projection component proof, read-only.
Not formal gate, HTTP, browser or final installer evidence.
"""
from pathlib import Path
import argparse,ast,hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';parser=argparse.ArgumentParser();parser.add_argument('--attempt',type=int,default=1);args=parser.parse_args();assert 1<=args.attempt<=9;o=Q/('ASSET74-REGISTER-PROJECTION-GENUINE.json'if args.attempt==1 else f'ASSET74-REGISTER-PROJECTION-GENUINE-v{args.attempt}.json');assert not o.exists()
m=json.loads((Q/'FIXTURE74-SOURCE73-asset1.json').read_text());assert m['status']=='ACTIVE_INACTIVE_ASSET74_EFFECT_SQL_QA_ONLY';d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
p=W/'rebuild/app/aset_register.py';source=p.read_text();names={'_journal_matches','_RECOGNITION_VALID','_ENTRY_VALID','_MIRROR_VALID','BOOK_SUMMARY_SQL','RETURN_SUMMARY_SQL','_returned_book_values','_listing_filter','status'};nodes=[]
for n in ast.parse(source).body:
 if isinstance(n,ast.FunctionDef)and n.name in names or isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id in names for t in n.targets):nodes.append(ast.get_source_segment(source,n))
component='\n\n'.join(nodes)
child=r'''from pathlib import Path
import json,sys
sys.path.insert(0,'/tmp/qa-deps');import psycopg
ns={};exec(sys.argv[1],ns);auth=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text());r=dict(status='RUNNING_GENUINE_REGISTER_COMPONENT',roles=[],full_ci=False,beta_touched=False,formal_gate_tested=False,http_browser_tested=False)
for role in ['lajur_pilot_a','lajur_pilot_b']:
 with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem')as c:
  c.execute('SET TRANSACTION READ ONLY');who=c.execute('SELECT session_user,current_user,k.perusahaan_id::text,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())FROM lajur.konteks()k').fetchone();assert who[0]==who[1]==role and who[3]is True
  before=c.execute("SELECT count(*),md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x").fetchone()
  ids=[x[0]for x in c.execute('SELECT id FROM lajur.aset_register ORDER BY CASE WHEN EXISTS(SELECT FROM lajur.retur_aset_efektif74 v WHERE v.aset_id=lajur.aset_register.id)THEN 0 ELSE 1 END,id LIMIT 20')];items=[]
  if ids:
   for ident,acq,count,cost,accum,valid in c.execute(ns['BOOK_SUMMARY_SQL'],(ids,ids,ids)):
    clean=count==1 and valid is True and 0<=accum<=cost
    items.append(dict(id=ident,acquisition_id=acq,recognized_amount=cost,depreciated_amount=accum,book_verified=clean,book_value=cost-accum if clean else None,disposed_return=None))
   originals={x['id']:dict(x)for x in items};ns['_returned_book_values'](c,items)
  else:originals={}
  returned=[x for x in items if x.get('disposed_return')];viewids={x[0]for x in c.execute('SELECT aset_id FROM lajur.retur_aset_efektif74')}
  assert {x['id']for x in returned}==viewids.intersection(ids)
  for item in returned:
   old=originals[item['id']];assert item['book_verified']is True and item['book_value']==0 and item['recognized_amount']==old['recognized_amount']and item['depreciated_amount']==old['depreciated_amount'];assert old['book_value']==item['disposed_return']['carrying']
  statuses={}
  for status in ['semua','siap','diretur']:
   where,args=ns['_listing_filter']('',status,True);found={x[0]for x in c.execute('SELECT id FROM lajur.aset_register'+where,args)};statuses[status]=len(found)
   if status=='siap':assert found.isdisjoint(viewids)
   if status=='diretur':assert found==viewids
  after=c.execute("SELECT count(*),md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x").fetchone();assert before==after
  if role=='lajur_pilot_a':assert len(returned)==2
  else:assert returned==[]and viewids==set()
  r['roles'].append(dict(role=role,company=who[2],tls=True,selected_ids=len(ids),returned_in_window=len(returned),filters=statuses,journal_rows=before[0],journal_unchanged=True))
r['status']='PASS_GENUINE_REGISTER_SQL_AND_PROJECTION_TWO_TENANTS';print(json.dumps(r))
'''
r=dict(status='INTENT_READ_ONLY_REGISTER_PROJECTION',source_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),operation=m['operation']);o.write_text(json.dumps(r,indent=2)+'\n');x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child,component],capture_output=True,text=True,timeout=60);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
if x.returncode:r.update(status='FAIL_STOP_REGISTER_PROJECTION',exit=x.returncode,error=x.stderr[-2200:])
else:r.update(json.loads(x.stdout))
o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));raise SystemExit(x.returncode)
