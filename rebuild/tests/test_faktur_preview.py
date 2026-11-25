"""Independent accounting boundaries for invoice estimates and the posting-review gate."""
from contextlib import nullcontext
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from uuid import uuid4
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.faktur_jasa_preview import estimate,PratinjauFakturTidakValid,MAX_MINOR

DAY=date(2026,5,12)
VERSION=str(uuid4())


def item(qty='1',price='100',mode='tanpa',version=''):
    return dict(produk=str(uuid4()),rev='1',qty=qty,harga=price,mode_ppn=mode,versi_ppn=version)


def connection(rate=12,numerator=11,denominator=12):
    conn=Mock()
    conn.execute.return_value.fetchall.return_value=[(VERSION,Decimal(rate),numerator,denominator)]
    return conn


class InvoiceAmounts(unittest.TestCase):
    def test_zero_item_cannot_hide_between_positive_items(self):
        for bad in (item('0','100'),item('1','0'),item('0.004','1'),item('0.001','0.01')):
            conn=connection()
            with self.subTest(bad=bad),self.assertRaisesRegex(PratinjauFakturTidakValid,'Item 2:.*Rp0,01'):
                estimate(conn,[item(price='100'),bad,item(price='200')],DAY)
            conn.execute.assert_not_called()

    def test_half_cent_is_rounded_per_item_and_stays_valid(self):
        conn=connection()
        self.assertEqual(estimate(conn,[item('0.005','1')],DAY),(1,0))
        self.assertEqual(estimate(conn,[item('0.009','1')],DAY),(1,0))
        self.assertEqual(estimate(conn,[item('0.5','0.01'),item('0.5','0.01')],DAY),(2,0))
        conn.execute.assert_not_called()

    def test_net_zero_after_inclusive_tax_cannot_hide_in_positive_total(self):
        with self.assertRaisesRegex(PratinjauFakturTidakValid,'Item 2: nilai sebelum PPN'):
            estimate(connection(100,1,1),[item(price='100'),item(price='0.01',mode='termasuk',version=VERSION)],DAY)

    def test_exact_factor_and_both_price_modes_match_oracle(self):
        for mode,price in [('belum_termasuk','1000000'),('termasuk','1110000')]:
            with self.subTest(mode=mode):
                self.assertEqual(estimate(connection(),[item(price=price,mode=mode,version=VERSION)],DAY),(100000000,11000000))
        self.assertEqual(estimate(connection(),[item(price='0.05',mode='belum_termasuk',version=VERSION)],DAY),(5,1))
        self.assertEqual(estimate(connection(),[item(price='0.06',mode='termasuk',version=VERSION)],DAY),(5,1))
        self.assertEqual(estimate(connection(100,1,1),[item(price='0.02',mode='termasuk',version=VERSION)],DAY),(1,1))
        self.assertEqual(estimate(connection(),[item(price='1000000000000',mode='termasuk',version=VERSION)],DAY),(90090090090090,9909909909910))

    def test_zero_tax_rate_keeps_positive_item_valid(self):
        for mode in ('termasuk','belum_termasuk'):
            self.assertEqual(estimate(connection(0,1,1),[item(price='0.01',mode=mode,version=VERSION)],DAY),(1,0))

    def test_limits_are_checked_per_item_and_on_total_after_tax(self):
        self.assertEqual(estimate(connection(),[item(price='1000000000000')],DAY),(MAX_MINOR,0))
        with self.assertRaisesRegex(PratinjauFakturTidakValid,'Item 1: nilai melebihi'):
            estimate(connection(),[item(price='1000000000000.01')],DAY)
        for rows in ([item(price='1000000000000'),item(price='0.01')],
                     [item(price='1000000000000',mode='belum_termasuk',version=VERSION)]):
            with self.assertRaisesRegex(PratinjauFakturTidakValid,'Total faktur'):
                estimate(connection(),rows,DAY)

    def test_invalid_amounts_and_unavailable_configuration_fail_safely(self):
        for bad in (item('-1','-1'),item('NaN','1'),item('Infinity','1')):
            with self.assertRaisesRegex(PratinjauFakturTidakValid,'Item 1:'):
                estimate(connection(),[bad],DAY)
        conn=connection();conn.execute.return_value.fetchall.return_value=[]
        with self.assertRaisesRegex(PratinjauFakturTidakValid,'versi PPN'):
            estimate(conn,[item(mode='termasuk',version=VERSION)],DAY)
        with self.assertRaisesRegex(PratinjauFakturTidakValid,'rasio PPN'):
            estimate(connection(101,1,1),[item(mode='termasuk',version=VERSION)],DAY)

    def test_database_failure_is_not_disguised_as_invalid_user_input(self):
        conn=connection();conn.execute.side_effect=RuntimeError('synthetic database failure')
        with self.assertRaisesRegex(RuntimeError,'synthetic database failure'):
            estimate(conn,[item(mode='termasuk',version=VERSION)],DAY)


class ReviewGate(unittest.TestCase):
    def review(self,rows,ppn=False):
        from fastapi.responses import HTMLResponse
        from app import faktur_jasa_web as ui
        ident,customer,company=uuid4(),uuid4(),uuid4()
        row=(ident,'FJ-SYN',customer,'Pelanggan Contoh',DAY,DAY,'Ref contoh',rows,None,1,None,None,None)
        conn=connection();conn.execute.return_value.fetchone.return_value=row
        req=SimpleNamespace(cookies={'lajur_csrf':'synthetic-csrf'})
        with patch.object(ui,'session',return_value=('actor',company,'csrf')), \
             patch.object(ui.web,'_principal',return_value=nullcontext(conn)), \
             patch.object(ui,'choices',return_value=([],[],[])), \
             patch.object(ui,'ppn_enabled',return_value=ppn), \
             patch.object(ui.web,'_page',side_effect=lambda title,body,active:HTMLResponse(title+body)):
            return ui.confirm(req,ident).body.decode()

    def test_non_tax_item_validation_runs_while_ppn_is_paused(self):
        html=self.review([item(price='100'),item('0.004','1')])
        self.assertIn('Periksa rincian faktur',html)
        self.assertIn('Item 2:',html)
        self.assertIn('role="alert"',html)
        self.assertNotIn('Posting faktur jasa</button>',html)
        html=self.review([item('0.005','1')])
        self.assertIn('Total Rp0,01',html)
        self.assertIn('Posting faktur jasa</button>',html)

    def test_active_ppn_keeps_the_same_item_gate_and_valid_tax_quote(self):
        html=self.review([item(price='100'),item('0.004','1')],ppn=True)
        self.assertIn('Item 2:',html)
        self.assertNotIn('Posting faktur jasa</button>',html)
        html=self.review([item(price='1000000',mode='belum_termasuk',version=VERSION)],ppn=True)
        self.assertIn('Total Rp1.110.000,00',html)
        self.assertIn('Posting faktur jasa</button>',html)

    def test_taxed_invoice_stays_paused_without_reinterpreting_it(self):
        from app import faktur_jasa_web as ui
        with patch.object(ui,'estimate',side_effect=AssertionError('No tax estimate while paused')):
            html=self.review([item(mode='termasuk',version=VERSION)])
        self.assertIn('Posting PPN dijeda',html)
        self.assertNotIn('Posting faktur jasa</button>',html)


if __name__=='__main__':
    unittest.main()
