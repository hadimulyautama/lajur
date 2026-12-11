"""QA-only service receipt/correction delta; no database access on import.

Default prints a plan. Root reviews and runs --run-owned-fixture only after
draining the owned integrated2 runtime. Reuse the finite PAY/REV harness helpers;
do not import or execute its fixture launcher. All new financial calls use the
public native interfaces. No role switching, private helper execution or grants.
"""
from pathlib import Path
import argparse, ast, hashlib, json, re, subprocess, sys

W = Path(__file__).resolve().parents[2]
Q = W / 'docs/qa/direct_return74'
COMMON = Path(__file__).with_name('native_payment_bridges74_draft.py')
HELPERS = ('save', 'staff', 'facts', 'journals', 'intent', 'sole', 'no_change', 'dual_same_key')

HEAD = r'''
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
out = root / 'native-service74-v2.json'
assert not out.exists(), 'Read previous service receipt before any retry'
auth = json.loads((root / 'auth.private.json').read_text())
ids = p['previous']['ids']
r = dict(status='INTENT_SERVICE_RECEIVE_AND_CORRECT_ONLY', operation=p['operation'],
         ids=ids, steps={}, intents=[], current=None, full_ci=False, beta_touched=False,
         synthetic_tax='11% inclusive fixture configuration; not an HMU tax policy or external tax invoice')
mutex = RLock()
owner = psycopg.connect(host='/var/run/postgresql', user='postgres', dbname='postgres',
    autocommit=True, options='-c default_transaction_read_only=on -c statement_timeout=12000')
'''

