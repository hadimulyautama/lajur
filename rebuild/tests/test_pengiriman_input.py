import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pengiriman as d

class ShippingInput(unittest.TestCase):
    def raw(self):
        return dict(tanggal='06-12-2026',jatuh_tempo='20-12-2026',gudang='10000000-0000-0000-0000-000000000001',item='10000000-0000-0000-0000-000000000002',jumlah='60',akun_belum_tagih='1210',akun_pendapatan='4100',referensi='',serah_terima='ya')
    def test_delivered_explicit_dates_and_quantity(self):
        r=d.normalize_input(self.raw());self.assertEqual((r['tanggal'],r['jatuh_tempo'],r['jumlah']),('2026-12-06','2026-12-20','60'))
    def test_dispatch_without_control_is_not_recognition(self):
        for v in ('','tidak',True,None):
            raw=self.raw();raw['serah_terima']=v
            with self.subTest(value=v),self.assertRaises(d.Invalid):d.normalize_input(raw)
    def test_due_date_required_and_not_backdated(self):
        for v in ('','05-12-2026','31-02-2026'):
            raw=self.raw();raw['jatuh_tempo']=v
            with self.subTest(value=v),self.assertRaises(d.Invalid):d.normalize_input(raw)
    def test_quantity_precision_range_and_float_denied(self):
        for v in ('0','-1','0.0000001','1000000001',1.1,True):
            raw=self.raw();raw['jumlah']=v
            with self.subTest(value=v),self.assertRaises(d.Invalid):d.normalize_input(raw)
        raw=self.raw();raw['jumlah']='0.000001';self.assertEqual(d.normalize_input(raw)['jumlah'],'0.000001')
    def test_request_cannot_inject_cost_or_source_price(self):
        for key in ('hpp','nilai','harga','jumlah_dasar'):
            raw=self.raw();raw[key]='1'
            with self.subTest(key=key),self.assertRaises(d.Invalid):d.normalize_input(raw)

if __name__=='__main__':unittest.main()
