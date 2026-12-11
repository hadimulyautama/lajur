"""Native one-source delta closes distinct AR transfer and receipt bridge, no old lifecycle replay."""
from pathlib import Path
import json,hashlib,subprocess,sys
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());source=json.loads((Q/'INTEGRATED74-SOURCE-B-RESUME.json').read_text());o=Q/'PAYMENT74-NATIVE-SALES.json';assert not o.exists();sys.path.insert(0,str(W/'rebuild'));from app import financial_startup74 as gate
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
out = root / 'native-payment74-sales.json'
assert not out.exists(), 'Read existing financial receipt before continuing'
auth = json.loads((root / 'auth.private.json').read_text())
ids = {k:str(uuid.uuid4())for k in ['return','return_key','invoice','invoice_key','invoice_item','receipt','receipt_key']}
r = dict(status='INTENT_NATIVE_SALES_BRIDGE_AND_DISTINCT_ACCOUNTS', operation=p['operation'],
         ids=ids, steps={}, intents=[], current=None, full_ci=False, beta_touched=False,
         scope='sales_receive; distinct unbilled12002 to AR12001 invoice, source unchanged')
mutex = RLock()

def save():
    with mutex:
        out.write_text(json.dumps(r, indent=2, default=str) + '\n')

def staff(who='b'):
    role = 'lajur_pilot_' + who
    return psycopg.connect(host='lajur-fixture68.railway.internal', hostaddr='127.0.0.1',
        dbname='postgres', user=role, password=auth['db_passwords'][role],
        sslmode='verify-full', sslrootcert='/tmp/lajur-native68/public-ca.pem',
        connect_timeout=3, autocommit=True,
        options='-c statement_timeout=12000 -c lock_timeout=10000')

