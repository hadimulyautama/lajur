"""Pure asset VAT rendering: source values, saved snapshots and retry envelopes."""
import unittest
from datetime import date
from html.parser import HTMLParser
from uuid import uuid4
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pembelian_aset65_ui as view,pembelian_ppn_aset66_tampilan as tax


class Controls(HTMLParser):
    def __init__(self,body):
        super().__init__();self.disabled=[];self.values={};self.select=None;self.feed(body)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='fieldset':self.disabled.append('disabled'in a)
        active=not any(self.disabled)and'disabled'not in a
        if tag=='select':self.select=a.get('name')if active else None
        if tag=='option'and self.select and'selected'in a:self.values.setdefault(self.select,[]).append(a.get('value',''))
        if tag=='input'and active and a.get('name')and(a.get('type')!='checkbox'or'checked'in a):self.values.setdefault(a['name'],[]).append(a.get('value',''))
    def handle_endtag(self,tag):
        if tag=='fieldset':self.disabled.pop()
        if tag=='select':self.select=None


def fixture(count=1):
    rows=[dict(id=str(uuid4()),nama='Mesin <uji> '+str(i),jumlah='2',satuan='unit',harga='50000000',jenis='',merek='',model='',spesifikasi='',deskripsi='')for i in range(count)]
    record=dict(id=uuid4(),nomor='LJ-PA-1',jenis='pembelian',status='disetujui',tanggal=date(2026,12,8),snapshot=dict(isian=dict(item=rows),item=[dict(isian=x,jumlah_minor=10000000000)for x in rows],pemasok=dict(nama='Pemasok')),pesanan=None,receipt=None,events=[],payments=[],versions=[],balance=dict(gross=0,dp=0,utang=0,akui_aktif=0))
    values=dict(csrf='csrf',company=str(uuid4()),permintaan=str(uuid4()),event=str(uuid4()),asal='',fingerprint='a'*64,tanggal='08-12-2026',tanggal_tagihan='08-12-2026',nomor_tagihan='FP-1',penerimaan=str(uuid4()),akun_utang='2101',akun_dp='1201',bukti='Faktur awal',konfirmasi_ppn='belum_dicatat',items=[dict(id=x['id'],harga='50000000',akun_aset='1501',mode_pajak='belum_termasuk',pajak_id=str(uuid4()),kredit_ppn='masukan')for x in rows])
    options=dict(aset=[dict(value='1501',label='Mesin')],dp=[],utang=[],kas=[],ppn_ready=True,taxes=dict(items=[],more=False))
    return record,values,options


def snapshot():
    return dict(tanggal='2026-12-08',jumlah='11100000000',total_aset='10000000000',total_ppn='1100000000',total_ppn_masukan='1100000000',total_dasar='10000000000',basis_unit=[],item_pajak=[dict(id=str(uuid4()),nama='Mesin <uji>',nilai_input='10000000000',nilai_dasar='10000000000',ppn='1100000000',bruto='11100000000',nilai_aset='10000000000',mode_pajak='belum_termasuk',pajak_id=str(uuid4()),kredit_ppn='masukan',akun_pajak='1151',data_pajak=dict(tarif='11',mulai='2026-01-01',referensi_bukti='FP <asal>'))])


