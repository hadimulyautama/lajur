import os,sys,json,pathlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
assert os.environ.get('SYNTHETIC_CORE_ONLY')=='1'
O=pathlib.Path('/tmp/qa-dokumen65/old-facts-parity.json');assert not O.exists()
def snapshot(db,oid):
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname=db)as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY');assert c.execute('SELECT oid FROM pg_database WHERE datname=current_database()').fetchone()==(oid,)
  names=[n for(n,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename")];facts={}
  for n in names:
   q=sql.SQL("SELECT count(*),encode(sha256(convert_to(coalesce(string_agg(v,E'\\n'ORDER BY v),''),'UTF8')),'hex')FROM(SELECT to_jsonb(t)::text v FROM lajur.{} t)x").format(sql.Identifier(n));facts[n]=c.execute(q).fetchone()
  seqs={n:c.execute(sql.SQL('SELECT last_value,is_called FROM lajur.{}').format(sql.Identifier(n))).fetchone()for(n,)in c.execute("SELECT sequencename FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename")}
  return facts,seqs
before,seqb=snapshot('lajur_aset64_p2_after_v2',42519);after,seqa=snapshot('lajur_dokumen65_proto_v1',42536)
added={'nomor_dokumen_pembelian65','dokumen_pembelian65','versi_dokumen_pembelian65','item_dokumen_pembelian65','asal_pesanan_pembelian65'}
assert set(after)-set(before)==added and not set(before)-set(after)
assert len(before)==172 and all(before[n]==after[n]for n in before if n!='request_aset_kandidat')
assert seqb==seqa and len(seqb)==4
r=dict(status='PASS_ALL_PRIOR_FACTS_EXCEPT_NEW_DOCUMENT_REQUEST_RECEIPTS',prior_tables_unchanged=171,new_tables=5,raw_sequences_unchanged=4,scope='owned synthetic clone only; source42519 to prototype42536',business_calls=0,readonly=True,stock_tables_unchanged=[n for n in before if'stok'in n or'persediaan'in n]);O.write_text(json.dumps(r,indent=2));print(json.dumps(r))
