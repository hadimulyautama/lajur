"""Conversion shell HTTP/asset checks. No database or business writes.

Only main.py's exact conversion-router registration nodes are executed, with
legacy routers replaced by GET sentinels. This proves its gate/order without
starting the application's workers or unrelated database startup checks.
"""
import ast
import json
import os
import sys
import tempfile
import unittest
from html import escape
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import psycopg
from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from app import frontend_assets, konversi_koreksi_web, konversi_web
from app import lot_conversion_web as shell


def registration_client(flag):
    """Use production registration condition/order; avoid importing main."""
    tree = ast.parse((Path(shell.__file__).parent / 'main.py').read_text())
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.If) and 'LAJUR_PHYSICAL_LOTS72_ENABLED' in ast.unparse(node.test):
            nodes.append(node)
        elif isinstance(node, ast.ImportFrom) and node.module in ('konversi_koreksi_web', 'konversi_web'):
            nodes.append(node)
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute) and node.value.func.attr == 'include_router' and node.value.args and isinstance(node.value.args[0], ast.Name) and node.value.args[0].id in ('konversi_koreksi_router', 'konversi_router'):
            nodes.append(node)
    if len(nodes) != 5:
        raise AssertionError('Production conversion registration changed; review this isolated harness.')
    app = FastAPI()
    namespace = {'app': app, 'os': os, '__package__': 'app', '__name__': 'app._lot_shell_registration_test'}
    with patch.dict(os.environ, LAJUR_PHYSICAL_LOTS72_ENABLED=flag):
        exec(compile(ast.Module(body=nodes, type_ignores=[]), '<conversion-router-registration>', 'exec'), namespace)
    return TestClient(app, raise_server_exceptions=False)


def legacy_sentinels(real_router, label):
    router = APIRouter()
    def endpoint(request: Request):
        return HTMLResponse(label)
    for route in real_router.routes:
        if 'GET' in getattr(route, 'methods', ()):
            router.add_api_route(route.path, endpoint, methods=['GET'])
    return router


