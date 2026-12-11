"""Native one-source delta closes distinct AR transfer and receipt bridge, no old lifecycle replay."""
from pathlib import Path
import json,hashlib,subprocess,sys
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());source=json.loads((Q/'INTEGRATED74-SOURCE-B-RESUME.json').read_text());o=Q/'UNBILLED74-FINAL32-RACE-CUTOFF.json';assert not o.exists();sys.path.insert(0,str(W/'rebuild'));from app import financial_startup74 as gate
rows=json.loads((W/'backend/migrations/0074_financial_replay_bridge.sql').read_text().split('$sealed74$')[1]);row=next(x for x in rows if x['signature'].startswith('lajur.simpan_penerimaan47('));names=['tampilan_tanggal','isian_tanggal','penawaran','penjualan_kontrak47'];normalizers={n:(W/'rebuild/app'/(n+'.py')).read_text()for n in names};d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
CHILD = r'''
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Event, RLock
import hashlib, json, sys, time, uuid
sys.path.insert(0, '/tmp/qa-deps')
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

p = json.load(sys.stdin)
root = Path('/var/lib/postgresql/return74-bootstrap')
out = root / 'unbilled-race-cutoff74.json'
assert not out.exists(), 'Read existing financial receipt before continuing'
auth = json.loads((root / 'auth.private.json').read_text())
ids = {k:str(uuid.uuid4())for k in ['return','return_key','invoice','invoice_key','invoice_item','receipt','receipt_key']}
r = dict(status='INTENT_NATIVE_SALES_BRIDGE_AND_DISTINCT_ACCOUNTS', operation=p['operation'],
         ids=ids, steps={}, intents=[], current=None, full_ci=False, beta_touched=False,
         scope='two competing unbilled returns; closed-period refusal on disposable restored database')
mutex = RLock()

def save():
    with mutex:
        out.write_text(json.dumps(r, indent=2, default=str) + '\n')

def staff(who='b'):
    role = 'lajur_pilot_' + who
    return psycopg.connect(host='lajur-fixture68.railway.internal', hostaddr='127.0.0.1',
        dbname=p['database'], user=role, password=auth['db_passwords'][role],
        sslmode='verify-full', sslrootcert='/tmp/lajur-native68/public-ca.pem',
        connect_timeout=3, autocommit=True,
        options='-c statement_timeout=12000 -c lock_timeout=10000')

owner = psycopg.connect(host='/var/run/postgresql', user='postgres', dbname=p['database'],
                        autocommit=True, options='-c default_transaction_read_only=on -c statement_timeout=12000')

def facts():
    with owner.transaction():
        owner.execute('SET TRANSACTION READ ONLY')
        tables = {}
        for (name,) in owner.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur' ORDER BY tablename"):
            rows = owner.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall()
            tables[name] = dict(count=len(rows), sha256=hashlib.sha256(json.dumps(rows, separators=(',', ':')).encode()).hexdigest())
        sequences = []
        for (name,) in owner.execute("SELECT sequencename FROM pg_sequences WHERE schemaname='lajur' ORDER BY sequencename"):
            sequences.append([name, *owner.execute(sql.SQL('SELECT last_value,is_called FROM lajur.{}').format(sql.Identifier(name))).fetchone()])
        return dict(tables=tables, sequences=sequences)

def journals():
    with owner.transaction():
        owner.execute('SET TRANSACTION READ ONLY')
        return {str(i): h for i, h in owner.execute("""
            SELECT j.id,md5(jsonb_build_object('header',to_jsonb(j),'lines',
              (SELECT jsonb_agg(to_jsonb(b)ORDER BY b.urutan)FROM lajur.baris_jurnal b
               WHERE(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)))::text)
            FROM lajur.jurnal j ORDER BY j.id""")}

def intent(label, query, args):
    with mutex:
        assert not any(x['label'] == label for x in r['intents'])
        r['current'] = label
        rec = dict(label=label, state='INTENT_BEFORE_SOLE_CALL', query=query,
                   args=[x.obj if isinstance(x, Jsonb) else x for x in args])
        r['intents'].append(rec)
        save()
        return rec

def sole(c, label, query, args):
    rec = intent(label, query, args)
    try:
        value = c.execute(query, args).fetchone()[0]
    except BaseException as e:
        rec.update(state='STOP_RECONCILE_NO_AUTOMATIC_RETRY', error_type=type(e).__name__, sqlstate=getattr(e, 'sqlstate', None))
        save()
        raise
    rec.update(state='COMMIT_ACK_OBSERVED', result=value)
    r['steps'][label] = value
    r['current'] = None
    save()
    return value

def no_change(label, c, query, args, *, expected=None, reject=False):
    before = facts()
    rec = intent(label, query, args)
    try:
        value = c.execute(query, args).fetchone()[0]
    except psycopg.Error as e:
        rec.update(state='SERVER_ERROR_OBSERVED', sqlstate=e.sqlstate, message=str(e))
        save()
        assert reject and e.sqlstate in ('P0002', 'P0003', '42501', '22023'), (label, e.sqlstate)
    else:
        rec.update(state='COMMIT_ACK_OBSERVED', result=value)
        save()
        assert not reject and str(value) == str(expected), (label, value)
    after = facts()
    assert before == after, label + ': business facts or sequence changed'
    r['steps'][label] = dict(all_business_facts_sequences_exact=True)
    r['current'] = None
    save()

def dual_same_key(c, label, query, args):
    """First native write stays uncommitted while the genuine second call waits.
    Commit the known first result and drain the second before checking overlap.
    No synthetic trigger, session identity change or writer lock is introduced."""
    rec = intent(label, query, args)
    ready = Event()
    state = {}
    def second():
        with staff() as other:
            state['pid'] = other.execute('SELECT pg_backend_pid()').fetchone()[0]
            ready.set()
            try:
                value = other.execute(query, args).fetchone()[0]
                with mutex:
                    rec['second'] = dict(state='COMMIT_ACK_OBSERVED', result=value)
                    save()
                return value
            except BaseException as e:
                with mutex:
                    rec['second'] = dict(state='STOP_RECONCILE_NO_RETRY', error_type=type(e).__name__, sqlstate=getattr(e, 'sqlstate', None))
                    save()
                raise
    with ThreadPoolExecutor(max_workers=1) as pool:
        with c.transaction():
            first_pid = c.execute('SELECT pg_backend_pid()').fetchone()[0]
            value = c.execute(query, args).fetchone()[0]
            rec['first'] = dict(state='RESULT_OBSERVED_BEFORE_COMMIT', result=value, pid=first_pid)
            rec['second'] = dict(state='INTENT_BEFORE_SECOND_EXACT_CALL')
            save()
            future = pool.submit(second)
            assert ready.wait(5), 'Second connection did not start; reconcile both calls'
            blocked = None
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                row = owner.execute("SELECT pg_blocking_pids(pid),wait_event_type,wait_event FROM pg_stat_activity WHERE pid=%s", (state['pid'],)).fetchone()
                if row and first_pid in row[0]:
                    blocked = dict(first_pid=first_pid, second_pid=state['pid'], blockers=row[0],
                                   wait_event_type=row[1], wait_event=row[2])
                    break
                if future.done():
                    break
                time.sleep(.03)
            rec['observed_overlap'] = blocked
            save()
        rec['first']['state'] = 'COMMIT_ACK_OBSERVED'
        save()
        second_value = future.result(timeout=15)
    assert str(value) == str(second_value), 'Duplicate key returned different receipts'
    assert blocked, 'Financial outcomes are known, but a true lock overlap was not observed; do not rerun automatically'
    rec.update(state='TWO_MATCHING_COMMIT_ACKS_ONE_OBSERVED_LOCK_WAIT', result=value)
    r['steps'][label] = dict(result=value, overlap=blocked)
    r['current'] = None
    save()
    return value


import types,copy
from decimal import Decimal
pkg=types.ModuleType('qa_normalizer');pkg.__path__=[];sys.modules['qa_normalizer']=pkg
for name,source in p['normalizers'].items():
 mod=types.ModuleType('qa_normalizer.'+name);mod.__package__='qa_normalizer';sys.modules[mod.__name__]=mod;exec(compile(source,'exact-normalizer/'+name+'.py','exec'),mod.__dict__)
normal=sys.modules['qa_normalizer.penjualan_kontrak47'];src=p['source'];source_ids=src['ids'];sj=src['steps']['proof']['source'];company=src['steps']['identity']['company'];ref=dict(kind='unbilled_delivery',document_id=source_ids['shipment'],version_id=sj['version'],revision=1)
QUERY='SELECT lajur.permintaan_penjualan56(%s,%s)'
def call(c,label,op,body):return sole(c,label,QUERY,(op,Jsonb(body)))
def book(c):
 return dict(gl={k:str(v)for k,v in c.execute('SELECT akun,sum(debit::numeric-kredit::numeric)FROM lajur.baris_jurnal GROUP BY akun')},stock=c.execute('SELECT sum(perubahan_jumlah)::text,sum(perubahan_nilai)::text FROM lajur.peristiwa_stok WHERE produk_id=%s',(source_ids['product'],)).fetchone(),source_hash=c.execute('SELECT md5(to_jsonb(v)::text)FROM lajur.versi_pengiriman46 v WHERE id=%s',(sj['version'],)).fetchone()[0])

save()
try:
 with staff()as first:
  day=first.execute("SELECT(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date::text").fetchone()[0];before=book(first);old_journals=journals();r['before']=before;save();assert Decimal(before['stock'][0])==0
  base=normal.normalize_return(dict(tanggal=day,alasan='Pembanding kuota bersamaan',akun_kredit='',referensi_pajak='',tanggal_pajak='',dokumen_pajak_sah=False,item=[dict(sumber=sj['registered_source'],jumlah='6',gudang=source_ids['warehouse'],kondisi='layak_jual')]))
  commands=[]
  for index in range(2):
   cmd=dict(source=ref,akar=str(uuid.uuid4()),raw=copy.deepcopy(base));pv=call(first,'preview_'+str(index),'pratinjau_retur_sumber74',cmd);assert pv['data']['snapshot']['total_minor']==120000;cmd.update(key=str(uuid.uuid4()),fp=pv['data']['fingerprint']);commands.append(cmd)
  r['commands']=commands;save();box=[]
  def second():
   with staff()as other:
    box.append(other.info.backend_pid)
    try:v=other.execute(QUERY,('simpan_retur_sumber74',Jsonb(commands[1]))).fetchone()[0];return dict(status='ACK',value=v)
    except psycopg.Error as e:return dict(status='REJECTED',sqlstate=e.sqlstate,message=e.diag.message_primary)
  with ThreadPoolExecutor(max_workers=1)as pool:
   with first.transaction():
    ack=first.execute(QUERY,('simpan_retur_sumber74',Jsonb(commands[0]))).fetchone()[0];r['first_uncommitted']=ack;save();future=pool.submit(second);deadline=time.monotonic()+5
    while not box and time.monotonic()<deadline:time.sleep(.02)
    assert box
    blocked=None
    while time.monotonic()<deadline:
     row=owner.execute('SELECT pg_blocking_pids(pid),wait_event_type,wait_event FROM pg_stat_activity WHERE pid=%s',(box[0],)).fetchone()
     if row and first.info.backend_pid in row[0]:blocked=dict(blocker=first.info.backend_pid,waiter=box[0],blocking_pids=row[0],wait_event_type=row[1],wait_event=row[2]);break
     time.sleep(.03)
    assert blocked;r['blocking']=blocked;save()
   r['first_committed']=True;save();r['second']=future.result(timeout=15);save()
  assert r['second']['status']=='REJECTED'and r['second']['sqlstate']=='P0003'
  after=book(first);assert Decimal(after['stock'][0])==6 and int(after['stock'][1])==78000 and int(after['gl']['12002'])==80000 and after['source_hash']==before['source_hash'];assert len(journals())==len(old_journals)+1
  # Prepare one genuinely valid remaining unit before closing the synthetic
  # metadata period. The old fingerprint must not authorize a later closed date.
  hold_raw=copy.deepcopy(base);hold_raw['item'][0]['jumlah']='1';hold_raw['alasan']='Pembanding periode tertutup';hold=dict(source=ref,akar=str(uuid.uuid4()),raw=hold_raw);pv=call(first,'open_period_preview','pratinjau_retur_sumber74',hold);hold.update(key=str(uuid.uuid4()),fp=pv['data']['fingerprint']);r['held_command']=hold;save()
  # QA METADATA ONLY. No production period/user authority or journal is changed.
  with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname=p['database'])as metadata:
   rows=metadata.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s AND %s::date BETWEEN awal AND akhir AND terbuka RETURNING id',(company,day)).fetchall();assert len(rows)==1
  r['metadata_period_closed']=[str(x[0])for x in rows];save()
  no_change('closed_period_preview',first,QUERY,('pratinjau_retur_sumber74',Jsonb({k:v for k,v in hold.items()if k not in['key','fp']})),reject=True);assert 'periode'in r['intents'][-1]['message'].lower()
  no_change('closed_period_writer',first,QUERY,('simpan_retur_sumber74',Jsonb(hold)),reject=True);assert 'periode'in r['intents'][-1]['message'].lower()
  assert book(first)==after and all(journals().get(k)==v for k,v in old_journals.items())
  r.update(status='PASS_UNBILLED_REAL_COMPETING_RETURNS_AND_CLOSED_PERIOD_NO_HALF_WRITE',new_journals=1,after=after,closed_database_must_be_cleaned=True,all_connections_closed=True,limits=['Synthetic same-day no-tax/no-DP source','Period metadata closed only on disposable restored DB, not product closing UI']);r['current']=None;save();print(json.dumps({k:v for k,v in r.items()if k not in['steps','intents','commands','held_command']}))
except BaseException as e:r.update(status='STOP_RECONCILE_UNBILLED_RACE_CUTOFF',error_type=type(e).__name__,error=str(e));save();raise
finally:owner.close()
'''
o.write_text(json.dumps(dict(status='INTENT_UNBILLED_RACE_CUTOFF',operation=m['operation']),indent=2)+'\n');x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',CHILD],input=json.dumps(dict(database='lajur_return74_race_workerfirst',operation=m['operation'],source=source,normalizers=normalizers)),text=True,capture_output=True,timeout=100);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr);z=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/unbilled-race-cutoff74.json'],text=True,capture_output=True,timeout=10);r=json.loads(z.stdout)if z.returncode==0 else dict(status='STOP_READBACK_REQUIRED',error=x.stderr[-1500:]);o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in['steps','intents','commands','held_command']}));raise SystemExit(x.returncode)