BODY = r'''
RECEIVE = 'SELECT lajur.terima_faktur_jasa(%s,%s,%s,%s,%s)'
CORRECT = 'SELECT lajur.koreksi_penerimaan_jasa(%s,%s,%s,%s,%s,%s,%s)'

def lines(c, journal):
    return sorted(c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s', (journal,)).fetchall())

def invoice_proof():
    with owner.transaction():
        owner.execute('SET TRANSACTION READ ONLY')
        return owner.execute("""SELECT jsonb_build_object('invoice',to_jsonb(f),
          'journal',(SELECT jsonb_agg(to_jsonb(b)ORDER BY b.urutan)FROM lajur.baris_jurnal b
             WHERE(b.perusahaan_id,b.jurnal_id)=(f.perusahaan_id,f.jurnal_id)))
          FROM lajur.faktur_jasa f WHERE(f.perusahaan_id,f.id)=(%s,%s)""",
          (r['company'], ids['invoice'])).fetchone()[0]

def receipt_proof(journal):
    # Privileged observer only reads the original row; cannot write any table.
    return owner.execute("""SELECT to_jsonb(t)FROM lajur.terima_faktur_jasa t
        WHERE(t.perusahaan_id,t.jurnal_id)=(%s,%s)""", (r['company'], journal)).fetchone()[0]

def outstanding(c):
    # Genuine role/public signed-event view, not the uncorrected raw receipt sum.
    total = c.execute('SELECT coalesce(sum(jumlah),0)FROM lajur.peristiwa_penerimaan_jasa WHERE faktur_id=%s',
                      (ids['invoice'],)).fetchone()[0]
    return 100000 - int(total)

def linked_ar(c, journal_ids):
    return int(c.execute("""SELECT coalesce(sum(debit::numeric-kredit::numeric),0)
        FROM lajur.baris_jurnal WHERE akun='1200'AND jurnal_id=ANY(%s::uuid[])""",
        ([str(x) for x in journal_ids],)).fetchone()[0])

save()
try:
    assert owner.execute("SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()").fetchone() == (0,), 'Drain runtime/worker first'
    assert owner.execute("SELECT current_setting('server_version_num')").fetchone() == ('180007',)
    with staff() as a, staff('b') as b:
        identity = a.execute("""SELECT jsonb_build_object('company',k.perusahaan_id,'actor',k.pengguna_id,
          'day',(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date,'session',session_user,'current',current_user,
          'tls',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()),
          'registry',lajur.registri_inti_keuangan74())FROM lajur.konteks()k""").fetchone()[0]
        assert identity['session'] == identity['current'] == 'lajur_pilot_a' and identity['tls'] is True
        assert identity['registry'] == p['module_sha256']
        r.update(identity=identity, company=identity['company'], actor=identity['actor'])
        day = identity['day']
        assert a.execute('SELECT lajur.periode_jurnal_manual35(%s)', (day,)).fetchone() == (True,)
        assert a.execute("SELECT current_setting('transaction_isolation')").fetchone() == ('read committed',)
        for signature, expected in p['bridge_functions'].items():
            assert a.execute("SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure(%s)",
                             (signature,)).fetchone() == (expected,), 'Effective service bridge source differs'
        codes = ['1110', '1130', '1200', '4100', '2291']
        available = a.execute("SELECT kode FROM lajur.rekening WHERE aktif AND kode=ANY(%s)ORDER BY kode", (codes,)).fetchall()
        assert [x[0] for x in available] == sorted(codes), 'Expected synthetic chart unavailable; stop before any master/financial call'
        units = a.execute("SELECT kode FROM lajur.satuan WHERE kode IN('jam','unit')ORDER BY CASE WHEN kode='jam'THEN 0 ELSE 1 END").fetchall()
        assert units, 'A genuine existing service base unit is required'
        unit = units[0][0]
        baseline_journals = journals()
        baseline_count = len(baseline_journals)
        baseline_facts = facts()
        save()
        sole(a, 'customer', 'SELECT to_jsonb(lajur.simpan_kontak(' + ','.join(['%s'] * 11) + '))',
             (ids['customer'], 0, ['pelanggan'], 'Pelanggan pengujian penerimaan74',
              'Perusahaan sintetis', 'service74@fixture.invalid', '', 'Lokasi contoh',
              Jsonb({'akun_piutang': '1200'}), '', True))
        sole(a, 'product', 'SELECT to_jsonb(lajur.simpan_produk(' + ','.join(['%s'] * 16) + '))',
             (ids['product'], 0, 'SR74-' + ids['product'][:10], 'Jasa pengujian penerimaan74',
              'jasa', 'Jasa', 'Sumber QA-only', unit, True, False, 1000, None, '4100', None, True, Jsonb([])))
        product_revision = a.execute('SELECT revisi FROM lajur.produk WHERE id=%s', (ids['product'],)).fetchone()[0]
        # Native public catalog writer: a new isolated synthetic version, no mutation of an old tax.
        sole(a, 'tax', 'SELECT to_jsonb(lajur.tambah_versi_pajak(' + ','.join(['%s'] * 17) + '))',
             (ids['tax'], 0, 'SV74-' + ids['tax'][:10].upper(), 'PPN jual fixture penerimaan74', 'jual',
              ids['tax_version'], day, None, 'terutang', 11, 'umum', 1, 1, '2291',
              'https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021',
              'Konfigurasi sintetis untuk regresi penerimaan, bukan kebijakan HMU', False))
        rows = [dict(produk=ids['product'], rev=str(product_revision), qty='1', harga='1000',
                     mode_ppn='termasuk', versi_ppn=ids['tax_version'])]
        result = sole(a, 'invoice_draft', 'SELECT lajur.simpan_faktur_jasa(%s,0,%s,%s,%s,%s,%s,%s)',
                      (ids['invoice'], ids['draft_key'], ids['customer'], day, day,
                       'Invoice uji penerimaan74, harga termasuk pajak', Jsonb(rows)))
        assert str(result) == ids['invoice']
        invoice_journal = sole(a, 'invoice_post', 'SELECT lajur.posting_faktur_jasa(%s,1,%s)',
                               (ids['invoice'], ids['post_key']))
        frozen = invoice_proof()
        assert frozen['invoice']['total'] == 100000
        assert lines(a, invoice_journal) == [('1200', 100000, 0), ('2291', 0, 9910), ('4100', 0, 90090)]
        assert outstanding(a) == 100000
        after_post = journals()
        assert len(after_post) == baseline_count + 1
        assert all(after_post.get(k) == v for k, v in baseline_journals.items())
        # First positive receipt is also the controlled same-key overlap proof.
        a_args = (ids['invoice'], ids['receive_a'], day, '1110', 40000)
        receipt_a = dual_same_key(a, 'receive_a_overlap', RECEIVE, a_args)
        assert outstanding(a) == linked_ar(a, [invoice_journal, receipt_a]) == 60000
        assert lines(a, receipt_a) == [('1110', 40000, 0), ('1200', 0, 40000)]
        after_a = journals()
        assert len(after_a) == baseline_count + 2
        no_change('receive_a_explicit_replay', a, RECEIVE, a_args, expected=receipt_a)
        no_change('receive_a_changed_amount', a, RECEIVE, (*a_args[:-1], 40001), reject=True)
        no_change('receive_a_other_company', b, RECEIVE, a_args, reject=True)
        b_args = (ids['invoice'], ids['receive_b'], day, '1130', 10000)
        receipt_b = sole(a, 'receive_b_once', RECEIVE, b_args)
        assert outstanding(a) == linked_ar(a, [invoice_journal, receipt_a, receipt_b]) == 50000
        original_b = receipt_proof(receipt_b)
        original_a = receipt_proof(receipt_a)
        before_correct = journals()
        assert len(before_correct) == baseline_count + 3
        assert frozen == invoice_proof()
        # No private helper is called. Fingerprint is produced from the public native snapshot.
        snap, fingerprint = a.execute("""SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')
             FROM(SELECT lajur.snapshot_koreksi_penerimaan(%s,%s)s)x""",
             (ids['invoice'], receipt_a)).fetchone()
        r['steps']['correction_snapshot'] = dict(snapshot=snap, fingerprint=fingerprint)
        save()
        assert int(snap['jumlah']) == 40000 and int(snap['total']) == 100000
        args = (ids['invoice'], str(receipt_a), ids['correction_key'], fingerprint,
                '1110', 30000, 'Koreksi nominal penerimaan uji dari400 ke300')
        replacement = dual_same_key(a, 'correct_a_overlap', CORRECT, args)
        # Owner observes only the specific new correction; actual report is read by the genuine role.
        correction = owner.execute("""SELECT jsonb_build_object('id',id,'original',asal_id,
           'mirror',pembalik_id,'replacement',pengganti_id,'version',versi)
           FROM lajur.koreksi_penerimaan_jasa WHERE(perusahaan_id,permintaan_id)=(%s,%s)""",
           (r['company'], ids['correction_key'])).fetchone()[0]
        assert correction['original'] == str(receipt_a) and correction['replacement'] == str(replacement)
        assert correction['version'] == 2
        mirror = correction['mirror']
        assert lines(a, mirror) == [('1110', 0, 40000), ('1200', 40000, 0)]
        assert lines(a, replacement) == [('1110', 30000, 0), ('1200', 0, 30000)]
        links = [invoice_journal, receipt_a, receipt_b, mirror, replacement]
        assert outstanding(a) == linked_ar(a, links) == 60000
        assert frozen == invoice_proof() and original_a == receipt_proof(receipt_a) and original_b == receipt_proof(receipt_b)
        assert owner.execute("""SELECT count(*)FROM lajur.reservasi_koreksi_penerimaan
             WHERE(perusahaan_id,koreksi_id)=(%s,%s)""", (r['company'], correction['id'])).fetchone() == (3,)
        after = journals()
        assert len(after) == baseline_count + 5
        assert all(after.get(k) == v for k, v in before_correct.items())
        no_change('correct_a_explicit_replay', a, CORRECT, args, expected=replacement)
        no_change('correct_a_changed_amount', a, CORRECT, (*args[:5], 30001, args[6]), reject=True)
        no_change('correct_a_other_company', b, CORRECT, args, reject=True)
        # A's original receive request remains a historical receipt after its correction.
        no_change('receive_a_replay_after_correction', a, RECEIVE, a_args, expected=receipt_a)
        assert outstanding(a) == 60000 and original_b == receipt_proof(receipt_b)
        assert frozen == invoice_proof()
        final_facts = facts()
        # Service flow must not mutate any pre-existing stock/cost/lot facts.
        unchanged_physical = [n for n in ['dokumen_fisik_stok', 'dokumen_biaya_stok', 'alokasi_biaya_stok',
                               'baris_lot72', 'peristiwa_penjualan47', 'gerakan_penjualan47']
                               if n in baseline_facts['tables']]
        assert unchanged_physical
        assert all(final_facts['tables'][n] == baseline_facts['tables'][n] for n in unchanged_physical)
        assert owner.execute('SELECT NOT EXISTS(SELECT FROM lajur.baris_jurnal GROUP BY perusahaan_id,jurnal_id HAVING sum(debit)<>sum(kredit))').fetchone() == (True,)
        r.update(status='PASS_NATIVE_SERVICE_RECEIVE_CORRECT_OVERLAP_REPLAY',
                 source_total_minor=100000, income_minor=90090, vat_minor=9910,
                 received_a_minor=40000, received_b_minor=10000, corrected_a_minor=30000,
                 outstanding_minor=60000, original_b_immutable=True, invoice_income_vat_immutable=True,
                 old_journals_immutable=True, new_journals=5, physical_tables_exact=unchanged_physical,
                 limits=['Two service bridges only; no purchase or modern sales receipt proof',
                         'No new period/revocation/fault injection or HTTP/browser tests',
                         'No external tax invoice; active shared fixture is not removed here'])
        r['current'] = None
        save()
        print(json.dumps({k:v for k,v in r.items()if k not in ['steps', 'intents']}))
except BaseException as e:
    r.update(status='STOP_RECONCILE_SERVICE_BRIDGES_NO_RETRY', error_type=type(e).__name__, error=str(e))
    save()
    raise
finally:
    owner.close()
'''

