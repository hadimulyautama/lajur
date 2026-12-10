"""Genuine synthetic-principal SQL client. Credentials never leave memory/env."""
from pathlib import Path
import subprocess,json,os,sys
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'rebuild/tools'),str(ROOT/'rebuild')]
from migrasi_penanggung_biaya_dimuka import literal
DOCKER=['/usr/local/bin/docker','--context','desktop-linux']
PUBLIC={'read':'baca_uang_pemasok71','preview':'pratinjau_uang_pemasok71','apply':'simpan_uang_pemasok71','cancel':'batalkan_permintaan_uang_pemasok71'}
class Client:
 def __init__(self):
  self.manifest=json.loads((ROOT/'docs/qa/paket-pemasok-lot71/NATIVE-FIXTURE-SETUP.json').read_text());m=self.manifest
  assert m['status']=='PASS_SYNTHETIC_SETUP_ONLY'and m['network']=='none'and m['container']=='186805c9d82a'and m['database'].startswith('lajur_supplier71_')
  r=subprocess.run(DOCKER+['exec','bcdc46355ddf','cat','/tmp/lajur-native68/runtime/auth.private.json'],capture_output=True,text=True,check=True)
  self._auth=json.loads(r.stdout);r=None
  self.identity=self.sql("SELECT jsonb_build_object('database',current_database(),'session',session_user,'effective',current_user,'company',k.perusahaan_id,'actor',k.pengguna_id,'module',lajur.registri_uang_pemasok71(),'tls',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()),'today',(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date)FROM lajur.konteks()k;")
  i=self.identity;assert i['database']==m['database']and i['session']==i['effective']=='lajur_pilot_a'and i['module']==m['module'][1]and i['tls']is True
 def sql(self,sql,who='a'):
  role='lajur_pilot_'+who;m=self.manifest
  conn='host=lajur-fixture68.railway.internal hostaddr=127.0.0.1 dbname='+m['database']+' user='+role+' sslmode=verify-full sslrootcert=/tmp/lajur-native68/public-ca.pem connect_timeout=3'
  r=subprocess.run(DOCKER+['exec','-i','-e','PGPASSWORD',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',conn],input=sql,text=True,env=dict(os.environ,PGPASSWORD=self._auth['db_passwords'][role]),capture_output=True,timeout=15)
  if r.returncode:raise RuntimeError(r.stderr[-3000:])
  return json.loads(r.stdout)
 def metadata_batch(self,queries,who='a'):
  # One genuine session and one repeatable-read snapshot; metadata only.
  role='lajur_pilot_'+who;m=self.manifest
  conn='host=lajur-fixture68.railway.internal hostaddr=127.0.0.1 dbname='+m['database']+' user='+role+' sslmode=verify-full sslrootcert=/tmp/lajur-native68/public-ca.pem connect_timeout=3'
  sql='BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;\n'+''.join("SELECT jsonb_build_object('key',"+literal(k)+",'value',("+q.strip().removesuffix(';')+"));\n"for k,q in queries)+'COMMIT;\n'
  r=subprocess.run(DOCKER+['exec','-i','-e','PGPASSWORD',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',conn],input=sql,text=True,env=dict(os.environ,PGPASSWORD=self._auth['db_passwords'][role]),capture_output=True,timeout=45)
  if r.returncode:raise RuntimeError(r.stderr[-3000:])
  values=[json.loads(line)for line in r.stdout.splitlines()if line.strip()];assert len(values)==len(queries)
  return {x['key']:x['value']for x in values}
 def read(self,kind,who='a',**kw):
  p=dict(company_id=self.identity['company'],id=None,supplier_id=None,document_kind=None,q='',page=1,per_page=20)|kw
  return self.sql('SELECT lajur.'+PUBLIC['read']+'('+literal(kind)+','+literal(json.dumps(p))+'::jsonb);',who)
 def command(self,op,body,who='a'):
  assert op in('preview','apply','cancel')
  return self.sql('SELECT lajur.'+PUBLIC[op]+'('+literal(json.dumps(body))+'::jsonb);',who)
