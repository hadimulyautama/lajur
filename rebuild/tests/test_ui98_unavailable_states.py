from contextlib import nullcontext
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from uuid import UUID
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import HTTPException
from app import biaya_dimuka_penanggung_web as owner,dokumen_biaya_cetak_tampilan as printing
class Tags(HTMLParser):
 def __init__(self,body):super().__init__();self.tags=[];self.feed(body)
 def handle_starttag(self,t,a):self.tags.append((t,dict(a)))
class OwnershipExit(TestCase):
 def load(self,error):
  with patch.object(owner,'session',return_value=(UUID(int=1),UUID(int=2),'fixture')),patch.object(owner.web,'_principal',return_value=nullcontext(object())),patch.object(owner,'available',side_effect=error),patch.object(owner.web,'_stream_page',side_effect=lambda title,s,request,loader,*args,**kw:loader):
   return owner.edit(SimpleNamespace(cookies={}),UUID(int=400))()
 def test_company_execution_has_useful_exit_and_no_owner_form(self):
  with patch.object(owner.prepaid,'source')as read:
   body=self.load(HTTPException(404,'Pengakuan berjalan sebagai Sistem perusahaan; pengalihan tidak diperlukan.'))
  self.assertIn('pengalihan tidak diperlukan',body);tags=Tags(body).tags
  self.assertIn(('a',dict(href='/biaya-dibayar-di-muka/'+str(UUID(int=400)))),tags)
  self.assertFalse(any(t=='form'for t,a in tags));read.assert_not_called()
 def test_metadata_failure_remains_a_failure(self):
  with self.assertRaises(HTTPException)as caught:self.load(HTTPException(503,'Metadata belum siap'))
  self.assertEqual(caught.exception.status_code,503)
class PrintHeading(TestCase):
 def test_pending_and_unavailable_each_have_one_primary_heading(self):
  ident=UUID(int=401)
  for body in(printing.scaffold(ident),printing.unavailable(ident,'Belum dibukukan')):
   with self.subTest(body=body[:40]):
    tags=Tags(body).tags;self.assertEqual(sum(t=='h1'for t,a in tags),1)
    self.assertTrue(any(t=='a'and a.get('href')=='/biaya/dokumen/'+str(ident)for t,a in tags))