def build_child():
    """Reuse QA helpers by their exact source text, without importing a launcher."""
    parent = ast.parse(COMMON.read_text())
    common_child = next(ast.literal_eval(n.value) for n in parent.body if isinstance(n, ast.Assign)
                        and any(isinstance(t, ast.Name) and t.id == 'CHILD' for t in n.targets))
    parsed = ast.parse(common_child)
    functions = {n.name: ast.get_source_segment(common_child, n) for n in parsed.body if isinstance(n, ast.FunctionDef)}
    assert all(n in functions for n in HELPERS)
    child = HEAD + '\n\n'.join(functions[n] for n in HELPERS) + '\n' + BODY
    ast.parse(child)
    return child

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-owned-fixture', action='store_true')
    args = parser.parse_args()
    if not args.run_owned_fixture:
        print(json.dumps(dict(status='DRAFT_SERVICE_PLAN_NOT_EXECUTED',
            scope='genuine new service invoice1000 including synthetic11% VAT; A400+B100 -> correctA300',
            cases=['receive same-key observed lock wait', 'correct same-key observed lock wait',
                   'exact replay and changed payload/tenant rejection', 'original B/invoice/income/VAT immutable',
                   'signed receipt view and linked AR600', 'one receipt and two correction journals only'],
            public_period_oracle='lajur.periode_jurnal_manual35(date)',
            limits=['No fullCI', 'No private financial helper execution', 'No other payment journey']), indent=2))
        return
    manifest = json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text())
    assert manifest['status'] == 'ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION'
    sys.path[:0] = [str(W/'rebuild')]
    from app import financial_startup74 as gate
    assert gate.pinned()
    previous=json.loads((Q/'PAYMENT74-NATIVE-SERVICE.json').read_text());assert previous['intents']==[]and previous['error']=='Expected synthetic chart unavailable; stop before any master/financial call'
    out = Q/'PAYMENT74-NATIVE-SERVICE-v2.json'
    assert not out.exists(), 'Read old receipt before retry'
    bridge_path = W/'backend/migrations/0074_financial_replay_bridge.sql'
    assert hashlib.sha256(bridge_path.read_bytes()).hexdigest() == 'c43cd6161a2989022f52fd8f851fe09726c8a63ee01533339b2cf1840db104b4'
    rows = json.loads(re.search(r'\$sealed74\$(.*?)\$sealed74\$', bridge_path.read_text(), re.S).group(1))
    needed = ('lajur.terima_faktur_jasa(', 'lajur.koreksi_penerimaan_jasa(')
    hashes = {x['signature']: hashlib.sha256(x['new'].encode()).hexdigest()
              for x in rows if x['signature'].startswith(needed)}
    assert len(hashes) == 2
    docker = ['/usr/local/bin/docker', '--context', 'desktop-linux']
    meta = json.loads(subprocess.check_output(docker+['inspect', manifest['container']]))[0]
    assert meta['Id'] == manifest['container']
    assert meta['Config']['Labels'] == {'lajur.fixture': 'synthetic', 'lajur.operation': manifest['operation'], 'lajur.owner': 'root'}
    assert meta['HostConfig']['NetworkMode'] == 'none' and not meta['HostConfig']['PortBindings']
    child = build_child()
    dep_sha = hashlib.sha256(COMMON.read_bytes()).hexdigest()
    payload = dict(operation=manifest['operation'], module_sha256=gate.MIGRATION_SHA, bridge_functions=hashes,previous=previous)
    out.write_text(json.dumps(dict(status='INTENT_NATIVE_SERVICE_BRIDGES', operation=manifest['operation'],
        harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), shared_qa_helpers_sha256=dep_sha,
        child_sha256=hashlib.sha256(child.encode()).hexdigest()), indent=2)+'\n')
    result = subprocess.run(docker+['exec','-i','-u','postgres',manifest['container'],'/usr/local/bin/python','-B','-c',child],
                            input=json.dumps(payload), capture_output=True, text=True, timeout=115)
    out.with_suffix('.stdout.log').write_text(result.stdout)
    out.with_suffix('.stderr.log').write_text(result.stderr)
    readback = subprocess.run(docker+['exec',manifest['container'],'cat',
        '/var/lib/postgresql/return74-bootstrap/native-service74-v2.json'],capture_output=True,text=True,timeout=10)
    value = json.loads(readback.stdout)if readback.returncode==0 else dict(status='STOP_READBACK_REQUIRED')
    value.update(operation=manifest['operation'], exit=result.returncode,
                 shared_qa_helpers_sha256=dep_sha, child_sha256=hashlib.sha256(child.encode()).hexdigest())
    out.write_text(json.dumps(value,indent=2,default=str)+'\n')
    print(json.dumps({k:v for k,v in value.items()if k not in ['steps','intents']}))
    raise SystemExit(result.returncode)

if __name__ == '__main__':
    main()
