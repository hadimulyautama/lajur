"""Asset transport never changes business state; fallback remains server rendered."""
import json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import frontend_assets as assets
from fastapi import HTTPException

class FrontendAssets(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);(self.root/'.vite').mkdir();(self.root/'assets').mkdir()
  self.env=patch.dict(os.environ,LAJUR_FRONTEND_DIST=str(self.root),LAJUR_SEARCHSELECT_ENABLED='1');self.env.start();assets.artifact.cache_clear()
 def tearDown(self):
  self.env.stop();assets.artifact.cache_clear();self.tmp.cleanup()
 def write(self,manifest):
  (self.root/'.vite'/'manifest.json').write_text(json.dumps(manifest));assets.artifact.cache_clear()
 def ready(self):
  for name in ('picker-ab.js','shared-cd.js','picker-ef.css'):(self.root/'assets'/name).write_text('/* synthetic */')
  self.write({'src/picker-entry.tsx':dict(file='assets/picker-ab.js',css=['assets/picker-ef.css'],imports=['_shared']), '_shared':dict(file='assets/shared-cd.js')})
 def test_disabled_or_missing_artifact_keeps_native_forms(self):
  self.assertEqual(assets.markup(),'');self.ready()
  with patch.dict(os.environ,LAJUR_SEARCHSELECT_ENABLED='0'):self.assertEqual(assets.markup(),'')
 def test_entry_css_and_shared_import_are_whitelisted(self):
  self.ready();html=assets.markup();self.assertIn('type="module"',html);self.assertIn('/static/lajur/assets/picker-ab.js',html);self.assertIn('/static/lajur/assets/picker-ef.css',html)
  response=assets.asset('assets/shared-cd.js');self.assertEqual(response.headers['cache-control'],'public,max-age=31536000,immutable');self.assertEqual(response.headers['x-content-type-options'],'nosniff')
 def test_unlisted_source_and_path_traversal_are_never_served(self):
  self.ready()
  for path in ('../.env','.vite/manifest.json','assets/unknown.js','/etc/passwd'):
   with self.subTest(path=path),self.assertRaises(HTTPException)as error:assets.asset(path)
   self.assertEqual(error.exception.status_code,404)
 def test_escaping_manifest_never_generates_a_script(self):
  self.write({'src/picker-entry.tsx':dict(file='assets/../../outside.js')});self.assertEqual(assets.markup(),'')
 def test_incomplete_shared_import_never_enhances_half_a_form(self):
  (self.root/'assets'/'picker-ab.js').write_text('/* synthetic */')
  self.write({'src/picker-entry.tsx':dict(file='assets/picker-ab.js',imports=['missing'])})
  self.assertEqual(assets.markup(),'')


 def test_receiving_has_its_own_complete_entry_and_static_allowlist(self):
  self.ready()
  (self.root/'assets'/'receiving-new.js').write_text('/* synthetic */')
  manifest=json.loads((self.root/'.vite/manifest.json').read_text())
  manifest['index.html']=dict(file='assets/receiving-new.js',imports=['_shared'])
  self.write(manifest)
  with patch.dict(os.environ,LAJUR_RECEIVING_ENABLED='0'):self.assertEqual(assets.receiving_markup(),'')
  with patch.dict(os.environ,LAJUR_RECEIVING_ENABLED='1'):
   html=assets.receiving_markup();self.assertIn('receiving-new.js',html);self.assertNotIn('picker-ab.js',html)
   self.assertEqual(assets.asset('assets/receiving-new.js').media_type,'text/javascript')
  self.assertIsNone(assets.artifact('unlisted-entry'))

 def test_purchasing_entry_and_shared_imports_have_separate_feature_gate(self):
  self.ready();(self.root/'assets'/'purchasing-new.js').write_text('/* synthetic */')
  manifest=json.loads((self.root/'.vite'/'manifest.json').read_text());manifest['src/purchasing/main.tsx']=dict(file='assets/purchasing-new.js',imports=['_shared'],css=['assets/picker-ef.css']);self.write(manifest)
  with patch.dict(os.environ,LAJUR_PURCHASING69_ENABLED='0'):self.assertEqual(assets.purchasing_markup(),'')
  with patch.dict(os.environ,LAJUR_PURCHASING69_ENABLED='1',LAJUR_RECEIVING_ENABLED='0'):
   html=assets.purchasing_markup();self.assertIn('purchasing-new.js',html);self.assertIn('picker-ef.css',html);self.assertNotIn('picker-ab.js',html)
   self.assertEqual(assets.asset('assets/purchasing-new.js').media_type,'text/javascript')
