"""Focused signed-context, one-form and composition contracts; DB QA is separate."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from html.parser import HTMLParser
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import produk_persediaan as p,produk_web,manufaktur_web
from test_produk import form,Form

class IntegratedProduct(unittest.TestCase):
 def setUp(self):
  self.settings=patch('app.web._settings',return_value=('fixture.up.railway.app',b'synthetic-only-context-key-123456789'));self.settings.start();self.addCleanup(self.settings.stop)
  self.active=(uuid4(),uuid4(),'synthetic-session-hash');self.ident=uuid4()
 def values(self,*,rev=0,pr=0,fr=None,key=None,kind='barang'):
  return dict(jenis=kind,profil_revisi=str(pr),profil_aset='1300' if kind=='barang' else '',profil_hpp='5100' if kind=='barang' else '',profil_aktif='1',profil_kontrak=p.token(self.active,self.ident,rev,pr,fr,key))
 def test_context_binds_company_actor_session_product_and_every_base_revision(self):
  v=self.values(rev=3,pr=7)
  self.assertEqual(p.validate(self.active,self.ident,3,v),(7,('1300','5100',True)))
  for active,ident,rev,change in ((self.active,uuid4(),3,{}),(self.active,self.ident,4,{}),((uuid4(),self.active[1],self.active[2]),self.ident,3,{}),((self.active[0],uuid4(),self.active[2]),self.ident,3,{}),((self.active[0],self.active[1],'other-session'),self.ident,3,{}),(self.active,self.ident,3,dict(profil_revisi='8'))):
   with self.subTest(change=change,rev=rev),self.assertRaises(p.Conflict):p.validate(active,ident,rev,dict(v,**change))
 def test_formula_context_binds_request_and_formula_revision(self):
  key=uuid4();v=self.values(rev=4,pr=6,fr=3,key=key)
  self.assertEqual(p.validate(self.active,self.ident,4,v,3,key)[0],6)
  for rev,key_ in ((4,key),(3,uuid4())):
   with self.assertRaises(p.Conflict):p.validate(self.active,self.ident,4,v,rev,key_)
 def test_missing_unsigned_tampered_token_cannot_enable_composite_save(self):
  for raw in ('','bad','AA.bb',self.values()['profil_kontrak'][:-1]+'x'):
   with self.subTest(raw=raw[:5]),self.assertRaises(p.Conflict):p.validate(self.active,self.ident,0,dict(self.values(),profil_kontrak=raw))
 def test_new_goods_profile_active_and_both_accounts_required(self):
  for change in (dict(profil_aset=''),dict(profil_hpp=''),dict(profil_hpp='bad account'),dict(profil_aktif='0')):
   with self.subTest(change=change),self.assertRaises(p.Invalid):p.validate(self.active,self.ident,0,dict(self.values(),**change))
 def test_service_has_context_without_stock_profile(self):
  v=self.values(kind='jasa');self.assertEqual(p.validate(self.active,self.ident,0,v),(0,None))
 def test_archived_existing_profile_remains_explicit(self):
  v=self.values(rev=2,pr=2);v['profil_aktif']='0';self.assertEqual(p.validate(self.active,self.ident,2,v)[1],('1300','5100',False))
 def test_scalar_duplicates_rejected_without_discarding_form(self):
  with self.assertRaises(p.Invalid):p.capture(Form(profil_aset=['1300','1400']),{})
 def test_context_inputs_are_outside_panel_and_survive_service_toggle(self):
  v=self.values();html=p.panel(v,dict(available=True,exists=False,accounts=[],locked=False))
  class Shape(HTMLParser):
   def __init__(self):super().__init__();self.depth=0;self.context=[];self.stock=[]
   def handle_starttag(self,tag,attrs):
    a=dict(attrs)
    if tag=='section':self.depth+=1
    if tag=='input' and a.get('name') in ('profil_revisi','profil_kontrak'):self.context.append((a['name'],self.depth))
    if tag=='input' and a.get('name') in ('profil_aset','profil_hpp'):self.stock.append((a['name'],self.depth))
   def handle_endtag(self,tag):
    if tag=='section':self.depth-=1
  s=Shape();s.feed(html);self.assertEqual(s.context,[('profil_revisi',0),('profil_kontrak',0)]);self.assertEqual(s.stock,[('profil_aset',1),('profil_hpp',1)])
 def test_common_form_has_one_save_and_escaped_readonly_mapping(self):
  v=self.values();html=produk_web.editor(self.active,'csrf',self.ident,3,v,inventory=dict(available=True,exists=True,locked=True,accounts=[('1300','Persediaan <test>','aset',True),('5100','Harga Pokok','beban',True)]))
  self.assertEqual(html.count('>Simpan produk</button>'),1);self.assertIn('Persediaan dan HPP',html);self.assertIn('&lt;test&gt;',html);self.assertIn('readonly aria-readonly="true"',html)
  self.assertNotIn('Simpan profil',html);self.assertIn('Mengisi acuan ini tidak membukukan transaksi',html)
 def test_replay_requires_immutable_target_profile_and_never_writes(self):
  class Conn:
   def execute(self,sql,args):self.sql=sql;return self
   def fetchone(self):return ('actor','time',dict(akun_persediaan='1300',akun_hpp='5100',aktif=True))
  c=Conn();p.check_replay(c,self.ident,0,('1300','5100',True));self.assertIn('audit_profil_persediaan',c.sql)
  with self.assertRaises(p.Conflict):p.check_replay(c,self.ident,0,('1400','5100',True))
  with self.assertRaises(p.Conflict):p.check_replay(c,self.ident,0,('1300','5100',True),master=('actor','different-time'))
 def test_missing_context_error_render_preserves_fields_and_mints_nothing(self):
  v=self.values();v.update(profil_kontrak='',profil_aset='typed-account',profil_revisi='23');original=dict(v)
  with patch.object(p.persediaan_gate,'installed',return_value=False):
   result=p.load(object(),self.active,self.ident,0,v,issue_context=False)
  self.assertFalse(result['available']);self.assertEqual(v,original)
 def test_service_context_issued_when_stock_schema_unavailable(self):
  v=dict(jenis='jasa')
  with patch.object(p.persediaan_gate,'installed',return_value=False):p.load(object(),self.active,self.ident,0,v)
  self.assertEqual(p.validate(self.active,self.ident,0,v),(0,None))
 def test_fresh_profile_cannot_accept_canonical_replay_shortcut(self):
  class Conn:
   def __init__(self):self.calls=[]
   def execute(self,q,args):self.calls.append(q);return self
   def fetchone(self):return (1,)
  c=Conn()
  with self.assertRaises(p.Conflict):p.save_profile(c,self.ident,0,('1300','5100',True))
  self.assertEqual(len(c.calls),1);self.assertNotIn('simpan_profil',c.calls[0])
 def test_autocommit_connection_is_rejected_before_any_writer(self):
  class Conn:autocommit=True
  with self.assertRaises(p.Invalid):p.ordinary(Conn(),self.active,self.ident,0,self.values(),lambda *a:self.fail('writer called'))
 def test_manufacturing_database_failure_handler_binds_exception(self):
  import ast,inspect
  t=ast.parse(inspect.getsource(manufaktur_web.save));handlers=[x for x in ast.walk(t) if isinstance(x,ast.ExceptHandler) and isinstance(x.type,ast.Tuple)]
  for h in handlers:
   if any(isinstance(x,ast.Name) and x.id=='exc' and isinstance(x.ctx,ast.Load) for b in h.body for x in ast.walk(b)):self.assertEqual(h.name,'exc')

if __name__=='__main__':unittest.main()
