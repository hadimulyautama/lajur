"""Bounded opening contracts: exact inputs, authority and uncertain save recovery."""
from contextlib import nullcontext
from html.parser import HTMLParser
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID
import sys,unittest
import psycopg
from starlette.datastructures import FormData
from fastapi import HTTPException
from fastapi.responses import HTMLResponse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import saldo_awal as domain,saldo_awal_web as ui,web
A=UUID('11111111-1111-4111-8111-111111111111')
C=UUID('22222222-2222-4222-8222-222222222222')
P=UUID('33333333-3333-4333-8333-333333333333')
K=UUID('44444444-4444-4444-8444-444444444444')
D=UUID('55555555-5555-4555-8555-555555555555')
SESSION=(A,C,'hash')


def values():
    return dict(csrf='csrf',company=str(C),permintaan=str(K),asal='',gudang=str(A),tanggal='26-11-2026',
        ekuitas='3100',referensi='Pembukaan QA',fingerprint='a'*64,
        items=[dict(produk=str(P),satuan='kg',jumlah='2,005',nilai='501250')],aksi='simpan')


def data(v=None):
    v=v or values();pairs=[(k,v[k]) for k in (*domain.FIELDS,'aksi')]
    for item in v['items']:pairs.extend(item.items())
    return FormData(pairs)


class ExactInput(unittest.TestCase):
    def test_positive_exact_quantity_and_amount_without_hidden_rounding(self):
        self.assertEqual(domain.quantity('0,000003'),'0.000003')
        self.assertEqual(domain.quantity('1000000000.000000'),'1000000000')
        self.assertEqual(domain.amount('0,01'),1)
        self.assertEqual(domain.amount('1000000000000,00'),domain.MAX_MINOR)
        for raw in ('0','-1','NaN','1e3','0.0000001','1000000000.000001','1.000,50'):
            with self.subTest(quantity=raw),self.assertRaises(domain.IsianTidakValid):domain.quantity(raw)
        for raw in ('0','-1','NaN','1e3','0,005','1.000,50','1000000000000,01'):
            with self.subTest(amount=raw),self.assertRaises(domain.IsianTidakValid):domain.amount(raw)

    def test_document_sum_and_duplicate_products(self):
        v=values();v['items'][0]['nilai']='1000000000000'
        v['items'].append(dict(produk=str(D),satuan='pcs',jumlah='3',nilai='0,01'))
        with self.assertRaises(domain.IsianTidakValid):domain.parameters(v)
        v=values();v['items'].append(v['items'][0].copy())
        with self.assertRaisesRegex(domain.IsianTidakValid,'Barang 2'):domain.parameters(v)

    def test_date_and_reference_are_explicit(self):
        self.assertEqual(domain.day('29-02-2024'),date(2024,2,29))
        for raw in ('2026-11-26','29-02-2026','01-01-0000','1-1-2026'):
            with self.subTest(date=raw),self.assertRaises(domain.IsianTidakValid):domain.day(raw)
        for reference in ('x'*241,'bad\nline','bad\x7fline'):
            v=values();v['referensi']=reference
            with self.assertRaises(domain.IsianTidakValid):domain.parameters(v)

    def test_minor_reports_and_quantities_never_use_float_or_scientific_notation(self):
        self.assertEqual(domain.money(-500000),'−Rp 5.000')
        self.assertEqual(domain.money(10**25+1),'Rp 100.000.000.000.000.000.000.000,01')
        self.assertEqual(domain.text_number(Decimal('1E+2')),'100')
        self.assertEqual(domain.text_number(Decimal('0.000001000')),'0,000001')

    def test_quantity_display_uses_comma_without_changing_canonical_input(self):
        self.assertEqual(domain.text_number('53.125'),'53,125')
        self.assertEqual(domain.text_number('-0.000001'),'-0,000001')
        self.assertEqual(domain.quantity('53,125'),'53.125')
        self.assertEqual(domain.amount('53,12'),5312)

    def test_form_rejects_authority_duplicates_unknown_fields_and_unbalanced_columns(self):
        for extra in ([('company',str(C))],[('csrf','csrf')],[('akun_persediaan','9999')],[('nilai','1')]):
            with self.subTest(extra=extra),self.assertRaises(domain.IsianTidakValid):domain.form_values(FormData([*data().multi_items(),*extra]))
        v=values();v['items']=[dict(produk=str(UUID(int=n+1)),satuan='kg',jumlah='1',nilai='1') for n in range(20)]
        self.assertEqual(len(domain.form_values(data(v))['items']),20)
        v['items'].append(v['items'][0])
        with self.assertRaises(domain.IsianTidakValid):domain.form_values(data(v))


