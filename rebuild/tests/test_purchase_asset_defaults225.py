"""Actual form/API/resolver delta on explicit synthetic dependencies; NOT native SQL."""
import ast,contextlib,html,importlib,json,sys,types,unittest
from pathlib import Path
from uuid import UUID
from fastapi.responses import JSONResponse,HTMLResponse,RedirectResponse
from fastapi import HTTPException
from starlette.datastructures import FormData
ROOT=Path(__file__).resolve().parents[1]/'app'
pkg=types.ModuleType('purchase225_fixture');pkg.__path__=[str(ROOT)];sys.modules[pkg.__name__]=pkg
D=importlib.import_module(pkg.__name__+'.purchase_defaults224');F=importlib.import_module(pkg.__name__+'.purchase_form_defaults225')
A='11111111-1111-4111-8111-111111111111';ACTOR='22222222-2222-4222-8222-222222222222';DOC='33333333-3333-4333-8333-333333333333';EVENT='44444444-4444-4444-8444-444444444444';KEY='55555555-5555-4555-8555-555555555555'
class DatabaseFailure(Exception):
 def __init__(self,state):self.sqlstate=state;super().__init__('private synthetic database details')
class Row:
 def __init__(self,v):self.v=v
 def fetchone(self):return self.v
class Connection:
 autocommit=False
 def __init__(self):self.queries=[];self.events=[];self.failure=None
 @contextlib.contextmanager
 def transaction(self):
  self.events.append('savepoint')
  try:yield self
  except BaseException:self.events.append('rollback-savepoint');raise
 def execute(self,sql,args=None):
  self.queries.append((sql,args))
  if sql=='SELECT lajur.akun_pembelian_default77()':
   self.events.append('default')
   if self.failure:raise DatabaseFailure(self.failure)
   return Row((dict(company_id=A,revision=2,advance_account='1131',payable_account='2100'),))
  if sql.startswith('SELECT s,encode'):
   self.events.append('canonical-preview');return Row((dict(jumlah=200000,tanggal='2026-12-20',debit='1131',kredit='1110'),'a'*64))
  if sql.startswith('SELECT lajur.simpan_keuangan_pembelian65('):self.events.append('existing-writer');return Row((EVENT,))
  raise AssertionError('Unexpected synthetic query '+sql)
def funcs(path,names,env):
 t=ast.parse(path.read_text());body=[]
 for n in t.body:
  if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))and n.name in names:n.decorator_list=[];body.append(n)
 body.insert(0,ast.ImportFrom(module='__future__',names=[ast.alias(name='annotations')],level=0))
 exec(compile(ast.fix_missing_locations(ast.Module(body=body,type_ignores=[])),str(path),'exec'),env);return env