class AssetVatPresentation(unittest.TestCase):
    def test_40_rows_have_unique_prefixed_vat_controls_and_original_prices(self):
        record,values,options=fixture(40);body=view.finance_form(record,'akui',values,options);controls=Controls(body)
        for i,row in enumerate(values['items']):
            for key in('id','harga','akun_aset','mode_pajak','pajak_id','kredit_ppn'):self.assertEqual(controls.values['item.'+str(i)+'.'+key],[row[key]])
        self.assertIn('data-kind="pajak"',body);self.assertNotIn('data-kind="item.',body)
        self.assertNotIn('menambah nilai persediaan',body)
    def test_mode_switch_does_not_rewrite_the_entered_price(self):
        record,values,options=fixture();values['items'][0].update(mode_pajak='termasuk',harga='123,45',kredit_ppn='aset')
        controls=Controls(view.finance_form(record,'akui',values,options));self.assertEqual(controls.values['item.0.harga'],['123,45']);self.assertEqual(controls.values['item.0.kredit_ppn'],['aset'])
    def test_uncertain_form_keeps_exact_single_successful_envelope(self):
        record,values,options=fixture(2);controls=Controls(view.finance_form(record,'akui',values,options,uncertain=True))
        for key in('csrf','company','permintaan','event','asal','fingerprint','tanggal','tanggal_tagihan','nomor_tagihan','penerimaan','akun_utang','akun_dp','bukti','konfirmasi_ppn'):self.assertEqual(controls.values[key],[values[key]])
        for i,row in enumerate(values['items']):
            for key,value in row.items():self.assertEqual(controls.values['item.'+str(i)+'.'+key],[value])
    def test_gate_closed_prevents_new_vat_choice_without_losing_prior_choice(self):
        record,values,options=fixture();options['ppn_ready']=False
        body=tax.item_fields(0,dict(mode_pajak='tanpa_pajak'),{},ready=False)
        self.assertIn('value="termasuk" disabled',body)
        prior=tax.item_fields(0,values['items'][0],{},ready=False)
        self.assertEqual(Controls(prior).values['item.0.pajak_id'],[values['items'][0]['pajak_id']])
    def test_confirmation_retained_and_explains_dp_without_extra_review(self):
        record,values,options=fixture();body=view.finance_form(record,'akui',values,options)
        self.assertEqual(Controls(body).values['konfirmasi_ppn'],['belum_dicatat']);self.assertIn('DP atau termin sebelumnya',body)
        self.assertEqual(body.count('<form '),1);self.assertNotIn('name="tindakan"value="review"',body)
    def test_new_confirmation_is_not_prechecked(self):
        record,values,options=fixture();values['konfirmasi_ppn']=''
        self.assertNotIn('konfirmasi_ppn',Controls(view.finance_form(record,'akui',values,options)).values)
    def test_invalid_price_and_tax_choice_remain_visible_on_error(self):
        record,values,options=fixture();values['items'][0]['harga']='angka salah <uji>'
        body=view.finance_form(record,'akui',values,options,error='Periksa harga')
        controls=Controls(body)
        self.assertEqual(controls.values['item.0.harga'],['angka salah <uji>']);self.assertEqual(controls.values['item.0.pajak_id'],[values['items'][0]['pajak_id']]);self.assertIn('role="alert">Periksa harga',body)
    def test_snapshot_separates_cost_input_vat_and_gross(self):
        s=snapshot();body=tax.details(s)
        for label in('Nilai aset','PPN Masukan','Utang pemasok','Rp100.000.000','Rp11.000.000','Rp111.000.000','1151','FP &lt;asal&gt;'):self.assertIn(label,body)
        self.assertNotIn('Mesin <uji>',body)
    def test_partial_snapshot66_never_uses_gross_as_cost(self):
        s=snapshot();del s['total_aset']
        with self.assertRaises(KeyError):tax.summary(s)
    def test_old_snapshot_keeps_old_nonvat_preview(self):
        record,values,options=fixture();body=view.finance_form(record,'akui',values,options,snapshot=dict(jumlah=10000,tanggal='2026-12-08',basis_unit=[]))
        self.assertIn('Nilai aset dan utang bertambah Rp100',body);self.assertEqual(tax.details(dict(jumlah=10000)),'')
    def test_server_preview_uses_new_snapshot_instead_of_gross_fallback(self):
        record,values,options=fixture();body=view.finance_form(record,'akui',values,options,snapshot=snapshot())
        self.assertIn('Nilai aset</dt><dd>Rp100.000.000',body);self.assertNotIn('Nilai aset dan utang bertambah',body.split('</form>')[0])
    def test_detail_displays_saved_tax_even_when_gate_off(self):
        record,values,options=fixture();s=snapshot();record['events']=[(uuid4(),'akui',None,None,date(2026,12,8),int(s['jumlah']),'FP-1',uuid4(),s)]
        body=view.detail(record,'tagihan',writable=False,ppn_ready=False)
        self.assertIn('Tarif tersimpan 11%',body);self.assertIn('Rp11.000.000',body);self.assertIn('FP &lt;asal&gt;',body)
    def test_ready_notice_does_not_claim_vat_unsupported(self):
        record,values,options=fixture();body=view.detail(record,'tagihan',writable=False,ppn_ready=True)
        self.assertIn('PPN dapat diatur per barang',body);self.assertNotIn('Pokok rupiah tanpa komponen PPN',body);self.assertIn('Bunga dan biaya tambahan belum didukung',body)


if __name__=='__main__':unittest.main()
