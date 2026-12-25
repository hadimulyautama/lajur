"""Exercise complete asset-request access order; no database or browser suite."""
import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import HTTPException
from app import frontend_assets as assets
class AssetCache(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(prefix='lajur-perf119-static-');self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name);(self.root/'.vite').mkdir();(self.root/'assets').mkdir()
  self.entries=('src/picker-entry.tsx','index.html','src/purchasing/main.tsx','src/lot-conversion/main.tsx','src/sales-returns/main.tsx','src/closing-preview/main.tsx','src/report-catalog/main.tsx','src/asset-adjustment/main.tsx','src/canonical-reports/main.tsx','src/settings/main.tsx','src/dashboard/main.tsx','src/purchasing-entry/main.tsx','src/expenses/main.tsx','src/sales-documents/main.tsx','src/purchase-payments/main.tsx','src/cash-bank/main.tsx','src/asset-register/main.tsx')
  rows={}
  for i,name in enumerate(self.entries):
   rows[name]={'file':'assets/entry'+str(i)+'.js','imports':[],'css':[]}
   (self.root/rows[name]['file']).write_text('/* synthetic public file */')
  self.manifest=self.root/'.vite/manifest.json';self.manifest.write_text(json.dumps(rows));self.reads=0
  original=Path.read_text
  def read(path,*a,**kw):
   if path==self.manifest:self.reads+=1
   return original(path,*a,**kw)
  self.patches=[patch.object(assets,'configured_root',return_value=self.root),patch.object(Path,'read_text',read)]
  for p in self.patches:p.start()
  self.addCleanup(patch.stopall);assets.artifact.cache_clear();self.addCleanup(assets.artifact.cache_clear)
 def test_complete_entry_sweep_and_default_alias_remain_warm(self):
  self.assertIsNotNone(assets.artifact())
  for i in range(3):
   result=assets.asset('assets/entry'+str(i)+'.js')
   self.assertEqual(result.status_code,200);self.assertIn('immutable',result.headers['cache-control'])
   self.assertTrue(str(result.path).startswith(str(self.root/'assets')))
  self.assertEqual(self.reads,len(self.entries)+1)
  self.assertGreaterEqual(assets.artifact.cache_info().hits,2*len(self.entries))
 def test_missing_or_traversal_filename_still_cannot_leave_public_manifest(self):
  for name in('../private.env','assets/missing.js'):
   with self.assertRaises(HTTPException)as result:assets.asset(name)
   self.assertEqual(result.exception.status_code,404)
if __name__=='__main__':unittest.main()
