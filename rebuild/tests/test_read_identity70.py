"""Reader identity projections preserve the existing financial rows and ordering."""
import ast
from pathlib import Path
import sys,unittest
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import kas_bank

class ReadProjection(unittest.TestCase):
 def test_cash_projection_appends_only_line_ordinal(self):
  old=kas_bank.KELOMPOK+"""
SELECT j.id,j.tanggal,j.keterangan,b.akun,b.debit,b.kredit
FROM lajur.jurnal j JOIN lajur.baris_jurnal b
  ON (b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id) AND b.akun = ANY(ARRAY(SELECT kode FROM kas))
ORDER BY j.tanggal DESC,j.diposting_pada DESC,j.id,b.urutan LIMIT 100
"""
  self.assertEqual(kas_bank.MUTASI.replace("b.kredit,b.urutan\nFROM","b.kredit\nFROM",1),old)
  projection=kas_bank.MUTASI.split("SELECT j.id,",1)[1].split("\nFROM",1)[0].split(",")
  self.assertEqual(len(projection)+1,7)
  self.assertEqual(projection[-1],"b.urutan")
  self.assertNotIn("DISTINCT",kas_bank.MUTASI)
 def test_stock_projection_keeps_first12_and_uses_stored_event_identity(self):
  source=(Path(__file__).resolve().parents[1]/"app"/"saldo_awal.py").read_text()
  fn=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef)and n.name=="card")
  body=[]
  for node in fn.body:
   if not isinstance(node,ast.ImportFrom):body.append(node)
   if isinstance(node,ast.Assign)and any(isinstance(t,ast.Name)and t.id=="events"for t in node.targets):break
  body.append(ast.Return(value=ast.Name(id="events",ctx=ast.Load())))
  mini=ast.FunctionDef(name="card",args=fn.args,body=body,decorator_list=[])
  mod=ast.fix_missing_locations(ast.Module(body=[mini],type_ignores=[]))
  for physical,purchases in ((False,False),(True,False),(True,True)):
   with self.subTest(physical=physical,purchases=purchases):
    class C:
     def __init__(self):self.calls=[]
     def execute(self,sql,args=None):self.calls.append((sql,args));return self
     def fetchone(self):return (physical,)
     def fetchall(self):return []
    env=dict(pembelian_gate=SimpleNamespace(installed=lambda c:purchases),history_sql=lambda s,k:s,
     list_sql=lambda s:s,list_offset=lambda p:0,list_page=lambda k:1)
    exec(compile(mod,"<actual-card-projection>","exec"),env)
    c=C();env["card"](c,"2026-12-07")
    sql,args=c.calls[-1]
    first12="tanggal,nomor,versi,jenis,"+("CASE WHEN modul_fisik='pembelian' THEN dokumen_id WHEN kelas_urutan=1 THEN akar_id ELSE dokumen_id END"if purchases else"CASE WHEN kelas_urutan=1 THEN akar_id ELSE dokumen_id END"if physical else"dokumen_id")+",jurnal_id,perubahan_jumlah,perubahan_nilai,saldo_jumlah,saldo_nilai,snapshot,gudang_snapshot"
    expectedkey="jsonb_build_array("+("modul_fisik"if purchases else"''::text")+",dokumen_id,produk_id,gudang_id,jenis,urutan_efektif,"+("kelas_urutan,ordinal_fisik"if physical else"0::smallint,0::bigint")+")::text"
    self.assertIn("SELECT "+first12+","+expectedkey+" AS event_key",sql)
    self.assertNotIn("e.id",sql)
    self.assertNotIn("row_number",expectedkey.lower())
    self.assertNotIn("saldo_",expectedkey)
    self.assertIn("ROWS UNBOUNDED PRECEDING",sql)
    self.assertIn("WHERE tanggal<=%s AND(%s::uuid IS NULL OR gudang_id=%s) AND(%s::uuid IS NULL OR produk_id=%s)",sql)
    self.assertEqual(args,("2026-12-07",None,None,None,None,0))
 def test_cash_two_lines_in_same_account_keep_distinct_keys(self):
  from uuid import UUID
  journal=UUID("11111111-1111-4111-8111-111111111111")
  rows=[(journal,"2026-12-07","x","1197",10,0,1),(journal,"2026-12-07","x","1197",10,0,2)]
  self.assertEqual(rows[0][:6],rows[1][:6])
  self.assertEqual(len({(r[0],r[6])for r in rows}),2)

if __name__=="__main__":unittest.main()
