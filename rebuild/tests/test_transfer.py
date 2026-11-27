"""Transfer input boundaries and browser recovery payload; financial tests use PG."""
import sys,unittest
from pathlib import Path
from uuid import uuid4
from datetime import date
from collections import Counter
from html.parser import HTMLParser
from unittest.mock import patch
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import transfer as domain,transfer_web as ui


def values():
    return dict(csrf='fixture-token',company=str(uuid4()),permintaan=str(uuid4()),asal='',gudang_asal=str(uuid4()),
      gudang_tujuan=str(uuid4()),produk=str(uuid4()),tanggal='27-11-2026',referensi='QA transfer',fingerprint='a'*64)


class EnabledControls(HTMLParser):
    def __init__(self):super().__init__();self.fields=[];self.disabled=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='fieldset':self.disabled.append('disabled' in a or any(self.disabled))
        if tag in ('input','select','textarea') and 'name' in a and 'disabled' not in a and not any(self.disabled):self.fields.append(a['name'])
    def handle_endtag(self,tag):
        if tag=='fieldset':self.disabled.pop()


class InputBoundary(unittest.TestCase):
    def test_no_client_quantity_value_or_company_override_field(self):
        for field in ('jumlah','jumlah_dasar','nilai','akun_persediaan','pengguna_id','ordinal'):
            data=values();data[field]='999'
            with self.subTest(field=field),self.assertRaises(domain.IsianTidakValid):domain.form_values(FormData(data))

    def test_duplicate_or_missing_authority_field_rejected(self):
        for field in domain.FIELDS:
            v=values();pairs=list(v.items())+[(field,v[field])]
            with self.subTest(field=field),self.assertRaises(domain.IsianTidakValid):domain.form_values(FormData(pairs))
            del v[field]
            with self.subTest(missing=field),self.assertRaises(domain.IsianTidakValid):domain.form_values(FormData(v))

    def test_parameters_are_identity_date_reference_only(self):
        v=values();parsed=domain.form_values(FormData(v));params=domain.parameters(parsed)
        self.assertEqual(len(params),6);self.assertEqual(params[4],date(2026,11,27));self.assertIsNone(params[0]);self.assertEqual(parsed['aksi'],'simpan')

    def test_same_warehouse_bad_date_and_control_reference_rejected(self):
        for field,value in [('gudang_tujuan',None),('tanggal','31-02-2026'),('tanggal','2026-11-27'),('referensi','bad\nref')]:
            v=values();v[field]=v['gudang_asal'] if value is None else value
            with self.subTest(field=field,value=value),self.assertRaises(domain.IsianTidakValid):domain.parameters(v)

    def test_bad_request_or_missing_fingerprint_never_calls_store(self):
        class Never:
            def execute(self,*args):raise AssertionError('Database should not be called')
        for key,value in [('permintaan','bad'),('fingerprint',''),('fingerprint','x'*64)]:
            v=values();v[key]=value
            with self.subTest(key=key),self.assertRaises(domain.IsianTidakValid):domain.store(Never(),uuid4(),v)

    def test_aggregate_display_does_not_apply_opening_caps_or_float(self):
        self.assertEqual(domain.text_number('2000000000.000001'),'2000000000,000001')
        self.assertEqual(domain.money('20000000000000000001'),'Rp 200.000.000.000.000.000,01')


