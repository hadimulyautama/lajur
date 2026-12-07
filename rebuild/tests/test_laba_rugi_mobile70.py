"""Existing P/L record presentation only; no query, closing policy or new report."""
import sys,unittest
from pathlib import Path
from datetime import date
from html.parser import HTMLParser
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import laba_rugi as d,laba_rugi_web as view,list_paging as paging
class Rows(HTMLParser):
 def __init__(self,html):super().__init__();self.keys=[];self.headers=[];self.footers=0;self.tables=[];self.feed(html)
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='tr'and'data-record-row'in a:self.keys.append(a['data-row-key'])
  if tag=='th'and a.get('scope')=='row':self.headers.append(a)
  if tag=='tfoot':self.footers+=1
  if tag=='table':self.tables.append(a)
class ExistingReportMobile(unittest.TestCase):
 def test_original_row_headers_amounts_total_footers_and_warning_preserved(self):
  period=d.Period(date(2026,12,1),date(2026,12,7))
  report=d.Report((d.Row('4100','Jasa <uji>','pendapatan',False,None,100,0,1),d.Row('5100','Beban contoh','beban',True,None,250,0,1)),-100,250,2)
  html=view.result(period,report);parsed=Rows(html)
  self.assertEqual(parsed.keys,['profit-loss:pendapatan:4100','profit-loss:beban:5100']);self.assertEqual(parsed.footers,2)
  self.assertEqual(len([h for h in parsed.headers if h.get('class')=='lr-account']),2)
  self.assertTrue(all('data-record-list'in t and'data-list-primary'in t for t in parsed.tables))
  for text in('data-record-label="Akun"','data-record-label="Jumlah"','Jasa &lt;uji&gt;','(nonaktif)','−Rp1,00','Rp2,50','Total pendapatan','Total beban','Selisih jurnal'):self.assertIn(text,html)
  self.assertNotIn('Jasa <uji>',html);self.assertNotIn('<script>',html)
  self.assertIn('Belum diverifikasi terhadap penutupan',view.status());self.assertIsNone(report.verified_profit)
 def test_independent_account_pagers_keep_page_window_filters_and_full_totals(self):
  rows=tuple(d.Row(str(4100+i),'Pendapatan '+str(i),'pendapatan',True,None,0,10000,1)for i in range(12))+tuple(d.Row(str(5100+i),'Beban '+str(i),'beban',True,None,5000,0,1)for i in range(12))
  report=d.Report(rows,120000,60000,24);period=d.Period(date(2026,12,1),date(2026,12,7))
  query=(('awal','2026-12-01'),('akhir','2026-12-07'),('company','00000000-0000-0000-0000-000000000001'),('pendapatan_page','2'),('beban_page','1'))
  token=paging._current.set(paging.Preferences(10,view.BASE,query))
  try:html=view.result(period,report)
  finally:paging._current.reset(token)
  parsed=Rows(html);self.assertEqual(parsed.keys,['profit-loss:pendapatan:4110','profit-loss:pendapatan:4111',*['profit-loss:beban:'+str(5100+i)for i in range(10)]])
  for text in('data-list-key="pendapatan_page"','data-list-key="beban_page"','awal=2026-12-01','akhir=2026-12-07','company=00000000-0000-0000-0000-000000000001','Rp1.200,00','Rp600,00','per_page=10'):self.assertIn(text,html)
  self.assertEqual(parsed.footers,2);self.assertEqual(len(parsed.tables),2)
if __name__=='__main__':unittest.main()
