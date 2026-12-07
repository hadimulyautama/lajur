"""Source59->draft metadata proof on a clean golden physical clone only.
No existing pin/registry/number is edited. Do not repeat after an intent exists.
"""
import sys,json,hashlib,re
from pathlib import Path
from collections import Counter
from types import SimpleNamespace
sys.path[:0]=['/candidate/rebuild','/candidate/rebuild/tools','/candidate/rebuild/qa/penjualan47']
import psycopg
import recovery56_check as rec
from app import pembelian_ppn60_startup as old,penjualan47_startup as sales
from migrasi_indeks_buku_besar import BASE_CATALOG,EXPECTED_BASE,INDEX_READY
OUT=Path('/tmp/kasbank60/lifecycle-proof61')
TABLES=('kas_bank_revisi','kas_bank_baris_bank','kas_bank_cocok','kas_bank_peristiwa','kas_bank_alokasi','kas_bank_permintaan','kas_bank_nomor','kas_bank_bukti_peristiwa')
FUNCTIONS=('kas_bank_jaga_induk7','_kas_bank_periode7','_kas_bank_mulai7','_kas_bank_selesai7','kas_bank_manual7','kas_bank_cocok7','kas_bank_batal7','registri_rekonsiliasi_bank61','_kas_bank_nomor7','_kas_bank_tulis_bukti7','kas_bank_bukti_ubah7')
INDEXES=('kas_bank_revisi_pkey','kas_bank_baris_bank_pkey','kas_bank_baris_bank_perusahaan_id_akun_id_key','kas_bank_baris_akun','kas_bank_cocok_pkey','kas_bank_cocok_perusahaan_id_akun_id_key','kas_bank_peristiwa_pkey','kas_bank_alokasi_pkey','kas_bank_alokasi_bank','kas_bank_alokasi_jurnal','kas_bank_permintaan_pkey','kas_bank_nomor_pkey','kas_bank_bukti_peristiwa_pkey','kas_bank_bukti_peristiwa_perusahaan_id_pengganti_id_key','kas_bank_baris_bank_perusahaan_id_nomor_key','kas_bank_cocok_perusahaan_id_nomor_key')
QUERY_MODULE=re.sub(r"c.relname IN\([^)]*\)","c.relname IN("+','.join("'"+x+"'"for x in TABLES)+")",old.CATALOG,count=1)
QUERY_MODULE=re.sub(r"p.proname IN\([^)]*\)","p.proname IN("+','.join("'"+x+"'"for x in FUNCTIONS)+")",QUERY_MODULE,count=1)
FK_QUERY="""SELECT child.relname,k.conname,
 ARRAY(SELECT a.attname FROM unnest(k.conkey)WITH ORDINALITY x(num,ord)JOIN pg_attribute a ON(a.attrelid,a.attnum)=(k.conrelid,x.num)ORDER BY x.ord),
 parent.relname,ARRAY(SELECT a.attname FROM unnest(k.confkey)WITH ORDINALITY x(num,ord)JOIN pg_attribute a ON(a.attrelid,a.attnum)=(k.confrelid,x.num)ORDER BY x.ord),
 k.confupdtype,k.confdeltype,k.confmatchtype,k.condeferrable,k.condeferred,k.convalidated,k.conenforced
 FROM pg_constraint k JOIN pg_class child ON child.oid=k.conrelid JOIN pg_namespace n ON n.oid=child.relnamespace
 JOIN pg_class parent ON parent.oid=k.confrelid WHERE n.nspname='lajur'AND k.contype='f'AND child.relname=ANY(%s)ORDER BY child.relname,k.conname"""
EXPECTED_FKS={
 ('kas_bank_revisi',('perusahaan_id',),'perusahaan',('id',)),('kas_bank_revisi',('perusahaan_id','akun'),'rekening',('perusahaan_id','kode')),
 ('kas_bank_baris_bank',('perusahaan_id',),'perusahaan',('id',)),('kas_bank_baris_bank',('pengguna_id',),'pengguna',('id',)),('kas_bank_baris_bank',('perusahaan_id','akun'),'rekening',('perusahaan_id','kode')),
 ('kas_bank_cocok',('perusahaan_id','akun'),'rekening',('perusahaan_id','kode')),
 ('kas_bank_peristiwa',('pengguna_id',),'pengguna',('id',)),('kas_bank_peristiwa',('perusahaan_id','cocok_id'),'kas_bank_cocok',('perusahaan_id','id')),
 ('kas_bank_alokasi',('perusahaan_id','akun','cocok_id'),'kas_bank_cocok',('perusahaan_id','akun','id')),('kas_bank_alokasi',('perusahaan_id','akun','baris_bank_id'),'kas_bank_baris_bank',('perusahaan_id','akun','id')),
 ('kas_bank_alokasi',('jurnal_id','perusahaan_id'),'jurnal',('id','perusahaan_id')),('kas_bank_alokasi',('jurnal_id','urutan'),'baris_jurnal',('jurnal_id','urutan')),
 ('kas_bank_nomor',('perusahaan_id',),'perusahaan',('id',)),('kas_bank_bukti_peristiwa',('pengguna_id',),'pengguna',('id',)),('kas_bank_bukti_peristiwa',('perusahaan_id','akun','asal_id'),'kas_bank_baris_bank',('perusahaan_id','akun','id')),('kas_bank_bukti_peristiwa',('perusahaan_id','akun','pengganti_id'),'kas_bank_baris_bank',('perusahaan_id','akun','id')),
 ('kas_bank_permintaan',('pengguna_id',),'pengguna',('id',)),('kas_bank_permintaan',('perusahaan_id','akun'),'rekening',('perusahaan_id','kode'))}
