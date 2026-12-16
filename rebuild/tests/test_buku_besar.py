"""Ledger numeric/paging/fallback contracts. No hosted DB or full suite."""
import sys,unittest
from pathlib import Path
from datetime import date,datetime,timezone
from decimal import Decimal
from dataclasses import replace
from uuid import uuid4
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import buku_besar as d,buku_besar_tampilan as v,list_paging as pg
TODAY=date(2026,12,4)
class Cursor:
 def __init__(self,rows):self.rows=rows
 def fetchall(self):return self.rows
 def fetchone(self):return self.rows[0] if self.rows else None
class Conn:
 def __init__(self,summary=(),details=()):self.summary=summary;self.details=details;self.calls=[]
 def execute(self,sql,params=None):
  self.calls.append((sql,params))
  if sql==d.SUMMARY_SQL:return Cursor(self.summary)
  if sql==d.DETAIL_SQL:return Cursor(self.details)
  if sql.startswith('SELECT kode'):return Cursor([('1110',)])
  return Cursor([])
def account(**kw):
 values=dict(code='1110',name='Kas',active=True,normal='debit',opening=100000,debit=90000,credit=55000,lines=6);values.update(kw);return d.Account(**values)
class Contract(unittest.TestCase):
 def test_invalid_date_form_preserves_cookie_page_size(self):
  token=pg._current.set(pg.Preferences(20,'/buku-besar'))
  try:
   html=v.filters(dict(awal='31-02-2026',akhir='04-12-2026',per_page=''),None,uuid4(),dict(awal='Tanggal salah'))
   self.assertIn('name="per_page" value="20"',html);self.assertIn('31-02-2026',html);self.assertNotIn('name="per_page" value=""',html)
  finally:pg._current.reset(token)
 def test_filter_preserves_independent_transaction_size(self):
  selected=d.select(dict(per_page='20',baris_per_page='10'),TODAY)
  html=v.filters(dict(awal='01-12-2026',akhir='04-12-2026'),selected,uuid4())
  self.assertIn('name="per_page" value="20"',html);self.assertIn('name="baris_per_page" value="10"',html)
 def test_default_period_and_compact(self):
  s=d.select({},TODAY);self.assertEqual((s.period.start,s.period.end,s.mode),(date(2026,12,1),TODAY,'compact'))
 def test_sizes_and_independent_line_window(self):
  for n in (10,20,50,100):
   s=d.select(dict(per_page=str(n),baris_per_page='10',halaman='2',rincian='1110',baris='3'),TODAY)
   self.assertEqual(s.limit,n);self.assertEqual(s.line_size,10);self.assertEqual(s.line_page,3)
  for value in ('0','15','25','200','1e2'):
   self.assertRaises(d.Invalid,d.select,dict(per_page=value),TODAY)
 def test_invalid_filters_and_period(self):
  for values in [dict(mode='x'),dict(halaman='0'),dict(halaman='10001'),dict(baris='2'),dict(akun='x\x00'),dict(kosong='true')]:
   self.assertRaises(d.Invalid,d.select,values,TODAY)
  self.assertRaises(d.InvalidRange,d.select,dict(awal='31-02-2026',akhir='04-12-2026'),TODAY)
 def test_summary_keeps_exact_large_numeric_and_credit_sign(self):
  n=Decimal('9007199254740993');c=Conn(summary=[('1110','Kas',False,'debit',n,Decimal(10),Decimal(15),2,1,10,15)])
  s=d.select(dict(per_page='20',halaman='2'),TODAY);r=d.read(c,s)
  self.assertEqual(r.accounts[0].opening,int(n));self.assertFalse(r.accounts[0].active);self.assertEqual(r.accounts[0].closing,int(n)-5)
  self.assertEqual(c.calls[-1][1]['limit'],20);self.assertEqual(c.calls[-1][1]['offset'],20)
  self.assertEqual(v.balance(9007199254740993),'Rp90.071.992.547.409,93 D');self.assertEqual(v.balance(-25),'Rp0,25 K')
 def test_empty_and_overflow(self):
  self.assertEqual(d.read(Conn(),d.select({},TODAY)).accounts,())
  self.assertRaises(d.Invalid,d.read,Conn(),d.select(dict(halaman='2'),TODAY))
 def test_repeated_same_account_lines_are_not_collapsed(self):
  j=uuid4();now=datetime.now(timezone.utc);a=account(opening=100,debit=30,credit=5,lines=2)
  c=Conn(details=[('1110',j,TODAY,now,1,30,0,'baris1',1,30,2),('1110',j,TODAY,now,2,0,5,'baris2',2,25,2)])
  s=d.select(dict(rincian='1110',per_page='20'),TODAY)
  with patch.object(d,'resolve',return_value={}):result=d.details(c,s,(a,))['1110']
  self.assertEqual([r.ordinal for r in result.rows],[1,2]);self.assertEqual([a.opening+r.delta for r in result.rows],[130,125]);self.assertEqual(result.carry,100)
 def test_second_page_carry_is_server_derived(self):
  j=uuid4();a=account(opening=100,debit=21,credit=0,lines=21)
  c=Conn(details=[('1110',j,TODAY,datetime.now(timezone.utc),1,1,0,'x',21,21,21)])
  s=d.select(dict(rincian='1110',baris='2',baris_per_page='20'),TODAY)
  with patch.object(d,'resolve',return_value={}):value=d.details(c,s,(a,))['1110']
  self.assertEqual(value.carry,120);self.assertFalse(value.has_next);self.assertEqual(c.calls[-1][1]['offset'],20)
 def test_truncated_or_gapped_page_is_rejected(self):
  j=uuid4();now=datetime.now(timezone.utc);s=d.select(dict(rincian='1110'),TODAY)
  for rows in [
   [('1110',j,TODAY,now,1,30,0,'x',1,30,2)],
   [('1110',j,TODAY,now,1,30,0,'x',1,30,2),('1110',j,TODAY,now,2,0,5,'x',3,25,2)]
  ]:
   with patch.object(d,'resolve',return_value={}):self.assertRaises(ValueError,d.details,Conn(details=rows),s,(account(lines=2),))
 def test_account_fanout_rejected_and_one_account_bound(self):
  s=d.select({},TODAY)
  self.assertRaises(ValueError,d.details,Conn(),s,(account(),account(code='1120')))
 def test_sql_period_order_rows_and_hide_zero_contract(self):
  self.assertIn('j.tanggal<=%(end)s',d.SUMMARY_SQL);self.assertIn('j.tanggal<%(start)s',d.SUMMARY_SQL)
  for name in ('a.awal','a.debit','a.kredit'):self.assertIn('COALESCE('+name+',0)<>0',d.SUMMARY_SQL)
  self.assertIn('j.tanggal,j.diposting_pada,j.id,b.urutan',d.DETAIL_SQL);self.assertIn('ROWS BETWEEN UNBOUNDED PRECEDING',d.DETAIL_SQL)
  self.assertNotIn('sum(b.debit::bigint)',d.DETAIL_SQL)
 def test_compact_headers_nojs_fallback_and_read_only_actions(self):
  s=d.select(dict(per_page='20'),TODAY);r=d.Report((account(name='<Kas>'),),1,90000,55000);body=v.result(s,uuid4(),r)
  self.assertIn('&lt;Kas&gt;',body);self.assertEqual(body.count('scope="col"'),3);self.assertIn('mode=expanded',body)
  self.assertIn('data-list-decoration',body);self.assertIn('data-list-key="halaman"',body);self.assertNotIn('method="post"',body)
 def test_expanded_lazily_loads_without_heavy_initial_detail(self):
  s=d.select(dict(mode='expanded'),TODAY);body=v.result(s,uuid4(),d.Report((account(),),1,90000,55000))
  self.assertIn('data-ledger-auto',body);self.assertIn('Buka mutasi akun',body);self.assertNotIn('data-ledger-journal=',body)
 def test_detail_eight_columns_balances_reference_and_empty_controls(self):
  s=d.select(dict(mode='expanded',rincian='1110'),TODAY);a=account(opening=135000,lines=0,debit=0,credit=0)
  body=v.detail(d.Detail(a,(),1,a.opening,20),s,uuid4());self.assertEqual(body.count('scope="col"'),8)
  self.assertIn('Saldo Awal',body);self.assertIn('Saldo Akhir',body);self.assertIn('Tidak ada mutasi',body);self.assertIn('name="baris_per_page"',body)
 def test_source_reference_escapes_and_carry_label(self):
  a=account();s=d.select(dict(mode='expanded',rincian='1110',baris='2'),TODAY);m=d.Movement('1110',uuid4(),TODAY,datetime.now(timezone.utc),1,100,0,'<desc>',51,500,100,dict(nomor='<BY>',referensi_sumber='<ref>',sumber=('Biaya','/biaya')))
  b=v.detail(d.Detail(a,(m,),2,100400,50),s,uuid4());self.assertIn('&lt;ref&gt;',b);self.assertIn('Saldo dibawa dari halaman sebelumnya',b);self.assertNotIn('<desc>',b)
if __name__=='__main__':unittest.main()