class AuthorityAndRecovery(unittest.TestCase):
    def test_choice_lookup_checks_form_company_before_reading_database(self):
        with patch.object(ui,'session_for',return_value=SESSION),patch.object(web,'_principal') as connection:
            with self.assertRaises(HTTPException) as caught:ui.choices(SimpleNamespace(),jenis='barang',company=D)
        self.assertEqual(caught.exception.status_code,409);connection.assert_not_called()

    def test_response_is_discarded_when_company_changes_during_lookup(self):
        with patch.object(web,'_session',side_effect=[SESSION,(A,D,'hash')]),patch.object(web,'_principal',return_value=nullcontext(object())):
            with self.assertRaises(HTTPException) as caught:ui.checked_json(SimpleNamespace(),SESSION,dict(items=['private A']))
        self.assertEqual(caught.exception.status_code,409)
        self.assertNotIn('private A',str(caught.exception.detail))

    def test_revoked_access_does_not_publish_preview_or_error_document_link(self):
        with patch.object(web,'_session',return_value=SESSION),patch.object(web,'_principal',side_effect=HTTPException(403,'Akses tidak tersedia.')):
            with self.assertRaises(HTTPException) as caught:ui.checked_json(SimpleNamespace(),SESSION,dict(root=str(D)),409)
        self.assertEqual(caught.exception.status_code,403);self.assertNotIn(str(D),str(caught.exception.detail))

    def test_uncertain_result_retains_payload_key_and_fingerprint_without_retry(self):
        for error in (psycopg.OperationalError,psycopg.errors.ReadOnlySqlTransaction):
            with patch.object(ui,'session_for',return_value=SESSION),patch.object(web,'_csrf'),patch.object(ui.gate,'writable',return_value=True),patch.object(web,'_principal',side_effect=error('offline')) as principal,patch.object(web,'_page',side_effect=psycopg.OperationalError('offline')):
                response=ui.save(SimpleNamespace(),D,data())
            body=response.body.decode();self.assertEqual(response.status_code,503);self.assertEqual(principal.call_count,1)
            for raw in (str(K),str(P),'501250','2,005','a'*64):self.assertIn(raw,body)
            self.assertIn('data-uncertain="1"',body);self.assertIn('data-save disabled',body)
            self.assertIn('/status/'+str(K),body);self.assertEqual(response.headers['cache-control'],'no-store')

    def test_uncertain_native_replay_has_only_original_successful_fields(self):
        class SuccessfulInputs(HTMLParser):
            def __init__(self):super().__init__();self.disabled=[];self.items=[]
            def handle_starttag(self,tag,attrs):
                attrs=dict(attrs)
                if tag=='fieldset':self.disabled.append('disabled' in attrs)
                if tag=='input' and attrs.get('name') and not any(self.disabled) and 'disabled' not in attrs:
                    self.items.append((attrs['name'],attrs.get('value','')))
            def handle_endtag(self,tag):
                if tag=='fieldset':self.disabled.pop()
        v=values();v['items'].append(dict(produk=str(D),satuan='pcs',jumlah='0,000001',nilai='0,01'))
        with patch.object(ui.gate,'writable',return_value=True):body=ui.editor(D,v,uncertain=True,error='Hasil belum pasti.')
        parser=SuccessfulInputs();parser.feed(body)
        replay=domain.form_values(FormData(parser.items))
        self.assertEqual(replay,v)
        self.assertIn('data-retry>Coba simpan isian yang sama',body)
        self.assertIn('data-uncertain="1"',body)

    def test_known_validation_failure_clears_stale_impact_and_keeps_other_input(self):
        with patch.object(ui,'session_for',return_value=SESSION),patch.object(web,'_csrf'),patch.object(ui.gate,'writable',return_value=True),patch.object(ui,'available',return_value=True),patch.object(web,'_principal',return_value=nullcontext(object())),patch.object(domain,'store',side_effect=domain.IsianTidakValid('Master berubah. Hitung lagi.')),patch.object(ui,'options_for',return_value={}),patch.object(web,'_page',return_value=HTMLResponse('placeholder')):
            # Exercise editor through response_page without replacing its body.
            with patch.object(ui,'response_page',side_effect=lambda title,body,active,status_code:HTMLResponse(body,status_code=status_code)):
                response=ui.save(SimpleNamespace(),D,data())
        body=response.body.decode();self.assertEqual(response.status_code,422)
        self.assertIn('name="fingerprint" value=""',body);self.assertIn('data-save disabled',body)
        self.assertIn('501250',body);self.assertIn(str(K),body)

    def test_repeated_submit_keeps_same_document_request_and_input(self):
        with patch.object(ui,'session_for',return_value=SESSION),patch.object(web,'_csrf'),patch.object(ui.gate,'writable',return_value=True),patch.object(ui,'available',return_value=True),patch.object(web,'_principal',return_value=nullcontext(object())),patch.object(domain,'store',return_value=D) as store:
            for _ in range(2):self.assertEqual(ui.save(SimpleNamespace(),D,data()).status_code,303)
        self.assertEqual(store.call_count,2)
        for call in store.call_args_list:self.assertEqual(call.args[1:],(D,domain.form_values(data())))

    def test_readonly_calculation_can_load_units_without_browser_validation_blocking(self):
        v=values();v['items'][0]['satuan']='';v['fingerprint']=''
        options={'barang':{'items':[dict(value=str(P),label='P · Barang QA · kg',units=[dict(code='kg',label='kg')])]}}
        with patch.object(ui.gate,'writable',return_value=True):body=ui.editor(D,v,options,error='Barang 1: Pilih satuan input.')
        self.assertIn('data-preview formnovalidate',body)
        self.assertIn('value="kg"',body);self.assertIn('2,005',body);self.assertIn('501250',body)
        self.assertIn('data-save disabled',body)

    def test_invalid_source_cannot_inject_cancel_link_attributes(self):
        v=values();v['asal']='" onmouseover="alert(7)" data-x="'
        body=ui.editor(D,v,error='Pilih sumber koreksi.')
        self.assertNotIn('" onmouseover="alert(7)',body)
        self.assertIn('&quot; onmouseover=&quot;alert(7)',body)


