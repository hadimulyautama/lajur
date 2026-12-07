"""Expense-print business presentation against literal independent amounts; no DB writes."""
from copy import deepcopy
from datetime import date, datetime, timezone
from pathlib import Path
import sys
import unittest
from uuid import UUID

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.dokumen_biaya_cetak_tampilan import render,scaffold,unavailable,STYLES

ID=UUID(int=901)
PRINTED=datetime(2026,12,7,6,25,tzinfo=timezone.utc)


def fixture():
    tax=dict(id_versi='tax-snapshot-1',mulai='2026-01-01',sampai=None,tarif='11.00',metode='umum',
             perlakuan='terutang',dasar_hukum='Dasar tersimpan',pasal='2',referensi_bukti='BUKTI-A',
             mode='belum_termasuk',pencatatan='masukan')
    items=[]
    for no,recipient,net,vat,gross,mode,remaining in (
        (1,'Penerima satu',10000000,1100000,11100000,'langsung',0),
        (2,'Penerima dua',20000000,2200000,22200000,'terutang',17100000),
        (3,'Penerima tiga',5000000,0,5000000,'terutang',4500000)):
        items.append(dict(urutan=no,nama_penerima=recipient,uraian='Rincian '+str(no),akun_lawan='1111' if mode=='langsung' else '2110',
            dasar=net,ppn=vat,jumlah=gross,mode_bayar=mode,sisa=remaining,akun_beban='5600',tag=['angkut','operasi'],
            data_pajak=deepcopy(tax) if vat else None,jatuh_tempo=date(2026,12,31) if mode=='terutang' else None))
    payments=[]
    for no in range(1,16):
        payments.append(dict(jurnal_id=UUID(int=1000+no),urutan=2,tanggal=date(2026,12,1),akun_kas='1112',jumlah=100000,
            pembalik_id=UUID(int=2000+no) if no==3 else None,tanggal_pembalik=date(2026,12,2) if no==3 else None,
            alasan='Pembayaran salah' if no==3 else None,nomor_jurnal='BBY-'+str(no),nomor_pembalik='RBBY-3' if no==3 else None,
            versi_saat_bayar=None,versi_saat_balik=None))
    return dict(id=ID,nomor='BY-2026-901',nomor_fisik='BY-2026-901',versi=1,tanggal=date(2026,12,1),
                referensi='REF-901',jurnal=UUID(int=900),nomor_jurnal='JBY-2026-901',pengganti=None,terbaru=ID,dihapus=None,
                items=items,payments=payments,origin=None)


