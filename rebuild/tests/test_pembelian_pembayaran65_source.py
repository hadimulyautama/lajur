import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from pembelian_pembayaran65_source import replacements,render


class ExistingPaymentEngine(unittest.TestCase):
    def test_existing_public_writer_and_receipt_are_reused(self):
        result=replacements()
        self.assertEqual(len(result),2)
        writer=result['_simpan_pembayaran27(uuid,uuid,uuid,text,date,text,bigint,text,uuid)']
        self.assertIn('INSERT INTO lajur.pembayaran_pembelian(',writer)
        self.assertIn('lajur._payload_pembayaran27(',writer)
        self.assertIn('lajur._kunci_sumber_tagihan_pembelian65(t,p_tagihan)',writer)
        self.assertNotIn('peristiwa_pembelian_aset65',writer)
        self.assertLess(writer.index('_kunci_sumber_tagihan'),writer.index('_snapshot_pembayaran27'))

    def test_gross_invoice_is_not_changed_to_net_due(self):
        snapshot=replacements()['_snapshot_pembayaran27(uuid,uuid,date,text,bigint,text,uuid)']
        self.assertIn("'total',h.total",snapshot)
        self.assertIn('after_paid>h.total-h.alokasi_dp',snapshot)
        self.assertIn("'sisa_sebelum',h.total-h.alokasi_dp-paid",snapshot)
        self.assertIn("'alokasi_dp',h.alokasi_dp",snapshot)
        self.assertIn('histori_jumlah',snapshot)

    def test_typed_source_keeps_real_foreign_keys_and_one_payment_table(self):
        sql=render()
        self.assertNotIn('CREATE TABLE lajur.pembayaran',sql)
        self.assertIn('REFERENCES lajur.pembelian_barang_stok(perusahaan_id,id)',sql)
        self.assertIn('REFERENCES lajur.dokumen_pembelian65(perusahaan_id,id)',sql)
        self.assertIn('FOREIGN KEY(perusahaan_id,tagihan_id)REFERENCES lajur.tagihan_pembelian65',sql)
        self.assertIn("jenis IN('stok','aset')",sql)


if __name__=='__main__':unittest.main()