class FormRecovery(unittest.TestCase):
    def test_normal_and_delete_uncertain_send_original_fields_once(self):
        for deleting in (False,True):
            v=values()
            if deleting:v['asal']=str(uuid4())
            with patch.object(ui.gate,'writable',return_value=True):
                body=ui.editor(uuid4(),v,original=dict(nomor='TG-2026-1',snapshot={}) if deleting else None,uncertain=True)
            tree=EnabledControls();tree.feed(body)
            self.assertEqual(Counter(tree.fields),Counter(domain.FIELDS))
            self.assertNotIn('name="jumlah"',body);self.assertNotIn('name="nilai"',body)
            self.assertIn('Coba simpan isian yang sama',body)
            self.assertNotIn('data-stock-cancel',body.split('<script>(()=>{')[0]);self.assertIn('Penyimpanan sudah dikirim. Periksa hasilnya.',body)

    def test_opening_uncertain_also_removes_cancel_but_keeps_status_and_retry(self):
        from app import saldo_awal_web as opening
        v=values();v.update(gudang=str(uuid4()),ekuitas='3000',items=[dict(produk=str(uuid4()),satuan='kg',jumlah='1',nilai='1')])
        with patch.object(opening.gate,'writable',return_value=True):
            normal=opening.editor(uuid4(),v);uncertain=opening.editor(uuid4(),v,uncertain=True)
        self.assertIn('data-stock-cancel',normal.split('<script>(()=>{')[0])
        self.assertNotIn('data-stock-cancel',uncertain.split('<script>(()=>{')[0])
        self.assertIn('Penyimpanan sudah dikirim. Periksa hasilnya.',uncertain)
        self.assertIn('Periksa hasil penyimpanan',uncertain);self.assertIn('data-retry',uncertain)

    def test_reference_and_recovery_links_escape_untrusted_input(self):
        v=values();v['asal']='x" onclick="bad()';v['referensi']='"><script>bad()</script>';v['permintaan']='x" onclick="bad()'
        with patch.object(ui.gate,'writable',return_value=True):body=ui.editor(uuid4(),v,original=dict(nomor='TG-2026-1',snapshot={}),uncertain=True)
        self.assertNotIn('<script>bad()</script>',body);self.assertNotIn('href="/persediaan/transfer/x" onclick=',body)
        self.assertIn('&quot;',body)

    def test_form_does_not_add_a_draft_or_required_review_page(self):
        v=values()
        with patch.object(ui.gate,'writable',return_value=True):body=ui.editor(uuid4(),v)
        self.assertIn('Simpan transfer',body);self.assertNotIn('Simpan draf',body)
        self.assertIn('data-impact',body);self.assertIn('name="fingerprint"',body)


class ReadOnlyFailureRecovery(unittest.TestCase):
    def test_failed_hitung_never_offers_a_save_retry_in_either_module(self):
        from app import saldo_awal_web
        from fastapi import HTTPException
        from fastapi.responses import HTMLResponse
        import psycopg
        from types import SimpleNamespace
        from contextlib import nullcontext
        for module in (ui,saldo_awal_web):
            for failure in (psycopg.OperationalError('synthetic connection failure'),HTTPException(503,'Synthetic pause')):
                v=values();v['aksi']='hitung'
                if module is saldo_awal_web:
                    v={k:v[k] for k in ('csrf','company','permintaan','asal','tanggal','referensi','fingerprint')}
                    v.update(gudang=str(uuid4()),ekuitas='3000',produk=str(uuid4()),satuan='kg',jumlah='1',nilai='1',aksi='hitung')
                with self.subTest(module=module.__name__,failure=type(failure).__name__),patch.object(module,'authorize',return_value=(uuid4(),uuid4(),'token')),patch.object(module.web,'_principal',side_effect=[failure,nullcontext(object())]),patch.object(module.domain if module is ui else module,'options' if module is ui else 'options_for',return_value={}),patch.object(module.gate,'writable',return_value=True),patch.object(module,'response_page',side_effect=lambda title,body,active,status_code=200:HTMLResponse(body,status_code=status_code)):
                    response=module.save(SimpleNamespace(),uuid4(),FormData(v))
                body=response.body.decode()
                self.assertEqual(response.status_code,503)
                self.assertIn('data-uncertain="0"',body);self.assertNotIn('data-retry',body.split('<script>(()=>{')[0])
                self.assertIn('name="fingerprint" value=""',body)
                self.assertIn('Tidak ada perubahan disimpan.',body)


if __name__=='__main__':unittest.main()
