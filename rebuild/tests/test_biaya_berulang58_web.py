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



class CanonicalWriteAndReplay(unittest.TestCase):
 def setUp(self):
  from contextlib import contextmanager
  from types import SimpleNamespace
  from uuid import UUID
  from copy import deepcopy
  self.copy=deepcopy;self.request=Mock();self.root=UUID('10000000-0000-0000-0000-000000000001')
  self.actor=UUID('20000000-0000-0000-0000-000000000001');self.company=UUID('30000000-0000-0000-0000-000000000001');self.key=UUID('40000000-0000-0000-0000-000000000001')
  self.session=(self.actor,self.company,'hash');self.revision=2;self.trace=[];self.write=Mock();self.read=Mock()
  self.values=w.initial();self.values.update(mulai='2027-01-31',referensi='Sewa')
  self.values['items'][0].update(penerima=str(self.actor),uraian='Sewa kantor',akun_beban='6101',jumlah='100.50',tempo_hari='30')
  self.context=dict(aksi='simpan_jadwal',q='');self.raw=w.form.normalize(self.values)
  self.source=dict(payload=self.copy(self.raw),versi=2,nomor='BB-2027-1')
  @contextmanager
  def principal(session,*,read_snapshot=False):
   self.assertEqual(session,self.session);self.trace.append('open-read'if read_snapshot else'open-write')
   try:yield self.read if read_snapshot else self.write
   except BaseException:
    self.trace.append('rollback-read'if read_snapshot else'rollback-write');raise
   else:self.trace.append('close-read'if read_snapshot else'commit-write')
  def normalize(values):self.trace.append('normalize');return self.raw
  def guard(conn,company,key):
   self.assertIs(conn,self.write);self.assertEqual((company,key),(self.company,self.key));self.trace.append('guard')
  def rpc(query,params):self.trace.append('rpc');return Mock(fetchone=Mock(return_value=(self.root,)))
  self.write.execute.side_effect=rpc
  self.patches=[patch.object(w,'identity',side_effect=lambda *a:(self.session,self.revision,self.key,self.company)),patch.object(w.web,'_principal',side_effect=principal),patch.object(w,'available',side_effect=lambda conn:self.trace.append('available')),patch.object(w.form,'normalize',side_effect=normalize),patch.object(w,'calculate',side_effect=AssertionError('Save must not calculate or recheck mutable preview')),patch.object(w,'guard_recurring',side_effect=guard),patch.object(w.base,'_choices',return_value={}),patch.object(w.read,'source',return_value=None),patch.object(w.read,'state',return_value=None),patch.object(w.read,'source_version',return_value=self.source),patch.object(w,'fresh'),patch.object(w.form,'render_editor',return_value='FORM'),patch.object(w.web,'_page',side_effect=lambda *a:SimpleNamespace(status_code=200,headers={}))]
  for item in self.patches:item.start();self.addCleanup(item.stop)
 def test_save_normalizes_guards_and_calls_only_canonical_rpc_before_commit(self):
  result=w.save_form(self.request,self.root,self.values,self.context)
  self.assertEqual(result.status_code,303);self.assertEqual(result.headers['location'],w.BASE+'/'+str(self.root))
  self.assertEqual(self.trace,['normalize','open-write','available','guard','rpc','commit-write'])
  query,args=self.write.execute.call_args.args
  self.assertEqual(query,'SELECT lajur.simpan_biaya_berulang58(%s,%s,%s,%s,%s)')
  self.assertEqual(args[:4],(self.root,2,self.key,'ubah'));self.assertEqual(args[4].obj,self.raw)
  w.calculate.assert_not_called();w.read.source.assert_not_called();w.read.state.assert_not_called()
 def test_new_save_uses_create_and_known_retries_still_reach_writer_same_payload(self):
  self.revision=0
  for attempt in range(2):self.assertEqual(w.save_form(self.request,self.root,self.values,self.context).status_code,303)
  self.assertEqual(self.write.execute.call_count,2)
  for call in self.write.execute.call_args_list:
   args=call.args[1];self.assertEqual(args[:4],(self.root,0,self.key,'buat'));self.assertEqual(args[4].obj,self.raw)
  w.calculate.assert_not_called();w.read.source.assert_not_called()
 def test_status_uses_exact_basis_payload_not_latest_template(self):
  data=dict(csrf='token',company=str(self.company),request_key=str(self.key),revisi='2')
  result=w.status_save(self.request,self.root,'jeda',data)
  self.assertEqual(result.status_code,303)
  w.read.source_version.assert_called_once_with(self.read,self.root,2);w.read.source.assert_not_called()
  w.calculate.assert_not_called();w.form.normalize.assert_not_called()
  query,args=self.write.execute.call_args.args
  self.assertEqual(args[:4],(self.root,2,self.key,'jeda'));self.assertEqual(args[4].obj,self.source['payload'])
  self.assertEqual(self.trace,['open-read','available','close-read','open-write','available','guard','rpc','commit-write'])
 def test_known_status_retry_reuses_old_basis_even_after_later_template_change(self):
  data=dict(csrf='token',company=str(self.company),request_key=str(self.key),revisi='2')
  latest=self.copy(self.source);latest['payload']['referensi']='Later template';latest['versi']=9
  w.read.source.return_value=latest
  for attempt in range(2):self.assertEqual(w.status_save(self.request,self.root,'hapus',data).status_code,303)
  self.assertEqual(w.read.source_version.call_count,2);w.read.source.assert_not_called()
  self.assertEqual(self.write.execute.call_count,2)
  for call in self.write.execute.call_args_list:
   args=call.args[1];self.assertEqual(args[:4],(self.root,2,self.key,'hapus'));self.assertEqual(args[4].obj,self.source['payload']);self.assertNotEqual(args[4].obj,latest['payload'])
 def test_missing_status_basis_has_no_latest_fallback_or_write(self):
  w.read.source_version.return_value=None
  with self.assertRaises(w.HTTPException)as error:w.status_save(self.request,self.root,'jeda',dict(csrf='token',company=str(self.company),request_key=str(self.key),revisi='2'))
  self.assertEqual(error.exception.status_code,404);self.write.execute.assert_not_called();w.guard_recurring.assert_not_called();w.read.source.assert_not_called()
 def test_save_family_conflict_409_and_unavailable_503_never_reach_rpc(self):
  for error,code in((w.RequestFamilyConflict('Other family'),409),(w.RequestFamilyUnavailable('Metadata unavailable'),503)):
   with self.subTest(code=code):
    self.trace.clear();self.write.execute.reset_mock();w.guard_recurring.side_effect=error
    response=w.save_form(self.request,self.root,self.values,self.context)
    self.assertEqual(response.status_code,code);self.write.execute.assert_not_called();w.calculate.assert_not_called()
    self.assertIn('rollback-write',self.trace);self.assertNotIn('commit-write',self.trace)
    self.assertIn('Tidak ada perubahan disimpan.',w.form.render_editor.call_args.kwargs['error'])
 def test_status_family_conflict_409_and_unavailable_503_never_reach_rpc(self):
  for error,code in((w.RequestFamilyConflict('Other family'),409),(w.RequestFamilyUnavailable('Metadata unavailable'),503)):
   with self.subTest(code=code):
    self.trace.clear();self.write.execute.reset_mock();w.guard_recurring.side_effect=error
    with self.assertRaises(w.HTTPException)as raised:w.status_save(self.request,self.root,'aktifkan',dict(csrf='token',company=str(self.company),request_key=str(self.key),revisi='2'))
    self.assertEqual(raised.exception.status_code,code);self.write.execute.assert_not_called()
    self.assertIn('rollback-write',self.trace);self.assertNotIn('commit-write',self.trace)
    self.assertIn('Tidak ada perubahan disimpan.',raised.exception.detail)

if __name__=='__main__':unittest.main()
