"""QA-only draft: close native expense PAY/REV replay bridges in the owned lab.

Default mode prints the remaining plan and does not access Docker or a database.
Root must review, drain the shared fixture and explicitly use --run-owned-fixture.
Never import or rerun this file to recover an uncertain financial outcome: read
the parent and child receipts first. No app code, grants or hosted data changes.
"""
from pathlib import Path
import argparse, hashlib, json, re, subprocess, sys

W = Path(__file__).resolve().parents[2]
Q = W / 'docs/qa/direct_return74'
REMAINING = {
    'purchase_payment': {
        'public_interfaces': [
            'lajur.snapshot_pembayaran_pembelian(uuid,uuid,date,text,bigint,text)',
            'lajur.simpan_pembayaran_pembelian(uuid,uuid,uuid,text,date,text,bigint,text)',
            'lajur.snapshot_hapus_pembayaran_pembelian(uuid,uuid,uuid,text)',
            'lajur.simpan_hapus_pembayaran_pembelian(uuid,uuid,uuid,uuid,text,text)',
        ],
        'proof': 'Use an owned manifest-pinned recognized invoice, original snapshot fingerprint and genuine company login. PAY and reversal both reach _simpan_pembayaran27. For each, exact dual-connection request must return one payment/journal, then explicit replay and changed payload must leave all facts fixed.',
        'source': 'rebuild/migrations/0027_pembayaran_pembelian.sql; effective65/73 source captured in PAYMENT73-FUNCTIONS.json',
    },
    'service_receive_and_correct': {
        'public_interfaces': [
            'lajur.simpan_faktur_jasa(uuid,integer,uuid,uuid,date,date,text,jsonb)',
            'lajur.posting_faktur_jasa(uuid,integer,uuid)',
            'lajur.terima_faktur_jasa(uuid,uuid,date,text,bigint)',
            'lajur.snapshot_koreksi_penerimaan(uuid,uuid)',
            'lajur.koreksi_penerimaan_jasa(uuid,uuid,uuid,text,text,bigint,text)',
        ],
        'proof': 'Create a minimal genuine service invoice only if no suitable manifest-pinned source exists. Receive A400 and B100 against1000, correct A400 to300: AR600, B unchanged, original income/VAT unchanged. First A receipt and correction use controlled duplicate-key overlap; preserve the three reserved correction keys. Do not invent a fingerprint: hash the native snapshot text. Replay/collision and cross-company rejection leave all facts fixed.',
        'source': 'rebuild/tests/faktur_jasa_pg.py; rebuild/tests/penerimaan_koreksi_pg.py; do not import their top-level fixture launchers',
    },
    'sales_receive': {
        'public_interfaces': ["lajur.permintaan_penjualan56('pratinjau_penerimaan47',jsonb)", "lajur.permintaan_penjualan56('simpan_penerimaan47',jsonb)"],
        'preview_envelope': ['tagihan', 'akar', 'revisi', 'aksi', 'raw'],
        'save_envelope': ['tagihan', 'akar', 'revisi', 'key', 'aksi', 'raw', 'fp'],
        'proof': 'Dispatcher names and closed envelope above were checked statically on exact entry56 source. Read the native raw DTO before execution. Use one owned, current unpaid modern47 invoice. The dispatcher must call simpan_penerimaan47 with a genuine principal; never fabricate invoice/event rows. Same key/body overlap -> one event/journal; payload or company change rejected; stock/HPP and income/VAT unchanged. This draft does not implement this journey.',
        'source': 'backend/migrations/0074_sales_return_entry.sql; native49/56; no private function execution',
    },
}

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
out = root / 'native-payment74-biaya-v2.json'
assert not out.exists(), 'Read existing financial receipt before continuing'
auth = json.loads((root / 'auth.private.json').read_text())
ids = p['previous']['ids']
r = dict(status='INTENT_NATIVE_EXPENSE_BRIDGES_ONLY', operation=p['operation'],
         ids=ids, steps={}, intents=[], current=None, full_ci=False, beta_touched=False,
         scope='expense_pay and expense_reverse only; other four bridges remain pending')
mutex = RLock()

def save():
    with mutex:
        out.write_text(json.dumps(r, indent=2, default=str) + '\n')

def staff(who='a'):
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

def staff_state(c):
    return c.execute("SELECT urutan,jumlah,dibayar FROM lajur.item_biaya_terbaca WHERE dokumen_id=%s ORDER BY urutan", (ids['document'],)).fetchall()

