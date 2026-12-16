"""Rendered, streamed PPN pages under a synthetic session, independent of PostgreSQL."""
from contextlib import nullcontext
from datetime import date
from html.parser import HTMLParser
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlencode
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from starlette.datastructures import FormData
from starlette.requests import Request
from app import pajak_web, web


class Markup(HTMLParser):
    """Read actual element attributes, including the valueless checked/disabled flags."""
    def __init__(self, chunk):
        super().__init__()
        self.elements = []
        self.feed(chunk.decode() if isinstance(chunk, bytes) else chunk)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))

    def find(self, tag, **attrs):
        return [actual for name, actual in self.elements if name == tag
                and all(k in actual and actual[k] == v for k, v in attrs.items())]


class PajakStream(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = (UUID(int=1), UUID(int=2), 'synthetic-hash')
        self.enterContext(patch.dict(os.environ, {'LAJUR_PAJAK_ENABLED': '1'}))
        self.enterContext(patch.object(web, '_session', return_value=self.session))
        identity = Mock()
        identity.execute.return_value.fetchone.return_value = ('Perusahaan Contoh A', 'operator@contoh.invalid', 1)
        self.enterContext(patch.object(web.db, 'identitas', return_value=nullcontext(identity)))
        self.catalog = Mock()
        self.catalog.execute.return_value.fetchall.return_value = []
        self.enterContext(patch.object(web, '_principal', return_value=nullcontext(self.catalog)))

    @staticmethod
    def request(path, **query):
        return Request({'type': 'http', 'method': 'GET', 'scheme': 'https',
                        'server': ('lajur.example.test', 443), 'path': path,
                        'query_string': urlencode(query).encode('ascii'),
                        'headers': [(b'cookie', b'lajur_csrf=synthetic')]})

    async def listing_shell(self, **filters):
        request = self.request('/pajak', **filters)
        response = pajak_web.daftar(request, **filters)
        chunk = await anext(response.body_iterator)
        first = Markup(chunk)
        self.catalog.execute.assert_not_called()
        self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertTrue(first.find('nav', **{'aria-label': 'Navigasi utama'}))
        self.assertTrue(first.find('a', href='/pajak'))
        self.assertTrue(first.find('a', href='/pajak/baru'))
        self.assertTrue(first.find('form', method='get', action='/pajak'))
        self.assertTrue(first.find('thead'))
        self.assertTrue(first.find('th', scope='col'))
        for label in ('Nama pajak', 'Digunakan untuk', 'Persentase efektif', 'Akun pajak', 'Versi terbaru mulai', 'Status'):
            self.assertIn(f'<th scope="col">{label}</th>', chunk)
        self.assertTrue(first.find('span', role='status'))
        if 'q' in filters:
            self.assertTrue(first.find('input', name='q', value=filters['q']))
        return response

    async def test_shell_then_empty_table(self):
        response = await self.listing_shell()
        chunk = await anext(response.body_iterator)
        self.catalog.execute.assert_called()
        loaded = Markup(chunk)
        self.assertTrue(loaded.find('thead'))
        self.assertIn('Belum ada', chunk)
        self.assertFalse(loaded.find('section', role='alert'))

    async def test_empty_filter_is_not_presented_as_an_empty_company(self):
        response = await self.listing_shell(q='Kosong', arah='jual', status='semua')
        chunk = await anext(response.body_iterator)
        self.assertIn('Tidak ada aturan yang cocok dengan filter.', chunk)
        self.assertTrue(Markup(chunk).find('thead'))

    async def test_failed_query_keeps_form_and_table_and_retries_same_get(self):
        filters = {'q': 'A & B'}
        self.catalog.execute.side_effect = RuntimeError('synthetic-error-not-for-the-page')
        response = await self.listing_shell(**filters)
        chunk = await anext(response.body_iterator)
        failed = Markup(chunk)
        self.assertTrue(failed.find('section', role='alert'))
        self.assertTrue(failed.find('a', href='/pajak?' + urlencode(filters)))
        self.assertNotIn('synthetic-error-not-for-the-page', chunk)
        self.assertNotIn('#page-scaffold{display:none}', chunk)

    async def test_initial_editor_exists_before_account_query(self):
        response = pajak_web.baru(self.request('/pajak/baru'))
        shell = Markup(await anext(response.body_iterator))
        self.catalog.execute.assert_not_called()
        self.assertTrue(shell.find('form', method='post'))
        self.assertTrue(shell.find('input', name='kode'))
        self.assertTrue(shell.find('select', name='perlakuan'))
        self.assertTrue(shell.find('input', name='mulai', type='date'))
        self.assertTrue(shell.find('button', type='submit', disabled=None))
        loaded = Markup(await anext(response.body_iterator))
        self.catalog.execute.assert_called()
        self.assertTrue(loaded.find('form', method='post'))
        self.assertTrue(loaded.find('input', name='company', value=str(self.session[1])))
        self.assertFalse(loaded.find('button', type='submit', disabled=None))
        self.assertFalse(loaded.find('input', name='gantikan_terbuka'))
        ids = [attrs['id'] for _, attrs in shell.elements + loaded.elements if 'id' in attrs]
        self.assertEqual(len(ids), len(set(ids)), 'Duplicate IDs break label/list relationships')

    async def test_open_ended_version_needs_explicit_unchecked_consent(self):
        ident = UUID(int=3)
        begin = date(2027, 1, 1)
        result = self.catalog.execute.return_value
        result.fetchone.side_effect = [('PPN-UJI', 'Contoh', 'jual', True, 1), (begin, None)]
        result.fetchall.side_effect = [
            [(begin, None, None, 'belum_ditetapkan', None, 'belum_ditetapkan',
              None, None, None, None, None)], []]
        response = pajak_web.detail(self.request('/pajak/' + str(ident)), ident)
        shell = Markup(await anext(response.body_iterator))
        self.catalog.execute.assert_not_called()
        self.assertTrue(shell.find('thead'))
        chunk = await anext(response.body_iterator)
        element, = Markup(chunk).find('input', type='checkbox', name='gantikan_terbuka', value='1')
        self.assertNotIn('checked', element)
        self.assertIn('01-01-2027', chunk)
        self.assertIn('sehari sebelum', chunk)
        self.assertIn('Tanpa tanggal akhir', chunk)
        self.assertIn('Belum ditetapkan', chunk)

    def test_validation_error_retains_input_and_consent_control(self):
        ident = UUID(int=3)
        path = f'/pajak/{ident}/versi'
        # The existing version is open. An unrelated invalid date must leave both
        # the next version's fields and the option to confirm replacement intact.
        form = FormData({'company': str(self.session[1]), 'csrf': 'synthetic',
                         'revisi': '1', 'versi_id': str(UUID(int=4)), 'kode': 'UJI',
                         'nama': 'Aturan contoh', 'arah': 'jual', 'mulai': '2028-01-01',
                         'sampai': '2027-01-01', 'perlakuan': 'belum_ditetapkan',
                         'metode': 'belum_ditetapkan', 'pasal': 'Bagian uji'})
        self.catalog.execute.return_value.fetchone.return_value = (date(2027,1,1), None)
        with patch.object(web, '_csrf'):
            response = pajak_web.tambah_versi(self.request(path), ident, form)
        self.assertEqual(response.status_code, 422)
        rendered = Markup(response.body)
        self.assertTrue(rendered.find('p', role='alert'))
        self.assertTrue(rendered.find('input', name='pasal', value='Bagian uji'))
        self.assertTrue(rendered.find('input', name='mulai', value='2028-01-01'))
        consent, = rendered.find('input', name='gantikan_terbuka', type='checkbox')
        self.assertNotIn('checked', consent)


if __name__ == '__main__':
    unittest.main()