QUERIES=dict(columns=rec.COLUMNS,constraints=rec.CONSTRAINTS,triggers=rec.TRIGGERS,policies=rec.POLICIES,indexes=rec.INDEXES,relations=rec.RELATIONS,functions=rec.FUNCTIONS)
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,default=str,separators=(',',':')).encode()).hexdigest()
def metadata(c):
 # Treat logical rows as an exact multiset: legacy SQL tie-order is not stable across restore.
 return {k:sorted(c.execute(q).fetchall(),key=lambda x:json.dumps(x,sort_keys=True,default=str,separators=(',',':')))for k,q in QUERIES.items()}
def snap(c,count):return rec.capture(c,SimpleNamespace(CATALOG=old.CATALOG,MIGRATION_PINS=sales.MIGRATION_PINS),expected_table_count=count)
def setup(c):c.execute('SET LOCAL TIME ZONE UTC');c.execute("SET LOCAL DateStyle TO 'ISO, MDY'");c.execute("SET LOCAL jit=off")
def main(*,port=5432,output=None):
 out=output or OUT
 out.mkdir(exist_ok=True)
 if (out/'readiness-intent.json').exists()and '--verify-installed'not in sys.argv:raise RuntimeError('Intent exists; inspect destination before continuation')
 raw=Path('/candidate/rebuild/migrations/0061_rekonsiliasi_bank_manual.sql').read_text();sha=hashlib.sha256(raw.encode()).hexdigest();assert sha=='bae445211c261105015615ede952592bbf7348a3522bb4080f3aef661fbe3a53'
 if '--verify-installed' in sys.argv:
  intent=json.loads((out/'readiness-intent.json').read_text());assert intent['sql_sha256']==sha
  before=json.loads((out/'readiness-before.private.json').read_text());bm=json.loads((out/'readiness-before-metadata.private.json').read_text())
 else:
  with psycopg.connect(host='/var/run/postgresql',port=port,dbname='postgres',user='postgres')as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ');setup(c)
   assert c.execute("SELECT current_setting('server_version_num'),datcollate,datctype FROM pg_database WHERE datname=current_database()").fetchone()==('180007','en_US.utf8','en_US.utf8')
   for q,p,e in old.catalogue_checks():assert c.execute(q,p).fetchone()==(e,)
   assert c.execute(BASE_CATALOG).fetchone()==(EXPECTED_BASE,)
   # capture requires read-only; separate quiescent reader before DDL.
  with psycopg.connect(host='/var/run/postgresql',port=port,dbname='postgres',user='postgres')as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');setup(c);before=snap(c,142);bm=metadata(c)
  (out/'readiness-before.private.json').write_text(json.dumps(before,default=str));(out/'readiness-before-metadata.private.json').write_text(json.dumps(bm,default=str))
  with psycopg.connect(host='/var/run/postgresql',port=port,dbname='postgres',user='postgres')as c:
   c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(raw,prepare=False)
   c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',('0061_rekonsiliasi_bank_manual',sha));c.execute('SET CONSTRAINTS ALL IMMEDIATE');c.rollback()
  with psycopg.connect(host='/var/run/postgresql',port=port,dbname='postgres',user='postgres')as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');setup(c)
   assert snap(c,142)==before and metadata(c)==bm,'rollback restores all pre-migration facts and metadata'
  (out/'readiness-intent.json').write_text(json.dumps(dict(sql_sha256=sha,scope='clean golden5434 only',state='APPLY_INTENT')))
  with psycopg.connect(host='/var/run/postgresql',port=port,dbname='postgres',user='postgres')as c:
   c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(raw,prepare=False);c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',('0061_rekonsiliasi_bank_manual',sha));c.execute('SET CONSTRAINTS ALL IMMEDIATE')
 with psycopg.connect(host='/var/run/postgresql',port=port,dbname='postgres',user='postgres')as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');setup(c);after=snap(c,150);am=metadata(c);fks=c.execute(FK_QUERY,(list(TABLES),)).fetchall()
  assert set((x[0],tuple(x[2]),x[3],tuple(x[4]))for x in fks)==EXPECTED_FKS and len(fks)==18
  assert all(x[5:]==('a','a','s',False,False,True,True)for x in fks)
  for k,v in before['tables'].items():
   if k!='migrasi_modul':assert json.loads(json.dumps(after['tables'][k],default=str))==json.loads(json.dumps(v,default=str)),k
  assert c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi').fetchall()==sorted([tuple(r)for r in json.loads(Path('/tmp/kasbank60/baseline60-result.json').read_text())['registry']]+[("0061_rekonsiliasi_bank_manual",sha)]), 'only approved registry append'
  for k in ('sequences','global_roles','ledger','journal_balances','cost_pools'):assert json.loads(json.dumps(after[k],default=str))==json.loads(json.dumps(before[k],default=str)),k
  added={};removed={}
  for label in QUERIES:
   oldset=Counter(json.dumps(x,default=str)for x in bm[label]);newset=Counter(json.dumps(x,default=str)for x in am[label]);removed[label]=list((oldset-newset).elements());assert not removed[label],label
   added[label]=[json.loads(x)for x in(newset-oldset).elements()]
  for label in ('columns','constraints','policies','indexes','relations'):
   assert all(x[0]in set(TABLES)|set(INDEXES)for x in added[label]),label
  assert {x[0]for x in added['functions']}==set(FUNCTIONS)and len(added['functions'])==11
  body_pattern=r'CREATE FUNCTION lajur\.(\w+)\([\s\S]*?AS \$\$(.*?)\$\$;'
  bodies=dict(re.findall(body_pattern,raw,re.S));assert set(bodies)==set(FUNCTIONS)
  for name,body in bodies.items():assert c.execute("SELECT prosrc FROM pg_proc WHERE oid=(SELECT p.oid FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname=%s)",(name,)).fetchone()==(body,)
  incoming={(x[3],x[1])for x in fks if x[3]not in TABLES};assert len(incoming)==13
  parent=[x for x in added['triggers']if x[0]not in TABLES];guard=[x for x in parent if x[1]=='kas_bank_jaga_induk7'];ri=[x for x in parent if x not in guard]
  assert len(guard)==1 and guard[0][0:6]==['rekening','kas_bank_jaga_induk7','lajur.kas_bank_jaga_induk7()',23,'O',False]
  assert len(ri)==26 and {(x[0],x[10])for x in ri}==incoming
  for fk in incoming:
   rows=[x for x in ri if(x[0],x[10])==fk];assert {x[3]for x in rows}=={9,17}and len(rows)==2
   assert all(x[1]is None and x[2]in('pg_catalog.RI_FKey_noaction_del()','pg_catalog.RI_FKey_noaction_upd()')and x[4:10]==['O',True,False,False,'','']and x[11]is None for x in rows)
  checks=[dict(query_sha256=hashlib.sha256(q.encode()).hexdigest(),prior=e,after=c.execute(q,p).fetchone()[0])for q,p,e in old.catalogue_checks()];changed=[x for x in checks if x['prior']!=x['after']];assert len(changed)==1 and changed[0]['query_sha256']=='8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f'
  assert c.execute(INDEX_READY).fetchone()==(True,)
  contract=dict(status='CANDIDATE_REVIEW_PENDING_NOT_RELEASE',source71='eeb26afecb29498e1ed0118948e0d288a8a1d7ec',sql_sha256=sha,postgres='180007',locale=['en_US.utf8','en_US.utf8'],checks_count=49,override=changed[0],core_prior=EXPECTED_BASE,core_after=c.execute(BASE_CATALOG).fetchone()[0],module_catalogue=c.execute(QUERY_MODULE).fetchone()[0],guard=digest(guard[0]),inventory=dict(relations=digest([x[0:2]for x in am['relations']]),functions=digest([x[0:2]for x in am['functions']])),full_metadata={k:digest(v)for k,v in am.items()},new_tables=list(TABLES),new_functions=list(FUNCTIONS),metadata_order='exact rows sorted by canonical JSON; multiplicity preserved')
  report=dict(status='PASS_EXACT_REVIEWED_STRUCTURE_DELTA',old_tables_unchanged=142,sequences_unchanged=4,new_tables=8,new_functions=11,new_fks=18,incoming_old_fks=13,old_parent_ri_triggers=26,explicit_old_guard=1,old_functions_unchanged=True,old_columns_acl_constraints_unchanged=True,added={k:len(v)for k,v in added.items()},fk_semantics=fks,parent_triggers=parent,prior_registry_unchanged=True,ddl_rollback_preserved=True,contract=contract)
 (out/'candidate-contract.json').write_text(json.dumps(contract,indent=2,default=str)+'\n');(out/'readiness-delta-result.json').write_text(json.dumps(report,indent=2,default=str)+'\n');(out/'readiness-after.private.json').write_text(json.dumps(after,default=str));print(json.dumps({k:v for k,v in report.items()if k not in('contract','fk_semantics','parent_triggers')}))
if __name__=='__main__':main()
