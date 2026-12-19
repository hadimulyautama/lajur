"""Settings document mount/guard delta; synthetic identity, no DB/network proof."""
import contextlib,os,sys,unittest
from pathlib import Path
from uuid import UUID
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app.main import app
from app import web,frontend_assets,header_navigasi
A=UUID(int=1);C=UUID(int=2);OTHER=UUID(int=3);SESSION=(A,C,"synthetic-settings")
class Settings145(unittest.TestCase):
 def setUp(self):
  self.stack=contextlib.ExitStack();self.addCleanup(self.stack.close)
  self.stack.enter_context(patch.dict(os.environ,{"LAJUR_PUBLIC_HOST":"settings-fixture.up.railway.app","LAJUR_CSRF_SECRET":"synthetic-settings145-secret-with-32-characters","LAJUR_POSTING_ENABLED":"1"}))
  self.session=self.stack.enter_context(patch.object(web,"_session",return_value=SESSION))
  self.stack.enter_context(patch.object(frontend_assets,"artifact",return_value=None))
  self.active=True;self.sql=[];outer=self
  class Read:
   def execute(self,sql,args):
    outer.sql.append((sql,args));assert sql.startswith("SELECT c.nama,u.email")
    return self
   def fetchone(self):return ("Perusahaan sintetis","qa@example.invalid",1) if outer.active else None
  self.stack.enter_context(patch.object(web.db,"identitas",return_value=contextlib.nullcontext(Read())))
  self.client=TestClient(app,base_url="https://settings-fixture.up.railway.app");self.addCleanup(self.client.close)
 def test_get_static_fallback_one_identity_read_and_session_recheck(self):
  r=self.client.get("/pengaturan");self.assertEqual(r.status_code,200)
  self.assertIn('id="settings-empty"',r.text);self.assertIn("Belum ada pengaturan yang tersedia.",r.text)
  self.assertIn('href="/pengaturan"',r.text);self.assertEqual(r.headers["cache-control"],"no-store")
  main=r.text.split('<main id="main-content"',1)[1].split("</main>",1)[0]
  self.assertNotIn("<form",main);self.assertNotIn("<input",main)
  self.assertEqual(len(self.sql),1);self.assertEqual(self.session.call_count,2)
 def test_missing_session_refuses_even_with_query(self):
  self.session.side_effect=HTTPException(401,"Silakan masuk.")
  for url in ("/pengaturan","/pengaturan?company="+str(OTHER)):
   r=self.client.get(url);self.assertEqual(r.status_code,401);self.assertNotIn("settings-empty",r.text)
  self.assertEqual(self.sql,[])
 def test_inactive_membership_refuses_document(self):
  self.active=False;r=self.client.get("/pengaturan")
  self.assertEqual(r.status_code,403);self.assertNotIn("settings-empty",r.text)
 def test_session_company_change_discards_rendered_document(self):
  sequence=iter((SESSION,(A,OTHER,"changed")))
  self.session.side_effect=lambda request:next(sequence,(A,OTHER,"changed"))
  r=self.client.get("/pengaturan");self.assertEqual(r.status_code,409);self.assertNotIn("settings-empty",r.text)
 def test_no_mutation_or_query_contract(self):
  r=self.client.post("/pengaturan",data={"value":"ignored"});self.assertEqual(r.status_code,405)
  r=self.client.get("/pengaturan?company="+str(OTHER));self.assertEqual(r.status_code,422)
 def test_exact_mounted_get_and_existing_header_root(self):
  paths=[r for r in app.routes if getattr(r,"path","")=="/pengaturan"]
  self.assertEqual(len(paths),1);self.assertEqual(paths[0].methods,{"GET"})
  self.assertEqual(header_navigasi.route("/pengaturan"),("/pengaturan",[("","Pengaturan")]))
if __name__=="__main__":unittest.main()
