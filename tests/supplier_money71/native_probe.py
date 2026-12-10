"""Read-only source probe through genuine fixture principals and public RPCs.
A generated synthetic password stays in memory/environment, never in argv,
printed results, repository files, or hosted connections. TLS verify-full.
"""
from pathlib import Path
import subprocess,json,sys,os
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'rebuild/tools'),str(ROOT/'rebuild')]
from migrasi_penanggung_biaya_dimuka import literal
DOCKER=['/usr/local/bin/docker','--context','desktop-linux']
SETUP=ROOT/'docs/qa/paket-pemasok-lot71/NATIVE-FIXTURE-SETUP.json'
def main():
 m=json.loads(SETUP.read_text());assert m['status']=='PASS_SYNTHETIC_SETUP_ONLY'and m['network']=='none'
 db=m['database'];assert db.startswith('lajur_supplier71_')and m['container']=='186805c9d82a'
 out=ROOT/('docs/qa/paket-pemasok-lot71/NATIVE-SOURCE-PROBE-'+m['module'][1][:12]+'.json')
 if out.exists():raise RuntimeError('Reconcile the existing probe receipt before rerunning')
 secret=subprocess.run(DOCKER+['exec','bcdc46355ddf','cat','/tmp/lajur-native68/runtime/auth.private.json'],capture_output=True,text=True,check=True)
 auth=json.loads(secret.stdout);secret=None
 def rpc(sql,who='a'):
  role='lajur_pilot_'+who;env=dict(os.environ,PGPASSWORD=auth['db_passwords'][role])
  conn='host=lajur-fixture68.railway.internal hostaddr=127.0.0.1 dbname='+db+' user='+role+' sslmode=verify-full sslrootcert=/tmp/lajur-native68/public-ca.pem connect_timeout=3'
  r=subprocess.run(DOCKER+['exec','-i','-e','PGPASSWORD',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',conn],input=sql,text=True,env=env,capture_output=True,timeout=15)
  if r.returncode:raise RuntimeError(r.stderr[-2200:])
  return json.loads(r.stdout)
 state={'status':'STARTED_READ_ONLY','database':db,'module':m['module'],'results':{},'financial_posting_tested':False}
 def save():out.write_text(json.dumps(state,indent=2)+'\n')
 save()
 try:
  identity=rpc("SELECT jsonb_build_object('database',current_database(),'session',session_user,'effective',current_user,'company',k.perusahaan_id,'actor',k.pengguna_id,'module',lajur.registri_uang_pemasok71(),'tls',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()))FROM lajur.konteks()k;")
  assert identity['database']==db and identity['session']==identity['effective']=='lajur_pilot_a'and identity['module']==m['module'][1]and identity['tls']is True
  state['identity']=identity;save()
  for kind in ['suppliers','accounts','advances','documents']:
   payload=dict(company_id=identity['company'],id=None,supplier_id=None,document_kind=None,q='',page=1,per_page=20)
   state['current']=kind;save()
   result=rpc('SELECT lajur.baca_uang_pemasok71('+literal(kind)+','+literal(json.dumps(payload))+'::jsonb);')
   assert result['pagination']['per_page']==20 and len(result['items'])<=20
   state['results'][kind]=result;save()
  state['status']='PASS_GENUINE_PRINCIPAL_SOURCE_READ_ONLY';state['current']=None;save()
 except Exception as e:
  state.update(status='FAIL_SOURCE_READ_ONLY',error=str(e));save();print(json.dumps({'status':state['status'],'step':state.get('current'),'error':str(e)}));return 1
 print(json.dumps({'status':state['status'],'counts':{k:len(v['items'])for k,v in state['results'].items()},'financial_posting_tested':False}));return 0
if __name__=='__main__':sys.exit(main())
