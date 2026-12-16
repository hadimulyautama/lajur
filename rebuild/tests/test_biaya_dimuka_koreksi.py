"""Independent published accounting oracles for full correction, integer sen."""
import sys,unittest
from pathlib import Path
from datetime import date
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.biaya_dimuka import Plan,Invalid
from app.biaya_dimuka_koreksi import Accounts,Correction
ACCOUNTS=Accounts('ASSET','EXPENSE','CASH')
def plan(amount,months=12):return Plan(date(2026,1,1),date(2026,1,31),months,amount)
class Oracles(unittest.TestCase):
 def test_twelve_to_ten_million_one_three_and_twelve_recognitions(self):
  for n,expense,remaining in((1,83333333,916666667),(3,249999999,750000001),(12,1000000000,0)):
   c=Correction(plan(1200000000),ACCOUNTS,n,plan(1000000000),ACCOUNTS)
   self.assertEqual(c.after_recognized,expense);self.assertEqual(c.remaining,remaining);self.assertEqual(c.account_delta()['CASH'],200000000)
   self.assertEqual(c.next_date is None,n==12)
 def test_new_total_below_old_recognition_is_valid_after_full_restatement(self):
  c=Correction(plan(1200000000),ACCOUNTS,3,plan(200000000),ACCOUNTS)
  self.assertEqual(c.after_recognized,49999998);self.assertEqual(c.remaining,150000002)
 def test_every_old_account_zeroes_when_replaced(self):
  new=Accounts('NEW-ASSET','NEW-EXPENSE','NEW-CASH');c=Correction(plan(1200000000),ACCOUNTS,1,plan(1000000000),new);d=c.account_delta()
  self.assertEqual(d,{'ASSET':-1100000000,'EXPENSE':-100000000,'CASH':1200000000,'NEW-ASSET':916666667,'NEW-EXPENSE':83333333,'NEW-CASH':-1000000000})
 def test_delete_after_partial_and_full_has_no_replacement_or_next_date(self):
  for n in(1,3,12):
   c=Correction(plan(1200000000),ACCOUNTS,n,None,None);self.assertEqual(c.remaining,0);self.assertEqual(c.after_recognized,0);self.assertIsNone(c.next_date);self.assertEqual(sum(c.account_delta().values()),0)
 def test_repeated_correction_uses_latest_effective_version_only(self):
  c=Correction(plan(10001,3),ACCOUNTS,1,plan(10002,3),ACCOUNTS);c2=Correction(c.after,ACCOUNTS,1,plan(10000,3),ACCOUNTS)
  self.assertEqual(c2.after_recognized,3333);self.assertEqual(c2.remaining,6667);self.assertEqual(c2.account_delta()['CASH'],2)
  self.assertEqual([e.minor for e in c2.after.preview()],[3333,3333,3334])
 def test_anchor_duration_and_payment_date_cannot_shift(self):
  for altered in(Plan(date(2025,12,31),date(2026,1,31),12,1000000000),Plan(date(2026,1,1),date(2026,1,30),12,1000000000),plan(1000000000,10)):
   self.assertRaises(Invalid,Correction,plan(1200000000),ACCOUNTS,1,altered,ACCOUNTS)

import json
from uuid import uuid4
from contextlib import ExitStack,contextmanager
from unittest.mock import patch
from app import biaya_dimuka as domain,biaya_dimuka_web as routes,biaya_dimuka_tampilan as view
class Cursor:
 def __init__(self,rows):self.rows=rows
 def fetchone(self):return self.rows[0]
 def fetchall(self):return self.rows
class Connection:
 def __init__(self,who,closed=()):self.who=who;self.closed=set(closed)
 def execute(self,q,p=()):
  if 'session_user::name'in q:return Cursor([self.who])
  if 'FROM unnest(%s::date[])'in q:return Cursor([(day,day not in self.closed)for day in p[0]])
  if 'periode_jurnal_manual35'in q:return Cursor([(p[0]not in self.closed,)])
  if 'clock_timestamp'in q:return Cursor([(date(2026,12,5),)])
  if 'SELECT kode,nama FROM lajur.rekening'in q:return Cursor([(v,'Nama '+v)for v in p[0]])
  raise AssertionError(q)
