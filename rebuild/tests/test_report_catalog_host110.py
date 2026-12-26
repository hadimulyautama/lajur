"""Delta host checks through the actual ASGI app; identity is synthetic, not PG/RBAC proof."""
import contextlib,json,os,re,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from uuid import UUID
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app.main import app
from app import web,report_catalog_web as catalog,frontend_assets as assets,header_navigasi as header

ACTOR=UUID('10000000-0000-0000-0000-000000000001')
COMPANY=UUID('20000000-0000-0000-0000-000000000001')
OTHER=UUID('20000000-0000-0000-0000-000000000002')
SESSION=(ACTOR,COMPANY,'synthetic-session')

class Cursor:
 def __init__(self,row):self.row=row
 def fetchone(self):return self.row

class Host110(unittest.TestCase):
 def setUp(self):
  self.stack=contextlib.ExitStack();self.addCleanup(self.stack.close)
  self.stack.enter_context(patch.dict(os.environ,LAJUR_PUBLIC_HOST='catalog-fixture.up.railway.app',LAJUR_CSRF_SECRET='synthetic-fixture-only-32-characters',LAJUR_POSTING_ENABLED='1'))
  self.session=self.stack.enter_context(patch.object(web,'_session',return_value=SESSION))
  self.sql=[];self.active=True
  outer=self
  class Connection:
   def execute(self,sql,args):
    outer.sql.append((sql,args))
    if sql.startswith('SELECT c.nama,u.email'):return Cursor(('Perusahaan Sintetis','staf@example.invalid',1)if outer.active else None)
    if sql.startswith('SELECT count(*) FROM lajur.keanggotaan'):return Cursor((1,))
    raise AssertionError('Unexpected business/ledger query')
  @contextlib.contextmanager
  def identity():yield Connection()
  self.stack.enter_context(patch.object(web.db,'identitas',identity))
  self.stack.enter_context(patch.object(catalog,'reports',wraps=catalog.reports))
  self.client=TestClient(app,base_url='https://catalog-fixture.up.railway.app');self.addCleanup(self.client.close)
 def get(self,path='/laporan'):return self.client.get(path)
 def test_real_app_route_metadata_only_and_guarded_sidebar(self):
  r=self.get();self.assertEqual(r.status_code,200)
  self.assertIn('href="/laporan">Semua Laporan',r.text)
  self.assertIn('href="/laporan/neraca-saldo"',r.text)
  self.assertNotIn('href="/laporan/neraca"',r.text)
  self.assertNotIn('href="/laporan/arus-kas"',r.text)
  payload=json.loads(re.search(r'id="report-catalog-config" type="application/json">(.*?)</script>',r.text).group(1))
  self.assertEqual(payload['actor'],str(ACTOR));self.assertEqual(payload['company'],str(COMPANY))
  mounted={route.path for route in app.routes if 'GET'in getattr(route,'methods',())}
  self.assertTrue(all(item['href']in mounted for item in payload['reports']))
  self.assertEqual(len(self.sql),1);self.assertTrue(all('lajur.jurnal'not in q for q,_ in self.sql))
  self.assertEqual(r.headers['cache-control'],'no-store')
 def test_native_filter_empty_and_escaped_search(self):
  r=self.get('/laporan?kategori=Akuntansi&q=neraca');self.assertEqual(r.status_code,200)
  native=r.text.split('id="report-catalog">',1)[1].split('id="report-catalog-config"',1)[0]
  self.assertIn('href="/laporan/neraca-saldo"',native);self.assertNotIn('href="/laporan/laba-rugi"',native)
  r=self.get('/laporan?q=%3Cscript%3E');self.assertIn('Tidak ada laporan yang cocok',r.text);self.assertIn('&lt;script&gt;',r.text)
 def test_bad_filter_and_foreign_company_refuse_before_identity_query(self):
  for query,status in [('q=a&q=b',422),('kategori=invalid',422),('q=%00',422),('redirect=https://evil.invalid',422),('company='+str(OTHER),409)]:
   with self.subTest(query=query):
    self.sql.clear();r=self.get('/laporan?'+query);self.assertEqual(r.status_code,status);self.assertEqual(self.sql,[])
 def test_membership_and_session_change_fail_closed(self):
  self.active=False;self.assertEqual(self.get().status_code,403)
  self.active=True;self.session.side_effect=[SESSION,(ACTOR,OTHER,'changed')]
  r=self.get();self.assertEqual(r.status_code,409);self.assertNotIn('report-catalog-config',r.text)
 def test_no_session_and_disabled_feature_no_catalog(self):
  self.session.side_effect=HTTPException(401,'Sesi tidak tersedia.')
  self.assertEqual(self.get().status_code,401)
  with patch.object(web,'_posting_enabled',return_value=False):self.assertEqual(self.get().status_code,404)
 def test_purchase_returns_and_refunds_follow_their_own_feature(self):
  for gate in('1','0'):
   with self.subTest(gate=gate),patch.dict(os.environ,LAJUR_PURCHASING69_ENABLED=gate):
    page=self.get('/laporan?kategori=Pembelian').text if gate=='1'else self.get().text
    for path in('/pembelian/penyelesaian/retur','/pembelian/penyelesaian/refund'):self.assertEqual('<a href="'+path+'">'in page,gate=='1')
 def test_disabled_descriptors_excluded_even_when_route_mounted(self):
  from starlette.requests import Request
  request=Request({'type':'http','app':app,'headers':[]})
  with patch.object(catalog.persediaan_gate,'enabled',return_value=False):
   self.assertNotIn('kartu-stok',[x['id']for x in catalog.reports(request)])
 def test_catalog_entry_only_manifest_paths_no_escape_and_cleanup(self):
  with tempfile.TemporaryDirectory(prefix='lajur110-catalog-')as directory,patch.dict(os.environ,LAJUR_FRONTEND_DIST=directory):
   root=Path(directory);(root/'.vite').mkdir();(root/'assets').mkdir()
   entry='src/report-catalog/main.tsx'
   (root/'assets/catalog.js').write_text('/* synthetic */');(root/'assets/catalog.css').write_text('/* synthetic */')
   manifest={entry:dict(file='assets/catalog.js',css=['assets/catalog.css'])}
   def save():
    (root/'.vite/manifest.json').write_text(json.dumps(manifest));assets.artifact.cache_clear()
   save();self.assertIn('catalog.js',assets.report_catalog_markup());self.assertEqual(assets.asset('assets/catalog.js').media_type,'text/javascript')
   with self.assertRaises(HTTPException):assets.asset('../.env')
   manifest[entry]['file']='assets/../../outside.js';save();self.assertEqual(assets.report_catalog_markup(),'')
  assets.artifact.cache_clear();self.assertFalse(root.exists())
 def test_report_back_parent_and_exact_filter_allowlist(self):
  self.assertEqual(header.route('/laporan'),('/laporan',[('','Laporan')]))
  self.assertEqual(header.route('/laporan/neraca-saldo')[1][0],('/laporan','Laporan'))
  # Execute the actual safe-URL function without opening a browser or network.
  source=header.SCRIPT.split(' function safe(value)',1)[1].split('\n const key=',1)[0]
  prefix=header.SCRIPT.split(' const roots=',1)[1].split(' function safe(value)',1)[0]
  js="const location={origin:'https://catalog.invalid'};const main={dataset:{company:'"+str(COMPANY)+"'}};const roots="+prefix+" function safe(value)"+source+"\n"
  js+="const assert=(x)=>{if(!x)throw Error('Back scope mismatch')};assert(safe('/laporan?q=saldo&kategori=Akuntansi')==='/laporan?q=saldo&kategori=Akuntansi');for(const url of ['/laporan/unknown','https://evil.invalid/laporan','/laporan?kategori=invalid','/laporan?redirect=x','/laporan?company="+str(OTHER)+"'])assert(safe(url)===null);console.log('safe-url PASS');"
  node=os.environ.get('LAJUR_TEST_NODE')or shutil.which('node');self.assertIsNotNone(node,'A real Node executable is required');done=subprocess.run([node,'--input-type=module','-e',js],capture_output=True,text=True)
  self.assertEqual(done.returncode,0,done.stderr)

if __name__=='__main__':unittest.main()
