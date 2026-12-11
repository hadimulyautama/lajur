"""Bounded REAL company-System worker, historical QA metadata only. No fake journal."""
from pathlib import Path
import ast,json,subprocess,hashlib
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION';o=Q/'ASSET74-HISTORICAL-WORKER.json';assert not o.exists()
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
module=ast.parse((W/'tests/direct_return74/system_return_guard.py').read_text());old=ast.literal_eval(next(n.value for n in module.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='child'for t in n.targets)));env=old[old.index('os.environ.update('):old.index('\ndef observe():')]
child=r"""from pathlib import Path
import sys,os,json,asyncio
sys.path[:0]=['/tmp/qa-deps','/var/lib/postgresql/metadata74-final32'];import psycopg
from app import jadwal_runner as engine,aset_susut62_runner as runner,financial_startup74 as gate
root=Path('/var/lib/postgresql/return74-bootstrap');out=root/'asset65-historical-worker.json';assert not out.exists();h=json.loads((root/'history65-final32-input/ASSET74-HISTORY-SOURCE.json').read_text());seed=json.loads((root/'history65-final32-proof/report.json').read_text());assert seed['status']=='PASS_METADATA65_HISTORY74_SEED_ONLY_NO_WORKER_OR_JOURNAL'
a=json.loads((root/'auth.private.json').read_text());passwords={k:v for k,v in a['db_passwords'].items()if k.startswith('lajur_sistem_')}
r=dict(status='INTENT_REAL_SYSTEM_BOUNDED_HISTORY',operation=h['operation'],container=h['container'],ticks=[],full_ci=False,beta_touched=False,modeled_metadata_only=True)
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def observe():
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
  c.execute('SET TRANSACTION READ ONLY');result={}
  result['company_a_journal_hash']=c.execute("SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x WHERE perusahaan_id=%s",(h['principals']['a']['company_id'],)).fetchone()[0]
  result['gl']={x[0]:str(x[1])for x in c.execute('SELECT akun,sum(debit::numeric-kredit::numeric)FROM lajur.baris_jurnal WHERE perusahaan_id=%s GROUP BY akun',(h['company_id'],))};result['stock_hash']=c.execute("SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.dokumen_fisik_stok x").fetchone()[0]
  result['balanced']=not bool(c.execute('SELECT FROM lajur.baris_jurnal GROUP BY perusahaan_id,jurnal_id HAVING sum(debit)<>sum(kredit)').fetchone());result['assets']={}
  for row in h['assets']:
   entries=c.execute('SELECT to_jsonb(e)FROM lajur.entry_susut_kandidat e WHERE perusahaan_id=%s AND aset_id=%s ORDER BY tanggal',(h['company_id'],row['asset_id'])).fetchall()
   attempts=c.execute('SELECT to_jsonb(e)FROM lajur.pelaksanaan_susut63 e WHERE perusahaan_id=%s AND aset_id=%s ORDER BY waktu',(h['company_id'],row['asset_id'])).fetchall()
   result['assets'][row['variant']]=dict(asset_id=row['asset_id'],entries=[x[0]for x in entries],attempts=[x[0]for x in attempts])
  return result
save()
__ENV__
async def main():
 state=engine.State();stop=asyncio.Event()
 first=await runner.tick(state,stop);r['ticks'].append(first);r['after_first']=observe();save()
 assert first['committed']==first['selected']==2 and not any(first[k]for k in ['failed','conflicts','errors','timed_out'])
 assert all(len(x['entries'])==1 and x['entries'][0]['tanggal']=='2026-10-20'for x in r['after_first']['assets'].values())
 second=await engine.tick(state,stop,runner.spec(),connect=engine.system_connection,max_events=1);r['ticks'].append(second);r['after_second']=observe();save()
 assert second['committed']==second['selected']==1 and not any(second[k]for k in ['failed','conflicts','errors','timed_out'])
 assert len(r['after_second']['assets']['normal']['entries'])==2 and len(r['after_second']['assets']['race']['entries'])==1
 stop.set()
save()
try:
 r['before']=observe();save();assert all(x['entries']==[]for x in r['before']['assets'].values())
 asyncio.run(main());after=r['after_second'];assert after['balanced']and after['company_a_journal_hash']==r['before']['company_a_journal_hash']and after['stock_hash']==r['before']['stock_hash']
 for code in ['1100','1400','1700','2100']:assert after['gl'].get(code,'0')==r['before']['gl'].get(code,'0')
 assert int(after['gl']['6100'])==300000000 and int(after['gl']['1790'])==-300000000
 role=h['principals']['b']['role']
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
  c.execute('SET TRANSACTION READ ONLY')
  for variant,item in after['assets'].items():
   for entry in item['entries']:
    assert entry['jumlah']==100000000 and entry['tanggal']in['2026-10-20','2026-11-20']
    journal=c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE perusahaan_id=%s AND jurnal_id=%s ORDER BY akun',(h['company_id'],entry['jurnal_id'])).fetchall();assert journal==[('1790',0,100000000),('6100',100000000,0)]
   assert all(x['prinsipal']==role and x['jenis']=='berhasil'for x in item['attempts'])
 r.update(status='PASS_REAL_SYSTEM_OCTOBER_BOTH_NOVEMBER_NORMAL_NO_MANUAL_POSTING',all_connections_closed=True,normal_book_value_minor=9800000000,race_book_value_minor=9900000000,limitations=['Historical activation is modeled QA metadata, not UI/backfill','Return/concurrent worker not yet executed']);save();print(json.dumps({k:v for k,v in r.items()if k not in ['before','after_first','after_second']}))
except BaseException as e:r.update(status='STOP_RECONCILE_BOUNDED_WORKER_NO_RETRY',error_type=type(e).__name__,error=str(e));save();raise
""".replace('__ENV__',env)
o.write_text(json.dumps(dict(status='INTENT_BOUNDED_WORKER',operation=m['operation'],container=m['container']),indent=2)+'\n');x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],text=True,capture_output=True,timeout=100);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
z=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/asset65-historical-worker.json'],text=True,capture_output=True,timeout=10);r=json.loads(z.stdout)if z.returncode==0 else dict(status='STOP_READBACK_REQUIRED',error=x.stderr[-1500:]);o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['before','after_first','after_second']}));raise SystemExit(x.returncode)
