"""Prepaid request integrity and commit outcomes; no database or timer."""
import copy,json,sys,unittest,os
from pathlib import Path
from uuid import UUID,uuid4
from datetime import date
from html.parser import HTMLParser
from contextlib import ExitStack,nullcontext
from unittest.mock import patch
from types import SimpleNamespace
import psycopg
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import biaya_dimuka as d,biaya_dimuka_web as r,biaya_dimuka_tampilan as v,header_navigasi as nav

def values():return dict(basis_pengakuan='[]',basis_penugasan='',csrf='x',company=str(uuid4()),permintaan=str(uuid4()),revisi='0',fingerprint='a'*64,tanggal='01-01-2026',mulai='31-01-2026',jumlah_bulan='12',nilai='12000000',akun_aset='1400',akun_beban='OPER',rekening_bayar='1198',referensi='Asuransi <b>baru</b>')
class Tags(HTMLParser):
 def __init__(self,html):super().__init__();self.tags=[];self.feed(html)
 def handle_starttag(self,t,a):self.tags.append((t,dict(a)))
class Forms(unittest.TestCase):
 def test_payment_precise_minor_and_anchored_schedule(self):
  x=values();p=d.payload(x);self.assertEqual(p['nilai'],1200000000);self.assertEqual(p['tanggal'],'2026-01-01');self.assertEqual(d.plan_from(p).recognition(2).day,date(2026,2,28))
  x['nilai']='100,01';x['jumlah_bulan']='3';self.assertEqual(d.payload(x)['nilai'],10001)
 def test_control_duplicate_unknown_and_amount_boundaries(self):
  x=values();self.assertEqual(d.form_values(FormData(x)),dict(x,aksi='simpan'))
  for extra in [('nilai','1'),('unknown','x')]:self.assertRaises(d.Invalid,d.form_values,FormData([*x.items(),extra]))
  for amount in('0','-1','1.001','NaN','1e5','1.000,00'):
   x['nilai']=amount;self.assertRaises((d.Invalid,ValueError),d.payload,x)
 def test_each_kind_exactly_one_named_transport_and_locked_anchor(self):
  x=values();before=dict(nomor='BDM-2026-1',nilai=1200000000,tanggal=date(2026,1,1))
  for kind in('buat','ubah','hapus'):
   for uncertain in(False,True):
    html=v.editor(uuid4(),x,kind=kind,before=before,uncertain=uncertain,state={'pernah_dicoba':True});tags=Tags(html).tags
    for field in d.FIELDS:
     named=[a for t,a in tags if a.get('name')==field and 'disabled'not in a]
     # A disabled fieldset makes its visible children unsuccessful in recovery.
     if uncertain and kind!='hapus':named=[a for a in named if a.get('type')=='hidden']
     self.assertEqual(len(named),1,(kind,uncertain,field))
    self.assertIn('&lt;b&gt;baru&lt;/b&gt;',html);self.assertNotIn('<b>baru</b>',html)
  tags=Tags(v.editor(uuid4(),x,kind='ubah',before=before,state={'pernah_dicoba':True})).tags
  self.assertIn('readonly',next(a for t,a in tags if a.get('name')=='mulai'));self.assertIn('readonly',next(a for t,a in tags if a.get('name')=='jumlah_bulan'))
 def test_recovery_has_exact_key_status_and_no_cancel_promise(self):
  x=values();html=v.editor(uuid4(),x,uncertain=True)
  form=html.split('</form>')[0];self.assertIn(x['permintaan'],form);self.assertIn('/status/'+x['permintaan'],form);self.assertNotIn('data-stock-cancel',form);self.assertIn('data-retry',form)
 def test_new_nav_root_and_server_list_pref(self):
  from app.list_paging import LIST_PATHS
  self.assertIn(d.BASE,LIST_PATHS);self.assertEqual(nav.route(d.BASE+'/baru')[0],d.BASE)
  self.assertIn(d.BASE,nav.SCRIPT)

class Cursor:
 def __init__(self,row):self.row=row
 def fetchone(self):return self.row
 def fetchall(self):return self.row
