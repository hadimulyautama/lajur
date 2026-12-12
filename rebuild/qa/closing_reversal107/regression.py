"""REV107: one new reversal case; official Actions-owned PG only. No full CI."""
from __future__ import annotations
import asyncio,hashlib,importlib.util,json,os,shutil,subprocess,tempfile,traceback
from datetime import date
from pathlib import Path
from uuid import uuid4
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
ROOT=Path(__file__).resolve().parents[3]
BASE='4f4368f51e3e1c15f5ef887fa7c9d765996fb612'
QUERY=ROOT/'backend/src/persistence/dao/closing_preview.sql'
ORIGINAL_SHA='ce0076d14b4ccf2f06157337845c5d0d7d877ed2891ec6754269cec411efe017'
RUST='docker.io/library/rust@sha256:b36c246742b4d323472588f789601be34eb4af053255e2af53969078ee8dcec7'
PATHS={'.github/workflows/closing-reversal107.yml','rebuild/qa/closing_reversal107/regression.py','rebuild/qa/closing_reversal107/candidate.sql','rebuild/qa/closing_reversal107/CONTRACT.md'}
report={'scope':'REV107 synthetic official reversal and read-only readiness delta','full_ci':False,'beta_writes':False,'checks':[],'base':BASE,'reused_browser_run':48952291341,'reused_positive_final_run':48959269377}
h=None;q=None

def check(name,ok,**data):
 assert ok,name
 report['checks'].append(dict(name=name,status='PASS',**data));print('PASS '+name,flush=True)
def run(args,timeout=60):
 p=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if p.returncode:raise RuntimeError('Scoped command failed '+args[0]+': '+p.stderr[-1600:])
 return p.stdout

def scope():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='pull_request'
 assert os.environ.get('REV107_QA_SCOPE')=='OWNED_SYNTHETIC_PG_ONLY'
 assert not any(k.startswith(('RAILWAY_','LAJUR_','PG'))for k in os.environ)
 e=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())['pull_request']
 assert e['base']['sha']==BASE and e['head']['repo']['full_name']=='hadimulyautama/lajur'and e['head']['repo']['private']
 report['head']=run(['git','rev-parse','HEAD']).strip();assert report['head']==e['head']['sha']
 assert set(run(['git','diff','--name-only',BASE,'HEAD']).splitlines())==PATHS
 assert hashlib.sha256(QUERY.read_bytes()).hexdigest()==ORIGINAL_SHA
 helper=ROOT/'rebuild/qa/closing_asset105/native.py'
 assert hashlib.sha256(helper.read_bytes()).hexdigest()=='061c44755805570e3b481e85ce1221af25423b30088621db315429800f6ea195'
 out=Path(os.environ['REV107_OUT']).resolve();assert out.parent==Path(os.environ['RUNNER_TEMP']).resolve()and out.name=='reversal107-public'and not out.exists()
 assert run(['git','-C',str(ROOT/'qa-foundation'),'rev-parse','HEAD']).strip()=='07600ba7bf51844e28fda54996436843305de028'
 return out,helper