PAY = 'SELECT lajur.bayar_item_biaya(%s,%s::smallint,%s,%s,%s,%s)'
REV = 'SELECT lajur.balik_pembayaran_item_biaya(%s,%s,%s,%s,%s)'
save()
try:
    assert owner.execute("SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()").fetchone() == (0,), 'Drain existing runtime/worker connections before this finite QA'
    assert owner.execute("SELECT current_setting('server_version_num')").fetchone() == ('180007',)
    with staff() as a, staff('b') as b:
        identity = a.execute("""SELECT jsonb_build_object('company',k.perusahaan_id,'actor',k.pengguna_id,
          'day',(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date,'session',session_user,'current',current_user,
          'tls',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()),
          'registry',lajur.registri_inti_keuangan74())FROM lajur.konteks()k""").fetchone()[0]
        assert identity['session'] == identity['current'] == 'lajur_pilot_a' and identity['tls'] is True
        assert identity['registry'] == p['module_sha256']
        r['identity'] = identity
        r['company'] = identity['company']
        r['actor'] = identity['actor']
        day = identity['day']
        assert a.execute("SELECT lajur.periode_jurnal_manual35(%s::date)", (day,)).fetchone() == (True,)
        for name, expected in p['bridge_functions'].items():
            observed = a.execute("SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure(%s)", (name,)).fetchone()
            assert observed == (expected,), 'Effective expense bridge body differs'
        required = ['1110', '2100', '5600']
        available = a.execute("SELECT kode FROM lajur.rekening WHERE aktif AND kode=ANY(%s)ORDER BY kode", (required,)).fetchall()
        assert [x[0] for x in available] == sorted(required), 'Required synthetic chart is not available; no master changes have happened'
        assert not a.execute("SELECT has_function_privilege(current_user,'lajur._replay_pelunasan74(text,uuid,uuid,uuid,jsonb,text)','EXECUTE')").fetchone()[0]
        assert not b.execute("SELECT has_function_privilege(current_user,'lajur._replay_pelunasan74(text,uuid,uuid,uuid,jsonb,text)','EXECUTE')").fetchone()[0]
        baseline = journals()
        baseline_count = len(baseline)
        save()
        sole(a, 'supplier', 'SELECT to_jsonb(lajur.simpan_kontak(' + ','.join(['%s'] * 11) + '))',
             (ids['supplier'], 0, ['pemasok'], 'Pemasok uji replay Biaya', 'Perusahaan sintetis',
              'expense74@fixture.invalid', '', 'Lokasi contoh', Jsonb({'akun_utang': '2100'}), '', True))
        items = [dict(penerima=ids['supplier'], uraian='Item ' + label, akun_beban='5600',
                 mode_bayar='terutang', akun_kas='', jatuh_tempo=day, jumlah='111000',
                 tag=['replay74'], mode_pajak='tanpa_pajak', versi_pajak='') for label in ['A', 'B']]
        revision = sole(a, 'draft', "SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,%s,%s)",
                        (ids['document'], ids['draft_key'], day, 'QA native replay74', Jsonb(items)))
        journal = sole(a, 'source_post', 'SELECT lajur.posting_multibaris_biaya(%s,%s,%s)',
                       (ids['document'], revision, ids['post_key']))
        assert staff_state(a) == [(1, 11100000, 0), (2, 11100000, 0)]
        source_journals = journals()
        assert len(source_journals) == baseline_count + 1
        assert all(source_journals.get(k) == v for k, v in baseline.items())
        pay_args = (ids['document'], 1, ids['pay_key'], day, '1110', 3000000)
        payment = dual_same_key(a, 'expense_pay_overlap', PAY, pay_args)
        assert staff_state(a) == [(1, 11100000, 3000000), (2, 11100000, 0)]
        paid_journals = journals()
        assert len(paid_journals) == baseline_count + 2
        assert all(paid_journals.get(k) == v for k, v in source_journals.items())
        assert sorted(a.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s', (payment,)).fetchall()) == [('1110', 0, 3000000), ('2100', 3000000, 0)]
        no_change('pay_explicit_replay', a, PAY, pay_args, expected=payment)
        no_change('pay_changed_amount', a, PAY, (*pay_args[:-1], 3000001), reject=True)
        no_change('pay_changed_item', a, PAY, (ids['document'], 2, *pay_args[2:]), reject=True)
        no_change('pay_other_company', b, PAY, pay_args, reject=True)
        reverse_args = (ids['document'], str(payment), ids['reverse_key'], day, 'Pembalik pembayaran uji replay74')
        reversal = dual_same_key(a, 'expense_reverse_overlap', REV, reverse_args)
        assert staff_state(a) == [(1, 11100000, 0), (2, 11100000, 0)]
        after_reverse = journals()
        assert len(after_reverse) == baseline_count + 3
        assert all(after_reverse.get(k) == v for k, v in paid_journals.items())
        assert sorted(a.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s', (reversal,)).fetchall()) == [('1110', 3000000, 0), ('2100', 0, 3000000)]
        no_change('reverse_explicit_replay', a, REV, reverse_args, expected=reversal)
        no_change('reverse_changed_reason', a, REV, (*reverse_args[:-1], 'Alasan berbeda pada key sama'), reject=True)
        no_change('reverse_other_company', b, REV, reverse_args, reject=True)
        # The original payment's key must remain a successful historical receipt after its reversal.
        no_change('pay_replay_after_reversal', a, PAY, pay_args, expected=payment)
        assert owner.execute('SELECT NOT EXISTS(SELECT FROM lajur.baris_jurnal GROUP BY perusahaan_id,jurnal_id HAVING sum(debit)<>sum(kredit))').fetchone() == (True,)
        r.update(status='PASS_NATIVE_EXPENSE_PAY_REVERSE_OVERLAP_REPLAY_COLLISIONS',
                 old_journal_hashes_exact=True, new_journals=3, item_b_untouched=True,
                 limits=['Only two of six changed payment functions executed',
                         'No source correction, period change or service/purchase/sales receipt proof',
                         'Not HTTP/browser or hosted; active shared lab remains for package QA'])
        r['current'] = None
        save()
        print(json.dumps({k:v for k,v in r.items() if k not in ['intents', 'steps']}))
except BaseException as e:
    r.update(status='STOP_RECONCILE_NATIVE_EXPENSE_BRIDGES_NO_RETRY',
             error_type=type(e).__name__, error=str(e))
    save()
    raise
finally:
    owner.close()
'''

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-owned-fixture', action='store_true')
    args = parser.parse_args()
    if not args.run_owned_fixture:
        print(json.dumps(dict(status='DRAFT_PLAN_NOT_EXECUTED', first_stage='expense_pay + expense_reverse',
                              remaining=REMAINING), indent=2))
        return
    manifest = json.loads((Q / 'FIXTURE74-SOURCE73-integrated2.json').read_text())
    assert manifest['status'] == 'ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION'
    sys.path[:0] = [str(W / 'rebuild')]
    from app import financial_startup74 as gate
    assert gate.pinned(), 'Final fixture constants are required'
    previous=json.loads((Q/'PAYMENT74-NATIVE-BIAYA.json').read_text());assert previous['intents']==[]and previous['error_type']=='InsufficientPrivilege'
    out = Q / 'PAYMENT74-NATIVE-BIAYA-v2.json'
    assert not out.exists(), 'Read existing receipt; never reissue an uncertain call'
    bridge = (W / 'backend/migrations/0074_financial_replay_bridge.sql').read_text()
    assert hashlib.sha256(bridge.encode()).hexdigest() == 'c43cd6161a2989022f52fd8f851fe09726c8a63ee01533339b2cf1840db104b4'
    rows = json.loads(re.search(r'\$sealed74\$(.*?)\$sealed74\$', bridge, re.S).group(1))
    required = ('lajur.bayar_item_biaya(', 'lajur.balik_pembayaran_item_biaya(')
    hashes = {x['signature']: hashlib.sha256(x['new'].encode()).hexdigest()
              for x in rows if x['signature'].startswith(required)}
    assert len(hashes) == 2
    docker = ['/usr/local/bin/docker', '--context', 'desktop-linux']
    meta = json.loads(subprocess.check_output(docker + ['inspect', manifest['container']]))[0]
    assert meta['Id'] == manifest['container']
    assert meta['Config']['Labels'] == {'lajur.fixture': 'synthetic', 'lajur.operation': manifest['operation'], 'lajur.owner': 'root'}
    assert meta['HostConfig']['NetworkMode'] == 'none' and not meta['HostConfig']['PortBindings']
    payload = dict(operation=manifest['operation'], module_sha256=gate.MIGRATION_SHA, bridge_functions=hashes,previous=previous)
    out.write_text(json.dumps(dict(status='INTENT_NATIVE_EXPENSE_BRIDGES', operation=manifest['operation'],
                                   harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()), indent=2) + '\n')
    result = subprocess.run(docker + ['exec', '-i', '-u', 'postgres', manifest['container'],
                                    '/usr/local/bin/python', '-B', '-c', CHILD],
                            input=json.dumps(payload), text=True, capture_output=True, timeout=110)
    out.with_suffix('.stdout.log').write_text(result.stdout)
    out.with_suffix('.stderr.log').write_text(result.stderr)
    readback = subprocess.run(docker + ['exec', manifest['container'], 'cat',
                                      '/var/lib/postgresql/return74-bootstrap/native-payment74-biaya-v2.json'],
                              text=True, capture_output=True, timeout=10)
    value = json.loads(readback.stdout) if readback.returncode == 0 else dict(status='STOP_READBACK_REQUIRED')
    value.update(operation=manifest['operation'], exit=result.returncode)
    out.write_text(json.dumps(value, indent=2, default=str) + '\n')
    print(json.dumps({k:v for k,v in value.items() if k not in ['steps', 'intents']}))
    raise SystemExit(result.returncode)

if __name__ == '__main__':
    main()
