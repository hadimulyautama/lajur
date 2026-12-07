"""SOURCE-ONLY bounded read delta; root supplies a frozen successor of factory58g.

No import-time app/factory/DB/browser execution and no command-line entry point.
Root alone calls run() after approving the new immutable source copy. This checks
only changed startup discovery and due-date copy. No saves, workers, queue scans,
System execution, reset, migration, GRANT or financial RPC are called by QA.
"""
from __future__ import annotations

from contextlib import ExitStack
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import secrets
from urllib.parse import urlsplit, parse_qs
from uuid import UUID
from unittest.mock import patch

CONTAINER = 'd11b10f40c6ece745d2fcd1d58169d65fbe6cc268e638fb3667567686f1dbf2d'
G_MANIFEST = 'c667495d3827b873704a68b4fe768b811e95ee610ce080a50d80d8e3ec287a8d'
DELTA_FILES = frozenset(('rebuild/app/biaya_berulang58_startup.py',
                         'rebuild/app/biaya_berulang58_form.py',
                         'rebuild/app/biaya_berulang58_tampilan.py'))
BASE = '/biaya/berulang'
DETAIL = 'da02c179-82db-4cc6-ad74-60c63145f92a'
LABEL = 'Jatuh tempo (hari dari tanggal kejadian terjadwal)'
EXAMPLE = 'jadwal 31 Januari + 7 hari jatuh tempo 7 Februari, meskipun diproses 10 Februari'
DETAIL_NOTE = 'Jatuh tempo dihitung dari tanggal kejadian terjadwal, bukan tanggal diproses oleh Sistem.'


class DeltaStopped(RuntimeError):
    def __init__(self, report):
        super().__init__('Read-only startup/label delta stopped; inspect persisted report')
        self.report = report


def _need(ok, why):
    if not ok:
        raise AssertionError(why)


def _digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None and value != '0' * 64


def _record(path, value):
    temporary = path.with_name(path.name + '.' + secrets.token_hex(6) + '.tmp')
    with temporary.open('x') as stream:
        os.chmod(temporary, 0o600)
        json.dump(value, stream, indent=2, default=str)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _source_guard(factory, expected_manifest, expected_source_hashes):
    _need(not any(k.startswith('RAILWAY_') for k in os.environ), 'No Railway environment allowed')
    _need(factory.state.get('container') == CONTAINER and factory.state.get('run_id') == 'b6d981b9d38c',
          'Only retained owned TLS fixture is allowed')
    _need(_digest(expected_manifest) and factory.manifest_sha256 == expected_manifest
          and expected_manifest != G_MANIFEST, 'A new immutable candidate manifest is required')
    _need(type(expected_source_hashes) is dict and set(expected_source_hashes) == DELTA_FILES
          and all(_digest(v) for v in expected_source_hashes.values()), 'Exact three candidate file pins required')
    for name, digest in expected_source_hashes.items():
        _need(hashlib.sha256((factory.source / name).read_bytes()).hexdigest() == digest,
              'Candidate source differs: ' + name)
    reference_path = factory.folder / 'APP69-58G-SOURCE-MANIFEST.json'
    _need(hashlib.sha256(reference_path.read_bytes()).hexdigest() == G_MANIFEST, 'Reference G manifest differs')
    reference = json.loads(reference_path.read_text())
    current = factory.manifest
    _need(set(current) == set(reference), 'Candidate manifest membership differs')
    changed = {name for name in current if current[name] != reference[name]}
    _need(changed == DELTA_FILES, 'Only startup58 and the two due-date render files may differ from G')
    _need(all(current[name] == expected_source_hashes[name] for name in DELTA_FILES),
          'Candidate manifest/source pins disagree')
    _need(all(v == '0' for k, v in factory.flags.items() if k.endswith('_RUNNER_ENABLED')),
          'Every background runner must remain disabled')
    for name in ('BIAYA_BERULANG_RUNNER', 'BIAYA_DIMUKA_RUNNER', 'JURNAL_BERULANG_RUNNER'):
        _need(factory.flags.get('LAJUR_' + name + '_ENABLED') == '0', 'Worker must be explicitly off')


