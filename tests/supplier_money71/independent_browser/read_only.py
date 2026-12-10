import json,subprocess
from browser_runtime import FOLDER,DOCKER
CID='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
def read(sql,who='a'):
 assert who in ('a','b')
 code='''import json,sys,psycopg
from pathlib import Path
p=json.load(sys.stdin);a=json.loads(Path('/tmp/lajur-native68/runtime71/auth.private.json').read_text());role='lajur_pilot_'+p['who']
with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='lajur_supplier71_http_bcf0c53f266d',user=role,password=a['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3)as c:
 with c.cursor()as q:
  q.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');q.execute(p['sql']);v=q.fetchone()[0];print(json.dumps(v,default=str));q.execute('ROLLBACK')
'''
 r=subprocess.run(DOCKER+['exec','-i',CID,'/usr/local/bin/python','-B','-c',code],input=json.dumps({'who':who,'sql':sql}).encode(),capture_output=True,timeout=30)
 if r.returncode:raise RuntimeError(r.stderr.decode()[-2000:])
 return json.loads(r.stdout)
def public(kind,who='a',**kw):
 t={'a':'831c5c06-9595-4019-b496-bf1d363050a6','b':'e8a9c4cc-20cb-4bf4-b88d-1e5abed33884'}[who]
 p=dict(company_id=t,id=None,supplier_id=None,document_kind=None,q='',page=1,per_page=20)|kw
 raw=json.dumps(p).replace("'","''")
 return read("SELECT lajur.baca_uang_pemasok71('"+kind+"','"+raw+"'::jsonb)",who)
def snapshot(who='a'):
 return read("""SELECT jsonb_build_object('identity',jsonb_build_object('database',current_database(),'role',current_user,'tenant',(SELECT perusahaan_id FROM lajur.konteks()),'tls',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())), 'journals',(SELECT count(*)FROM lajur.jurnal),'gl',(SELECT coalesce(jsonb_object_agg(z.akun,z.net::text),'{}')FROM(SELECT akun,sum(debit::numeric-kredit::numeric)net FROM lajur.baris_jurnal GROUP BY akun)z),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.peristiwa_stok s),'assets',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.aset_register s))""",who)
if __name__=='__main__':
 out={'snapshot':snapshot(),'advances':public('advances'),'invoices':public('invoices',supplier_id='ab897c74-f20c-49d2-bb33-dd726747dd7f'),'tenant_b':snapshot('b')}
 p=FOLDER/'browser/qa-independent-baseline.json';assert not p.exists();p.write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({'status':'PASS_READ_ONLY_BASELINE','journals':out['snapshot']['journals'],'advances':len(out['advances']['items']),'invoices':len(out['invoices']['items'])}))
