"""Review token and receipt impact invariants without a database."""
import unittest
import sys
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import penerimaan_koreksi_web as ui


class ReceiptReview(unittest.TestCase):
    def setUp(self):
        self.form=dict(csrf='',company='',key='',rev='1',aksi='periksa',fingerprint='a'*64,
                       rekening='1130',jumlah='300000',catatan='',tinjauan='')
        self.data=dict(snap=dict(jumlah=40000000,total=100000000,rekening='1130'),paid=50000000,
                       accounts=[('1130','Bank A'),('1120','Bank B')])

    def test_impact_is_per_receipt_and_other_receipts_stay_fixed(self):
        html=ui.impact(self.data,'1130',30000000)
        self.assertIn('Rp600.000,00',html)
        self.assertIn('Rp100.000,00',html)
        self.assertIn('Rp500.000,00',ui.impact(self.data,'1120',40000000))
        self.assertIn('Rp0,00',ui.impact(self.data,'1130',90000000))
        with self.assertRaises(ValueError):ui.impact(self.data,'1130',90000001)

    def test_non_ascii_or_malformed_review_token_rejects_before_comparison(self):
        for value in ('é','a'*63,'A'*64,'0'*65):
            with self.subTest(value=value),self.assertRaises(ValueError):ui.parsed(dict(self.form,tinjauan=value))

    def test_zero_precision_control_characters_and_duplicate_fields_fail_closed(self):
        for field,value in [('jumlah','0'),('jumlah','1.001'),('catatan','a\x01b'),('catatan','x'*241),('aksi','hapus')]:
            with self.subTest(field=field,value=value),self.assertRaises(ValueError):ui.parsed(dict(self.form,**{field:value}))
        with self.assertRaises(ValueError):ui.parsed(dict(self.form,tambahan='1'))

    def test_review_binds_actor_company_source_snapshot_and_every_editable_value(self):
        args=[(uuid4(),uuid4()),uuid4(),uuid4(),uuid4(),'a'*64,'1130',30000000,'catatan']
        with patch.object(ui.web,'_settings',return_value=('example.up.railway.app',b'synthetic-review-secret')):
            original=ui.signature(*args)
            for index,value in [(0,(uuid4(),args[0][1])),(0,(args[0][0],uuid4())),(1,uuid4()),(2,uuid4()),(3,uuid4()),(4,'b'*64),(5,'1120'),(6,30000001),(7,'lain')]:
                changed=args.copy();changed[index]=value
                with self.subTest(index=index):self.assertNotEqual(original,ui.signature(*changed))
            self.assertEqual(original,ui.signature(*args))


if __name__=='__main__':unittest.main()
