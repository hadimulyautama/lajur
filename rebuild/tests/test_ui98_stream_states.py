"""Presentation-only stream contract; no database, user or business writes."""
import asyncio,sys,unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fastapi.responses import HTMLResponse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import web
class StreamStates(unittest.TestCase):
 def render(self,scaffold,*,fail=False):
  active=('actor','company','synthetic');request=SimpleNamespace(url=SimpleNamespace(path='/fixture',query='q=contoh&per_page=20&page=2'));called=[]
  def load():
   called.append(True)
   if fail:raise RuntimeError('Synthetic read failure, never shown')
   return '<section id="loaded">Data siap</section>'
  async def collect(response):
   first=await anext(response.body_iterator);self.assertEqual(called,[])
   rest=[chunk async for chunk in response.body_iterator]
   return first,''.join(rest)
  shell='<main><h1>Fixture</h1>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>'
  with patch.object(web,'_page',return_value=HTMLResponse(shell)),patch.object(web,'_session',return_value=active),patch.object(web,'_principal',return_value=nullcontext()):
   first,rest=asyncio.run(collect(web._stream_page('Fixture',active,request,load,scaffold,fixed='<nav>Tujuan tetap</nav>')))
  return first,rest
 def test_plain_progress_is_not_a_visible_framework(self):
  first,rest=self.render('<p role="status">Memuat dokumen…</p>')
  self.assertNotIn('<p role="status">Memuat dokumen',first)
  self.assertIn('role="status"',first) # clipped accessibility status is retained
  self.assertIn('<div id="page-scaffold"></div>',first)
  self.assertIn('Data siap',rest)
 def test_progress_only_panels_do_not_add_visible_loading_blocks(self):
  panels=['<section class="panel">Memuat ringkasan tindakan…</section>',
   '<section class="panel"><p>Memuat rincian transfer…</p></section>',
   '<section class="panel"><h2>Faktur Barang</h2><p>Memuat rincian…</p></section>',
   '<section class="panel" aria-busy="true"><h2>Faktur Barang</h2><p role="status">Memuat daftar…</p></section>']
  for panel in panels:
   with self.subTest(panel=panel):
    first,rest=self.render(panel)
    self.assertNotIn(panel,first);self.assertIn('<div id="page-scaffold"></div>',first)
    self.assertIn('role="status"',first);self.assertIn('Data siap',rest)
 def test_panel_with_real_disabled_controls_is_not_plain_progress(self):
  panel='<section class="panel"><h2>Ubah</h2><p>Memuat transaksi…</p><fieldset disabled><button>Simpan</button></fieldset></section>'
  first,rest=self.render(panel)
  self.assertIn(panel,first);self.assertIn('Data siap',rest)
 def test_real_form_framework_is_retained_until_read_finishes(self):
  form='<section class="panel"><label>Nama<input disabled></label></section>'
  first,rest=self.render(form)
  self.assertIn(form,first);self.assertNotIn('Data siap',first)
  self.assertIn('#loading-state,#page-scaffold{display:none}',rest)
 def test_failed_read_removes_old_framework_and_keeps_retry_context(self):
  first,rest=self.render('<fieldset disabled><input aria-label="Nama"></fieldset>',fail=True)
  self.assertIn('<nav>Tujuan tetap</nav>',first)
  self.assertIn('#loading-state,#page-scaffold{display:none}',rest)
  self.assertIn('role="alert"',rest)
  self.assertIn('/fixture?q=contoh&amp;per_page=20&amp;page=2',rest)
  self.assertNotIn('Synthetic read failure',rest)
  self.assertNotIn('Data siap',rest)
 def test_nested_controls_are_never_removed_as_plain_progress(self):
  form='<p role="status">Memuat <input aria-label="Pilihan" disabled></p>'
  first,_=self.render(form)
  self.assertIn(form,first)
if __name__=='__main__':unittest.main()
