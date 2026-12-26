"""New navigation/lifecycle cases on actual handlers/renderers, synthetic I/O only."""
import ast,contextlib,html,importlib,sys,types,unittest
from pathlib import Path
from uuid import UUID
from datetime import date
from fastapi.responses import RedirectResponse
ROOT=Path(__file__).resolve().parents[1]/'app'
pkg=types.ModuleType('lifecycle226_fixture');pkg.__path__=[str(ROOT)];sys.modules[pkg.__name__]=pkg
L=importlib.import_module(pkg.__name__+'.purchasing_lifecycle226')
DOC='11111111-1111-4111-8111-111111111111';ASSET='22222222-2222-4222-8222-222222222222'

def funcs(path,names,env):
 t=ast.parse(path.read_text());body=[]
 for n in t.body:
  if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))and n.name in names:n.decorator_list=[];body.append(n)
 body.insert(0,ast.ImportFrom(module='__future__',names=[ast.alias(name='annotations')],level=0));exec(compile(ast.fix_missing_locations(ast.Module(body=body,type_ignores=[])),str(path),'exec'),env);return env

def rendered(rec,writable=True):
 ui=types.SimpleNamespace(day=str,money=lambda value:'Rp '+str(value),mobile=types.SimpleNamespace(record_row=lambda cells,**kw:'<tr>'+''.join('<td>'+str(c)+'</td>'for c in cells)+'</tr>'))
 e=dict(lifecycle=L,domain=types.SimpleNamespace(DETAIL='/pembelian-aset/dokumen/',STAGES=(('tagihan','Tagihan'),)),documents=types.SimpleNamespace(STATES={'disetujui':'Disetujui'}),ui=ui,path=lambda record:'/pembelian-aset/dokumen/'+DOC,nav=lambda *a:'<nav></nav>',h=lambda value:html.escape(str(value)),goods=lambda record:'<p>Barang sumber</p>',link=lambda url,label,**kw:'<a href="'+html.escape(str(url))+'">'+html.escape(str(label))+'</a>',tax_ui=types.SimpleNamespace(STYLE=''))
 funcs(ROOT/'pembelian_aset65_ui.py',{'detail'},e);return e['detail'](rec,'penerimaan',writable=writable)

def record():return dict(id=DOC,nomor='PB-SYN',jenis='pembelian',status='disetujui',tanggal=date(2026,12,20),snapshot=dict(pemasok=dict(nama='Pemasok sintetis'),isian=dict(item=[])),receipt=dict(status='diterima',tanggal=date(2026,12,20),nomor_bukti='RC-SYN'),units=[('unit','item','1','','',dict(sumber=dict(nama='Mesin sintetis')),None,None)],balance=dict(akui_aktif=0,gross=0,dp=0,utang=0),events=[],pesanan=None)

class Lifecycle226(unittest.TestCase):
 def test_actual_direct_asset_save_uses_one_commercial_writer_and_opens_invoice_stage(self):
  writes=[];values=dict(jenis='pembelian',aksi='simpan',revisi='0',raw=dict(item='source fixture'))
  @contextlib.contextmanager
  def principal(*a,**kw):yield 'same-fixture-connection'
  class Invalid(ValueError):pass
  documents=types.SimpleNamespace(Invalid=Invalid,get=lambda *a:None,normalize_input=lambda raw:raw,store=lambda *a:writes.append(a))
  e=dict(lifecycle=L,active_session=lambda request:('actor','company'),authorize=lambda *a:None,form=types.SimpleNamespace(parse=lambda data:values,check_storage_size=lambda raw:None),documents=documents,web=types.SimpleNamespace(_principal=principal),verify=lambda conn:None,Depends=lambda fn:None,submitted_form=lambda:None,psycopg=types.SimpleNamespace(Error=type('DatabaseFailure',(Exception,),{})),redirected=lambda ident,stage:RedirectResponse('/pembelian-aset/dokumen/'+str(ident)+'?tab='+stage,303))
  funcs(ROOT/'pembelian_aset65_web.py',{'save_document'},e);response=e['save_document'](None,UUID(DOC),{})
  self.assertEqual(response.status_code,303);self.assertTrue(response.headers['location'].endswith('?tab=tagihan'));self.assertEqual(len(writes),1);self.assertEqual(writes[0][2]['jenis'],'pembelian');self.assertEqual(writes[0][-1],'buat');self.assertNotEqual(writes[0][2]['jenis'],'pesanan')
 def test_actual_receipt_view_offers_existing_recognition_without_a_payment_requirement(self):
  rec=record();body=rendered(rec);self.assertIn('/keuangan/akui',body);self.assertIn('Catat Tagihan &amp; Akui Aset',body);self.assertIn('belum lunas',body);self.assertNotIn('/keuangan/bayar',body);self.assertNotIn('Tambah Aset',body)
 def test_existing_register_is_linked_and_recognition_is_not_duplicated(self):
  rec=record();rec['balance']['akui_aktif']=1;row=list(rec['units'][0]);row[-2:]=[ASSET,'AST-SYN'];rec['units']=[tuple(row)];body=rendered(rec);self.assertIn('/aset-tetap/'+ASSET,body);self.assertNotIn('/keuangan/akui',body)
  rec=record();self.assertNotIn('/keuangan/akui',rendered(rec,writable=False));rec['receipt']['status']='dibatalkan';self.assertIsNone(L.asset_recognition_path(rec,writable=True))
if __name__=='__main__':unittest.main()
