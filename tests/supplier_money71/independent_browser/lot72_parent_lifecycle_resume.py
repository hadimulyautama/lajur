"""PREPARED ONLY: one real-frontend lot72 parent, three commands/unique ACKs.

Do not run until root authorizes the calibrated runtime. Default invocation
does not import Browser, inspect Docker, connect, seed or post anything.
All mutations, after explicit authorization, are the user's three UI actions.
Read-only SQL is only an independent oracle on the same approved fixture.
No POST retry, recovery cancel, forced cleanup or automatic resume is provided.
"""
import argparse
import copy
import json
import re
import subprocess
import time
import traceback
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[3]
FOLDER = ROOT / 'docs/qa/paket-pemasok-lot71'
BASE = '/manufaktur/konversi'
API = '/api/v1/inventory/lot-conversions'
MODULE = '9980befa641a64e4e363319aee1c2eb94e39c92af87dad8fb739ab5dcf69f741'
DATABASE = 'lajur_lot72_3a1cf21d19ea145f'
CONTAINER = '541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
COMPANY = '831c5c06-9595-4019-b496-bf1d363050a6'
WAREHOUSE = '39f77301-3a3c-4d31-8172-19023901a794'
RAW = '27dc89c8-fb83-4e41-b552-1696963cb99c'
MAIN = 'db2fc7c3-5fac-49c4-96f7-533ce5e63944'
SIDE = '2037370a-ebca-45e7-aded-fb96eb24f0f3'
LOT_A = 'edf6bb00-3523-810c-5fd3-736f5991478d'
LOT_B = '6c357db3-9291-5db9-bbf8-bfa91777f5d1'


def snapshot(browser):
    """Future execution only: genuine existing role, READ ONLY transaction/TLS.

    Deliberately does not reuse independent_browser/read_only.py, whose database
    is supplier71 rather than this lot72 fixture. No privilege or writer calls.
    """
    from native_client import DOCKER
    code = r'''
import json,sys,psycopg
from pathlib import Path
p=json.load(sys.stdin)
auth=json.loads(Path('/tmp/lajur-native68/runtime71/auth.private.json').read_text())
with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname=p['database'],user='lajur_pilot_a',password=auth['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,options='-c default_transaction_read_only=on -c statement_timeout=5000',application_name='qa72-browser-parent-oracle-ro')as c:
 with c.cursor()as q:
  q.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
  q.execute("SELECT current_database(),session_user,current_user,k.perusahaan_id::text,lajur.registri_lot_fisik72()FROM lajur.konteks()k")
  identity=q.fetchone()
  assert identity==(p['database'],'lajur_pilot_a','lajur_pilot_a',p['company'],p['module'])and c.pgconn.ssl_in_use
  q.execute("""SELECT jsonb_build_object(
    'journals',(SELECT count(*)FROM lajur.jurnal),
    'journal_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY z.id),'[]')::text)FROM lajur.jurnal z),
    'line_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.baris_jurnal z),
    'gl',(SELECT coalesce(jsonb_object_agg(akun,n::text),'{}')FROM(SELECT akun,sum(debit::numeric-kredit::numeric)n FROM lajur.baris_jurnal GROUP BY akun)z),
    'stock',(SELECT coalesce(jsonb_object_agg(k,v),'{}')FROM(SELECT gudang_id::text||':'||produk_id::text k,jsonb_build_object('quantity',sum(perubahan_jumlah)::text,'value',sum(perubahan_nilai)::text)v FROM lajur.peristiwa_stok GROUP BY gudang_id,produk_id)z),
    'assets',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.aset_register z))""")
  result=q.fetchone()[0];q.execute('ROLLBACK')
print(json.dumps(dict(identity=identity,tls=True,read_only=True,all_connections_closed=True,**result),default=str))
'''
    result = subprocess.run(DOCKER + ['exec', '-i', browser.rpc.cid, '/usr/local/bin/python', '-B', '-c', code], input=json.dumps(dict(database=DATABASE, company=COMPANY, module=MODULE)).encode(), capture_output=True, timeout=15)
    if result.returncode:
        raise RuntimeError('Read-only oracle failed; stop without another command: ' + result.stderr.decode()[-1600:])
    return json.loads(result.stdout)