class PreviewAcceptance(unittest.TestCase):
 def scenario(self,n=1):
  actor,company,root,version=uuid4(),uuid4(),uuid4(),uuid4()
  v=dict(csrf='x',company=str(company),permintaan=str(uuid4()),revisi='1',fingerprint='',basis_pengakuan='[]',tanggal='01-01-2026',mulai='31-01-2026',jumlah_bulan='12',nilai='10000000',akun_aset='ASSET',akun_beban='EXPENSE',rekening_bayar='CASH',referensi='Asuransi')
  old=dict(v,nilai='12000000');p=domain.payload(old)
  before=dict(p,id=version,akar_id=root,versi=1,aksi='buat',pengguna_id=actor,prinsipal='lajur_pilot_a',prinsipal_oid=16386,payload=p,tanggal=date(2026,1,1),mulai=date(2026,1,31),jumlah_bulan=12,nomor='BDM-2026-1')
  events=[dict(id=uuid4(),ordinal=i,tanggal=plan(1200000000).recognition(i).day,nilai=100000000,jurnal_id=uuid4())for i in range(1,n+1)]
  state=dict(pernah_dicoba=True,jumlah_berhasil=n,diakui=n*100000000,sisa=1200000000-n*100000000)
  return v,(actor,company,'csrf'),root,before,events,state
 @contextmanager
 def environment(self,before,events,state):
  with ExitStack()as st:
   st.enter_context(patch.object(routes.correction,'configured',return_value=True));st.enter_context(patch.object(domain,'source',return_value=before));st.enter_context(patch.object(domain,'status',return_value=state));st.enter_context(patch.object(domain,'current_success',return_value=events));st.enter_context(patch.object(routes.web,'_settings',return_value=('test.up.railway.app',b'x'*32)))
   st.enter_context(patch.object(domain,'choices',side_effect=lambda c,t,k,*a,**kw:dict(items=[dict(value=kw['selected'],label='Nama '+kw['selected'])],more=False)))
   yield
 def preview(self,scenario,kind='ubah',closed=(),wrong_actor=False):
  v,active,root,before,events,state=scenario;who=(uuid4()if wrong_actor else active[0],before['prinsipal'],before['prinsipal_oid'])
  with self.environment(before,events,state):return routes.preview_data(Connection(who,closed),active,root,kind,v)
 def test_actual_one_event_correction_and_future_plan_are_separate(self):
  x=self.scenario();out=self.preview(x);s=out['snapshot']
  self.assertEqual(s['before']['diakui'],100000000);self.assertEqual(s['diakui'],83333333);self.assertEqual(s['sisa'],916666667)
  self.assertEqual(len(s['pengakuan_diganti']),1);self.assertEqual(len(s['rencana']),11);self.assertEqual(s['rencana'][0]['ordinal'],2)
  self.assertEqual(out['basis_pengakuan'],[str(x[4][0]['id'])]);self.assertEqual(s['pengakuan_diganti'][0]['tanggal'],'2026-01-31')
  self.assertIn('Beban sudah diakui',view.forecast_html(s,'ubah'));self.assertIn('Rp833.333,33',view.forecast_html(s,'ubah'))
 def test_full_schedule_stays_completed(self):
  s=self.preview(self.scenario(12))['snapshot'];self.assertEqual(s['diakui'],1000000000);self.assertEqual(s['sisa'],0);self.assertEqual(s['rencana'],[]);self.assertEqual(s['jatuh_tempo'],0)
 def test_delete_reverses_actual_expense_and_payment_without_future_schedule(self):
  x=self.scenario(3);x[0]['nilai']='12000000';s=self.preview(x,'hapus')['snapshot'];self.assertEqual(s['diakui'],0);self.assertEqual(s['sisa'],0);self.assertEqual(s['rencana'],[])
  changes={e['akun']:e['nilai']for e in s['perubahan_akun']};self.assertEqual(changes,dict(ASSET=-900000000,EXPENSE=-300000000,CASH=1200000000))
 def test_fingerprint_binds_actual_recognition_identity_and_ordinal_set(self):
  x=self.scenario();first=self.preview(x);x[4][0]['id']=uuid4();second=self.preview(x);self.assertNotEqual(first['fingerprint'],second['fingerprint'])
  x[4].append(dict(id=uuid4(),ordinal=2,tanggal=date(2026,2,28),nilai=100000000,jurnal_id=uuid4()));third=self.preview(x);self.assertNotEqual(second['fingerprint'],third['fingerprint']);self.assertEqual(len(third['basis_pengakuan']),2)
 def test_actor_is_not_implicitly_reassigned(self):self.assertRaises(domain.Invalid,self.preview,self.scenario(),wrong_actor=True)
 def test_only_posted_periods_are_required_open(self):
  self.assertRaises(domain.Invalid,self.preview,self.scenario(),closed=[date(2026,1,31)])
  self.assertEqual(self.preview(self.scenario(),closed=[date(2026,2,28)])['snapshot']['diakui'],83333333)
 def test_payment_date_locks_after_failed_attempt_even_without_success(self):
  x=self.scenario(0);x[0]['tanggal']='02-01-2026';self.assertRaises(domain.Invalid,self.preview,x)
 def test_old_unstarted_document_can_still_change_calendar(self):
  x=self.scenario(0);x[5]['pernah_dicoba']=False;x[0]['mulai']='30-01-2026';x[0]['jumlah_bulan']='10';self.assertEqual(self.preview(x)['snapshot']['jumlah_bulan'],10)
 def test_basis_parser_rejects_duplicate_or_unbounded_arrays(self):
  key=str(uuid4())
  for raw in('{}','null','[null]',json.dumps([key,key]),json.dumps([str(uuid4())for _ in range(121)])):
   self.assertRaises(domain.Invalid,domain.basis,{'basis_pengakuan':raw})
 def test_attempted_editor_locks_all_three_calendar_controls_and_carries_basis_once(self):
  from html.parser import HTMLParser
  class Tags(HTMLParser):
   def __init__(self,html):super().__init__();self.tags=[];self.feed(html)
   def handle_starttag(self,t,a):self.tags.append((t,dict(a)))
  x=self.scenario();html=view.editor(x[2],x[0],kind='ubah',before=x[3],state=x[5]);tags=Tags(html).tags
  for name in('tanggal','mulai','jumlah_bulan'):self.assertIn('readonly',next(a for t,a in tags if a.get('name')==name))
  self.assertEqual(len([a for t,a in tags if a.get('name')=='basis_pengakuan']),1)
 def test_worker_race_restores_only_locked_calendar_preserving_other_edits(self):
  x=self.scenario(0);v,active,root,before,events,state=x
  v.update(tanggal='02-01-2026',mulai='15-02-2026',jumlah_bulan='8',nilai='9000000',referensi='Perbaikan saya',rekening_bayar='BANK-BARU')
  original={k:v[k]for k in('permintaan','basis_pengakuan','nilai','referensi','rekening_bayar','akun_aset','akun_beban','revisi')}
  self.assertTrue(routes.restore_locked_calendar(v,before,state))
  self.assertEqual((v['tanggal'],v['mulai'],v['jumlah_bulan']),('2026-01-01','2026-01-31','12'))
  self.assertEqual({k:v[k]for k in original},original)
 def test_worker_next_recognition_is_not_labelled_as_replacement(self):
  x=self.scenario();row=dict(x[3],versi=2,jurnal_bayar=uuid4(),pembalik_id=uuid4());current=row['id'];old=uuid4()
  state=dict(x[5],status='aktif',berikutnya='2026-03-31',jumlah_berhasil=2,diakui=200000000,sisa=1000000000,otorisasi_aktif=True)
  def event(version,ordinal,mirror=None):return dict(versi_id=version,ordinal=ordinal,tanggal=plan(1200000000).recognition(ordinal).day,nilai=100000000,jenis='berhasil',alasan='',jurnal_id=uuid4(),pembalik_jurnal=mirror,jumlah_pengganti=1)
  html=view.detail(row,state,[event(current,2),event(current,1),event(old,1,uuid4())],[],runner_enabled=True)
  self.assertEqual(html.count('Pengganti aktif'),1);self.assertEqual(html.count('Jurnal pengganti'),1)
  self.assertIn('Asal — dibalik',html);self.assertIn('tidak dihitung lagi',html)
 def test_native_preview_race_discards_forecast_when_calendar_is_restored(self):
  from contextlib import nullcontext
  from types import SimpleNamespace
  from starlette.datastructures import FormData
  x=self.scenario(0);v,active,root,before,events,state=x
  state['pernah_dicoba']=False;v.update(mulai='15-02-2026',jumlah_bulan='8')
  preview=self.preview(x);state['pernah_dicoba']=True
  with ExitStack()as st:
   for obj,name,value in[(routes,'session',active),(routes.web,'_principal',nullcontext(object())),(routes,'available',None),(routes.web,'_csrf',None),(routes.web,'_check_company',None),(domain,'receipt',None),(routes,'preview_data',preview),(domain,'source',before),(domain,'status',state),(routes,'options',{})]:st.enter_context(patch.object(obj,name,return_value=value))
   st.enter_context(patch.object(routes,'response_page',side_effect=lambda title,body,active,**kw:SimpleNamespace(body=body,status_code=kw.get('status_code',200))))
   writer=st.enter_context(patch.object(domain,'store',side_effect=AssertionError('Preview cannot write')))
   out=routes.save(SimpleNamespace(),root,'ubah',FormData([*v.items(),('aksi','pratinjau')]))
  self.assertEqual(out.status_code,200);self.assertEqual(writer.call_count,0)
  form=out.body.split('</form>')[0];self.assertIn('name="fingerprint" value=""',form);self.assertNotIn('Pembayaran pengganti tercatat:',form)
  self.assertIn('31-01-2026',form);self.assertIn('Kalender dikembalikan',form);self.assertIn('value="10000000"',form)
 def failed_json_preview(self,x):
  from contextlib import nullcontext
  from types import SimpleNamespace
  v,active,root,before,events,state=x
  with ExitStack()as st:
   for obj,name,value in[(routes,'session',active),(routes,'parse',v),(routes.web,'_principal',nullcontext(object())),(routes,'available',None),(domain,'source',before),(domain,'status',state)]:st.enter_context(patch.object(obj,name,return_value=value))
   st.enter_context(patch.object(routes,'preview_data',side_effect=domain.Invalid('Kalender terkunci.')))
   st.enter_context(patch.object(routes,'checked_json',side_effect=lambda request,active,data,status=200:(status,data)))
   writer=st.enter_context(patch.object(domain,'store',side_effect=AssertionError('JSON preview cannot write')))
   out=routes.preview(SimpleNamespace(),root,'ubah',v)
   self.assertEqual(writer.call_count,0)
   return out
 def test_json_calendar_race_returns_only_authoritative_calendar_preserving_form(self):
  x=self.scenario(0);v=x[0];v.update(tanggal='02-01-2026',mulai='15-02-2026',jumlah_bulan='8',nilai='9000000',referensi='Tetap',rekening_bayar='BANK-BARU')
  original=dict(v);status,result=self.failed_json_preview(x)
  self.assertEqual(status,422);self.assertEqual(v,original)
  self.assertEqual(result['locked_calendar'],dict(tanggal='2026-01-01',mulai='2026-01-31',jumlah_bulan='12'))
  self.assertNotIn('fingerprint',result);self.assertIn('Hitung dampak lagi',result['error'])
 def test_json_calendar_error_does_not_refresh_changed_version_or_unattempted(self):
  for changed in('version','unattempted'):
   x=self.scenario(0)
   if changed=='version':x[3]['versi']=2
   else:x[5]['pernah_dicoba']=False
   status,result=self.failed_json_preview(x);self.assertEqual(status,422);self.assertNotIn('locked_calendar',result)