class _ReadOnlyTransportClient:
    """Second guard before actual ASGI; no app/session/principal replacement."""

    def __init__(self, client, report, preview_paths):
        self.client, self.report, self.preview_paths = client, report, preview_paths
        self.cookies = client.cookies
        self.requests = 0

    def request(self, method, path, **kwargs):
        self.requests += 1
        parsed = urlsplit(path)
        _need(not parsed.scheme and not parsed.netloc and self.requests <= 180,
              'Unexpected transport target or request ceiling')
        route = parsed.path
        allowed_get = route in ('/login', '/perusahaan', '/draf', '/favicon.ico', BASE, BASE + '/baru')
        allowed_get |= bool(re.fullmatch(BASE + r'/[0-9a-f-]{36}(?:/ubah)?', route))
        allowed_post = route in ('/login', '/perusahaan') or route in self.preview_paths
        if not ((method == 'GET' and allowed_get) or (method == 'POST' and allowed_post)):
            self.report['blocked_financial_posts'].append({'layer': 'pre-ASGI', 'method': method, 'path': route})
            raise AssertionError('Unapproved transport request blocked before ASGI')
        return self.client.request(method, path, **kwargs)


def run(factory, *, expected_manifest, expected_source_hashes, output_dir, detail_id=DETAIL):
    """Root-only execution after handoff; genuine I/A/B gate and two UI widths.

    Relogin normally in fresh Chromium contexts. Auth POSTs are allowed. Only
    automatic read-only previews for the currently open new/edit form may POST;
    every Save/status/master route is blocked twice. No business state is changed
    deliberately, and full A/B snapshot equality is required after each context.
    """
    _source_guard(factory, expected_manifest, expected_source_hashes)
    _need(str(UUID(detail_id)) == detail_id, 'Canonical existing schedule UUID required')
    out = Path(output_dir).resolve()
    _need(out.parent == (factory.r / 'qa69').resolve()
          and out.name.startswith('startup-label-delta-') and not out.exists(), 'Fresh owned evidence folder required')
    out.mkdir(mode=0o700)
    report = dict(status='STARTED_READONLY_STARTUP_LABEL_DELTA', manifest=expected_manifest,
                  source_sha256=expected_source_hashes, checks=[], http=[], browser_requests=[], connects=[],
                  proxy_errors=[], page_errors=[], external_requests=[], websockets=[],
                  blocked_financial_posts=[], limits=['Not Railway or performance evidence',
                  'No financial Save/worker/System/queue operation; prior27 functional checks not rerun',
                  'Jan31+7/Feb10 is explanatory UI copy, not new production execution'])
    def save():
        _record(out / 'report.json', report)
    def note(label, **values):
        report['checks'].append(dict(label=label, **values))
        save()
    def safe(value):
        text = str(value)
        # Use existing auth interface solely to redact possible authentication errors.
        for secret in list(factory.role_secrets.values()) + [factory.login('a')['password'],
                                                            factory.flags['LAJUR_CSRF_SECRET']]:
            if secret:
                text = text.replace(secret, '[REDACTED]')
        return text
    save()
    page = browser = context = None
    try:
        import psycopg
        from fastapi.testclient import TestClient
        from playwright.sync_api import sync_playwright
        from biaya69_transport import StrictOriginProxy, observe_requests, reconcile_requests, ORIGIN
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ, factory.flags))
            stack.enter_context(patch.object(psycopg, 'connect', side_effect=factory.fixture_connect))
            gate = importlib.import_module('app.biaya_berulang58_gate')
            sales = importlib.import_module('app.penjualan47_gate')
            for module in (gate, sales):
                _need(Path(module.__file__).resolve().is_relative_to((factory.source / 'rebuild/app').resolve()),
                      'Wrong imported application source')
            # Deliberately DO NOT call factory.preflight()/system_preflight().
            for who in ('identity', 'a', 'b'):
                with factory.principal(who) as connection:
                    factory.readtx(connection)
                    expected_role = 'lajur_pilot_' + who
                    actual = connection.execute("SELECT session_user,current_user,"
                                                "current_setting('transaction_read_only'),"
                                                "pg_current_xact_id_if_assigned() IS NULL").fetchone()
                    _need(actual == (expected_role, expected_role, 'on', True), 'Actual principal/RO context differs')
                    _need(connection.pgconn.ssl_in_use and gate.ready(connection) and sales.ready(connection),
                          'Genuine startup/successor gate not ready')
                    if who != 'identity':
                        _need(str(connection.execute('SELECT perusahaan_id FROM lajur.konteks()').fetchone()[0])
                              == factory.companies[who], 'Genuine tenant differs')
                    _need(connection.execute('SELECT pg_current_xact_id_if_assigned() IS NULL').fetchone() == (True,),
                          'Read-only gate assigned XID')
                note('genuine-' + who + '-gate', status='PASS', tls=True, read_only=True,
                     xid_null_before_after=True, role_context_unchanged=True)
            app = importlib.import_module('app.main').app
            client = TestClient(app, base_url=ORIGIN, follow_redirects=False, raise_server_exceptions=False)
            stack.callback(client.close)
            _need(client.get('/health').status_code == 200 and client.get('/biaya').status_code == 401,
                  'Health or signed-out route failed')
            note('actual-health-signedout', status='PASS', workers_started=False)
            previews = set()
            guarded_client = _ReadOnlyTransportClient(client, report, previews)
            proxy = stack.enter_context(StrictOriginProxy(guarded_client, report, module='biaya69'))
            with sync_playwright() as playwright:
                settings = dict(server=proxy.url, bypass='<-loopback>')
                proxy.phase = 'bootstrap-no-context'
                browser = playwright.chromium.launch(headless=True, proxy=settings,
                    args=['--disable-quic', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
                try:
                    for width, theme in ((1366, 'light'), (390, 'dark')):
                        proxy.phase = 'application-context'
                        proxy.case = dict(who='a', width=width, theme=theme)
                        context = browser.new_context(viewport=dict(width=width, height=900),
                            service_workers='block', color_scheme=theme, proxy=settings, ignore_https_errors=True)
                        observe_requests(context, report, width, theme)
                        context.add_init_script('try{localStorage.setItem("lajur.theme.v1",' + json.dumps(theme) + ')}catch(e){}')
                        page = context.new_page()
                        page.set_default_timeout(20000)
                        page.on('pageerror', lambda error: report['page_errors'].append(safe(error)))
                        def browser_guard(route):
                            request = route.request
                            path = urlsplit(request.url).path
                            if request.method == 'POST' and path not in ('/login', '/perusahaan'):
                                current_url = urlsplit(page.url)
                                current = current_url.path
                                expected = (BASE + '/' + detail_id + '/pratinjau')
                                editable = current == BASE + '/' + detail_id + '/ubah' and path == expected
                                newform = (parse_qs(current_url.query).get('baru') == ['1']
                                           and bool(re.fullmatch(BASE + r'/[0-9a-f-]{36}', current))
                                           and path == current + '/pratinjau')
                                if not (editable or newform):
                                    report['blocked_financial_posts'].append({'layer': 'browser', 'path': path})
                                    route.abort()
                                    return
                                previews.add(path)
                            route.continue_()
                        context.route('**/*', browser_guard)
                        def ready():
                            page.locator('#loading-state').wait_for(state='hidden')
                            _need('Data belum dapat ditampilkan' not in page.locator('#main-content').inner_text(),
                                  'Actual app load failed')
                        def goto(path):
                            response = page.goto(ORIGIN + path)
                            _need(response is not None and response.status == 200, 'GET failed: ' + path)
                            ready()
                        def capture(label):
                            metrics = page.evaluate('''()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,
                              theme:document.documentElement.dataset.theme,
                              h1:[...document.querySelectorAll('h1')].filter(x=>x.getClientRects().length).length})''')
                            _need(metrics['width'] == width and metrics['scroll'] <= width + 1
                                  and metrics['theme'] == theme and metrics['h1'] == 1, 'Changed screen layout failed')
                            name = str(width) + '-' + theme + '-' + label
                            page.screenshot(path=str(out / (name + '.png')), full_page=True)
                            note(name, status='PASS_CHANGED_COPY_VISIBLE', metrics=metrics)
                        def preview_response(response):
                            return response.request.method == 'POST' and urlsplit(response.url).path.endswith('/pratinjau')
                        def check_form_copy():
                            form = page.locator('form.biaya-recurring-editor[data-ready="1"]')
                            form.wait_for(state='visible')
                            inputs = form.locator('input[name$="[tempo_hari]"]')
                            _need(inputs.count() > 0, 'Actual form tempo inputs missing')
                            labels = inputs.evaluate_all('(xs)=>xs.map(x=>[...x.labels].map(y=>y.textContent.trim()))')
                            _need(all(labels_for_input == [LABEL] for labels_for_input in labels), 'Due-date input label differs')
                            _need(EXAMPLE in form.inner_text(), 'Jan31+7 versus late processing example missing')
                            return form
                        page.goto(ORIGIN + '/login')
                        auth = factory.login('a')
                        page.get_by_label('Email', exact=True).fill(auth['email'])
                        page.get_by_label('Kata sandi', exact=True).fill(auth['password'])
                        page.get_by_role('button', name='Masuk ke Lajur', exact=True).click()
                        page.wait_for_url(ORIGIN + '/draf')
                        # Company selection is the standalone authentication layout,
                        # not a streamed application page with #main-content.
                        company_response = page.goto(ORIGIN + '/perusahaan')
                        _need(company_response is not None and company_response.status == 200,
                              'Company selection GET failed')
                        company_select = page.get_by_label('Perusahaan', exact=True)
                        _need(company_select.count() == 1, 'Company selector must be unique')
                        company_select.wait_for(state='visible')
                        company_select.select_option(factory.companies['a'])
                        page.get_by_role('button', name='Masuk ke perusahaan', exact=True).click()
                        page.wait_for_url(ORIGIN + '/draf')
                        ready()
                        before_a, before_b = factory.observer('a'), factory.observer('b')
                        _record(out / (str(width) + '-before-a.json'), before_a)
                        _record(out / (str(width) + '-before-b.json'), before_b)
                        detail = BASE + '/' + detail_id
                        goto(detail)
                        main = page.locator('#main-content')
                        _need(DETAIL_NOTE in main.inner_text(), 'Actual detail due-date basis note missing')
                        due_cells = main.locator('.berulang-item-table tbody td:nth-child(4)').all_text_contents()
                        _need(due_cells and all(re.fullmatch(r'\d+ hari dari tanggal kejadian terjadwal', x.strip())
                                               for x in due_cells), 'Actual stored item due-date labels unclear')
                        capture('detail')
                        with page.expect_response(preview_response) as response_wait:
                            main.get_by_role('link', name='Ubah jadwal', exact=True).click()
                        ready()
                        response = response_wait.value
                        _need(response.status == 200 and response.json().get('company') == factory.companies['a'],
                              'Existing edit read-only preview not accepted')
                        check_form_copy()
                        capture('edit')
                        _need(page.locator('#page-back').get_attribute('href') == detail, 'Edit Back target changed')
                        page.locator('#page-back').click()
                        ready()
                        goto(BASE)
                        with page.expect_response(preview_response) as response_wait:
                            page.locator('#main-content').get_by_role('link', name='Tambah Biaya Berulang', exact=True).click()
                        ready()
                        response = response_wait.value
                        _need(response.status == 422 and response.json().get('state') == 'invalid'
                              and response.json().get('company') == factory.companies['a'],
                              'Empty new-form preview must remain honest422')
                        check_form_copy()
                        capture('new')
                        _need(page.locator('#page-back').get_attribute('href') == BASE, 'New Back target changed')
                        page.locator('#page-back').click()
                        ready()
                        after_a, after_b = factory.observer('a'), factory.observer('b')
                        _record(out / (str(width) + '-after-a.json'), after_a)
                        _record(out / (str(width) + '-after-b.json'), after_b)
                        _need(before_a == after_a and before_b == after_b, 'Read-only delta changed business facts/sequences')
                        note(str(width) + '-whole-A-B-no-write', status='PASS',
                             scope='142tables/4sequences/ledger/journals via existing approved observer')
                        context.close()
                        context = None
                    reconcile_requests(report)
                    _need(not report['proxy_errors'] and not report['page_errors']
                          and not report['external_requests'] and not report['blocked_financial_posts'],
                          'Transport/app/external/unapproved POST error')
                    report['status'] = 'PASS_READONLY_STARTUP_AND_DUE_DATE_COPY_DELTA'
                finally:
                    if context is not None:
                        context.close()
                        context = None
                    if browser is not None:
                        browser.close()
                        browser = None
    except Exception as error:
        report.update(status='STOPPED_READONLY_DELTA', error_type=type(error).__name__,
                      error=safe(error), current_url=page.url if page is not None else None)
    finally:
        if context is not None:
            context.close()
        if browser is not None:
            browser.close()
        for connection in factory.connections:
            if not connection.closed:
                connection.close()
        report['connections_closed'] = all(c.closed for c in factory.connections)
        report['application_connections'] = len(factory.connections)
        report['workers_started'] = False
        save()
    if report['status'] != 'PASS_READONLY_STARTUP_AND_DUE_DATE_COPY_DELTA':
        raise DeltaStopped(report)
    return report