class LotConversionShell(unittest.TestCase):
    def setUp(self):
        def start(p):
            value = p.start()
            self.addCleanup(p.stop)
            return value
        self.actor, self.company, self.source, self.document = uuid4(), uuid4(), uuid4(), uuid4()
        self.active = (self.actor, self.company, 'synthetic-csrf')
        start(patch.dict(os.environ, LAJUR_PHYSICAL_LOTS72_ENABLED='1'))
        self.auth = start(patch.object(shell.web, '_session', return_value=self.active))
        self.assets = start(patch.object(frontend_assets, 'lot_conversion_markup', return_value='<script type="module" src="/static/lajur/assets/lot-qa.js"></script>'))
        self.page = start(patch.object(shell.web, '_page', side_effect=lambda title, body, active, **kw: HTMLResponse(body)))
        self.context = start(patch.object(shell, 'check_response_context'))
        self.conn = MagicMock()
        principal = MagicMock()
        principal.__enter__.return_value = self.conn
        self.principal = start(patch.object(shell.web, '_principal', return_value=principal))
        self.old_listing = start(patch.object(konversi_web, 'listing', return_value=HTMLResponse('legacy-list')))
        self.old_new = start(patch.object(konversi_web, 'new', return_value=HTMLResponse('legacy-new')))
        self.old_edit = start(patch.object(konversi_koreksi_web, 'edit', return_value=HTMLResponse('legacy-edit')))
        self.old_delete = start(patch.object(konversi_koreksi_web, 'delete', return_value=HTMLResponse('legacy-delete')))
        app = FastAPI()
        app.include_router(shell.router)
        self.client = TestClient(app, raise_server_exceptions=False)

    def test_direct_react_list_create_detail_update_delete_have_frame_and_no_store(self):
        for suffix in ('', '/baru', '/dokumen/' + str(self.document), '/dokumen/' + str(self.document) + '/ubah', '/dokumen/' + str(self.document) + '/hapus'):
            with self.subTest(suffix=suffix):
                response = self.client.get(shell.BASE + suffix)
                self.assertEqual(response.status_code, 200)
                self.assertIn('id="lajur-lot-conversion"', response.text)
                self.assertIn('role="status"', response.text)
                self.assertIn('data-company-id="' + str(self.company) + '"', response.text)
                self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertTrue(self.page.call_args.kwargs['frontend_header'])
        self.principal.assert_not_called()

    def test_expired_session_or_missing_company_cannot_publish_shell(self):
        self.auth.side_effect = HTTPException(401, 'Sesi berakhir')
        self.assertEqual(self.client.get(shell.BASE).status_code, 401)
        self.auth.side_effect = None
        self.auth.return_value = (self.actor, None, 'synthetic-csrf')
        self.assertEqual(self.client.get(shell.BASE).status_code, 403)
        self.assets.assert_not_called()
        self.page.assert_not_called()

    def test_missing_assets_or_disabled_shell_does_not_render_half_a_workspace(self):
        self.assets.return_value = ''
        response = self.client.get(shell.BASE)
        self.assertEqual(response.status_code, 503)
        self.assertIn('Tidak ada perubahan disimpan', response.text)
        self.page.assert_not_called()
        self.auth.reset_mock()
        with patch.dict(os.environ, LAJUR_PHYSICAL_LOTS72_ENABLED='0'):
            self.assertEqual(self.client.get(shell.BASE).status_code, 404)
        self.auth.assert_not_called()

    def test_no_js_disclosure_and_native_list_and_form_keep_actual_legacy_arguments(self):
        response = self.client.get(shell.BASE)
        self.assertIn('<noscript>', response.text)
        self.assertIn(shell.BASE + '?native=1', response.text)
        self.assertIn('alokasi fisik otomatis', response.text)
        self.assertIn('Tidak ada transaksi disimpan', response.text)
        self.assertEqual(self.client.get(shell.BASE + '?native=1&page=3&status=dikoreksi').text, 'legacy-list')
        self.assertEqual(self.old_listing.call_args.args[1:], (3, 'dikoreksi'))
        self.assertEqual(self.client.get(shell.BASE + '/baru?native=1&produk=produk-qa&company=company-qa&q=QA&page=2').text, 'legacy-new')
        self.assertEqual(self.old_new.call_args.args[1:], ('produk-qa', 'company-qa', 'QA', 2))
        self.principal.assert_not_called()

    def test_company_attribute_is_escaped_even_if_the_session_adapter_is_malformed(self):
        malicious = '"><img src=x onerror=alert(1)>'
        self.auth.return_value = (self.actor, malicious, 'synthetic-csrf')
        response = self.client.get(shell.BASE)
        self.assertEqual(response.status_code, 200)
        self.assertIn('data-company-id="' + escape(malicious, quote=True) + '"', response.text)
        self.assertNotIn('<img', response.text)

    def test_unknown_routes_and_malformed_document_ids_stop_before_auth(self):
        for suffix, status in (('/not-a-route/extra', 404), ('/dokumen/not-a-uuid', 422), ('/dokumen/' + str(self.document) + '/duplikat', 404)):
            with self.subTest(suffix=suffix):
                self.assertEqual(self.client.get(shell.BASE + suffix).status_code, status)
        self.auth.assert_not_called()

    def test_canonical_owned_legacy_actions_redirect_via_only_the_public_scoped_reader(self):
        for kind in ('ubah', 'hapus'):
            with self.subTest(kind=kind):
                self.conn.execute.return_value.fetchone.return_value = ({'document_id': str(self.document)},)
                response = self.client.get(shell.BASE + '/' + str(self.source) + '/' + kind, follow_redirects=False)
                self.assertEqual(response.status_code, 303)
                self.assertEqual(response.headers['location'], shell.BASE + '/dokumen/' + str(self.document) + '/' + kind)
                self.principal.assert_called_with(self.active, read_snapshot=True)
                sql, values = self.conn.execute.call_args.args
                self.assertEqual(sql, "SELECT lajur.baca_konversi_lot72('canonical_owner',%s::jsonb)")
                query = values[0].obj
                self.assertEqual(query['company_id'], str(self.company))
                self.assertEqual(query['id'], str(self.source))
                self.assertIsNone(query['document_revision'])
                self.assertEqual((query['page'], query['per_page']), (1, 20))
                self.context.assert_called_with(unittest.mock.ANY, self.active)
        self.old_edit.assert_not_called()
        self.old_delete.assert_not_called()

    def test_untracked_legacy_actions_stay_native_after_context_recheck(self):
        self.conn.execute.return_value.fetchone.return_value = (None,)
        self.assertEqual(self.client.get(shell.BASE + '/' + str(self.source) + '/ubah').text, 'legacy-edit')
        self.assertEqual(self.client.get(shell.BASE + '/' + str(self.source) + '/hapus').text, 'legacy-delete')
        self.old_edit.assert_called_once_with(unittest.mock.ANY, self.source)
        self.old_delete.assert_called_once_with(unittest.mock.ANY, self.source)
        self.assertEqual(self.context.call_count, 2)

    def test_reader_error_or_invalid_owner_fails_closed_without_legacy_action_or_diagnostics(self):
        self.conn.execute.side_effect = psycopg.OperationalError('private-db-diagnostic')
        response = self.client.get(shell.BASE + '/' + str(self.source) + '/ubah')
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('private-db-diagnostic', response.text)
        self.conn.execute.side_effect = None
        for owner in ({'document_id': 'bad-id'}, {}, 'not-a-record'):
            with self.subTest(owner=owner):
                self.old_edit.reset_mock()
                self.conn.execute.return_value.fetchone.return_value = (owner,)
                response = self.client.get(shell.BASE + '/' + str(self.source) + '/ubah')
                self.assertEqual(response.status_code, 503)
                self.old_edit.assert_not_called()

    def test_company_switch_during_lookup_does_not_redirect_or_fall_back(self):
        self.conn.execute.return_value.fetchone.return_value = ({'document_id': str(self.document)},)
        self.context.side_effect = HTTPException(409, 'Perusahaan telah berubah.')
        response = self.client.get(shell.BASE + '/' + str(self.source) + '/hapus', follow_redirects=False)
        self.assertEqual(response.status_code, 409)
        self.assertNotIn('location', response.headers)
        self.old_delete.assert_not_called()

    def test_context_database_failure_is_a_readable_503_not_an_unhandled_error(self):
        self.conn.execute.return_value.fetchone.return_value = ({'document_id': str(self.document)},)
        self.context.side_effect = psycopg.OperationalError('private-context-diagnostic')
        response = self.client.get(shell.BASE + '/' + str(self.source) + '/ubah', follow_redirects=False)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('private-context-diagnostic', response.text)
        self.assertNotIn('location', response.headers)
        self.old_edit.assert_not_called()

    def test_main_gate_and_registration_order_delegate_to_legacy_when_off(self):
        native = legacy_sentinels(konversi_web.router, 'legacy-standard-router')
        correction = legacy_sentinels(konversi_koreksi_web.router, 'legacy-correction-router')
        with patch.object(konversi_web, 'router', native), patch.object(konversi_koreksi_web, 'router', correction):
            off = registration_client('0')
            with patch.dict(os.environ, LAJUR_PHYSICAL_LOTS72_ENABLED='0'):
                self.assertEqual(off.get(shell.BASE).text, 'legacy-standard-router')
                self.assertEqual(off.get(shell.BASE + '/baru').text, 'legacy-standard-router')
                self.assertEqual(off.get(shell.BASE + '/' + str(self.source) + '/ubah').text, 'legacy-correction-router')
            on = registration_client('1')
            self.assertIn('id="lajur-lot-conversion"', on.get(shell.BASE).text)
            self.assertIn('id="lajur-lot-conversion"', on.get(shell.BASE + '/baru').text)
        self.principal.assert_not_called()