class ExpensePrintPresentationTests(unittest.TestCase):
    def test_current_position_uses_canonical_allocation_without_double_cash(self):
        # Independent oracle: gross383000, direct111000 + paid56000, AP216000.
        html=render(fixture(),'Perusahaan Cetak',PRINTED)
        self.assertIn('<dt>Total biaya</dt><dd>Rp383.000,00</dd>',html)
        self.assertIn('<dt>Dibayar</dt><dd>Rp167.000,00</dd>',html)
        self.assertIn('<dt>Sisa</dt><dd>Rp216.000,00</dd>',html)
        self.assertIn('Posisi pembayaran saat cetak',html)
        self.assertIn('07-12-2026 13:25 WIB',html)
        self.assertIn('01-12-2026',html)
        self.assertIn('31-12-2026',html)

    def test_all_payment_records_and_reversal_are_not_page_sliced(self):
        html=render(fixture(),'Perusahaan',PRINTED)
        self.assertEqual(html.count('<tr class="ep-payment">'),15)
        self.assertIn('BBY-15',html)
        self.assertIn('RBBY-3',html)
        self.assertIn('Pembayaran salah',html)
        self.assertIn('Dibalik',html)
        self.assertNotIn('bayar_page',html)
        self.assertNotIn('per_page',html)

    def test_prior_version_keeps_own_values_and_explicit_historic_state(self):
        doc=fixture();doc['pengganti']=UUID(int=902);doc['terbaru']=UUID(int=902)
        html=render(doc,'Perusahaan',PRINTED)
        self.assertIn('Versi sebelumnya',html)
        self.assertIn('<dt>Total historis</dt><dd>Rp383.000,00</dd>',html)
        self.assertNotIn('<dt>Dibayar</dt>',html)
        self.assertNotIn('<dt>Sisa</dt>',html)
        self.assertNotIn('Posisi pembayaran saat cetak',html)
        self.assertIn('Nilai historis; bukan saldo utang aktif.',html)
        self.assertIn('/biaya/dokumen/'+str(ID)+'">',html)

    def test_deleted_version_is_labelled_on_paper_with_receipt(self):
        doc=fixture();doc['dihapus']=(UUID(int=999),PRINTED,'Transaksi tidak terjadi')
        html=render(doc,'Perusahaan',PRINTED)
        self.assertIn('<strong>Dihapus</strong>',html)
        self.assertIn('Transaksi tidak terjadi',html)
        self.assertNotIn('<dt>Dibayar</dt>',html)
        self.assertNotIn('<dt>Sisa</dt>',html)
        self.assertIn('Dihapus 07-12-2026 13:25 WIB',html)

    def test_deleted_payments_are_historic_and_deletion_journals_traceable(self):
        doc=fixture();doc['dihapus']=(UUID(int=999),PRINTED,'Tidak terjadi')
        doc['hapus_journals']=[dict(tanggal=date(2026,12,1),nomor_asal='BBY-1',nomor_pembalik='HBY-1',jenis='bayar')]
        html=render(doc,'Perusahaan',PRINTED)
        self.assertIn('HBY-1 membalik BBY-1',html)
        self.assertIn('Catatan sebelum Hapus',html)
        self.assertNotIn('>Aktif</div>',html)
        self.assertIn('RBBY-3',html)
        self.assertNotIn('<dt>Sisa</dt>',html)

    def test_tax_zero_has_snapshot_and_noncredit_is_distinct_from_no_tax(self):
        doc=fixture();tax=doc['items'][0]['data_pajak'];tax.update(tarif='0.00',perlakuan='nol',pencatatan='beban')
        doc['items'][0]['ppn']=0
        html=render(doc,'Perusahaan',PRINTED)
        self.assertIn('PPN menjadi biaya',html)
        self.assertIn('0.00%',html)
        self.assertIn('BUKTI-A',html)
        self.assertIn('Dasar tersimpan',html)
        self.assertEqual(html.count('<p>Tanpa PPN</p>'),1)
        self.assertNotIn('<details',html)

    def test_long_description_uses_full_width_with_item_context(self):
        doc=fixture();doc['items'][0]['uraian']='Uraian panjang khusus'
        html=render(doc,'Perusahaan',PRINTED)
        main=html.split('<tr class="ep-item-main">',1)[1].split('</tr>',1)[0]
        self.assertNotIn('Uraian panjang khusus',main)
        details=html.split('<tr class="ep-item-details">',1)[1].split('</tr>',1)[0]
        self.assertIn('colspan="5"',details)
        self.assertIn('Uraian panjang khusus',details)
        self.assertIn('Item 1 · Penerima satu',details)
        self.assertIn('.ep-item-group{break-inside:avoid;page-break-inside:avoid}',STYLES)
        self.assertIn('.ep-item-details{break-inside:auto!important}',STYLES)

    def test_nonzero_vat_without_snapshot_is_not_called_untaxed(self):
        doc=fixture();doc['items']=doc['items'][:1];doc['items'][0]['data_pajak']=None
        html=render(doc,'Perusahaan',PRINTED)
        self.assertIn('Snapshot PPN tidak tersedia.',html)
        self.assertNotIn('Tanpa PPN',html)
        self.assertIn('Rp11.000,00',html)

    def test_saved_values_and_company_are_escaped_and_input_unmodified(self):
        doc=fixture();doc['items'][0]['nama_penerima']='<script>alert(1)</script>'
        doc['items'][0]['uraian']='A & B <produk>'
        doc['referensi']='"><img src=x onerror=alert(1)>'
        doc['payments'][0]['alasan']='<b>salah</b>';doc['payments'][0]['pembalik_id']=UUID(int=3001)
        before=deepcopy(doc)
        html=render(doc,'Perusahaan <nama>',PRINTED)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;',html)
        self.assertNotIn('<script>alert(1)',html)
        self.assertIn('A &amp; B &lt;produk&gt;',html)
        self.assertIn('Perusahaan &lt;nama&gt;',html)
        self.assertIn('Nama perusahaan saat cetak',html)
        self.assertEqual(doc,before)

    def test_many_items_large_amount_and_long_text_are_preserved(self):
        doc=fixture();base=doc['items'][0];doc['items']=[]
        for no in range(1,41):
            row=deepcopy(base);row.update(urutan=no,uraian='Keterangan panjang '+('kata '*70)+'akhir-'+str(no),jumlah=2500000000000,dasar=2500000000000,ppn=0)
            doc['items'].append(row)
        html=render(doc,'Perusahaan',PRINTED)
        self.assertEqual(html.count('<tr class="ep-item-main">'),40)
        self.assertEqual(html.count('<tbody class="ep-item-group">'),40)
        self.assertIn('<p class="ep-item-context">Item 40 · Penerima satu</p>',html)
        self.assertIn('akhir-40',html)
        self.assertIn('Rp25.000.000.000,00',html)
        single=fixture();single['items']=single['items'][:1]
        single['items'][0].update(jumlah=100000000000000,dasar=100000000000000,ppn=0)
        self.assertIn('Rp1.000.000.000.000,00',render(single,'Perusahaan',PRINTED))
        self.assertNotIn('text-overflow:ellipsis',STYLES)
        self.assertIn('table-header-group',STYLES)

    def test_only_complete_document_enables_explicit_print(self):
        loading=scaffold(ID);error=unavailable(ID,'Dokumen belum diposting.')
        for html in (loading,error):
            self.assertIn(' disabled',html)
            self.assertNotIn('window.print()',html)
            self.assertNotIn('Rp0,00',html)
            self.assertNotIn('data-expense-print-ready',html)
            self.assertIn('/biaya/dokumen/'+str(ID),html)
        self.assertIn('Bukti biaya belum siap',loading)
        self.assertIn('Dokumen belum diposting.',error)
        html=render(fixture(),'Perusahaan',PRINTED)
        self.assertEqual(html.count('onclick="window.print()"'),1)
        self.assertNotIn('window.print();',html)
        self.assertNotIn('<form',html)
        self.assertNotIn('method="post"',html)

    def test_output_does_not_invent_metadata_or_expose_edit_actions(self):
        html=render(fixture(),'Perusahaan',PRINTED)
        for forbidden in ('Dokumen lokal sintetis','NPWP','tanda tangan','/hapus','/ubah','/posting','/duplikat'):
            self.assertNotIn(forbidden,html)
        self.assertIn('Nomor jurnal biaya',html)
        self.assertIn('Identitas versi',html)
        self.assertIn('Pembayaran langsung tercantum',html)


if __name__=='__main__':unittest.main()
