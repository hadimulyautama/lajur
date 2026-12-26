"""The final bank response guard stays fresh, read-only and fail-closed."""
import sys,unittest
from pathlib import Path
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
from fastapi import HTTPException
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import rekonsiliasi_bank_web as page
class Boundary(unittest.TestCase):
 def test_final_check_opens_new_read_snapshot_before_fresh_session_check(self):
  s=(uuid4(),uuid4(),'csrf');events=[]
  @contextmanager
  def principal(active,*,read_snapshot=False):
   self.assertEqual(active,s);self.assertTrue(read_snapshot)
   events.append('new_read_snapshot');yield object();events.append('closed')
  def session(request):events.append('fresh_session');return s
  with patch.object(page,'principal',side_effect=principal),patch.object(page.web,'_session',side_effect=session):
   page.response_context(SimpleNamespace(),s)
  self.assertEqual(events,['new_read_snapshot','closed','fresh_session'])
 def test_changed_company_or_actor_still_rejects_response(self):
  s=(uuid4(),uuid4(),'csrf')
  @contextmanager
  def principal(active,*,read_snapshot=False):
   self.assertTrue(read_snapshot);yield object()
  for other in((uuid4(),s[1],'csrf'),(s[0],uuid4(),'csrf')):
   with patch.object(page,'principal',side_effect=principal),patch.object(page.web,'_session',return_value=other):
    with self.assertRaises(HTTPException)as error:page.response_context(SimpleNamespace(),s)
    self.assertEqual(error.exception.status_code,409)
 def test_revoked_database_principal_is_not_hidden_by_session(self):
  s=(uuid4(),uuid4(),'csrf')
  with patch.object(page,'principal',side_effect=HTTPException(403,'Akses dicabut')),patch.object(page.web,'_session')as session:
   with self.assertRaises(HTTPException)as error:page.response_context(SimpleNamespace(),s)
   self.assertEqual(error.exception.status_code,403);session.assert_not_called()
if __name__=='__main__':unittest.main()
