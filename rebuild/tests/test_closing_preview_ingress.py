import json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI,HTTPException
from fastapi.testclient import TestClient
from app import closing_preview_web,frontend_assets,receiving_api
class ClosingIngress(unittest.TestCase):
 def test_default_off_has_no_preview(self):
  app=FastAPI();app.include_router(closing_preview_web.router)
  with patch.dict(os.environ,{'LAJUR_CLOSING_PREVIEW_ENABLED':'0'}):self.assertEqual(TestClient(app).get('/tutup-buku/pratinjau').status_code,404)
 def test_read_profile_never_becomes_writable(self):
  with patch.dict(os.environ,{'LAJUR_POSTING_ENABLED':'1'}):self.assertFalse(receiving_api.writable(receiving_api.CLOSING_PREVIEW))
 def test_no_close_or_reopen_post_route(self):
  app=FastAPI();app.include_router(closing_preview_web.router);c=TestClient(app)
  for path in ['/tutup-buku/pratinjau','/api/v1/accounting/closing-preview/snapshot','/api/v1/accounting/closing-preview/bootstrap']:
   self.assertEqual(c.post(path).status_code,405)
 def test_active_route_requires_session_before_assets(self):
  app=FastAPI();app.include_router(closing_preview_web.router)
  with patch.dict(os.environ,{'LAJUR_CLOSING_PREVIEW_ENABLED':'1'}),patch.object(closing_preview_web.web,'_session',side_effect=HTTPException(401,'Required')),patch.object(frontend_assets,'closing_preview_markup')as assets:
   self.assertEqual(TestClient(app).get('/tutup-buku/pratinjau').status_code,401);assets.assert_not_called()
 def test_new_entry_and_its_assets_are_registered(self):
  with tempfile.TemporaryDirectory(prefix='closing-assets-')as tmp:
   root=Path(tmp);(root/'.vite').mkdir();(root/'assets').mkdir();(root/'assets/closing.js').write_text('/* synthetic */');(root/'assets/closing.css').write_text('.closing-preview{}')
   (root/'.vite/manifest.json').write_text(json.dumps({'src/closing-preview/main.tsx':{'file':'assets/closing.js','css':['assets/closing.css']}}))
   frontend_assets.artifact.cache_clear()
   with patch.object(frontend_assets,'configured_root',return_value=root),patch.dict(os.environ,{'LAJUR_CLOSING_PREVIEW_ENABLED':'1'}):
    self.assertIn('assets/closing.js',frontend_assets.closing_preview_markup());app=FastAPI();app.include_router(frontend_assets.router);c=TestClient(app);self.assertEqual(c.get('/static/lajur/assets/closing.js').status_code,200);self.assertEqual(c.get('/static/lajur/assets/closing.css').status_code,200)
   frontend_assets.artifact.cache_clear()
if __name__=='__main__':unittest.main()
