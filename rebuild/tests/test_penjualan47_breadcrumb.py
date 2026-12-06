"""Navigation parents for new financial documents; no database or identity."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import header_navigasi as nav

IDENT = '10000000-0000-0000-0000-000000000001'
BASE = '/penjualan/barang'

class SettlementBreadcrumb(unittest.TestCase):
    def test_payment_creation_returns_to_exact_parent_invoice(self):
        root, crumbs = nav.route(BASE + '/' + IDENT + '/penerimaan/baru')
        self.assertEqual(root, BASE)
        self.assertEqual(crumbs[-2], (BASE + '/' + IDENT, 'Detail Faktur Barang'))
        self.assertEqual(crumbs[-1], ('', 'Terima Pembayaran'))
        self.assertNotIn(IDENT, ' '.join(label for _, label in crumbs))

    def test_refund_has_real_return_parent_and_no_invented_fund_detail(self):
        _, crumbs = nav.route(BASE + '/retur/' + IDENT + '/refund/baru')
        self.assertEqual(crumbs[-2], (BASE + '/retur/' + IDENT, 'Detail Retur Barang'))
        _, fund_crumbs = nav.route(BASE + '/dana/' + IDENT + '/refund/baru')
        self.assertFalse(any('/dana/' in url for url, _ in fund_crumbs))
        self.assertEqual(fund_crumbs[-1], ('', 'Kembalikan Uang'))

    def test_edit_goes_to_its_document_and_dp_stays_in_order_context(self):
        _, crumbs = nav.route(BASE + '/penerimaan/' + IDENT + '/ubah')
        self.assertEqual(crumbs[-2], (BASE + '/penerimaan/' + IDENT, 'Detail Penerimaan Pembayaran'))
        self.assertEqual(crumbs[-1], ('', 'Ubah Penerimaan Pembayaran'))
        root, crumbs = nav.route(BASE + '/uang-muka/' + IDENT)
        self.assertEqual(root, '/penjualan/pemesanan')
        self.assertEqual(crumbs[-1], ('', 'Detail DP Pelanggan'))

if __name__ == '__main__':
    unittest.main()