class BatchPeriodsAcceptance(unittest.TestCase):
 def hold(self,closed=(),duplicate=False):
  periods=[];old_plan=plan(1200000000,120)
  events=[dict(tanggal=old_plan.recognition(i).day)for i in range(1,121)]
  if duplicate:events.append(events[0])
  class C:
   def execute(self,q,p=()):
    periods.append(p[0])
    return Cursor([(d,d not in closed)for d in p[0]])
  row=dict(aksi='buat',id=uuid4(),tanggal=old_plan.payment_date)
  state=dict(jumlah_berhasil=120,pelaksana='sistem')
  with patch.object(routes.correction,'configured',return_value=True),patch.object(domain,'current_success',return_value=events):
   result=routes.hold(C(),row,state)
  return result,periods,old_plan
 def test_long_completed_plan_has_one_period_read_and_same_first_error(self):
  result,queries,p=self.hold(closed={date(2026,3,31),date(2026,4,30)})
  self.assertEqual(len(queries),1);self.assertEqual(len(queries[0]),121)
  self.assertEqual(result,'Tidak dapat diubah atau dihapus: pengakuan 31-03-2026 berada pada periode terkunci atau belum tersedia.')
 def test_payment_error_stays_first_and_duplicate_dates_are_not_reread(self):
  result,queries,p=self.hold(closed={date(2026,1,1),date(2026,1,31)},duplicate=True)
  self.assertEqual(len(queries),1);self.assertEqual(len(queries[0]),121)
  self.assertIn('pembayaran 01-01-2026',result)
 def test_open_long_plan_retains_no_hold(self):
  result,queries,p=self.hold()
  self.assertEqual(result,'');self.assertEqual(len(queries),1)
if __name__=='__main__':unittest.main()
