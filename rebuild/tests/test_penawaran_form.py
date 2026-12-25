"""Quote parser and actual HTTP routes with synthetic, mocked DB boundaries.

These are not PostgreSQL, browser-layout, hosted, or release-approval evidence.
The real form parser, CSRF/company checks, response context recheck and HTML
renderers run; only session lookup, principal connections and catalogue reads
are replaced. No application startup worker or external connection is started.
"""
from contextlib import ExitStack, contextmanager, nullcontext
from datetime import datetime, timezone
from html.parser import HTMLParser
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.parse import urlencode
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
import psycopg
from starlette.datastructures import FormData

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import penawaran as domain, penawaran_form as forms
from app import penawaran_web as screen, list_paging, web

HOST = 'quote-fixture.up.railway.app'
CSRF = 'q' * 48
ACTOR, COMPANY, ROOT, CUSTOMER, PRODUCT, LINE, KEY = (uuid4() for _ in range(7))
ACTIVE = (ACTOR, COMPANY, web._hash(CSRF))
FINGERPRINT = 'a' * 64


def raw():
    return dict(pelanggan=str(CUSTOMER), tanggal='05-12-2026', jatuh_tempo='',
                termin='Custom', referensi='REFERENSI-UTUH', harga_termasuk_pajak=False,
                pesan='Pesan utuh\nBaris kedua', item=[dict(
                    id=str(LINE), produk=str(PRODUCT), produk_revisi='1',
                    deskripsi='Deskripsi tetap', jumlah='5', satuan='kg', harga='100',
                    diskon_jenis='persen', diskon='0', versi_ppn='')])


def payload(*, revision=0, fingerprint='', state='draf'):
    value = raw()
    form = dict(csrf=CSRF, company=str(COMPANY), permintaan=str(KEY),
                revisi=str(revision), status=state, fingerprint=fingerprint, aksi='simpan')
    form.update({k: v for k, v in value.items() if k not in ('item', 'harga_termasuk_pajak')})
    for index, row in enumerate(value['item']):
        form.update({f'item.{index}.{k}': v for k, v in row.items()})
    return form


def snapshot():
    value = domain.normalize_input(raw())
    return dict(isian=value, pelanggan=dict(id=str(CUSTOMER), nama='Pelanggan contoh'),
                item=[dict(id=str(LINE), master=dict(sku='PN-ITEM', nama='Produk contoh',
                          satuan='kg'), bruto_minor=50000, diskon_minor=0,
                          neto_minor=50000, ppn_minor=0, total_minor=50000, pajak=None)],
                neto_minor=50000, ppn_minor=0, total_minor=50000)


def record():
    return dict(id=ROOT, nomor='PN-2026-000001', revisi=1, status='draf',
                snapshot=snapshot(), waktu=datetime(2026, 12, 5, tzinfo=timezone.utc),
                pengguna_id=ACTOR)