def make():
 c=Connection();log=[];known=[];values=dict(company=A,csrf='fixture',permintaan=KEY,event=EVENT,asal='',fingerprint='',tanggal='20/12/2026',jumlah='2000',akun_dp='1131',akun_kas='1110',bukti='fixture',items=[])
 payload=dict(tanggal='2026-12-20',jumlah='200000',akun_dp='1131',akun_kas='1110',bukti='fixture')
 @contextlib.contextmanager
 def principal(active,**kw):log.append(('principal',kw));yield c
 def receipt(*args):
  log.append('replay')
  return known.pop(0)if known else None
 denv=dict(account_defaults=F,default_errors=D,check_tax_gate=lambda *a:None,UUID=UUID,Jsonb=lambda x:x,known_fingerprint=receipt)
 funcs(ROOT/'pembelian_aset65.py',{'preview','store','resolve_fingerprint'},denv)
 domain=types.SimpleNamespace(**{n:denv[n]for n in('preview','store','resolve_fingerprint')},FINANCE_FIELDS={'akui':('tanggal','tanggal_tagihan','nomor_tagihan','penerimaan','akun_utang','akun_dp','bukti'),'dp':('tanggal','jumlah','akun_dp','akun_kas','bukti'),'bayar':('tanggal','jumlah','akun_kas','bukti')},CONTROL=('csrf','company','permintaan','event','asal','fingerprint'))
 domain.accounts=lambda conn:dict(dp=[dict(value='1131',label='1131 · DP pemasok')],utang=[dict(value='2100',label='2100 · Utang')],kas=[dict(value='1110',label='1110 · Bank')],aset=[])
 domain.tax_ready=lambda conn:False;domain.finance_envelope=lambda data,action:dict(values);domain.finance_data=lambda data,action:dict(payload)
 record=dict(id=DOC,nomor='PB-fixture',snapshot=dict(isian=dict(item=[])))
 class Invalid(ValueError):pass
 documents=types.SimpleNamespace(Invalid=Invalid)
 def hidden(k,v):return '<input type="hidden" name="'+html.escape(k)+'" value="'+html.escape(str(v))+'">'
 def select(k,label,choices,value):return '<label>'+label+'<select name="'+k+'"></select></label>'
 ui=types.SimpleNamespace(LOOKUP_SCRIPT='',form_open=lambda url,uncertain:'<form action="'+url+'" data-uncertain="'+('1'if uncertain else'0')+'">',day=str,money=str,recovery=lambda *a:'')
 renv=dict(link=lambda url,label,**kw:'<a href="'+html.escape(url)+'">'+html.escape(label)+'</a>',path=lambda r:'/pembelian-aset/dokumen/'+DOC,nav=lambda *a:'<nav></nav>',h=lambda v:html.escape(str(v)),hidden=hidden,field=lambda k,label,value,**kw:'<input name="'+k+'">',select=select,date_field=lambda *a,**kw:'<input>',ui=ui,tax_ui=types.SimpleNamespace(STYLE=''),DATE_STYLE='',DATE_SCRIPT='',FINANCE_SCRIPT='',domain=domain)
 funcs(ROOT/'pembelian_aset65_ui.py',{'finance_form','cancel'},renv);view=types.SimpleNamespace(STYLE='',finance_form=renv['finance_form'])
 web=types.SimpleNamespace(_principal=principal,_page=lambda title,body,active:HTMLResponse(body))
 e=dict(web=web,domain=domain,view=view,ui=ui,gate=types.SimpleNamespace(writable=lambda:True),account_defaults=F,default_errors=D,documents=documents,JurnalTidakValid=type('JurnalTidakValid',(ValueError,),{}),UUID=UUID,JSONResponse=JSONResponse,HTTPException=HTTPException,Depends=lambda fn:None,submitted_form=lambda:None,psycopg=types.SimpleNamespace(Error=DatabaseFailure,OperationalError=type('OperationalError',(DatabaseFailure,),{})),active_session=lambda req:(ACTOR,A),authorize=lambda *a:log.append('authorize'),verify=lambda *a:log.append('verify'),read_record=lambda *a:record,financial_values=lambda *a:dict(values),redirected=lambda *a:RedirectResponse('/pembelian-aset/dokumen/'+DOC+'?tab=tagihan',303))
 funcs(ROOT/'pembelian_aset65_web.py',{'response','finance_options','finance_form','financial_form','save_finance','preview_finance'},e)
 return types.SimpleNamespace(c=c,log=log,known=known,values=values,payload=payload,e=e,domain=domain,record=record)