def normalized(stock):
    return {key: {field: str(Decimal(value[field]).normalize()) for field in ('quantity', 'value')} for key, value in stock.items() if Decimal(value['quantity']) or Decimal(value['value'])}


def stock_row(image, product):
    row = image['stock'].get(WAREHOUSE + ':' + product, {})
    return Decimal(row.get('quantity', '0')), Decimal(row.get('value', '0'))


def unchanged_books(before, after):
    for key in ('journals', 'journal_digest', 'line_digest', 'gl', 'assets'):
        assert before[key] == after[key], (key, before[key], after[key])
    assert after['journals'] == 78, 'Same account1300 means zero new journal headers; do not demand four journals'


def effects(before, after, active):
    unchanged_books(before, after)
    expected = copy.deepcopy(before['stock'])
    for product, quantity, value in ((RAW, '-1', '-600000'), (MAIN, '0.67', '600000'), (SIDE, '0.1', '0')):
        old_q, old_v = stock_row(before, product)
        q, v = (Decimal(quantity), Decimal(value)) if active else (Decimal(0), Decimal(0))
        expected[WAREHOUSE + ':' + product] = dict(quantity=str(old_q + q), value=str(old_v + v))
    assert normalized(after['stock']) == normalized(expected), 'Unexpected stock/value movement, including unrelated products/warehouses'


def money(minor):
    n = int(minor)
    return ('−' if n < 0 else '') + 'Rp' + format(abs(n) // 100, ',').replace(',', '.') + ',' + str(abs(n) % 100).zfill(2)


def latest_get(b, path):
    return next(row['body'] for row in reversed(b.rep['api_get']) if row['path'] == API + path and row['status'] == 200)


def api_get(b, path):
    # Verification read through the authenticated browser and closed proxy, not
    # a forged role/session or a POST outside the form.
    value = b.page.evaluate("""async ({url,company})=>{const r=await fetch(url,{method:'GET',credentials:'same-origin',cache:'no-store',headers:{Accept:'application/json','X-Lajur-Company':company}});return {status:r.status,body:await r.json()};}""", dict(url=API + path, company=COMPANY))
    assert value['status'] == 200, value
    return value['body']


def current_lots(b):
    lots = {}
    for page in range(1, 21):
        result = api_get(b, '/lots?' + urlencode(dict(warehouse_id=WAREHOUSE, product_id=RAW, q='', page=page, per_page=20)))
        for lot in result['items']:
            assert lot['warehouse']['value'] == WAREHOUSE and lot['product']['value'] == RAW
            lots[lot['lot_id']] = lot
        if not result['pagination']['more']:
            assert LOT_A in lots and LOT_B in lots
            return lots
    raise AssertionError('Bounded lot catalogue exceeded; no transaction launched')


def choose_id(b, label, path, ident):
    box = b.page.get_by_role('combobox', name=label, exact=True)
    box.click()
    try:
        b.page.get_by_role('option').first.wait_for(timeout=10000)
    except Exception:
        group=box.locator('xpath=ancestor::div[contains(@class,"lajur-search-select")]')
        state=group.inner_text()
        assert 'Tidak ada pilihan yang cocok.' in state and not group.get_by_role('alert').count(), state
        assert group.get_by_role('listbox').get_attribute('aria-busy')=='false',state
        search={MAIN:'QA72-db2fc7c3',WAREHOUSE:'GUDANG61'}.get(ident)
        assert search,'No approved normal UI search for this picker'
        b.event('Empty picker observed; normal SKU search',label=label,visible_state=state,search=search,last_gets=b.rep['api_get'][-3:])
        with b.page.expect_response(lambda r:r.request.method=='GET'and urlsplit(r.url).path==API+path):
            box.fill(search)
        b.page.get_by_role('option').first.wait_for(timeout=10000)
    for _ in range(20):
        data = latest_get(b, path)
        item = next((row for row in data['items'] if row['value'] == ident), None)
        if item:
            b.page.get_by_role('option').filter(has_text=item['label']).first.click()
            box.press('Tab')
            return item
        more = b.page.get_by_role('button', name='Muat pilihan berikutnya', exact=True)
        assert more.count() and more.is_enabled(), (label, ident, 'not available through normal catalogue')
        with b.page.expect_response(lambda r: r.request.method == 'GET' and urlsplit(r.url).path == API + path):
            more.click()
    raise AssertionError('Bounded picker pagination exceeded')


def viewport(b, width):
    b.page.set_viewport_size(dict(width=width, height=900 if width > 760 else 844))
    b.width = width
    # strict_origin71 correlation retains one context's launch width/theme;
    # actual viewport is an additional field, not a changing correlation key.
    b.proxy.case.update(viewport_width=width)
    b.rep['active_width'] = width
    b.event('Viewport changed', width=width)


def geometry(b, stage):
    value = b.page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})')
    assert value['scroll'] <= value['width'], (stage, value)
    b.page.screenshot(path=str(b.out / (stage + '-' + str(b.width) + '.png')), full_page=True)
    b.event('No page horizontal overflow', stage=stage, geometry=value)


