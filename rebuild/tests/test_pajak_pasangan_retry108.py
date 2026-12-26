"""P2 route regression: uncertain acknowledgement must retain the exact command."""
import sys,unittest
from contextlib import nullcontext
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import Mock,patch
from uuid import uuid4
from starlette.datastructures import FormData
from starlette.requests import Request
from starlette.responses import HTMLResponse
import psycopg
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parent)]
from app import pajak_web,pajak_pasangan as pair,pajak_pasangan_tampilan as view
from test_pajak_pasangan import values
class Controls(HTMLParser):
 def __init__(self,text):
  super().__init__();self.fields=[];self.select=None;self.inputs=[];self.feed(text)
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='input':
   self.inputs.append(a)
   if a.get('name')and a.get('type')not in('submit','button')and(a.get('type')not in('checkbox','radio')or'checked'in a):self.fields.append((a['name'],a.get('value','')))
  if tag=='select':self.select=a.get('name')
  if tag=='option'and self.select and'selected'in a:self.fields.append((self.select,a.get('value','')))
 def handle_endtag(self,tag):
  if tag=='select':self.select=None
class UncertainPairSave(unittest.TestCase):
 def test_future_replacement_retry_is_same_command_without_reading_model(self):
  active=(uuid4(),uuid4(),'fixture');root=uuid4()
  data=FormData(values(revisi='1',mulai='2027-01-01',gantikan_terbuka='1'))
  before=pair.command(root,data)
  request=Request(dict(type='http',method='POST',path='/pajak/'+str(root)+'/pasangan',headers=[(b'cookie',b'lajur_csrf=synthetic')]))
  conn=Mock()
  with patch.object(pajak_web,'authorize',return_value=active),patch.object(pajak_web.web,'_principal',return_value=nullcontext(conn)),patch.object(pair,'ready',return_value=True),patch.object(pair,'save',side_effect=psycopg.OperationalError('synthetic unknown acknowledgement')),patch.object(pair,'family')as family,patch.object(pajak_web.web,'_page',side_effect=lambda title,body,session:HTMLResponse(body)):
   response=pajak_web.paired_save(request,root,data)
  self.assertEqual(response.status_code,503);family.assert_not_called()
  parsed=Controls(response.body.decode())
  confirmations=[x for x in parsed.inputs if x.get('name')=='gantikan_terbuka']
  self.assertEqual(len(confirmations),1);self.assertIn('checked',confirmations[0])
  self.assertEqual(pair.command(root,FormData(parsed.fields)),before)
 def test_unknown_model_never_creates_replacement_consent(self):
  active=(uuid4(),uuid4(),'fixture');raw=view.initial();raw.update(values());raw['id']=str(uuid4())
  rendered=Controls(view.form(active,'synthetic',raw,accounts=dict(beli=[],jual=[]),error='Unknown acknowledgement'))
  self.assertFalse(any(x.get('name')=='gantikan_terbuka'for x in rendered.inputs))
if __name__=='__main__':unittest.main()