class PreviewConnection:
 def execute(self,q,p=()):
  if 'SELECT kode,nama FROM lajur.rekening'in q:return Cursor([(code,code+' sumber')for code in p[0]])
  if 'FROM unnest(%s::date[])'in q:return Cursor([(day,True)for day in p[0]])
  if 'periode_jurnal_manual35'in q:return Cursor((True,))
  if 'clock_timestamp'in q:return Cursor((date(2026,12,5),))
  raise AssertionError(q)
class Preview(unittest.TestCase):
 def ctx(self,source=None,state=None):
  stack=ExitStack();stack.enter_context(patch.object(d,'source',return_value=source));stack.enter_context(patch.object(d,'status',return_value=state));stack.enter_context(patch.object(r.web,'_settings',return_value=('test.up.railway.app',b'x'*32)))
  stack.enter_context(patch.object(d,'choices',side_effect=lambda c,t,k,*a,**kw:dict(items=[dict(value=kw.get('selected'),label=k+' '+kw.get('selected',''))],more=False)))
  return stack
 def test_fingerprint_binds_actor_company_request_kind_revision_and_fields(self):
  x=values();active=(uuid4(),UUID(x['company']),'csrf');root=uuid4()
  with self.ctx():
   base=r.preview_data(PreviewConnection(),active,root,'buat',x)
   self.assertEqual(len(base['snapshot']['rencana']),12);self.assertEqual(base['snapshot']['rencana'][-1]['sisa'],0)
   for field,value in [('referensi','changed'),('nilai','12000001'),('permintaan',str(uuid4())),('akun_beban','OTHER')]:
    y=dict(x,**{field:value});self.assertNotEqual(base['fingerprint'],r.preview_data(PreviewConnection(),active,root,'buat',y)['fingerprint'])
   self.assertNotEqual(base['fingerprint'],r.preview_data(PreviewConnection(),(uuid4(),active[1],active[2]),root,'buat',x)['fingerprint'])
 def test_failed_anchor_change_is_rejected_before_write(self):
  x=values();x['revisi']='1';before=dict(versi=1,aksi='buat',mulai=date(2026,1,31),jumlah_bulan=12,tanggal=date(2026,1,1),payload=d.payload(x),nilai=1200000000)
  state=dict(pernah_dicoba=True,jumlah_berhasil=0)
  with self.ctx(before,state):
   x['mulai']='01-02-2026';self.assertRaises(d.Invalid,r.preview_data,PreviewConnection(),(uuid4(),UUID(x['company']),'csrf'),uuid4(),'ubah',x)
 def test_successful_recognition_holds_both_financial_actions(self):
  x=values();x['revisi']='1';before=dict(versi=1,aksi='buat',mulai=date(2026,1,31),jumlah_bulan=12,tanggal=date(2026,1,1),payload=d.payload(x),nilai=1200000000)
  with self.ctx(before,dict(pernah_dicoba=True,jumlah_berhasil=1)):
   for kind in('ubah','hapus'):self.assertRaises(d.Invalid,r.preview_data,PreviewConnection(),(uuid4(),UUID(x['company']),'csrf'),uuid4(),kind,x)

class CorrectionPreview(unittest.TestCase):
 ctx=Preview.ctx
 def source_values(self):
  x=values();x['revisi']='1';p=d.payload(x)
  return x,dict(versi=1,aksi='buat',mulai=date(2026,1,31),jumlah_bulan=12,tanggal=date(2026,1,1),payload=p,nilai=p['nilai'],akun_aset='1400',akun_beban='OPER',rekening_bayar='1198')
 def test_delete_does_not_require_expense_eligibility(self):
  x,before=self.source_values()
  with self.ctx(before,dict(pernah_dicoba=False,jumlah_berhasil=0)),patch.object(d,'choices',side_effect=AssertionError('Hapus must not require expense eligibility')):
   out=r.preview_data(PreviewConnection(),(uuid4(),UUID(x['company']),'csrf'),uuid4(),'hapus',x)
  self.assertIn('1198',out['snapshot']['accounts']['kas']);self.assertIn('tidak ada refund',v.forecast_html(out['snapshot'],'hapus').lower())
 def test_changed_bank_and_value_has_original_and_net_effect(self):
  x,before=self.source_values();x['nilai']='10000000';x['rekening_bayar']='1199'
  with self.ctx(before,dict(pernah_dicoba=False,jumlah_berhasil=0)):
   out=r.preview_data(PreviewConnection(),(uuid4(),UUID(x['company']),'csrf'),uuid4(),'ubah',x)
  s=out['snapshot'];self.assertIn('1198',s['before']['accounts']['kas']);self.assertIn('1199',s['accounts']['kas']);self.assertEqual(s['perubahan_kas'],[dict(akun='1198',nilai=1200000000),dict(akun='1199',nilai=-1000000000)])
  html=v.forecast_html(s,'ubah');self.assertIn('Jadwal asal',html);self.assertIn('Pembayaran pengganti tercatat',html);self.assertIn('aset 1400',html)
  self.assertLess(html.index('1400 sumber'),html.index('1198 sumber'));self.assertIn("b.accounts.aset+' → '+b.accounts.kas",v.CLIENT)