def form_create(b, reference, lots):
    p = b.page
    p.get_by_role('button', name='Tambah Konversi', exact=True).click()
    p.get_by_role('heading', name='Konversi produk berdasarkan lot', exact=True).wait_for()
    choose_id(b, 'Gudang', '/warehouses', WAREHOUSE)
    choose_id(b, 'Produk dan formula', '/formulas', MAIN)
    p.get_by_text('Versi formula 2', exact=True).wait_for()
    formula = latest_get(b, '/formulas/' + MAIN)
    assert formula['revision'] == 2 and formula['product']['value'] == MAIN
    assert len(formula['materials']) == 1 and formula['materials'][0]['product']['value'] == RAW
    assert formula['materials'][0]['unit'] == formula['materials'][0]['base_unit'] == 'kg'
    assert Decimal(formula['materials'][0]['ratio_source']) == Decimal(formula['materials'][0]['ratio_base'])
    assert [side['product']['value'] for side in formula['byproducts']] == [SIDE]
    p.get_by_label(re.compile(r'^Jumlah bahan 1 ')).fill('1')
    p.get_by_label(re.compile(r'^Hasil utama aktual')).fill('0.67')
    p.get_by_label('Jumlah hasil samping 1', exact=True).fill('0.1')
    p.get_by_label('Nilai pembukuan hasil samping 1 (Rp)', exact=True).fill('0')
    p.get_by_label('Dasar nilai pembukuan hasil samping', exact=True).fill('QA hasil samping0.1kg dengan nilai buku0 eksplisit; tidak mengubah kebijakan biaya')
    p.get_by_role('checkbox', name='Tetapkan alokasi biaya batch produksi per hasil', exact=True).check()
    p.get_by_label('Biaya batch untuk hasil samping 1 (Rp)', exact=True).fill('0')
    p.get_by_label('Dasar alokasi biaya batch produksi', exact=True).fill('QA alokasi operasional hasil samping0 eksplisit; sisa untuk hasil utama')
    p.get_by_label('Referensi', exact=True).fill(reference)
    for ident in (LOT_A, LOT_B):
        picker = p.get_by_role('combobox', name='Lot bahan', exact=True)
        picker.click()
        option = p.get_by_role('option').filter(has_text=lots[ident]['label']).first
        option.wait_for()
        option.click()
        p.get_by_role('button', name=re.compile('Tambah lot')).click()
        p.get_by_label('Jumlah dari lot ' + lots[ident]['label'] + ' (kg)', exact=True).fill('0.5')