class LotConversionAssetEntry(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / '.vite').mkdir()
        (self.root / 'assets').mkdir()
        self.env = patch.dict(os.environ, LAJUR_FRONTEND_DIST=str(self.root), LAJUR_PHYSICAL_LOTS72_ENABLED='1')
        self.env.start()
        self.addCleanup(self.env.stop)
        frontend_assets.artifact.cache_clear()
        self.addCleanup(frontend_assets.artifact.cache_clear)

    def manifest(self, value):
        (self.root / '.vite' / 'manifest.json').write_text(json.dumps(value))
        frontend_assets.artifact.cache_clear()

    def test_own_entry_shared_styles_and_static_allowlist_have_their_own_gate(self):
        for name in ('lot-qa.js', 'shared-qa.js', 'lot-qa.css'):
            (self.root / 'assets' / name).write_text('/* synthetic */')
        self.manifest({'src/lot-conversion/main.tsx': {'file': 'assets/lot-qa.js', 'imports': ['shared'], 'css': ['assets/lot-qa.css']}, 'shared': {'file': 'assets/shared-qa.js'}})
        with patch.dict(os.environ, LAJUR_PHYSICAL_LOTS72_ENABLED='0'):
            self.assertEqual(frontend_assets.lot_conversion_markup(), '')
        with patch.dict(os.environ, LAJUR_RECEIVING_ENABLED='0', LAJUR_PURCHASING69_ENABLED='0'):
            markup = frontend_assets.lot_conversion_markup()
            self.assertIn('assets/lot-qa.js', markup)
            self.assertIn('assets/lot-qa.css', markup)
            self.assertNotIn('picker-entry', markup)
            static = frontend_assets.asset('assets/shared-qa.js')
            self.assertEqual(static.media_type, 'text/javascript')
            self.assertEqual(static.headers['x-content-type-options'], 'nosniff')

    def test_missing_shared_or_unsafe_asset_never_returns_half_a_manifest(self):
        (self.root / 'assets' / 'lot-qa.js').write_text('/* synthetic */')
        self.manifest({'src/lot-conversion/main.tsx': {'file': 'assets/lot-qa.js', 'imports': ['missing']}})
        self.assertEqual(frontend_assets.lot_conversion_markup(), '')
        self.manifest({'src/lot-conversion/main.tsx': {'file': 'assets/../../outside.js'}})
        self.assertEqual(frontend_assets.lot_conversion_markup(), '')


if __name__ == '__main__':
    unittest.main()
