"""Invoice list/detail rendering with independent per-item receivable facts."""
from copy import deepcopy
from html.parser import HTMLParser
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import tagihan47_detail as view

ROOT='10000000-0000-0000-0000-000000000001'
ITEM_A='20000000-0000-0000-0000-000000000001'
ITEM_B='20000000-0000-0000-0000-000000000002'
SHIPMENT='30000000-0000-0000-0000-000000000001'
BASE='/penjualan/barang/'+ROOT


class Links(HTMLParser):
    def __init__(self,html):
        super().__init__(convert_charrefs=True);self.links=[];self.text=[];self._anchor=None;self.feed(html)
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='a':self._anchor=[attrs.get('href'),[]]
    def handle_data(self,data):
        self.text.append(data)
        if self._anchor is not None:self._anchor[1].append(data)
    def handle_endtag(self,tag):
        if tag=='a'and self._anchor is not None:
            self.links.append((self._anchor[0],''.join(self._anchor[1])))
            self._anchor=None


def record():
    items=[]
    for ident,label,cash,returned,remaining,credit in [
            (ITEM_A,'Barang A',3000000,11100000,0,3000000),
            (ITEM_B,'Barang B',0,0,11100000,0)]:
        items.append(dict(id=ident,jumlah='1',satuan='karung',harga='111000',diskon_jenis='persen',diskon='0',
            ppn_minor=0,total_minor=11100000,penerimaan_minor=cash,dp_minor=0,retur_minor=returned,refund_minor=0,
            sisa_minor=remaining,kredit_minor=credit,snapshot=dict(master=dict(nama=label,sku='SKU-'+label[-1])),
            sumber_penyerahan=dict(nomor='SJ-2026-000001',url='/penjualan/pengiriman/'+SHIPMENT)))
    return dict(id=ROOT,nomor='FB-2026-000001',tanggal='2026-12-06',jatuh_tempo='2027-01-06',
        pelanggan_label='Pelanggan A',akun_piutang='1201',akun_piutang_label='Piutang Dagang',
        mode='dari_pengiriman',aksi='buat',revisi=1,total_minor=22200000,penerimaan_minor=3000000,
        dp_minor=0,retur_minor=11100000,refund_minor=0,sisa_minor=11100000,kredit_minor=3000000,
        saldo_bersih_minor=8100000,item=items,
        snapshot=dict(isian=dict(referensi='PO-Pelanggan',termin='30 hari',pesan='Terima kasih',
                                item=[dict(id=ITEM_A,deskripsi='Kemasan A'),dict(id=ITEM_B,deskripsi='Kemasan B')])),
        sources=[dict(label='Pemesanan PS-2026-000001',url='/penjualan/pemesanan/'+SHIPMENT)],
        can_edit=False,edit_blocked_reason='Selesaikan ketergantungan pembayaran terlebih dahulu.',
        can_delete=False,delete_blocked_reason='Masih ada penerimaan dan retur.',
        can_duplicate=True,can_receive=True,can_allocate=False,allocate_blocked_reason='Tidak ada DP tersedia.',
        can_return=True,actions=dict(edit=BASE+'/ubah',delete=BASE+'/hapus',duplicate=BASE+'/duplikat',
            receive=BASE+'/penerimaan/baru',allocate=BASE+'/dp',return_=BASE+'/retur/baru'),
        history=[],journals=[dict(id=SHIPMENT,nomor='LJ-FB-2026-000001',kaki='catat',tanggal='2026-12-06',url='/jurnal/'+SHIPMENT)],
        versions=[dict(revisi=1,aksi='buat',tanggal='2026-12-06',actor='Operator A',waktu='2026-12-06',url=BASE+'?versi=1')])