def ready(b, button, action, operational):
    from playwright.sync_api import expect
    p = b.page
    save = p.get_by_role('button', name=button, exact=True)
    expect(save).to_be_enabled(timeout=30000)
    rows = [json.loads(line) for line in (b.out / 'rpc.jsonl').read_text().splitlines()]
    observed = next(row for row in reversed(rows) if row['phase'] == 'HTTP_OBSERVED' and row['path'] == API + '/preview' and row['status'] == 200 and row['request_body']['action'] == action)
    command, preview = observed['request_body'], observed['response']
    assert command['company_id'] == COMPANY and preview['blockers'] == [] and preview['policy']['method'] == 'FIFO'
    assert sum(int(row['debit_minor']) for row in preview['journal']) == sum(int(row['credit_minor']) for row in preview['journal'])
    assert sum(int(row['debit_minor']) for row in preview['reversal_journal']) == sum(int(row['credit_minor']) for row in preview['reversal_journal'])
    if action != 'delete':
        body = command['input']
        assert body['warehouse_id'] == WAREHOUSE and body['manufactured_product_id'] == MAIN and body['formula_revision'] == 2
        assert body['materials'][0]['quantity'] == '1' and body['output']['quantity'] == '0.67'
        allocations = [(row['lot_id'], row['quantity_base']) for row in body['materials'][0]['lots']]
        assert allocations == ([(LOT_A, '0.5'), (LOT_B, '0.5')] if action == 'create' else [(LOT_A, '1')])
        assert body['byproducts'] == [dict(product_id=SIDE, quantity='0.1', unit='kg', book_value_minor='0')]
        assert body['operational_allocation'] is not None and body['operational_allocation']['basis']
        assert body['operational_allocation']['side_values'] == [dict(product_id=SIDE, amount_minor='0')]
        assert preview['book_total_minor'] == '600000' and preview['operational_cost_minor'] == str(operational)
        main = next(row for row in preview['outputs'] if row['product']['value'] == MAIN)
        side = next(row for row in preview['outputs'] if row['product']['value'] == SIDE)
        assert main['book_value_minor'] == '600000' and main['operational_cost_minor'] == str(operational)
        assert side['quantity_base'] == '0.1' and side['book_value_minor'] == side['operational_cost_minor'] == '0'
        summary = p.locator('.lot-cost-summary')
        for label, amount in (('Nilai pembukuan', 600000), ('Biaya batch produksi', operational)):
            assert summary.get_by_text(label, exact=True).locator('..').locator('dd').inner_text() == money(amount)
        assert p.get_by_text('Perbandingan saja; tidak membentuk jurnal selisih.', exact=True).count() == 1
    else:
        assert command['input'] is None and command['reason']
        p.get_by_role('heading', name='Stok yang akan dibalik', exact=True).wait_for()
    b.event('Current server preview and button ready', command=command, preview=preview, button=button)
    return save, command, preview


def submit(b, button, action, operational=None, persist_ack=None):
    save, command, preview = ready(b, button, action, operational)
    exact = dict(command, fingerprint=preview['fingerprint'])
    geometry(b, action + '-ready-preview')
    b.rep['armed_apply'] = exact
    b.rep['intents'].append(dict(stage=action, state='ARMED_BEFORE_ONE_CLICK', command=exact))
    b.save()
    with b.page.expect_response(lambda response: response.request.method == 'POST' and urlsplit(response.url).path == API + '/apply') as response:
        save.click()
    result = response.value
    ack = result.json()
    b.event('Unique ' + action + ' ACK', status=result.status, ack=ack)
    assert result.status in (200, 201) and ack['document_id'] == exact['document_id'] and ack['event_id'] == exact['event_id'] and ack['revision'] == exact['revision'] + 1 and ack['replayed'] is False
    b.rep['intents'][-1].update(state='ACK_OBSERVED', ack=ack)
    b.save()
    if persist_ack is not None:
        persist_ack(ack, exact)
    from browser_runtime import ORIGIN
    b.page.wait_for_url(re.compile(re.escape(ORIGIN + BASE) + r'/dokumen/' + ack['document_id'] + '$'))
    b.page.get_by_role('heading', name=ack['number'], exact=True).wait_for()
    # GET replay of the receipt is the only replay in this scenario.
    replay = api_get(b, '/requests/' + exact['request_id'])
    assert all(replay[key] == ack[key] for key in ('document_id', 'event_id', 'revision', 'number'))
    b.event('GET receipt replay matches; no POST retry', request_id=exact['request_id'], receipt=replay)
    return ack, exact


