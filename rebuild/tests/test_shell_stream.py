"""Focused rendering tests: no connection to Railway or real data."""
import sys
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fastapi.responses import HTMLResponse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import web


class StreamTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # These rendering-only tests deliberately stub the authorization boundary.
        scope=patch.object(web.identity_stream116,'stream_reads',side_effect=nullcontext)
        scope.start();self.addCleanup(scope.stop)

    async def test_shell_arrives_before_data_query(self):
        calls = []
        request = SimpleNamespace(url=SimpleNamespace(path='/draf'))
        with patch.object(web, '_page', return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')), \
             patch.object(web, '_session', return_value=('actor','company','csrf')), \
             patch.object(web, '_principal', return_value=nullcontext()):
            response = web._stream_page('Draf', ('actor','company','csrf'), request, lambda: calls.append(1) or '<p>data</p>')
            first = await anext(response.body_iterator)
            self.assertIn('Memuat', first)
            # Pending status remains detectable by Back restoration, with no
            # visible panel or vertical space ahead of the usable scaffold.
            self.assertIn('id="loading-state" role="status"', first)
            self.assertIn('position:absolute;width:1px;height:1px', first)
            self.assertIn('clip-path:inset(50%)', first)
            self.assertNotIn('class="panel state"', first)

            self.assertEqual(calls, [])
            second = await anext(response.body_iterator)
            self.assertIn('<p>data</p>', second)
            self.assertEqual(calls, [1])
            self.assertEqual(response.headers['cache-control'], 'no-store')

    async def test_switched_company_discards_result(self):
        request = SimpleNamespace(url=SimpleNamespace(path='/draf'))
        with patch.object(web, '_page', return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')), \
             patch.object(web, '_session', side_effect=[('actor','A','csrf'),('actor','B','csrf')]), \
             patch.object(web, '_principal', return_value=nullcontext()):
            response = web._stream_page('Draf', ('actor','A','csrf'), request, lambda: '<p>STALE A</p>')
            await anext(response.body_iterator)
            second = await anext(response.body_iterator)
            self.assertNotIn('STALE A', second)
            self.assertIn('Coba lagi', second)

    async def test_all_page_scaffolds_and_empty_states(self):
        calls = []
        class Connection:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def execute(self, query):
                calls.append(query)
                return self
            def fetchall(self): return []
        request = SimpleNamespace(url=SimpleNamespace(path='/draf'), cookies={'lajur_csrf':'fixture'})
        cases = (
            (web.drafts, ('Draf terbaru','Keterangan','Buat draf jurnal','Simpan draf'), 'Belum ada draf jurnal.'),
            (web.daftar_akun, ('Tambah akun','Daftar akun','Nama akun','Kategori'), 'Belum ada akun.'),
            (web.ledger, ('Saldo per akun','Akun','Debit (sen)','Kredit (sen)'), 'Belum ada jurnal yang diposting.'),
        )
        with patch.object(web, '_page', return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')), \
             patch.object(web, '_session', return_value=('actor','company','csrf')), \
             patch.object(web, '_principal', side_effect=lambda session: Connection()), \
             patch.object(web, '_posting_enabled', return_value=True):
            for handler, headings, empty_text in cases:
                calls.clear()
                response = handler(request)
                first = await anext(response.body_iterator)
                self.assertTrue(all(text in first for text in headings))
                self.assertEqual(calls, [])
                second = await anext(response.body_iterator)
                self.assertRegex(second, r'<table(?:\s[^>]*)?>')
                self.assertIn(empty_text, second)
                self.assertTrue(calls)

    async def test_failed_load_replaces_disabled_scaffold_with_retry(self):
        request = SimpleNamespace(url=SimpleNamespace(path='/draf'))
        def fail(): raise RuntimeError('internal fixture error')
        with patch.object(web, '_page', return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')), \
             patch.object(web, '_session', return_value=('actor','company','csrf')):
            response = web._stream_page('Draf', ('actor','company','csrf'), request, fail,
                                        '<table><th>Keterangan</th></table><button disabled>Simpan draf</button>')
            first = await anext(response.body_iterator)
            second = await anext(response.body_iterator)
            self.assertIn('<th>Keterangan</th>', first)
            self.assertIn('disabled', first)
            self.assertIn('Coba lagi', second)
            self.assertIn('#loading-state,#page-scaffold{display:none}', second)
            self.assertIn('role="alert"', second)
            self.assertIn('href="/draf"', second)
            self.assertNotIn('internal fixture error', second)

    async def test_load_failure_offers_retry_without_error_detail(self):
        request = SimpleNamespace(url=SimpleNamespace(path='/akun'))
        def fail():
            raise RuntimeError('internal fixture error')
        with patch.object(web, '_page', return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')), \
             patch.object(web, '_session', return_value=('actor','company','csrf')):
            response = web._stream_page('Akun', ('actor','company','csrf'), request, fail)
            await anext(response.body_iterator)
            second = await anext(response.body_iterator)
            self.assertIn('Coba lagi', second)
            self.assertNotIn('internal fixture error', second)


if __name__ == '__main__':
    unittest.main()