class InvoiceDetail(unittest.TestCase):
    def test_number_in_list_opens_document_and_dates_are_dmy(self):
        html=view.listing([record()]);parsed=Links(html)
        self.assertIn((BASE,'FB-2026-000001'),parsed.links)
        self.assertIn('06-12-2026',html)
        self.assertNotIn('href="'+BASE+'/ubah"',html)
        self.assertIn('invoice47-list-cards',html)
        self.assertIn('invoice47-list-table',html)

    def test_unknown_identity_never_becomes_a_constructed_url(self):
        row=record();row['id']='../hapus';row['nomor']='FB-test'
        parsed=Links(view.listing([row]))
        self.assertFalse(parsed.links)
        self.assertIn('FB-test',''.join(parsed.text))

    def test_credit_on_a_does_not_close_receivable_b_or_imply_paid(self):
        html=view.detail(record());visible=' '.join(Links(html).text)
        self.assertIn('Sisa piutang',visible);self.assertIn('Rp 111.000,00',visible)
        self.assertIn('Kredit pelanggan',visible);self.assertIn('Rp 30.000,00',visible)
        self.assertIn('Posisi neto: Rp 81.000,00',visible)
        self.assertIn('Piutang tersisa',visible)
        self.assertNotIn('Lunas',visible)
        self.assertIn('tidak otomatis dipindahkan',visible)

    def test_actions_require_both_permission_and_provided_safe_url(self):
        row=record();row['actions']['return']=BASE+'/retur/baru'
        html=view.detail(row);links=Links(html).links
        self.assertIn((BASE+'/penerimaan/baru','Terima Pembayaran'),links)
        self.assertIn((BASE+'/duplikat','Duplikat'),links)
        self.assertIn((BASE+'/retur/baru','Retur'),links)
        self.assertNotIn((BASE+'/ubah','Ubah'),links)
        self.assertNotIn((BASE+'/hapus','Hapus'),links)
        self.assertIn('Masih ada penerimaan dan retur.',html)
        row['can_edit']=True;row['actions'].pop('edit')
        self.assertNotIn((BASE+'/ubah','Ubah'),Links(view.detail(row)).links)

    def test_supplied_action_url_without_can_flag_is_not_advertised_as_live(self):
        row=record();del row['can_duplicate']
        self.assertNotIn((BASE+'/duplikat','Duplikat'),Links(view.detail(row)).links)
        self.assertIn('Aksi belum tersedia',view.detail(row))

    def test_historical_or_deleted_versions_have_no_live_document_actions(self):
        for change in (dict(historical=True),dict(aksi='hapus')):
            row=record();row.update(change)
            for action in ('edit','delete','receive','duplicate','allocate','return'):
                row['can_'+action]=True;row['actions'][action]=BASE+'/'+action
            links=Links(view.detail(row)).links
            self.assertFalse(any(url in row['actions'].values()for url,label in links))
            self.assertIn('hanya baca'if change.get('historical')else'sudah dihapus',view.detail(row))

    def test_payment_and_dp_history_remain_separate_from_invoice_and_journal(self):
        row=record();row['history']=[
            dict(jenis='penerimaan',nomor='PBJ-2026-1',tanggal='2026-12-07',jumlah_minor=3000000,
                 url=BASE+'/penerimaan/'+SHIPMENT,source_label='Rekening Bank',can_edit=True,
                 actions={'edit':BASE+'/penerimaan/'+SHIPMENT+'/ubah'}),
            dict(jenis='alokasi_dp',nomor='ADP-2026-1',tanggal='2026-12-08',jumlah_minor=1000000,
                 url=BASE+'/alokasi/'+SHIPMENT,source_label='DPJ-2026-1',source_url='/penjualan/pemesanan/'+SHIPMENT+'/dp/'+ROOT),
            dict(jenis='retur',nomor='RJ-2026-1',tanggal='2026-12-09',jumlah_minor=11100000),
            dict(jenis='refund',nomor='RF-2026-1',tanggal='2026-12-10',jumlah_minor=500000)]
        html=view.detail(row);links=Links(html).links
        self.assertIn((BASE+'/penerimaan/'+SHIPMENT,'PBJ-2026-1'),links)
        self.assertIn(('/jurnal/'+SHIPMENT,'LJ-FB-2026-000001'),links)
        self.assertIn('Penerimaan uang',html);self.assertIn('Alokasi DP',html)
        self.assertIn('bukan penerimaan kas baru',html)
        self.assertIn('Retur barang',html);self.assertIn('Pengembalian uang',html)
        self.assertIn('06-12-2026',html);self.assertIn('10-12-2026',html)
        self.assertIn('Operator A',html)

    def test_journal_number_and_version_are_not_fabricated_from_invoice_number(self):
        row=record();row['journals'][0]['nomor']=''
        html=view.detail(row)
        self.assertIn('Nomor jurnal belum tersedia',html)
        self.assertNotIn('LJ-FB-2026-000001',html)
        self.assertIn((BASE+'?versi=1','Versi 1'),Links(html).links)

    def test_external_script_encoded_redirect_and_traversal_urls_never_linked(self):
        bad=['https://example.com','//example.com/path','javascript:alert(1)',
             '/penjualan/barang/../auth','/penjualan/barang/%2e%2e/auth',
             '/penjualan/barang/%5cevil','/penjualan/barang/%0d%0aevil',
             '/penjualan-evil/anything','%2fpenjualan/barang/test','/logout','/penjualan/barang/%252f%252fevil/../other']
        for url in bad:
            row=record();row['can_duplicate']=True;row['actions']['duplicate']=url
            row['sources']=[dict(label='Dokumen sumber',url=url)]
            row['journals'][0]['url']=url
            with self.subTest(url=url):
                html=view.detail(row)
                self.assertFalse(any(target==url for target,label in Links(html).links))
        row=record();row['actions']['duplicate']=BASE+'?versi=2&lihat=1'
        self.assertIn((BASE+'?versi=2&lihat=1','Duplikat'),Links(view.detail(row)).links)

    def test_values_labels_actor_and_blocked_reasons_are_escaped(self):
        row=record();payload='<script>alert(1)</script>'
        row.update(nomor=payload,pelanggan_label=payload,edit_blocked_reason=payload)
        row['item'][0]['snapshot']['master']['nama']=payload
        row['versions'][0]['actor']=payload
        row['history']=[dict(jenis=payload,nomor=payload,source_label=payload,jumlah_minor=1)]
        for html in (view.detail(row),view.listing([row])):
            self.assertNotIn(payload,html)
            self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;',html)

    def test_missing_fields_are_unknown_not_zero_or_paid(self):
        html=view.detail({})
        self.assertIn('Belum tersedia',html)
        self.assertIn('Status belum tersedia',html)
        self.assertNotIn('Rp 0,00',html)
        self.assertNotIn('Lunas',html)
        self.assertIn('Rincian barang belum tersedia',html)

    def test_source_document_links_are_present_per_item_and_globally(self):
        html=view.detail(record());links=Links(html).links
        self.assertIn(('/penjualan/pengiriman/'+SHIPMENT,'SJ-2026-000001'),links)
        self.assertIn(('/penjualan/pemesanan/'+SHIPMENT,'Pemesanan PS-2026-000001'),links)
        self.assertIn('Kemasan A',html);self.assertIn('Barang B',html)
        self.assertIn('invoice47-item-cards',html)
        self.assertIn('Pajak dan pelunasan item',html)

    def test_empty_list_filter_and_paging_fragments_are_passed_through(self):
        html=view.listing([],filters_html='<div data-safe-filter>Filter</div>',paging_html='<nav data-safe-paging>Halaman</nav>')
        self.assertIn('<div data-safe-filter>Filter</div>',html)
        self.assertIn('<nav data-safe-paging>Halaman</nav>',html)
        self.assertIn('Belum ada Faktur Barang sesuai filter',html)

    def test_all_history_versions_are_labelled_not_two_receipts(self):
        row=record();row['history']=[
            dict(jenis='penerimaan',nomor='PBJ-2026-1',tanggal='2026-12-07',waktu='2026-12-07',
                 jumlah_minor=2000000,revisi=2,aksi='ubah',efektif=True,can_edit=True,
                 url=BASE+'/penerimaan/'+SHIPMENT+'?versi=2',actions={'edit':BASE+'/penerimaan/'+SHIPMENT+'/ubah'}),
            dict(jenis='penerimaan',nomor='PBJ-2026-1',tanggal='2026-12-07',waktu='2026-12-06',
                 jumlah_minor=3000000,revisi=1,aksi='buat',efektif=False,can_edit=True,
                 url=BASE+'/penerimaan/'+SHIPMENT+'?versi=1',actions={'edit':BASE+'/penerimaan/'+SHIPMENT+'/lama/ubah'})]
        html=view.detail(row)
        self.assertIn('Versi 2',html);self.assertIn('Aktif',html)
        self.assertIn('Versi 1',html);self.assertIn('Diganti',html)
        self.assertIn('Rp 20.000,00',html);self.assertIn('Rp 30.000,00',html)
        self.assertIn('Nilai historis; tidak ditambahkan sebagai transaksi baru.',html)
        self.assertIn('Nilai antarversi tidak dijumlahkan sebagai kas masuk baru.',html)
        links=Links(html).links
        self.assertIn((BASE+'/penerimaan/'+SHIPMENT+'/ubah','Ubah'),links)
        self.assertNotIn((BASE+'/penerimaan/'+SHIPMENT+'/lama/ubah','Ubah'),links)

    def test_effective_deletion_is_explicit_and_cannot_be_edited(self):
        row=record();row['history']=[dict(jenis='penerimaan',nomor='PBJ-2026-1',tanggal='2026-12-07',
            jumlah_minor=0,revisi=3,aksi='hapus',efektif=True,can_edit=True,
            actions={'edit':BASE+'/penerimaan/'+SHIPMENT+'/ubah'})]
        html=view.detail(row)
        self.assertIn('Versi 3',html);self.assertIn('Dihapus',html)
        self.assertIn('Versi penghapusan; tidak menerima uang baru.',html)
        self.assertNotIn((BASE+'/penerimaan/'+SHIPMENT+'/ubah','Ubah'),Links(html).links)

    def test_historical_invoice_history_heading_is_explicit_all_time(self):
        row=record();row['historical']=True
        row['history']=[dict(jenis='alokasi_dp',nomor='ADP-2026-1',tanggal='2027-01-06',waktu='2027-01-07',
                            jumlah_minor=1000000,revisi=1,aksi='buat',efektif=True,tag_label='Cabang A',referensi='REF-1')]
        html=view.detail(row)
        self.assertIn('Riwayat seluruh waktu dan seluruh versi',html)
        self.assertIn('tidak dibatasi tanggal versi faktur',html)
        self.assertIn('06-01-2027',html);self.assertIn('Dicatat 07-01-2027',html)
        self.assertIn('Cabang A',html);self.assertIn('REF-1',html)
        self.assertIn('Jumlah versi',html)

    def test_render_does_not_mutate_record_or_call_a_writer(self):
        row=record();before=deepcopy(row)
        detail=view.detail(row);listing=view.listing([row])
        self.assertEqual(row,before)
        self.assertNotIn('<form',detail)
        from app import daftar_transaksi_mobile as mobile
        self.assertEqual(detail.count(mobile.SCRIPT),1)
        self.assertNotIn('<script',detail.replace(mobile.SCRIPT,''))
        self.assertNotIn('fetch(',mobile.SCRIPT)
        self.assertNotIn('<form',listing)


if __name__=='__main__':unittest.main()
