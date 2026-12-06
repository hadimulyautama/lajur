import sys,unittest
from pathlib import Path
from datetime import date
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import biaya_berulang58_web as w
class CalendarAndTransport(unittest.TestCase):
 def test_original_anniversary_and_inclusive_end(self):
  raw=dict(mulai='2027-01-31',interval_bulan=1,selesai='2027-03-31')
  self.assertEqual(w.dates(raw),[date(2027,1,31),date(2027,2,28),date(2027,3,31)])
  raw['mulai']='2028-01-31';raw['selesai']=None
  self.assertEqual(w.dates(raw)[1],date(2028,2,29))
 def test_pending_ordinal_not_worker_date(self):
  self.assertEqual(w.dates(dict(mulai='2027-01-31',interval_bulan=1,selesai=None),2)[0],date(2027,2,28))
 def test_row_copy_preserves_tempo_not_amount_or_description(self):
  original=w.initial();original['items'][0].update(tempo_hari='10',jumlah='111000',uraian='Sewa',tag=['Operasional'])
  copied,focus=w.rows_action(original,'salin:1');self.assertEqual(focus,2)
  self.assertEqual(copied['items'][1]['tempo_hari'],'10');self.assertEqual(copied['items'][1]['jumlah'],'');self.assertEqual(copied['items'][1]['uraian'],'')
  copied['items'][1]['tag'].append('Baru');self.assertEqual(original['items'][0]['tag'],['Operasional'])
 def test_single_item_cannot_be_removed(self):
  with self.assertRaises(w.DokumenTidakValid):w.rows_action(w.initial(),'hapus:1')
 def test_calendar_overflow_explicit(self):
  with self.assertRaises(w.DokumenTidakValid):w.dates(dict(mulai='9999-12-31',interval_bulan=1,selesai=None))
 def test_real_expense_preview_accepts_schedule_projection(self):
  from uuid import UUID
  from app import dokumen_biaya_preview as ordinary
  receiver='8b417f04-373f-400b-9abf-bba522e75d6a'
  class Cursor:
   def __init__(self,rows):self.rows=rows
   def fetchall(self):return self.rows
   def fetchone(self):return self.rows[0]
  class Connection:
   def execute(self,q,p=None):
    if 'SELECT id,nama,tipe' in q:return Cursor([(UUID(receiver),'Penerima contoh',['pemasok'],'2100')])
    if 'SELECT r.kode,r.nama,r.kategori' in q:return Cursor([('5600','Beban','beban','debit',False),('2100','Utang','liabilitas','kredit',False)])
    if 'SELECT v.id,p.kode' in q:return Cursor([])
    if 'periode_jurnal_manual35' in q:return Cursor([(True,)])
    raise AssertionError('Unexpected query')
  values=w.initial();values.update(mulai='2027-01-31')
  values['items'][0].update(penerima=receiver,uraian='Sewa kantor',akun_beban='5600',jumlah='111000',tempo_hari='10')
  with patch.object(w.biaya_terutang,'hari_ini',return_value=date(2026,12,7)),patch.object(ordinary,'hitung',wraps=ordinary.hitung)as calculate:
   raw,html=w.calculate(Connection(),values)
  sent=calculate.call_args.args[1]
  self.assertNotIn('tempo_hari',sent['items'][0]);self.assertEqual(sent['items'][0]['jatuh_tempo'],'2027-02-10')
  self.assertEqual(raw['item'][0]['tempo_hari'],10);self.assertIn('111.000',html);self.assertIn('28-02-2027',html)
 def test_wrong_origin_context_rejected_before_sql(self):
  request=Mock();session=('user','a')
  with patch.object(w,'active',return_value=session),patch.object(w.base,'_identity',return_value=(('user','b'),0,'key','b')):
   with self.assertRaises(w.HTTPException)as exc:w.identity(request,{})
  self.assertEqual(exc.exception.status_code,409)
if __name__=='__main__':unittest.main()