class StreamingContract(unittest.IsolatedAsyncioTestCase):
    async def test_form_shell_appears_before_any_master_query(self):
        with patch.object(ui,'session_for',return_value=SESSION),patch.object(web,'_page',return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')),patch.object(web,'_session',return_value=SESSION),patch.object(ui.gate,'writable',return_value=True),patch.object(web,'_principal') as principal:
            req=SimpleNamespace(cookies={'lajur_csrf':'csrf'},url=SimpleNamespace(path=ui.BASE+'/baru',query=''))
            response=ui.form_page(req);first=await anext(response.body_iterator)
            principal.assert_not_called();self.assertIn('<fieldset disabled',first)
            self.assertIn('Tanggal pembukaan (DD-MM-YYYY)',first);self.assertIn('Simpan saldo awal',first);self.assertIn('Batal',first)

    async def test_filtered_card_shell_does_not_claim_all_warehouses_while_loading(self):
        with patch.object(ui,'session_for',return_value=SESSION),patch.object(web,'_page',return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')),patch.object(web,'_session',return_value=SESSION),patch.object(web,'_principal') as principal:
            req=SimpleNamespace(url=SimpleNamespace(path='/persediaan/kartu-stok',query=''))
            response=ui.card(req,gudang=str(A),barang=str(P),tanggal='26-11-2026');first=await anext(response.body_iterator)
            principal.assert_not_called();self.assertIn('Gudang terpilih',first);self.assertIn('Barang terpilih',first)
            self.assertIn(str(A),first);self.assertIn(str(P),first)
            self.assertNotIn('Semua gudang',first);self.assertNotIn('Semua barang',first)


if __name__=='__main__':unittest.main()