def seed_asset(role,start=None):
 a=uuid4();acquisition=uuid4();proof=uuid4();day='2026-12-15'
 with h.connect(role)as c:
  supplier=q.supplier(c)
  c.execute("SELECT lajur.simpan_aset_register62(%s,0,%s,'tambah',%s)",(a,uuid4(),Jsonb(dict(nomor='',nama='Mesin sintetis periode105',kategori='Mesin',catatan='Isolated QA',mode='dengan'))))
  profile=dict(akun_aset='1500',akun_dp='1400',akun_utang='2100',akun_beban='5300',akun_akumulasi='1590',referensi='Explicit synthetic profile')
  c.execute('SELECT lajur.simpan_profil_akun_aset62(%s,%s,0,%s)',(a,uuid4(),Jsonb(profile)))
  c.execute('SELECT lajur.buat_perolehan_aset62(%s,%s,%s,%s,%s,%s,%s,%s)',(acquisition,uuid4(),a,supplier,'pesanan',date(2026,12,15),'PO-'+acquisition.hex,'IDR'))
  c.execute("SELECT lajur.simpan_aset_register62(%s,1,%s,'catat_tiba',%s)",(a,uuid4(),Jsonb(dict(tanggal=day))))
  data=dict(jenis='bast',nomor='BAST-'+proof.hex,digest=hashlib.sha256(proof.bytes).hexdigest(),tanggal_serah_terima=day,tanggal_diterima=day,referensi='Synthetic ownership proof',mengganti='')
  c.execute("SELECT lajur.simpan_penerimaan_aset62(%s,%s,%s,%s,0,'catat',%s)",(acquisition,proof,uuid4(),uuid4(),Jsonb(data)))
  c.execute("SELECT lajur.simpan_penerimaan_aset62(%s,%s,%s,%s,1,'terima',%s)",(acquisition,proof,uuid4(),uuid4(),Jsonb(dict(penguasaan='terverifikasi',tanggal_penguasaan=day,referensi_review='Explicit synthetic factual control'))))
  event=uuid4();key=uuid4();data=dict(tanggal=day,jumlah='10000000000',nomor_tagihan='INV-'+acquisition.hex,tanggal_tagihan=day,bukti='Ownership-'+proof.hex,scope_pajak='tanpa_ppn_biaya_bunga',bunga='0',biaya='0',penerimaan_id=str(proof))
  fp=c.execute("SELECT encode(sha256(convert_to(lajur.snapshot_perolehan_aset62(%s,%s,'akui',%s,NULL)::text,'UTF8')),'hex')",(acquisition,event,Jsonb(data))).fetchone()[0]
  c.execute("SELECT lajur.simpan_perolehan_aset62(%s,%s,%s,'akui',%s,NULL,%s)",(acquisition,event,key,Jsonb(data),fp))
  rev=c.execute('SELECT revisi FROM lajur.aset_register WHERE id=%s',(a,)).fetchone()[0]
  c.execute("SELECT lajur.simpan_aset_register62(%s,%s,%s,'catat_siap',%s)",(a,rev,uuid4(),Jsonb(dict(tanggal=day))))
  if start is not None:
   activation=uuid4();key=uuid4();data=dict(pengakuan_id=str(event),mulai=start,metode='garis_lurus',umur_bulan='96',residu='400000000',prorata='bulan_penuh',kebijakan='buku_eksplisit',alasan='Explicit isolated temporal fixture; not HMU tax policy')
   before=h.fingerprint();c.execute("SELECT lajur.simpan_rencana_susut62(%s,%s,%s,'mulai',%s)",(a,activation,key,Jsonb(data)))
   check('manual activation '+role+' is metadata only',h.fingerprint()==before)
 return a,event

def read_projection(query,role='lajur_pilot_a',month='2026-12'):
 import calendar
 y,m=map(int,month.split('-'));params=dict(company_id=str(q.companies[role]),**{'from':f'{month}-01','to':f'{month}-{calendar.monthrange(y,m)[1]}'},page=1,account_page=1,per_page=20)
 with h.connect(role)as c:return c.execute(query.replace('$1','%s'),(Jsonb(params),)*query.count('$1')).fetchone()[0]

def backend_manifest(candidate):
 rows=[]
 for line in run(['git','ls-tree','-r','HEAD','backend']).splitlines():
  meta,path=line.split('\t');mode,kind,sha=meta.split()
  if path=='backend/src/persistence/dao/closing_preview.sql':sha=hashlib.sha1(b'blob '+str(len(candidate)).encode()+b'\0'+candidate).hexdigest()
  rows.append([mode,kind,sha,path])
 return hashlib.sha256(json.dumps(sorted(rows,key=lambda r:r[3]),separators=(',',':')).encode()).hexdigest()