class AssetDefaults225(unittest.TestCase):
 def setUp(self):
  self.previous=sys.modules.get('psycopg');sys.modules['psycopg']=types.SimpleNamespace(Error=DatabaseFailure)
 def tearDown(self):
  if self.previous is None:sys.modules.pop('psycopg',None)
  else:sys.modules['psycopg']=self.previous
 def test_actual_get_fills_dp_and_removes_manual_selector(self):
  x=make();x.values['akun_dp']='';r=x.e['financial_form'](None,UUID(DOC),'dp')
  self.assertEqual(r.status_code,200);body=r.body.decode();self.assertIn('name="akun_dp" value="1131"',body);self.assertNotIn('<select name="akun_dp"',body);self.assertIn('<select name="akun_kas"',body);self.assertIn('1131 · DP pemasok',body);self.assertNotIn('existing-writer',x.c.events)
 def test_recognition_get_projects_dp_and_payable_as_readonly(self):
  x=make();x.values['akun_dp']='';r=x.e['financial_form'](None,UUID(DOC),'akui');self.assertEqual(r.status_code,200);body=r.body.decode();self.assertIn('name="akun_dp" value="1131"',body);self.assertIn('name="akun_utang" value="2100"',body);self.assertNotIn('<select name="akun_dp"',body);self.assertNotIn('<select name="akun_utang"',body);self.assertNotIn('existing-writer',x.c.events)
 def test_actual_get_missing_default_is_clear_and_save_is_disabled(self):
  x=make();x.c.failure='55000';r=x.e['financial_form'](None,UUID(DOC),'dp');self.assertEqual(r.status_code,503);body=r.body.decode();self.assertIn('belum ditetapkan',body);self.assertIn('data-default-blocked="1"',body);self.assertIn('value="simpan" disabled',body);self.assertIn('rollback-savepoint',x.c.events)
 def test_actual_preview_checks_replay_before_defaults_then_calls_only_preview(self):
  x=make();r=x.e['preview_finance'](None,UUID(DOC),'dp',{});self.assertEqual(r.status_code,200);self.assertEqual(x.log[0],'authorize');self.assertIn('replay',x.log);self.assertEqual(x.c.events.count('canonical-preview'),1);self.assertNotIn('existing-writer',x.c.events)
 def test_actual_preview_known_receipt_never_reads_changed_default(self):
  x=make();x.known.append('a'*64);x.c.failure='55000';r=x.e['preview_finance'](None,UUID(DOC),'dp',{});self.assertEqual(r.status_code,409);self.assertIn('sudah tercatat',r.body.decode());self.assertEqual(x.c.queries,[])
 def test_actual_preview_rejects_tampered_dp_without_writing(self):
  x=make();x.payload['akun_dp']='1201';r=x.e['preview_finance'](None,UUID(DOC),'dp',{});self.assertEqual(r.status_code,409);self.assertEqual(json.loads(r.body)['code'],'PURCHASE_DEFAULTS_CHANGED');self.assertNotIn('canonical-preview',x.c.events);self.assertNotIn('existing-writer',x.c.events)
 def test_receipt_that_arrives_during_default_failure_is_recovered(self):
  x=make();x.known.extend([None,'a'*64]);x.c.failure='55000';r=x.e['preview_finance'](None,UUID(DOC),'dp',{});self.assertEqual(r.status_code,409);self.assertIn('sudah tercatat',r.body.decode());self.assertEqual(x.log.count('replay'),2);self.assertNotIn('existing-writer',x.c.events)
 def test_actual_save_known_receipt_delegates_once_with_original_payload(self):
  x=make();x.known.append('a'*64);x.c.failure='55000';r=x.e['save_finance'](None,UUID(DOC),'dp',FormData());self.assertEqual(r.status_code,303);self.assertEqual(x.c.events,['existing-writer']);self.assertEqual(len(x.c.queries),1);args=x.c.queries[0][1];self.assertEqual(args[2],UUID(KEY));self.assertEqual(args[4],x.payload)
 def test_payment_and_allocation_do_not_resolve_dp_defaults(self):
  x=make();x.c.failure='55000'
  for action in('bayar','alokasi','balik'):
   self.assertIs(F.asset_options(x.c,action,x.values,{}).__class__,dict);self.assertIs(F.validate_asset_preview(x.c,A,action,x.payload),x.payload)
  self.assertEqual(x.c.queries,[])
if __name__=='__main__':unittest.main()