def history(b, ack, revision):
    label = {1: 'Dibuat', 2: 'Diubah', 3: 'Dihapus'}[revision]
    b.page.get_by_text('Versi ' + str(revision) + ' · ' + label, exact=True).wait_for()
    result = api_get(b, '/documents/' + ack['document_id'] + '/history?' + urlencode(dict(page=1, per_page=20)))
    assert result['pagination']['total'] == revision and len({row['event_id'] for row in result['items']}) == revision
    assert all(row['journal_ids'] == [] for row in result['items']), 'Zero header case1300 must not invent journals'
    b.event('UI history and public history agree', revision=revision, history=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-reviewed', action='store_true')
    parser.add_argument('--expected-runtime-source')
    parser.add_argument('--run-name', default='qa-independent-lot72-one-parent-resume-9980')
    parser.add_argument('--delete-width', type=int, choices=(1366, 390), default=1366)
    args = parser.parse_args()
    if not args.execute_reviewed:
        print('PREPARED_NOT_EXECUTED: root GO + calibrated running receipt + reviewed exact source required; no browser/runtime/DB activity')
        return 0
    assert re.fullmatch('[a-z0-9-]{1,100}', args.run_name) and re.fullmatch('[0-9a-f]{64}', args.expected_runtime_source or '')
    runtime = json.loads((FOLDER / 'HTTP-RUNTIME-LOT72-START.json').read_text())
    assert runtime['status'] == 'PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING', 'Root intentionally stopped runtime; do not start it here'
    assert runtime['database'] == DATABASE and runtime['container'] == CONTAINER and runtime['module'][1] == MODULE and runtime['source_sha256'] == args.expected_runtime_source
    output = FOLDER / 'browser' / (args.run_name + '-summary.json')
    assert not output.exists() and not (FOLDER / 'browser' / args.run_name).exists(), 'Inspect prior intents/ACKs, never repeat an uncertain lifecycle'
    from browser_runtime import Browser
    from playwright.sync_api import expect
    from strict_origin71 import classify_blocked_browser_attempts, observe_requests, reconcile_requests
    report = dict(status='STARTED_REVIEWED_ONE_PARENT_LIFECYCLE', source_sha256=runtime['source_sha256'], module=runtime['module'], database=DATABASE, cases=[], acks=[], commands=[], expected_unique_acks=3, expected_new_journals=0, limitations=['Actual Chromium/synthetic fixture only; not hosted Beta, Safari/WebKit or performance proof', 'No source/DB seed, role grants, policy edits, private writers, POST retries or forced cleanup', 'Read-only independent oracle uses the same exact fixture and genuine pilotA principal'])
    def save_report():
        output.write_text(json.dumps(report, indent=2, default=str) + '\n')
    def persist_ack(ack, command):
        # Commit the receipt to the aggregate checkpoint BEFORE navigation,
        # history or GET verification can fail. Never replay the POST to repair
        # a later browser/read assertion failure.
        assert ack['event_id'] not in {row['event_id'] for row in report['acks']}
        report['acks'].append(copy.deepcopy(ack))
        report['commands'].append(copy.deepcopy(command))
        report['last_confirmed_ack_before_navigation'] = copy.deepcopy(ack)
        save_report()
    save_report()
    try:
        with Browser(args.run_name, 1366, module='lot72') as b:
            b.rep['api_get'] = []
            theme = 'lot72-single-context-lifecycle'
            b.proxy.case.update(theme=theme, viewport_width=1366)
            observe_requests(b.context, b.rep, 1366, theme)
            # Browser creates its first page before returning from __enter__;
            # context request hooks still cover all navigation below. Install
            # the same sanitized websocket observation for that existing page.
            def websocket_opened(socket):
                parsed = urlsplit(socket.url)
                b.rep['websockets'].append(dict(width=1366, theme=theme, viewport_width=b.width, scheme=parsed.scheme, host=parsed.hostname or '', path_without_query=parsed.path[:200], query_present=bool(parsed.query)))
            b.page.on('websocket', websocket_opened)
            b.rep['request_correlation_context'] = dict(width=1366, theme=theme, actual_viewport='Each HTTP case and geometry event records viewport_width; context width remains fixed for reconciliation')
            original = b.rpc.request
            def closed(method, path, **kw):
                clean = urlsplit(path).path
                if method == 'POST' and clean.startswith('/api/'):
                    assert clean in (API + '/preview', API + '/apply'), 'No cancel/recovery POST or other business path allowed'
                    if clean == API + '/apply':
                        body = json.loads(kw['content'])
                        assert b.rep.get('armed_apply') == body and len(report['acks']) < 3, 'Unarmed or duplicate POST stopped before transport'
                        expected_action = ('create', 'update', 'delete')[len(report['acks'])]
                        assert body['action'] == expected_action and body['revision'] == len(report['acks'])
                        if report['acks']:
                            assert body['document_id'] == report['acks'][0]['document_id'], 'Never touch a parent not created by this browser scenario'
                        assert body['request_id'] not in {command['request_id'] for command in report['commands']}
                        b.rep['armed_apply'] = None
                        b.rep['intents'][-1]['state'] = 'BEFORE_SOLE_HTTP_TRANSPORT'
                        b.save()
                return original(method, path, **kw)
            b.rpc.request = closed
            def observed(response):
                parsed = urlsplit(response.url)
                if response.request.method == 'GET' and parsed.path.startswith(API + '/'):
                    body = response.json()
                    if parsed.path.endswith('/bootstrap') and 'csrf_token' in body:
                        body = {key: value for key, value in body.items() if key != 'csrf_token'} | dict(csrf_present=bool(body['csrf_token']))
                    b.rep['api_get'].append(dict(path=parsed.path, query=parsed.query, status=response.status, body=body))
                    b.save()
            b.page.on('response', observed)
            b.login()
            b.goto(BASE)
            p = b.page
            p.get_by_role('heading', name='Riwayat konversi', exact=True).wait_for()
            before = snapshot(b)
            lots = current_lots(b)
            assert before['journals'] == 78 and stock_row(before, RAW)[0] == Decimal('8'), 'Fresh baseline differs from calibrated78J/raw8; stop for review, never reseed'
            assert all(Decimal(lots[ident]['available_quantity_base']) >= Decimal('0.5') for ident in (LOT_A, LOT_B))
            report.update(before=before, source_lots_before=lots)
            save_report()
            b.event('Fresh calibrated baseline', snapshot=before, lots=lots)
            reference = 'QA lot72 one parent ' + args.run_name
            prior_name='qa-independent-lot72-one-parent-final-9980'
            recovery=json.loads((FOLDER/'browser'/(prior_name+'-recovery-readonly.json')).read_text())
            prior=json.loads((FOLDER/'browser'/(prior_name+'-summary.json')).read_text())
            diagnostic=json.loads((FOLDER/'browser'/'qa-independent-lot72-picker-cancel-diagnostic-9980-summary.json').read_text())
            assert recovery['status']=='PASS_RECOVERY_ZERO_APPLY_BASELINE78_EXACT' and recovery['apply_count']==0 and not prior['acks']
            assert before==recovery['after'] and diagnostic['second_empty_query_pass'] and diagnostic['all_owned_browser_resources_closed']
            report['reused_evidence']=dict(keyboard_cancel=prior_name+'-summary.json',zero_apply_recovery=prior_name+'-recovery-readonly.json',picker_diagnostic='qa-independent-lot72-picker-cancel-diagnostic-9980-summary.json')
            report['cases'].append('REUSED_PASS_INPUT_CHANGE_KEYBOARD_BATAL_NO_MUTATION_NO_CANCEL_POST')
            b.rep['browser_version']=b.browser.version
            save_report()
            # Sole create at desktop, fresh lots and revisions through the UI.
            lots = current_lots(b)
            form_create(b, reference, lots)
            geometry(b, 'create-preview')
            created, create_command = submit(b, 'Simpan Konversi', 'create', 625000, persist_ack)
            after_create = snapshot(b)
            effects(before, after_create, True)
            lots_created = current_lots(b)
            assert all(Decimal(lots_created[ident]['available_quantity_base']) == Decimal(report['source_lots_before'][ident]['available_quantity_base']) - Decimal('0.5') for ident in (LOT_A, LOT_B))
            history(b, created, 1)
            geometry(b, 'created-detail')
            report.update(after_create=after_create, source_lots_after_create=lots_created)
            save_report()
            # Detail/list/back preserves the search context and normal entry.
            p.get_by_role('button', name='← Kembali', exact=True).click()
            p.get_by_label('Cari konversi', exact=True).fill(reference)
            p.get_by_role('button', name='Cari', exact=True).click()
            p.get_by_role('link').filter(has_text=created['number']).first.click()
            p.get_by_role('heading', name=created['number'], exact=True).wait_for()
            p.get_by_role('button', name='← Kembali', exact=True).click()
            expect(p.get_by_label('Cari konversi', exact=True)).to_have_value(reference)
            p.get_by_role('link').filter(has_text=created['number']).first.click()
            # Same parent, mobile correction A1 only. Server correction metadata
            # is authoritative; never substitute current create capacity.
            viewport(b, 390)
            p.get_by_role('link', name='Ubah', exact=True).click()
            p.get_by_role('heading', name='Ubah konversi produk', exact=True).wait_for()
            assert p.get_by_label('Tanggal konversi', exact=True).get_attribute('readonly') is not None
            p.get_by_role('button', name='Hapus lot ' + lots[LOT_B]['label'], exact=True).click()
            p.get_by_label('Jumlah dari lot ' + lots[LOT_A]['label'] + ' (kg)', exact=True).fill('1')
            p.get_by_label('Alasan koreksi', exact=True).fill('QA satu parent: koreksi campuran A/B menjadi A1; nilai buku tetap')
            geometry(b, 'update-mobile-preview')
            updated, update_command = submit(b, 'Simpan Perubahan', 'update', 600000, persist_ack)
            assert update_command['document_id'] == create_command['document_id'] and update_command['input']['date'] == create_command['input']['date']
            assert [(row['lot_id'], row['quantity_base']) for row in update_command['input']['materials'][0]['lots']] == [(LOT_A, '1')]
            after_update = snapshot(b)
            effects(before, after_update, True)
            assert normalized(after_update['stock']) == normalized(after_create['stock'])
            lots_updated = current_lots(b)
            assert Decimal(lots_updated[LOT_A]['available_quantity_base']) == Decimal(report['source_lots_before'][LOT_A]['available_quantity_base']) - Decimal('1')
            assert Decimal(lots_updated[LOT_B]['available_quantity_base']) == Decimal(report['source_lots_before'][LOT_B]['available_quantity_base'])
            history(b, updated, 2)
            geometry(b, 'updated-mobile-detail')
            report.update(after_update=after_update, source_lots_after_update=lots_updated)
            save_report()
            # Sole delete, one viewport only, not duplicate delete commands.
            viewport(b, args.delete_width)
            p.get_by_role('link', name='Hapus', exact=True).click()
            p.get_by_label('Alasan hapus', exact=True).fill('QA membalik hanya parent lifecycle sendiri; histori tetap utuh')
            geometry(b, 'delete-preview')
            deleted, delete_command = submit(b, 'Hapus Konversi', 'delete', persist_ack=persist_ack)
            history(b, deleted, 3)
            assert api_get(b, '/documents/' + deleted['document_id'])['summary']['status'] == 'deleted'
            final = snapshot(b)
            effects(before, final, False)
            final_lots = current_lots(b)
            for ident in (LOT_A, LOT_B):
                for key in ('available_quantity_base', 'operational_cost_minor'):
                    if key.endswith('quantity_base'):
                        assert Decimal(final_lots[ident][key]) == Decimal(report['source_lots_before'][ident][key])
                    else:
                        assert final_lots[ident][key] == report['source_lots_before'][ident][key]
            assert len(report['acks']) == len({ack['event_id'] for ack in report['acks']}) == len({command['request_id'] for command in report['commands']}) == 3
            assert len({ack['document_id'] for ack in report['acks']}) == 1 and [ack['revision'] for ack in report['acks']] == [1, 2, 3]
            assert len([row for row in b.rep['http'] if row['method'] == 'POST' and row['path'] == API + '/apply']) == 3
            assert not any(row['method'] == 'POST' and row['path'] == API + '/cancel' for row in b.rep['http'])
            p.wait_for_load_state('networkidle', timeout=5000)
            reconcile_requests(b.rep)
            classification = classify_blocked_browser_attempts(b.rep['external_requests'])
            b.rep['blocked_browser_classification'] = classification
            report['blocked_browser_classification'] = classification
            report['request_reconciliation'] = b.rep['request_reconciliation']
            b.save()
            # Every attempt remains in external_requests. Known background
            # endpoints were denied403 without DNS/forwarding; no application
            # or unknown event is waived, and the transport scope is unchanged.
            assert not classification['unknown_or_application_event_indices']
            assert not b.rep['page_errors'] and not b.rep['blocked_requests'] and not b.rep['websockets']
            report.update(final=final, source_lots_final=final_lots, status='PASS_ONE_PARENT_THREE_UNIQUE_ACKS_78J_RESTORED')
            b.rep['status'] = report['status']
            b.event('PASS sole parent lifecycle; baseline stock/value/GL and78journals restored', unique_acks=3, actual_apply_posts=3, get_only_replays=3)
            save_report()
        report['all_owned_browser_resources_closed'] = True
        save_report()
    except BaseException as error:
        report.update(status='STOP_RECONCILE_RECEIPTS_NO_POST_RETRY', error_type=type(error).__name__, error=str(error)[:2500], traceback=traceback.format_exc()[-3500:])
        save_report()
        raise
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
