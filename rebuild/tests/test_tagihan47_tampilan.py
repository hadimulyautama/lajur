"""Rendered native controls round-trip without a database or account browser."""
from copy import deepcopy
from html.parser import HTMLParser
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from starlette.datastructures import FormData
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import tagihan47_tampilan as view, tagihan47_client as client, tagihan47_form as forms
from app import penjualan_kontrak47 as domain
from test_tagihan47_form import (payload, record, COMPANY, CUSTOMER, ROOT, PRODUCT, ITEM,
                                WAREHOUSE, SHIPMENT, FUND, VERSION)


class Controls(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.pairs=[];self.form=0;self.template=0;self.select=None;self.area=None
        self.input_names=[];self.buttons=[];self.form_attrs={};self.feed(html)
    def handle_starttag(self, tag, attrs):
        attrs=dict(attrs)
        if tag=='template':self.template+=1
        if self.template:return
        if tag=='form':self.form+=1;self.form_attrs=attrs
        if not self.form:return
        if tag=='input':
            self.input_names.append(attrs.get('name'))
            if attrs.get('name') and attrs.get('type') not in ('submit','button'):
                if attrs.get('type')!='checkbox' or 'checked' in attrs:
                    self.pairs.append((attrs['name'],attrs.get('value','')))
        elif tag=='select':self.select=[attrs.get('name'),[],None]
        elif tag=='option' and self.select is not None:
            self.select[1].append(attrs.get('value',''))
            if 'selected' in attrs:self.select[2]=attrs.get('value','')
        elif tag=='textarea':self.area=[attrs.get('name'),'']
        elif tag=='button':self.buttons.append(attrs)
    def handle_data(self, data):
        if self.area is not None and not self.template:self.area[1]+=data
    def handle_endtag(self, tag):
        if tag=='template':self.template-=1;return
        if self.template:return
        if tag=='select' and self.select is not None:
            name,options,selected=self.select
            if name:self.pairs.append((name,selected if selected is not None else options[0] if options else ''))
            self.select=None
        elif tag=='textarea' and self.area is not None:
            if self.area[0]:self.pairs.append(tuple(self.area))
            self.area=None
        elif tag=='form':self.form-=1


def options():
    return dict(pelanggan=[dict(value=CUSTOMER,label='Pelanggan A',data={})],
        produk=[dict(value=PRODUCT,label='Beras Premium',data=dict(revisi=1,dasar='kg',satuan=[dict(value='karung',label='Karung 25 kg')]))],
        gudang=[dict(value=WAREHOUSE,label='Gudang Utama',data={})],
        piutang=[dict(value='1201',label='Piutang Pelanggan',data={})],
        pendapatan=[dict(value='4101',label='Penjualan Barang',data={})],ppn=[],
        dp=[dict(value=FUND,label='DP-2026-1',data=dict(versi=VERSION,tersedia_minor=50000000,usulan={ITEM:'500000'}))],
        sumber=dict(nomor='SJ-2026-1',pesanan_nomor='PS-2026-1',pelanggan_label='Pelanggan A'))


def values(linked=False):
    data=payload()
    if linked:
        data.update(mode='dari_pengiriman',gudang='',tanggal_pajak='',kejadian_pajak='')
        data['item.0.pengiriman']=SHIPMENT
        data.update({'dp.0.sumber':FUND,'dp.0.versi':VERSION,'dp.0.item':ITEM,'dp.0.jumlah':'500000'})
    return forms.parse(FormData(data))


def snapshot(linked=False):
    return dict(isian=values(linked)['raw'],neto_minor=2400000000,ppn_minor=0,total_minor=2400000000,
                total_hpp_minor=1600000000,alokasi_dp_minor=50000000 if linked else 0,
                sisa_piutang_minor=2350000000 if linked else 2400000000,
                expected_jurnal={'catat':[dict(akun='1201',nama='Piutang',debit=2400000000,kredit=0),
                                         dict(akun='1202',nama='Belum Ditagih',debit=0,kredit=2400000000)]})


class InvoicePresentation(unittest.TestCase):
    def test_direct_render_roundtrip_keeps_every_paired_field(self):
        source=values();html=view.editor(ROOT,source,options(),writable=True)
        parsed=forms.parse(FormData(Controls(html).pairs))
        self.assertEqual(domain.normalize_invoice(parsed['raw']),domain.normalize_invoice(source['raw']))
        self.assertEqual(parsed['permintaan'],source['permintaan'])
        self.assertIn('Simpan Faktur Barang',html)
        self.assertNotIn('Simpan Draf',html)
        self.assertNotIn('name="status"',html)

    def test_linked_roundtrip_keeps_source_version_accounts_and_dp_item(self):
        source=values(True);html=view.editor(ROOT,source,options(),writable=True)
        parsed=forms.parse(FormData(Controls(html).pairs))
        self.assertEqual(domain.normalize_invoice(parsed['raw']),domain.normalize_invoice(source['raw']))
        self.assertIn('Produk dari Pengiriman',html)
        self.assertIn('Satuan sumber',html)
        self.assertIn('Akun pendapatan sumber',html)
        self.assertNotIn('data-invoice-add>',html)
        self.assertIn('Tersedia dari DP ini: Rp 500.000,00',html)

    def test_skeleton_has_no_form_control_names_or_script_binding(self):
        html=view.editor(ROOT,values(),options(),loading=True)
        self.assertIn('aria-busy="true"',html)
        self.assertNotIn('<form',html)
        self.assertNotIn('name=',html)
        self.assertNotIn('<script',html)
        self.assertNotIn('data-invoice-editor',html)

    def test_save_requires_exact_preview_fingerprint_and_writable_gate(self):
        for fingerprint,snap,writable,expected_disabled in [('',None,True,True),
                ('bad',snapshot(),True,True),('a'*64,snapshot(),False,True),
                ('a'*64,snapshot(),True,False)]:
            source=values();source['fingerprint']=fingerprint
            parsed=Controls(view.editor(ROOT,source,options(),snapshot=snap,writable=writable))
            save=next(button for button in parsed.buttons if 'data-invoice-save'in button)
            self.assertEqual('disabled'in save,expected_disabled)

    def test_uncertain_result_preserves_request_and_disables_form(self):
        source=values();source['fingerprint']='a'*64
        html=view.editor(ROOT,source,options(),snapshot=snapshot(),writable=True,uncertain=True)
        self.assertIn('<fieldset disabled>',html)
        self.assertIn('data-uncertain="1"',html)
        self.assertIn('/status/'+source['permintaan'],html)
        self.assertEqual(dict(Controls(html).pairs)['permintaan'],source['permintaan'])

    def test_contextual_error_is_escaped_and_only_explicit_clearable(self):
        html=view.editor(ROOT,values(),options(),error={'message':'<img src=x onerror=alert(1)>','field':'jumlah','preview_clearable':True})
        self.assertIn('&lt;img src=x onerror=alert(1)&gt;',html)
        self.assertNotIn('<img src=x',html)
        self.assertIn('data-invoice-error-clearable="1"',html)
        self.assertIn('data-invoice-error-clearable="0"',view.editor(ROOT,values(),error='Hasil belum pasti'))

    def test_values_labels_and_journal_text_are_escaped(self):
        source=values();source['raw']['pesan']='</textarea><script>alert(1)</script>'
        opts=options();opts['produk'][0]['label']='<img src=x>'
        snap=snapshot();snap['expected_jurnal']['catat'][0]['nama']='</td><script>alert(2)</script>'
        html=view.editor(ROOT,source,opts,snapshot=snap,writable=True)
        self.assertNotIn('<img src=x>',html)
        self.assertNotIn('<script>alert(',html)
        self.assertIn('&lt;img src=x&gt;',html)
        parsed=forms.parse(FormData(Controls(html).pairs))
        self.assertEqual(parsed['raw']['pesan'],source['raw']['pesan'])

    def test_impact_does_not_fabricate_unknown_dp_or_remaining_balance(self):
        snap=snapshot();del snap['alokasi_dp_minor'];del snap['sisa_piutang_minor']
        html=view.impact(snap)
        self.assertEqual(html.count('Belum dihitung'),2)
        self.assertIn('Rp 24.000.000,00',html)
        linked=view.impact(snapshot(True))
        self.assertIn('Stok, HPP dan pendapatan sumber tidak dicatat ulang',linked)
        self.assertIn('Rp 23.500.000,00',linked)

    def test_render_never_mutates_editor_values_or_options(self):
        source=values(True);opts=options();before=deepcopy((source,opts))
        view.editor(ROOT,source,opts,snapshot=snapshot(True),writable=True)
        self.assertEqual((source,opts),before)

    def test_legacy_revision_zero_renders_edit_with_required_reason(self):
        source=values();source.update(mode_aksi='ubah',alasan_koreksi='Perbaiki akun',revisi='0')
        html=view.editor(ROOT,source,options(),writable=True)
        self.assertIn('<h2>Ubah Faktur Barang</h2>',html)
        self.assertIn('name="mode_aksi" value="ubah"',html)
        self.assertIn('<textarea required name="alasan_koreksi"',html)
        self.assertIn('Alasan perubahan',html)
        parsed=forms.parse(FormData(Controls(html).pairs))
        self.assertEqual(parsed['mode_aksi'],'ubah')
        self.assertEqual(parsed['revisi'],'0')
        self.assertEqual(parsed['alasan_koreksi'],'Perbaiki akun')
        self.assertNotIn('alasan_koreksi',parsed['raw'])
        self.assertIn('href="/penjualan/barang/'+ROOT+'" data-invoice-cancel',html)

    def test_create_keeps_reason_empty_and_does_not_render_edit_control(self):
        html=view.editor(ROOT,values(),options(),writable=True)
        self.assertIn('<h2>Tambah Faktur Barang</h2>',html)
        self.assertIn('name="mode_aksi" value="buat"',html)
        self.assertIn('type="hidden" name="alasan_koreksi" value=""',html)
        self.assertNotIn('<textarea required name="alasan_koreksi"',html)

    def test_correction_impact_compares_before_after_without_second_stock_claim(self):
        snap=snapshot();snap.update(sebelum=dict(total_minor=2500000000,sisa_minor=2500000000,kredit_minor=0),
                                   fisik_tindakan=False,expected_jurnal={'balik_01':[dict(akun='1201',debit=0,kredit=2500000000)]})
        html=view.impact(snap)
        self.assertIn('Sebelum perubahan',html);self.assertIn('Setelah perubahan disimpan',html)
        self.assertIn('Rp 25.000.000,00',html);self.assertIn('Rp 24.000.000,00',html)
        self.assertIn('tidak menggerakkan stok atau menghitung ulang HPP',html)
        self.assertNotIn('Stok keluar dan pendapatan dicatat sekali pada tagihan mandiri',html)
        self.assertIn('Pembalik jurnal asal 1',html)

    def test_client_is_valid_javascript_without_execution_or_network(self):
        node=shutil.which('node')
        if not node:self.skipTest('Node runtime not available')
        result=subprocess.run([node,'--check'],input=client.SCRIPT.removeprefix('<script>').removesuffix('</script>'),
                              text=True,capture_output=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)


if __name__=='__main__':unittest.main()