owner = psycopg.connect(host='/var/run/postgresql', user='postgres', dbname='postgres',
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
 with staff()as c,staff('a')as other:
  who=c.execute("SELECT session_user,current_user,k.perusahaan_id::text,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()),(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date::text FROM lajur.konteks()k").fetchone();assert who[:4]==('lajur_pilot_b','lajur_pilot_b',company,True);day=who[4]
  assert c.execute('SELECT lajur.registri_inti_keuangan74()').fetchone()==(p['module_sha'],)
  assert c.execute("SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid='lajur.simpan_penerimaan47(uuid,uuid,integer,uuid,text,jsonb,text)'::regprocedure").fetchone()==(p['bridge_body'],)
  before=book(c);assert Decimal(before['stock'][0])==0 and int(before['stock'][1])==0;original_journals=journals();r['before']=before;r['original_journals']=original_journals;save()
  raw=normal.normalize_return(dict(tanggal=day,alasan='Pembanding invoice akun berbeda',akun_kredit='',referensi_pajak='',tanggal_pajak='',dokumen_pajak_sah=False,item=[dict(sumber=sj['registered_source'],jumlah='4',gudang=source_ids['warehouse'],kondisi='layak_jual')]))
  ret=dict(source=ref,akar=ids['return'],raw=raw);pv=call(c,'unbilled_return_preview','pratinjau_retur_sumber74',ret);assert pv['data']['snapshot']['total_minor']==80000
  ret.update(key=ids['return_key'],fp=pv['data']['fingerprint']);r['return_command']=ret;save();ra=call(c,'unbilled_return','simpan_retur_sumber74',ret)
  returned=book(c);assert Decimal(returned['stock'][0])==4 and int(returned['stock'][1])==52000 and int(returned['gl']['12002'])==120000
  sources=call(c,'invoice_sources','rincian_sumber_tagihan53',dict(ids=[sj['version']]))['data'];source,=sources['pengiriman'];assert Decimal(source['jumlah_tersisa'])==6
  order=sources['pesanan']['snapshot']['isian'];row=copy.deepcopy(source['isian_item']);row.update(id=ids['invoice_item'],jumlah='6');tax=(source['snapshot'].get('pajak47')or{}).get('pajak')or{};row['versi_ppn']=tax.get('versi_id','')
  invoice_raw={k:copy.deepcopy(order[k])for k in normal.commercial.HEADER if k!='item'};invoice_raw.update(mode='dari_pengiriman',gudang='',tanggal=max(day,source['tanggal']),jatuh_tempo=max(day,source['jatuh_tempo']),akun_piutang='12001',item=[row],akun_pendapatan=[dict(item=ids['invoice_item'],akun=source['akun_pendapatan'])],sumber=[dict(item=ids['invoice_item'],pengiriman=source['id'],jumlah='6')],alokasi_dp=[],tanggal_pajak='',kejadian_pajak='',alasan_penyesuaian='');invoice_raw=normal.normalize_invoice(invoice_raw)
  invoice=dict(akar=ids['invoice'],revisi=0,raw=invoice_raw);pv=call(c,'invoice_preview','pratinjau_tagihan47',invoice);snap=pv['data']['snapshot'];assert snap['total_minor']==120000 and snap['total_hpp_minor']==0 and snap['gerakan_biaya']==[]
  invoice.update(key=ids['invoice_key'],fp=pv['data']['fingerprint']);r['invoice_command']=invoice;save();ia=call(c,'invoice','simpan_tagihan47',invoice);after_invoice=book(c)
  assert after_invoice['stock']==returned['stock']and after_invoice['source_hash']==before['source_hash']
  assert int(after_invoice['gl']['12001'])==120000 and int(after_invoice['gl']['12002'])==0
  assert all(after_invoice['gl'].get(k,'0')==returned['gl'].get(k,'0')for k in set(returned['gl'])|set(after_invoice['gl'])if k not in['12001','12002'])
  r['after_invoice']=after_invoice;save();no_change('invoice_known_replay',c,QUERY,('simpan_tagihan47',Jsonb(invoice)),expected=ia)
  raw_receipt=normal.normalize_receipt(dict(tanggal=day, rekening='11001',jumlah='400',referensi='Penerimaan bridge bersama',alokasi_item=[dict(item=ids['invoice_item'],jumlah='400')]))
  receipt=dict(tagihan=ids['invoice'],akar=ids['receipt'],revisi=0,aksi='buat',raw=raw_receipt);pv=call(c,'receive_preview','pratinjau_penerimaan47',receipt);assert pv['data']['snapshot']['total_minor']==40000
  receipt.update(key=ids['receipt_key'],fp=pv['data']['fingerprint']);r['receipt_command']=receipt;save();ack=dual_same_key(c,'sales_receive_overlap',QUERY,('simpan_penerimaan47',Jsonb(receipt)))
  after=book(c);assert after['stock']==after_invoice['stock']and after['source_hash']==before['source_hash']
  assert int(after['gl']['12001'])==80000 and int(after['gl']['11001'])-int(after_invoice['gl'].get('11001','0'))==40000
  assert all(after['gl'].get(k,'0')==after_invoice['gl'].get(k,'0')for k in set(after['gl'])|set(after_invoice['gl'])if k not in['12001','11001'])
  no_change('receive_known_replay',c,QUERY,('simpan_penerimaan47',Jsonb(receipt)),expected=ack)
  changed=copy.deepcopy(receipt);changed['raw']['jumlah']='400.01';changed['raw']['alokasi_item'][0]['jumlah']='400.01';no_change('receive_key_payload_collision',c,QUERY,('simpan_penerimaan47',Jsonb(changed)),reject=True)
  no_change('receive_other_company',other,QUERY,('simpan_penerimaan47',Jsonb(receipt)),reject=True)
  pos=call(c,'invoice_position','posisi_tagihan47',dict(akar=ids['invoice']))['data'];assert pos['sisa_minor']==80000 and pos['penerimaan_minor']==40000
  final_journals=journals();assert len(final_journals)==len(original_journals)+3 and all(final_journals.get(k)==v for k,v in original_journals.items())
  assert owner.execute('SELECT NOT EXISTS(SELECT FROM lajur.baris_jurnal GROUP BY perusahaan_id,jurnal_id HAVING sum(debit)<>sum(kredit))').fetchone()==(True,)
  r.update(status='PASS_DISTINCT_UNBILLED_AR_INVOICE_AND_SALES_RECEIVE_NATIVE_BRIDGE',after=after,source_unchanged=True,stock_hpp_not_reposted_by_invoice_or_receipt=True,old_journals_unchanged=True,new_journals=3,limits=['Same-day no-tax shipment invoice','Return lifecycle already proven is not repeated','Not browser or hosted']);r['current']=None;save();print(json.dumps({k:v for k,v in r.items()if k not in['steps','intents','original_journals']}))
except BaseException as e:r.update(status='STOP_RECONCILE_NATIVE_SALES_BRIDGE_NO_RETRY',error_type=type(e).__name__,error=str(e));save();raise
finally:owner.close()
'''
o.write_text(json.dumps(dict(status='INTENT_NATIVE_SALES_BRIDGE',operation=m['operation']),indent=2)+'\n');x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',CHILD],input=json.dumps(dict(operation=m['operation'],source=source,module_sha=gate.MIGRATION_SHA,bridge_body=hashlib.sha256(row['new'].encode()).hexdigest(),normalizers=normalizers)),text=True,capture_output=True,timeout=110);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr);z=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/native-payment74-sales.json'],text=True,capture_output=True,timeout=10);r=json.loads(z.stdout)if z.returncode==0 else dict(status='STOP_READBACK_REQUIRED',error=x.stderr[-1500:]);o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in['steps','intents','original_journals','return_command','invoice_command','receipt_command']}));raise SystemExit(x.returncode)