class HiddenForm(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.forms = []
        self.current = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'form':
            self.current = dict(attrs=attrs, fields={})
            self.forms.append(self.current)
        elif tag == 'input' and self.current is not None and attrs.get('type') == 'hidden':
            self.current['fields'][attrs['name']] = attrs.get('value', '')

    def handle_endtag(self, tag):
        if tag == 'form':
            self.current = None


class QuoteNativeParser(unittest.TestCase):
    def test_optional_empty_columns_stay_on_their_own_item(self):
        data = payload()
        second = dict(raw()['item'][0], id=str(uuid4()), produk=str(uuid4()),
                      deskripsi='', jumlah='2', versi_ppn='')
        data.update({f'item.1.{k}': v for k, v in second.items()})
        parsed = forms.parse(FormData(data))
        self.assertEqual(parsed['raw']['item'][0]['deskripsi'], 'Deskripsi tetap')
        self.assertEqual(parsed['raw']['item'][1], second)
        self.assertFalse(parsed['raw']['harga_termasuk_pajak'])

    def test_duplicate_unknown_sparse_and_missing_optional_columns_are_rejected(self):
        base = list(payload().items())
        cases = [base + [('csrf', CSRF)], base + [('total_minor', '1')],
                 [(k.replace('item.0.', 'item.1.'), v) for k, v in base],
                 [(k, v) for k, v in base if k != 'item.0.versi_ppn']]
        for pairs in cases:
            with self.subTest(names=[k for k, _ in pairs]), self.assertRaises(domain.Invalid):
                forms.parse(FormData(pairs))

    def test_forty_complete_rows_allowed_and_forty_one_rejected(self):
        data = payload()
        for index in range(1, 40):
            row = dict(raw()['item'][0], id=str(uuid4()))
            data.update({f'item.{index}.{k}': v for k, v in row.items()})
        self.assertEqual(len(forms.parse(FormData(data))['raw']['item']), 40)
        data.update({f'item.40.{k}': v for k, v in raw()['item'][0].items()})
        with self.assertRaises(domain.Invalid):
            forms.parse(FormData(data))

    def test_mutation_and_identity_metadata_are_not_coerced_or_client_totals(self):
        for key, value in [('company', 'not-uuid'), ('permintaan', ''), ('revisi', '-1'),
                           ('status', 'dihapus'), ('fingerprint', 'A' * 64),
                           ('aksi', 'posting'), ('harga_termasuk_pajak', 'on')]:
            data = payload(); data[key] = value
            with self.subTest(key=key), self.assertRaises(domain.Invalid):
                forms.parse(FormData(data))


class Result:
    def __init__(self, row=None, rows=()):
        self.row, self.rows = row, rows

    def fetchone(self):
        return self.row

    def fetchall(self):
        return self.rows


class FakeConnection:
    """Reject every unplanned SQL call, especially implicit mutations."""
    def __init__(self):
        self.calls = []
        self.writer_error = None

    def execute(self, query, params=None):
        self.calls.append((query, params))
        if query.startswith('SELECT lajur.simpan_penawaran43('):
            if self.writer_error:
                raise self.writer_error
            return Result((uuid4(),))
        if query.startswith('SELECT lajur.pratinjau_penawaran43('):
            return Result((dict(snapshot=snapshot(), fingerprint=FINGERPRINT),))
        if query.startswith('SELECT snapshot,encode('):
            return Result((snapshot(), FINGERPRINT))
        if 'FROM lajur.versi_penawaran43 v JOIN lajur.penawaran43 r' in query:
            return Result(rows=[])
        raise AssertionError('Unexpected SQL in HTTP boundary fixture: ' + str(query))

    def writers(self):
        return [call for call in self.calls if call[0].startswith('SELECT lajur.simpan_penawaran43(')]


class QuoteHttpBoundary(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack(); self.addCleanup(self.stack.close)
        self.conn = FakeConnection(); self.contexts = []

        @contextmanager
        def principal(active, *, read_snapshot=False):
            self.assertEqual(active[:2], ACTIVE[:2])
            self.contexts.append(read_snapshot)
            yield self.conn

        self.stack.enter_context(patch.dict(os.environ, dict(
            LAJUR_PENAWARAN_ENABLED='1', LAJUR_PUBLIC_HOST=HOST, LAJUR_CSRF_SECRET='s' * 48)))
        self.session = self.stack.enter_context(patch.object(web, '_session', return_value=ACTIVE))
        self.stack.enter_context(patch.object(web, '_principal', side_effect=principal))
        self.stack.enter_context(patch.object(web, '_page', side_effect=lambda title, body, active:
            HTMLResponse('<main><h1>' + title + '</h1>' + body + '</main>')))
        self.stack.enter_context(patch.object(screen.gate, 'ready', return_value=True))
        self.stack.enter_context(patch.object(screen.reads, 'options', return_value={}))
        self.receipt = self.stack.enter_context(patch.object(screen.reads, 'receipt', return_value=None))
        self.stack.enter_context(patch.object(screen.reads, 'source', return_value=record()))
        self.stack.enter_context(patch.object(screen.reads, 'history', return_value=[]))
        self.stack.enter_context(patch.object(screen, 'names', return_value=None))
        app = FastAPI()
        app.add_middleware(list_paging.ListPreferences)
        app.include_router(screen.router)
        self.client = TestClient(app, base_url='https://' + HOST,
                                 cookies={'lajur_csrf': CSRF}, follow_redirects=False)
        self.addCleanup(self.client.close)

    def post(self, path, data):
        return self.client.post(path, content=urlencode(data), headers={
            'Origin': 'https://' + HOST, 'Content-Type': 'application/x-www-form-urlencoded'})

    def test_new_get_has_one_save_and_cancel_without_allocating_or_writing(self):
        response = self.client.get(domain.BASE + '/baru')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Tambah Penawaran', response.text)
        self.assertIn('Simpan Penawaran', response.text)
        self.assertIn('data-quote-cancel', response.text)
        self.assertIn('href="' + domain.BASE + '" data-quote-cancel', response.text)
        self.assertEqual(self.conn.calls, [])
        self.assertLess(response.text.index('id="loading-state"'), response.text.rindex('data-quote-save'))

    def test_save_posts_once_without_a_required_preview_round_trip(self):
        response = self.post(domain.BASE + '/simpan/' + str(ROOT), payload())
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers['location'], domain.BASE + '/' + str(ROOT))
        writes = self.conn.writers(); self.assertEqual(len(writes), 1)
        self.assertEqual(writes[0][1][:5], (ROOT, 0, KEY, 'buat', 'draf'))
        self.assertEqual(writes[0][1][-1], FINGERPRINT)
        self.assertEqual(writes[0][1][5].obj, domain.normalize_input(raw()))
        self.assertEqual(len([q for q, _ in self.conn.calls if 'pratinjau_penawaran43(' in q]), 1)

    def test_existing_quote_edit_preserves_status_and_root(self):
        data = payload(revision=1, fingerprint=FINGERPRINT, state='diterima')
        response = self.post(domain.BASE + '/simpan/' + str(ROOT), data)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(self.conn.writers()[0][1][:5], (ROOT, 1, KEY, 'ubah', 'diterima'))
        self.assertFalse(any('pratinjau_penawaran43(' in q for q, _ in self.conn.calls))

    def test_invalid_quantity_keeps_all_input_and_key_without_writer(self):
        data = payload(); data['item.0.jumlah'] = '0'
        response = self.post(domain.BASE + '/simpan/' + str(ROOT), data)
        self.assertEqual(response.status_code, 422)
        for value in ('REFERENSI-UTUH', 'Deskripsi tetap', 'Pesan utuh', str(KEY),
                      'name="item.0.jumlah" value="0"'):
            self.assertIn(value, response.text)
        self.assertEqual(self.conn.writers(), [])

    def test_sql_validation_failure_preserves_input_after_one_attempt(self):
        self.conn.writer_error = psycopg.errors.InvalidParameterValue('Diskon melebihi nilai baris')
        response = self.post(domain.BASE + '/simpan/' + str(ROOT), payload(fingerprint=FINGERPRINT))
        self.assertEqual(response.status_code, 422)
        self.assertIn('REFERENSI-UTUH', response.text); self.assertIn(str(KEY), response.text)
        self.assertEqual(len(self.conn.writers()), 1)

    def test_uncertain_save_retains_request_identity_and_disables_resubmit(self):
        self.conn.writer_error = psycopg.OperationalError('synthetic connection loss')
        response = self.post(domain.BASE + '/simpan/' + str(ROOT), payload(fingerprint=FINGERPRINT))
        self.assertEqual(response.status_code, 503)
        self.assertIn('data-uncertain="1"', response.text)
        self.assertIn('<fieldset disabled>', response.text)
        self.assertIn(domain.BASE + '/status/' + str(KEY), response.text)
        self.assertIn('REFERENSI-UTUH', response.text)
        self.assertEqual(len(self.conn.writers()), 1)

    def test_csrf_and_company_denied_before_any_database_mutation(self):
        for field, value, expected in [('csrf', 'bad', 403), ('company', str(uuid4()), 409)]:
            data = payload(); data[field] = value
            with self.subTest(field=field):
                response = self.post(domain.BASE + '/simpan/' + str(ROOT), data)
                self.assertEqual(response.status_code, expected)
                self.assertEqual(self.conn.calls, [])

    def test_preview_response_is_withheld_when_company_changes(self):
        self.session.side_effect = [ACTIVE, (ACTOR, uuid4(), ACTIVE[2])]
        response = self.post(domain.BASE + '/simpan/' + str(ROOT) + '/pratinjau', payload())
        self.assertEqual(response.status_code, 409)
        self.assertNotIn('Pelanggan contoh', response.text)
        self.assertEqual(self.conn.writers(), [])

    def test_preview_response_is_withheld_when_access_is_revoked_after_calculation(self):
        with patch.object(web, '_principal', side_effect=[
                nullcontext(self.conn), HTTPException(403, 'revoked synthetic membership')]):
            response = self.post(domain.BASE + '/simpan/' + str(ROOT) + '/pratinjau', payload())
        self.assertEqual(response.status_code, 403)
        self.assertNotIn('Pelanggan contoh', response.text)
        self.assertEqual(self.conn.writers(), [])

    def test_detail_edit_and_delete_confirmation_get_never_post(self):
        for suffix in ('', '/ubah', '/hapus'):
            with self.subTest(suffix=suffix):
                response = self.client.get(domain.BASE + '/' + str(ROOT) + suffix)
                self.assertEqual(response.status_code, 200)
                self.assertIn('Penawaran', response.text)
                self.assertNotIn('Data belum dapat ditampilkan', response.text)
        self.assertEqual(self.conn.writers(), [])

    def test_actual_delete_confirmation_form_can_submit_and_cancel_is_get(self):
        response = self.client.get(domain.BASE + '/' + str(ROOT) + '/hapus')
        self.assertEqual(response.status_code, 200)
        form = [form for form in HiddenForm(response.text).forms
                if 'data-quote-delete' in form['attrs']][-1]
        self.assertIn('href="' + domain.BASE + '/' + str(ROOT) + '">Batal</a>', response.text)
        self.assertEqual(self.conn.writers(), [])
        response = self.post(form['attrs']['action'], form['fields'])
        self.assertEqual(response.status_code, 303)
        self.assertEqual(len(self.conn.writers()), 1)
        self.assertEqual(self.conn.writers()[0][1][3:5], ('hapus', 'dihapus'))

    def test_list_fetches_only_requested_window_plus_continuation_sentinel(self):
        response = self.client.get(domain.BASE + '?native=1&per_page=20&page=3')
        self.assertEqual(response.status_code, 200)
        calls = [call for call in self.conn.calls if 'LIMIT %s OFFSET %s' in call[0]]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][1][-2:], (21, 40))
        self.assertIn('data-list-size="20"', response.text)
        self.assertEqual(self.conn.writers(), [])

    def test_invalid_page_size_and_oversized_body_do_not_reach_writer(self):
        self.assertEqual(self.client.get(domain.BASE + '?per_page=101').status_code, 422)
        data = payload(); data['pesan'] = 'x' * 66000
        self.assertEqual(self.post(domain.BASE + '/simpan/' + str(ROOT), data).status_code, 413)
        self.assertEqual(self.conn.calls, [])

    def test_feature_disabled_is_404_without_principal_access(self):
        with patch.dict(os.environ, {'LAJUR_PENAWARAN_ENABLED': '0'}):
            response = self.client.get(domain.BASE)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.conn.calls, [])

    def test_unready_catalogue_keeps_new_form_disabled_and_shows_retry(self):
        with patch.object(screen.gate, 'ready', return_value=False):
            response = self.client.get(domain.BASE + '/baru')
        self.assertEqual(response.status_code, 200)  # Existing streamed-shell contract.
        self.assertIn('<fieldset disabled>', response.text)
        self.assertIn('Data belum dapat ditampilkan', response.text)
        self.assertIn('Coba lagi', response.text)
        self.assertEqual(self.conn.calls, [])


if __name__ == '__main__':
    unittest.main()
