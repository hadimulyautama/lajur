"""Kontrak HTTP dan scaffold AP. Transaksi PostgreSQL dan Chromium dijalankan oleh fixture CI."""
from contextlib import nullcontext
from datetime import date
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, patch
from uuid import UUID

import psycopg
from fastapi import HTTPException
from starlette.requests import Request

from test_pajak_stream import Markup
from app import biaya_terutang as utang, biaya_terutang_web as ui, web


class BiayaTerutangStream(IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = (UUID(int=1), UUID(int=2), 'synthetic')
        self.ident = UUID(int=10)
        self.supplier = UUID(int=11)
        self.choices = {'pemasok': [(str(self.supplier), 'Pemasok contoh')], 'beban': [('5600', 'Beban')],
                        'kas': [('1110', 'Kas')]}
        self.enterContext(patch.object(web, '_session', return_value=self.session))
        db = Mock()
        db.execute.return_value.fetchone.return_value = ('Contoh','operator@contoh.invalid',1)
        self.enterContext(patch.object(web.db, 'identitas', return_value=nullcontext(db)))
        self.principal = self.enterContext(patch.object(web, '_principal', return_value=nullcontext(Mock())))

    def request(self, path='', query=b'', method='GET', body=b''):
        async def receive():
            return {'type': 'http.request', 'body': body, 'more_body': False}
        return Request({'type': 'http', 'method': method, 'scheme': 'https', 'server': ('fixture.test', 443),
                        'path': ui.BASE + path, 'query_string': query,
                        'headers': [(b'cookie', b'lajur_csrf=synthetic'),
                                    (b'content-type', b'application/x-www-form-urlencoded')]}, receive)

    def form(self):
        return {'csrf': 'synthetic', 'id': str(self.ident), 'company': str(self.session[1]),
                'request_key': str(UUID(int=3)), 'revisi': '0', 'tanggal': '2026-01-10',
                'jatuh_tempo': '2026-01-31', 'keterangan': 'Servis & material', 'pemasok_id': str(self.supplier),
                'akun_beban': '5600', 'jumlah': '1250000'}

    async def test_list_table_and_filter_render_before_data_even_if_query_fails(self):
        with patch.object(utang, 'daftar', side_effect=Exception('do-not-show')) as query:
            response = ui.daftar(self.request(query=b'q=alat'), q='alat')
            self.assertEqual(response.headers['cache-control'], 'no-store')
            first = Markup(await anext(response.body_iterator))
            query.assert_not_called()
            self.assertTrue(first.find('a', href='/biaya/baru'))
            self.assertTrue(first.find('form', action=ui.BASE))
            self.assertFalse(first.find('a', href=ui.BASE + '/laporan'))
            self.assertTrue(first.find('input', name='q', value='alat'))
            self.assertTrue(first.find('th', scope='col'))
            second = await anext(response.body_iterator)
            self.assertIn('Coba lagi', second)
            self.assertIn('href="/biaya-terutang?q=alat"', second)
            self.assertNotIn('do-not-show', second)
            self.assertIn('#loading-state,#page-scaffold{display:none}', second)

    async def test_empty_company_and_empty_filter_have_distinct_messages(self):
        with patch.object(utang, 'daftar', return_value=[]):
            for q, expected in [('', 'Belum ada biaya terutang.'), ('lain', 'Tidak ada dokumen yang cocok.')]:
                response = ui.daftar(self.request(), q=q)
                await anext(response.body_iterator)
                chunk = await anext(response.body_iterator)
                self.assertIn(expected, chunk)
                self.assertIn('Jatuh tempo</th>', chunk)

    async def test_editor_displays_fields_before_read_and_keeps_key(self):
        with patch.object(utang, 'pilihan', return_value=self.choices) as query:
            response = ui.baru(self.request('/baru'))
            first = Markup(await anext(response.body_iterator))
            query.assert_not_called()
            self.assertTrue(first.find('span', **{'aria-current': 'page'}))
            self.assertFalse(first.find('a', href=ui.BASE + '/baru'))
            self.assertTrue(first.find('a', href='/biaya/baru'))
            self.assertTrue(first.find('input', name='jatuh_tempo', type='date'))
            self.assertTrue(first.find('select', name='pemasok_id'))
            self.assertTrue(first.find('fieldset', disabled=None))
            key, = first.find('input', name='request_key')
            second = Markup(await anext(response.body_iterator))
            query.assert_called_once()
            self.assertTrue(second.find('input', name='request_key', value=key['value']))
            self.assertFalse(second.find('fieldset', disabled=None))
            self.assertTrue(second.find('option', value=str(self.supplier)))
            self.assertTrue(second.find('input', name='company', value=str(self.session[1])))
            self.assertFalse(second.find('input', name='akun_utang'))

    async def test_detail_actions_follow_document_state_and_no_edit_after_post(self):
        row = dict(id=self.ident, pemasok_id=self.supplier, status='sebagian', jumlah=125000000, dibayar=45000000,
                   sisa=80000000, keterangan='Jasa contoh', jatuh_tempo=date(2026,1,31), revisi=3, pembayaran=[])
        path = '/' + str(self.ident)
        with patch.object(utang, 'detail', return_value=row) as lookup, patch.object(utang, 'pilihan', return_value=self.choices):
            response = ui.detail(self.request(path), self.ident)
            shell = await anext(response.body_iterator)
            self.assertIn('Riwayat pembayaran</caption>', shell)
            self.assertTrue(Markup(shell).find('fieldset', disabled=None))
            lookup.assert_not_called()
            loaded = await anext(response.body_iterator)
            self.assertIn('Rp800.000,00', loaded)
            self.assertTrue(Markup(loaded).find('form', action=ui.BASE + path + '/bayar'))
            self.assertNotIn(path + '/posting', loaded)
            self.assertNotIn(path + '/koreksi', loaded)
            self.assertNotIn(path + '/ubah', loaded)
            self.assertIn('pembayaran tercatat', loaded)

    async def test_report_preserves_cutoff_buckets_and_control_difference(self):
        document = dict(id=self.ident, keterangan='Perawatan Januari', nama_pemasok='Pemasok Contoh',
                        tanggal=date(2026,1,10), jatuh_tempo=date(2026,1,31), jumlah=125000000,
                        dibayar=45000000, sisa=80000000, kategori='jatuh_hari_ini')
        report = {'dokumen': [document], 'pemasok': [], 'umur': {'jatuh_hari_ini': 80000000}, 'total_sisa': 80000000,
                  'kontrol': [dict(akun_utang='2100', nama='Utang', buku_besar=87500000,
                                   pembantu=80000000, selisih=7500000)]}
        with patch.object(utang, 'laporan', return_value=report) as read:
            response = ui.laporan(self.request('/laporan', query=b'per=2026-01-31'), per='2026-01-31')
            first = await anext(response.body_iterator)
            read.assert_not_called()
            self.assertIn('Rekonsiliasi akun utang</caption>', first)
            self.assertTrue(Markup(first).find('input', name='per', value='2026-01-31'))
            loaded = await anext(response.body_iterator)
            self.assertEqual(read.call_args.args[1], date(2026,1,31))
            self.assertIn(f'href="{ui.BASE}/{self.ident}">Perawatan Januari</a>', loaded)
            for value in ('Pemasok Contoh', 'Jatuh tempo hari ini', 'Rp875.000,00', 'Rp800.000,00', 'Rp75.000,00'):
                self.assertIn(value, loaded)

    async def test_form_rejects_oversized_duplicate_and_extra_before_writer(self):
        for body, expected in [(b'jumlah=' + b'0' * 8192, 413), (b'jumlah=2&jumlah=2', 422),
                               (b'akun_utang=2100', 422), (b'keterangan=%00', 422)]:
            with self.assertRaises(HTTPException) as exc:
                await ui.browser_form(self.request('/baru', method='POST', body=body))
            self.assertEqual(exc.exception.status_code, expected)
        self.principal.assert_not_called()

    def test_invalid_supplier_id_retains_input_without_invalid_lookup(self):
        form = self.form()
        form['pemasok_id'] = 'tidak-valid'
        with patch.object(web, '_csrf'), patch.object(utang, 'pilihan', return_value=self.choices) as choices:
            response = ui.simpan_baru(self.request('/baru'), form)
        self.assertEqual(response.status_code, 422)
        self.assertIsNone(choices.call_args.kwargs['pemasok_id'])
        markup = Markup(response.body)
        self.assertTrue(markup.find('p', role='alert'))
        self.assertTrue(markup.find('option', value='tidak-valid', selected=None))
        for name in ('keterangan', 'jumlah', 'tanggal', 'request_key'):
            self.assertTrue(markup.find('input', name=name, value=form[name]))

    def test_conflicting_payment_retains_original_retry_key_and_inputs(self):
        form = {'csrf': 'synthetic', 'company': str(self.session[1]), 'request_key': str(UUID(int=16)),
                'tanggal': '2026-01-20', 'jumlah': '900000', 'akun_kas': '1110'}
        with patch.object(web, '_csrf'), patch.object(utang, 'pilihan', return_value=self.choices), \
                patch.object(utang, 'bayar', side_effect=psycopg.errors.TooManyRows()):
            response = ui.bayar(self.request('/' + str(self.ident) + '/bayar'), self.ident, form)
        self.assertEqual(response.status_code, 409)
        rendered = Markup(response.body)
        self.assertTrue(rendered.find('p', role='alert'))
        for name in ('tanggal', 'jumlah', 'request_key'):
            self.assertTrue(rendered.find('input', name=name, value=form[name]))
        self.assertTrue(rendered.find('option', value='1110', selected=None))
        self.assertTrue(rendered.find('a', href=ui.BASE + '/' + str(self.ident)))

    def test_stale_company_and_invalid_csrf_stop_every_action(self):
        for action, extra in [('baru', {}), ('ubah', {'revisi': '1'}), ('posting', {'revisi': '1'}), ('bayar', {}), ('koreksi', {})]:
            data = dict(self.form(), **extra)
            for valid_csrf in (True, False):
                with patch.object(web, '_csrf', side_effect=None if valid_csrf else HTTPException(403)):
                    with self.assertRaises(HTTPException) as exc:
                        ui.submit(action, self.request('/' + action), self.ident, dict(data, company=str(UUID(int=4))))
                self.assertEqual(exc.exception.status_code, 409 if valid_csrf else 403)
        self.principal.assert_not_called()


if __name__ == '__main__':
    import unittest
    unittest.main()