def main():
 global h,q
 out,helper=scope();out.mkdir();original=QUERY.read_bytes();candidate=(ROOT/'rebuild/qa/closing_reversal107/candidate.sql').read_bytes()
 spec=importlib.util.spec_from_file_location('rev107_asset_helper',helper);h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h);h.report=report
 h.private=Path(tempfile.mkdtemp(prefix='reversal107-',dir=os.environ['RUNNER_TEMP']));os.chmod(h.private,0o755)
 report['status']='RUNNING'
 try:
  clock=h.compile_review_clock();old=h.load_helpers();q=h.q;h.start_pg(clock);q.ca=old.fixture_tls(h.cid,h.private);q.install();q.prepare_worker_periods()
  with h.connect()as c:
   for company in q.companies.values():c.execute('INSERT INTO lajur.periode(id,perusahaan_id,awal,akhir)VALUES(%s,%s,%s,%s)',(uuid4(),company,date(2027,1,1),date(2027,1,31)))
  asset,source=seed_asset('lajur_pilot_a','2026-12-15')
  unstarted_a,_=seed_asset('lajur_pilot_a');unstarted_b,_=seed_asset('lajur_pilot_b')
  h.DB='lajur_closing_reversal107_fixture'
  with h.connect()as c:c.execute(sql.SQL('CREATE DATABASE {} TEMPLATE postgres').format(sql.Identifier(h.DB)))
  original_parameters=q.fixture.parameters
  def parameters(*a,**kw):return original_parameters(*a,**kw)|{'dbname':h.DB}
  q.fixture.parameters=parameters
  with h.connect()as c:
   c.execute(sql.SQL('REVOKE CONNECT ON DATABASE {} FROM PUBLIC').format(sql.Identifier(h.DB)))
   for role in ['lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b',*(v['role']for v in q.systems.values())]:c.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(sql.Identifier(h.DB),sql.Identifier(role)))
  before_b=h.fingerprint(q.companies['lajur_pilot_b'])
  h.clock_to('2026-12-20T03:00:00+00:00')
  tick=asyncio.run(q.worker('aset_susut62_runner'))
  check('one December posting prerequisite, not repeated positive suite',tick['committed']==1 and tick['failed']==0)
  with h.connect('lajur_pilot_a')as c:
   entry=c.execute('SELECT id,jurnal_id,tanggal,jumlah FROM lajur.entry_susut_kandidat WHERE aset_id=%s',(asset,)).fetchall()
   check('genuine December entry Rp1million exists once',len(entry)==1 and entry[0][2:]==(date(2026,12,20),100000000))
   entry_id,journal_id,_,_=entry[0]
   original_header=c.execute('SELECT to_jsonb(j)FROM lajur.jurnal j WHERE id=%s',(journal_id,)).fetchone()[0]
   original_lines=c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(journal_id,)).fetchall()
   data=dict(scope='balik_penuh',konfirmasi='ditinjau',referensi='REV107 isolated correction',alasan='Requested negative completion test only')
   fp=c.execute("SELECT encode(sha256(convert_to(lajur.snapshot_koreksi_susut62(%s,%s,%s)::text,'UTF8')),'hex')",(asset,entry_id,Jsonb(data))).fetchone()[0]
   event,key=uuid4(),uuid4()
   result=c.execute('SELECT lajur.balik_susut62(%s,%s,%s,%s,%s,%s)',(asset,entry_id,event,key,Jsonb(data),fp)).fetchone()[0]
   check('official reversal returns its canonical event',result==event)
  stable=h.fingerprint()
  with h.connect('lajur_pilot_a')as c:
   correction=c.execute('SELECT asal_id,jurnal_id,tanggal,jumlah FROM lajur.koreksi_susut_kandidat WHERE aset_id=%s',(asset,)).fetchall()
   check('typed correction links original entry and dated reversal',correction==[(entry_id,event,date(2026,12,20),100000000)])
   check('original header and legs immutable',c.execute('SELECT to_jsonb(j)FROM lajur.jurnal j WHERE id=%s',(journal_id,)).fetchone()[0]==original_header and c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(journal_id,)).fetchall()==original_lines)
   reverse_lines=c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(event,)).fetchall()
   check('reversal exactly opposes original expense and accumulation',sorted(reverse_lines)==sorted((a,credit,debit)for a,debit,credit in original_lines)and len(reverse_lines)==2)
   net=c.execute('SELECT akun,sum(debit-kredit),sum(debit),sum(kredit)FROM lajur.baris_jurnal WHERE jurnal_id=ANY(%s)GROUP BY akun ORDER BY akun',([journal_id,event],)).fetchall()
   check('original plus reversal net zero and both retained',len(net)==2 and all(r[1]==0 and r[2]==r[3]==100000000 for r in net)and c.execute('SELECT count(*)FROM lajur.audit_posting WHERE jurnal_id=ANY(%s)',([journal_id,event],)).fetchone()==(2,))
   replay=c.execute('SELECT lajur.balik_susut62(%s,%s,%s,%s,%s,%s)',(asset,entry_id,event,key,Jsonb(data),fp)).fetchone()[0]
   check('official reversal replay is idempotent',replay==event and h.fingerprint()==stable)
  baseline=read_projection(original.decode());fixed=read_projection(candidate.decode())
  report['baseline_after_reversal']={'outstanding':baseline['total_outstanding'],'journal_count':baseline['journal_count'],'fingerprint':baseline['snapshot_fingerprint']}
  check('proven baseline incorrectly treats reversed receipt as completed',baseline['total_outstanding']==0)
  rows=fixed['outstanding'];check('candidate retains exactly corrected December obligation',fixed['total_outstanding']==len(rows)==1 and rows[0]['document_id']==str(asset)and rows[0]['last_kind']=='dikoreksi'and 'pembalik tertaut'in rows[0]['reason'])
  check('unstarted assets are not due on either tenant',str(unstarted_a)not in[str(r['document_id'])for r in rows]and read_projection(candidate.decode(),'lajur_pilot_b')['total_outstanding']==0)
  check('candidate ledger equals frozen baseline without financial writes',all(fixed[k]==baseline[k]for k in ['journal_count','invalid_journal_count','opening_minor','debit_minor','credit_minor','ending_minor','accounts'])and h.fingerprint()==stable)
  tick=asyncio.run(q.worker('aset_susut62_runner'));check('System never reposts corrected December',tick['selected']==0 and tick['committed']==0 and h.fingerprint()==stable)
  h.clock_to('2027-01-20T03:00:00+00:00');tick=asyncio.run(q.worker('aset_susut62_runner'))
  check('next month System does not silently restart corrected plan',tick['selected']==0 and tick['committed']==0 and h.fingerprint()==stable)
  check('tenantB facts unchanged',h.fingerprint(q.companies['lajur_pilot_b'])==before_b)
  report['candidate_query_sha256']=hashlib.sha256(candidate).hexdigest();report['candidate_backend_manifest']=backend_manifest(candidate)
  QUERY.write_bytes(candidate)
  check('temporary native build changes only the reviewed DAO projection',run(['git','diff','--name-only']).splitlines()==['backend/src/persistence/dao/closing_preview.sql'])
  print('BUILD candidate native Rust after causal negative proof',flush=True)
  run(['docker','run','--rm','-v',str(ROOT)+':/work','-w','/work/backend',RUST,'sh','-ec','cargo build --locked --features runtime --bin lajur-api'],timeout=720)
  port,auth=h.start_rust()
  for role,expected in [('lajur_pilot_a',1),('lajur_pilot_b',0)]:
   target='/api/v1/accounting/closing-preview/snapshot?period=2026-12';status,body=h.request(port,target,auth(role,target));snapshot=body.get('snapshot',{})
   check('native signed read preserves correction and isolates '+role,status==200 and snapshot.get('total_outstanding')==expected and len(snapshot.get('outstanding',[]))==expected and body.get('closing_available')is False and(expected==0 or snapshot['outstanding'][0]['last_kind']=='dikoreksi'))
  check('native reads and worker replay leave all canonical facts unchanged',h.fingerprint()==stable)
  with h.connect()as c:check('exact schema74 seal unchanged',c.execute('SELECT lajur.registri_inti_keuangan74()').fetchone()[0]=='71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206')
  report['worker_results']=q.report.get('worker_results',[]);report['status']='VERIFIED_CAUSAL_REVERSAL_AND_NATIVE_READ_DELTA'
 except BaseException as e:
  report.update(status='FAILED',failure_type=type(e).__name__,failure_message=str(e)[:500]);traceback.print_exc();raise
 finally:
  if h.process is not None:
   h.process.terminate()
   try:h.process.wait(timeout=8)
   except subprocess.TimeoutExpired:h.process.kill();h.process.wait(timeout=3)
  removed=False
  if h.cid is not None:
   info=json.loads(run(['docker','inspect',h.cid]))[0];assert info['Name']=='/'+h.name and info['Config']['Labels']['lajur.run']==os.environ['GITHUB_RUN_ID']and info['Config']['Labels']['lajur.qa']=='asset105'
   run(['docker','rm','-f','-v',h.cid]);removed=not run(['docker','ps','-aq','--filter','name=^/'+h.name+'$']).strip()
  if h.private is not None:run(['sudo','rm','-rf','--',str(h.private)])
  QUERY.write_bytes(original)
  report['cleanup']={'owned_container_and_anonymous_volume_removed':removed,'rust_stopped':h.process is None or h.process.poll()is not None,'run_private_directory_removed':not h.private.exists(),'source_query_restored':hashlib.sha256(QUERY.read_bytes()).hexdigest()==ORIGINAL_SHA,'real_clock_changed':False}
  (out/'reversal107.json').write_text(json.dumps(report,indent=2,default=str)+'\n')
if __name__=='__main__':main()