class Outcome(unittest.TestCase):
 def run_save(self,connection,known=None,preview=None,store=None,action='simpan'):
  x=values();active=(uuid4(),UUID(x['company']),'csrf');root=uuid4();known=known(root,x)if known else None
  with ExitStack()as s:
   for obj,name,value in[(r,'session',active),(r.web,'_principal',connection),(r,'available',None),(r.web,'_csrf',None),(r.web,'_check_company',None),(d,'receipt',known),(d,'receipt_basis',[]),(d,'receipt_assignment',None),(r,'preview_data',preview or dict(fingerprint='a'*64,basis_pengakuan=[],basis_penugasan='')),(d,'source',None),(d,'status',None),(r,'options',{})]:s.enter_context(patch.object(obj,name,return_value=value))
   st=s.enter_context(patch.object(d,'store',side_effect=store))
   s.enter_context(patch.object(r,'response_page',side_effect=lambda title,body,active,**kw:SimpleNamespace(status_code=kw.get('status_code',200),body=body)))
   out=r.save(SimpleNamespace(),root,'buat',FormData([*x.items(),('aksi',action)]));return out,st.call_count
 def test_success_redirect_only_after_commit_context(self):
  class C:
   def __enter__(self):return object()
   def __exit__(self,*args):self.committed=True
  c=C();out,n=self.run_save(c);self.assertTrue(c.committed);self.assertEqual(out.status_code,303);self.assertEqual(n,1)
 def test_commit_failure_keeps_key_locked_and_not_success(self):
  class C:
   def __enter__(self):return object()
   def __exit__(self,*args):raise psycopg.OperationalError('commit receipt lost')
  out,n=self.run_save(C());self.assertEqual(n,1);self.assertEqual(out.status_code,503);self.assertIn('data-uncertain="1"',out.body);self.assertIn('data-retry',out.body)
 def test_replay_exact_receipt_redirect_without_second_writer(self):
  out,n=self.run_save(nullcontext(object()),known=lambda root,x:dict(akar_id=root,versi=1,aksi='buat',payload=d.payload(x)))
  self.assertEqual(out.status_code,303);self.assertEqual(n,0)
 def test_native_preview_retains_ringkasan_and_fingerprint_without_write(self):
  x=values()
  with Preview().ctx():snapshot=r.preview_data(PreviewConnection(),(uuid4(),UUID(x['company']),'csrf'),uuid4(),'buat',x)['snapshot']
  out,n=self.run_save(nullcontext(object()),preview=dict(fingerprint='c'*64,snapshot=snapshot,basis_pengakuan=[],basis_penugasan=''),action='pratinjau')
  self.assertEqual(n,0);self.assertEqual(out.status_code,200);self.assertIn('value="'+'c'*64+'"',out.body);self.assertIn('Kas keluar sekali',out.body)
 def test_changed_fingerprint_does_not_enter_writer(self):
  out,n=self.run_save(nullcontext(object()),preview=dict(fingerprint='b'*64,basis_pengakuan=[],basis_penugasan=''));self.assertEqual(n,0);self.assertEqual(out.status_code,422);self.assertIn('data-uncertain="0"',out.body)
if __name__=='__main__':unittest.main()
