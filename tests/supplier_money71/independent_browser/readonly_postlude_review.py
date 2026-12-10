"""Pure after-teardown review; never opens a browser, socket or database.

This is a scoped functional read acceptance, not strict transport completeness.
Original receipts and their FAIL status are immutable inputs.
"""
import copy
import hashlib
import json
import re
import unittest
from pathlib import Path

DOC = '7b3ed117-2885-464a-8683-d445b6c3ac17'
API = '/api/v1/inventory/lot-conversions'
DETAIL = API + '/documents/' + DOC
HISTORY = DETAIL + '/history'
HTML = '/manufaktur/konversi/dokumen/' + DOC
FIXTURES = Path(__file__).resolve().parents[3] / 'docs/qa/paket-pemasok-lot71/browser'


def need(value, message):
    if not value:
        raise AssertionError(message)


def allowed(method, path):
    if method == 'POST':
        return path in ('/login', '/perusahaan')
    return method == 'GET' and (
        path in ('/login', '/perusahaan', '/draf', '/jurnal-manual', HTML,
                 API + '/bootstrap', DETAIL, HISTORY)
        or bool(re.fullmatch(r'/static/lajur/assets/[A-Za-z0-9_.-]+\.(?:js|css)', path)))


def validate(receipt):
    """Validate the FINAL saved receipt; do not mutate it or infer cancellation."""
    r = receipt
    need(r['width'] in (390, 1366) and r['who'] == 'a' and r['module'] == 'lot72', 'wrong fixture scope')
    need(r.get('proxy_closed') is True and r.get('all_owned_browser_resources_closed') is True,
         'owned resources not proven closed')
    for key in ('external_requests', 'blocked_requests', 'page_errors', 'websockets', 'intents'):
        need(r.get(key) == [], 'unexpected ' + key)
    # Self-signed fixture handshake observations are retained explicitly. No
    # unknown proxy exception is dismissed as this known fixture category.
    need(all(x.get('error_type') == 'SSLError'
             and x.get('reason') == 'SSLV3_ALERT_CERTIFICATE_UNKNOWN'
             and x.get('phase') == 'application-context' for x in r['proxy_errors']),
         'unknown proxy error')
    http, browser = r['http'], r['browser_requests']
    need(all(x.get('who') == 'a' for x in http), 'cross-actor origin event')
    for x in http + browser:
        need(x.get('width') == r['width'] and x.get('theme') == 'final-readonly', 'cross-case event')
        need(allowed(x['method'], x['path']), 'unknown path or business write')
    need(not any(x['method'] == 'POST' and x['path'].startswith('/api/') for x in http + browser),
         'business POST forbidden')
    origins = {x['transport_id']: x for x in http}
    need(len(origins) == len(http), 'duplicate origin identity')
    seen, unresolved, completed = set(), [], []
    for x in browser:
        if 'status' in x:
            ident = x.get('transport_id')
            y = origins.get(ident)
            need(y is not None and ident not in seen, 'missing or duplicate response identity')
            need(all(x[k] == y[k] for k in ('width', 'theme', 'method', 'path', 'url_sha256', 'status')),
                 'response disagreement')
            need(x.get('finished') is True and not x.get('failure') and y.get('delivered') is True,
                 'response not completed')
            need(x['status'] in (200, 303), 'unexpected response status')
            seen.add(ident)
            completed.append(x)
        else:
            need(x['method'] == 'GET' and x['path'] == HISTORY and not x.get('finished'),
                 'unobserved request outside own read-history')
            need(x.get('failure') in (None, 'net::ERR_ABORTED'), 'unknown read-tail failure')
            unresolved.append(x)
    for path in (DETAIL, HISTORY):
        need(any(x['method'] == 'GET' and x['path'] == path and x['status'] == 200 for x in completed),
             'completed current detail/history absent')
    history_hashes = {x['url_sha256'] for x in completed if x['path'] == HISTORY}
    need(all(x['url_sha256'] in history_hashes for x in unresolved), 'unobserved query differs from completed history')
    tail = [x for ident, x in origins.items() if ident not in seen]
    need(len(tail) <= len(unresolved), 'unexplained extra origin responses')
    need(all(x['method'] == 'GET' and x['path'] == HISTORY and x['status'] == 200
             and x.get('delivered') is True and x['url_sha256'] in history_hashes for x in tail),
         'unsafe or unexplained origin tail')
    need(len(unresolved) <= 2, 'read-tail exceeds this bounded case')
    return dict(status='PASS_WITH_UNOBSERVED_READ_TAIL' if unresolved else 'PASS_SCOPED_FUNCTIONAL_READ',
                width=r['width'], raw_status=r['status'], observed_completed_responses=len(completed),
                final_origin_responses=len(http), unobserved_read_tail=unresolved,
                unobserved_origin_tail=tail, business_api_posts=0,
                known_fixture_tls_handshake_observations=len(r['proxy_errors']),
                limit='Pending remains pending; no strict-observability PASS or inference of cancellation. '
                      'Origin delivered does not prove browser consumption. No financial replay or platform gate waiver.')


def load(width):
    path = FIXTURES / ('qa-final-lot72-readonly-5a-reconnect-' + str(width)) / 'receipt.json'
    return path, json.loads(path.read_text())


class PureNegativeGuards(unittest.TestCase):
    def setUp(self):
        self.r = copy.deepcopy(load(1366)[1])

    def rejected(self):
        with self.assertRaises(AssertionError):
            validate(self.r)

    def test_business_post(self):
        self.r['browser_requests'][-1]['method'] = 'POST'
        self.rejected()

    def test_other_document(self):
        self.r['browser_requests'][-1]['path'] = HISTORY.replace(DOC, '00000000-0000-0000-0000-000000000001')
        self.rejected()

    def test_origin_tail_503(self):
        self.r['http'][-1]['status'] = 503
        self.rejected()

    def test_unknown_path(self):
        self.r['browser_requests'][-1]['path'] = '/api/v1/unknown'
        self.rejected()

    def test_unclosed_context(self):
        self.r['all_owned_browser_resources_closed'] = False
        self.rejected()


if __name__ == '__main__':
    results = []
    for width in (390, 1366):
        path, receipt = load(width)
        result = validate(receipt)
        image = path.parent / 'deleted-detail.png'
        need(image.is_file(), 'saved screenshot absent')
        result.update(receipt=str(path), receipt_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                      screenshot=str(image), screenshot_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
                      screenshot_review='Independent visual review: KP-2026-9 Dihapus; versions3/2/1 visible; Ubah/Hapus held with reasons. No pixel/layout automation claimed.')
        results.append(result)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(PureNegativeGuards)
    tests = unittest.TextTestRunner(verbosity=2).run(suite)
    need(tests.wasSuccessful(), 'pure negative guards failed')
    print(json.dumps(dict(status='PASS_WITH_UNOBSERVED_READ_TAIL', cases=results,
                         pure_negative_guards=tests.testsRun,
                         scope='Existing synthetic fixture receipts only. No browser/network/database execution; raw strict FAIL unchanged.'), indent=2))
