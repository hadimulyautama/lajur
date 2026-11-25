"""Date presentation is locale-independent and never rewrites machine form values."""
from datetime import date,datetime,timezone
from pathlib import Path
import sys
import unittest
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.tampilan_tanggal import tanggal_tampil,waktu_tampil
from app import faktur_jasa_web as sales,dokumen_biaya_form as form,dokumen_biaya_preview as review,kas_bank_web
from app.dokumen_biaya import pratinjau
from test_dokumen_biaya import item,dokumen,sumber
from test_pajak_stream import Markup


class DatePresentationTests(unittest.TestCase):
    def test_date_string_boundaries_and_missing_values(self):
        for value,expected in ((date(2026,11,25),'25-11-2026'),('2026-02-28','28-02-2026'),(date(1,2,3),'03-02-0001'),(None,'—'),('','—'),('input belum sah','input belum sah')):
            with self.subTest(value=value):self.assertEqual(tanggal_tampil(value),expected)
        instant=datetime(2026,12,31,18,30,tzinfo=timezone.utc)
        self.assertEqual(waktu_tampil(instant),'01-01-2027 01:30 WIB')
        self.assertEqual(tanggal_tampil(instant),'01-01-2027')

    def test_locked_identity_has_day_first_text_but_iso_hidden_value(self):
        values=dokumen(item(),tanggal='2026-07-12')
        html=form.form_workspace(values,{},locked=True)
        self.assertIn('<p>12-07-2026</p>',html)
        self.assertEqual(Markup(html).find('input',name='tanggal')[0]['value'],'2026-07-12')
        self.assertEqual(values['tanggal'],'2026-07-12')
        ordinary=form.form_workspace(values,{})
        self.assertEqual(Markup(ordinary).find('input',name='tanggal')[0]['type'],'date')
        self.assertEqual(Markup(ordinary).find('input',name='tanggal')[0]['value'],'2026-07-12')

    def test_expense_preview_and_sales_list_present_dates_in_same_order(self):
        result=pratinjau(dokumen(item()),sumber());html=review.ringkasan(result,{})
        self.assertIn('15-01-2026',html);self.assertEqual(result.tanggal.isoformat(),'2026-01-15')
        listing=sales.list_html([(uuid4(),'F-1','Contoh',date(2026,7,12),date(2026,8,5),True,100)])
        self.assertIn('12-07-2026',listing);self.assertIn('05-08-2026',listing)
        self.assertNotIn('2026-07-12',listing)

    def test_cash_mutation_date_and_invalid_input_escape(self):
        html=kas_bank_web._ringkasan([],[(uuid4(),date(2026,11,25),'Uji','1110',100,0)])
        self.assertIn('25-11-2026',html);self.assertNotIn('25/11/2026',html)
        html=form.form_workspace(dokumen(item(),tanggal='<script>alert(1)</script>'),{},locked=True)
        self.assertNotIn('<script>alert(1)</script>',html);self.assertIn('&lt;script&gt;',html)

if __name__=='__main__':unittest.main()
