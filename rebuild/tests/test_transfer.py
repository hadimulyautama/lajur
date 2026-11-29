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


class PartialBoundary(unittest.TestCase):
    def modern(self,**changes):
        v=values();v.update(mode='sebagian',jumlah='1,000001');v.update(changes);return v

    def test_precision_and_large_quantity_remain_exact(self):
        from decimal import Decimal,localcontext
        with localcontext() as c:
            c.prec=3
            for raw,expected in [('1,000001','1.000001'),('2000000000.000001','2000000000.000001'),('0001.000000','1.000000')]:
                parsed=domain.form_values(FormData(self.modern(jumlah=raw)))
                self.assertEqual(domain.request_quantity(parsed),('sebagian',Decimal(expected)))

    def test_ambiguous_nonpositive_or_overprecision_input_is_rejected(self):
        for raw in ('','0','0.000000','-1','+1','1e2','NaN','Infinity','1.0000001','1.','1,234.5','1 000','١','1'*61):
            with self.subTest(raw=raw),self.assertRaises(domain.IsianTidakValid):domain.request_quantity(self.modern(jumlah=raw))
        with self.assertRaises(domain.IsianTidakValid):domain.request_quantity(self.modern(mode='other'))
        with self.assertRaises(domain.IsianTidakValid):domain.request_quantity(self.modern(mode='seluruh',jumlah='1'))
        self.assertEqual(domain.request_quantity(self.modern(mode='seluruh',jumlah='')),('seluruh',None))

    def test_modern_wire_requires_both_mode_and_quantity_and_denies_value(self):
        v=self.modern();self.assertEqual(domain.form_values(FormData(v))['kontrak'],25)
        for key in ('mode','jumlah'):
            bad=dict(v);del bad[key]
            with self.subTest(missing=key),self.assertRaises(domain.IsianTidakValid):domain.form_values(FormData(bad))
        for key in ('nilai','jumlah_dasar','kontrak','akun_persediaan'):
            with self.subTest(forged=key),self.assertRaises(domain.IsianTidakValid):domain.form_values(FormData(dict(v,**{key:'25'})))
        with self.assertRaises(domain.IsianTidakValid):domain.form_values(FormData(self.modern(asal=str(uuid4()))))

    def test_correction_protocol_does_not_accept_legacy_or_fixed_object_fields(self):
        v={k:self.modern().get(k,'') for k in domain.CORRECTION_FIELDS};v['sumber']=str(uuid4())
        self.assertEqual(domain.correction_form_values(FormData(v))['kontrak'],25)
        for field in ('asal','gudang_asal','gudang_tujuan','produk','tanggal','nilai'):
            with self.subTest(field=field),self.assertRaises(domain.IsianTidakValid):domain.correction_form_values(FormData(dict(v,**{field:'forged'})))
        for field in domain.CORRECTION_FIELDS:
            with self.subTest(duplicate=field),self.assertRaises(domain.IsianTidakValid):domain.correction_form_values(FormData([*v.items(),(field,v[field])]))

    def test_adapter_preserves_legacy_and_separates_modern_public_functions(self):
        from unittest.mock import Mock
        c=Mock();c.execute.return_value.fetchone.return_value=(uuid4(),)
        with patch.object(domain.gate,'partial_installed',return_value=True):
            domain.store(c,uuid4(),values());sql,params=c.execute.call_args.args
            self.assertIn('lajur.simpan_transfer(',sql);self.assertEqual(len(params),9)
            domain.store(c,uuid4(),dict(self.modern(),kontrak=25));sql,params=c.execute.call_args.args
            self.assertIn('lajur.simpan_transfer_sebagian(',sql);self.assertEqual(len(params),10)
            cv=dict(csrf='x',company=str(uuid4()),permintaan=str(uuid4()),sumber=str(uuid4()),mode='sebagian',jumlah='1',referensi='',fingerprint='a'*64,kontrak=25)
            domain.store_correction(c,uuid4(),cv);sql,params=c.execute.call_args.args
            self.assertIn('lajur.simpan_koreksi_transfer(',sql);self.assertEqual(len(params),7)
            self.assertEqual(str(params[1]),cv['sumber'])

    def test_uncertain_modern_and_correction_preserve_exact_wire_once(self):
        for correction in (False,True):
            v=dict(self.modern(jumlah='1,000001'),kontrak=25)
            if correction:
                v={k:v.get(k,'') for k in domain.CORRECTION_FIELDS};v.update(sumber=str(uuid4()),kontrak=25)
            with patch.object(ui.gate,'writable',return_value=True):body=ui.editor(uuid4(),v,uncertain=True,correction=correction)
            tree=EnabledControls();tree.feed(body)
            self.assertEqual(Counter(tree.fields),Counter(domain.CORRECTION_FIELDS if correction else domain.PARTIAL_FIELDS))
            self.assertIn('name="jumlah" value="1,000001"',body)
            self.assertNotIn('data-stock-cancel',body.split('<script>(()=>{')[0])

    def test_invalid_whole_input_is_retained_and_no_javascript_path_is_available(self):
        with patch.object(ui.gate,'writable',return_value=True):body=ui.editor(uuid4(),dict(self.modern(mode='seluruh',jumlah='7'),kontrak=25))
        self.assertIn('name="jumlah" value="7"',body);self.assertIn('Untuk Seluruh saldo, kosongkan jumlah.',body)
        self.assertIn('Simpan transfer',body);self.assertNotIn('name="nilai"',body)

    def test_lineage_labels_do_not_confuse_correction_with_deletion(self):
        from datetime import datetime,timezone
        link=dict(asal=uuid4(),pengganti=uuid4(),waktu=datetime(2026,11,29,tzinfo=timezone.utc))
        result=ui.lineage(dict(incoming=link,outgoing=link,inverse=None))
        self.assertIn('Pengganti dari transfer',result);self.assertIn('Dikoreksi menjadi transfer',result)
        self.assertNotIn('Dihapus',result)


if __name__=='__main__':unittest.main()
