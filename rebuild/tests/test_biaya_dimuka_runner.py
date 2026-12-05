"""The two schedule adapters retain separate authority and share one stop budget."""
import asyncio,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import biaya_dimuka_runner as prepaid,jurnal_berulang_runner as recurring
class Lifecycle(unittest.IsolatedAsyncioTestCase):
 async def test_both_stop_signals_are_set_before_either_task_is_awaited(self):
  from app import main
  a,b=asyncio.Event(),asyncio.Event();finished=[]
  async def work(name,own,other):
   await own.wait();self.assertTrue(other.is_set());finished.append(name)
  t1=asyncio.create_task(work('recurring',a,b));t2=asyncio.create_task(work('prepaid',b,a))
  with patch.object(main.app.state,'recurring_stop',a,create=True),patch.object(main.app.state,'prepaid_stop',b,create=True),patch.object(main.app.state,'recurring_task',t1,create=True),patch.object(main.app.state,'prepaid_task',t2,create=True):
   await main.stop_schedules()
  self.assertCountEqual(finished,['recurring','prepaid']);self.assertTrue(t1.done()and t2.done())
 async def test_absent_runner_has_no_shutdown_wait(self):
  from app import main
  with patch.object(main.app.state,'recurring_task',None,create=True),patch.object(main.app.state,'prepaid_task',None,create=True):await main.stop_schedules()
 def test_domains_have_distinct_due_and_run_contracts(self):
  a,b=prepaid.spec(),recurring.spec();self.assertNotEqual(a.registry_query,b.registry_query);self.assertNotEqual(a.due_query,b.due_query);self.assertNotEqual(a.run_query,b.run_query)
 def test_prepaid_requires_feature_runner_and_posting(self):
  names=['LAJUR_BIAYA_DIMUKA_ENABLED','LAJUR_BIAYA_DIMUKA_RUNNER_ENABLED','LAJUR_POSTING_ENABLED'];base=dict.fromkeys(names,'1')
  with patch.dict(os.environ,base):self.assertTrue(prepaid.enabled())
  for name in names:
   with patch.dict(os.environ,dict(base,**{name:'0'})):self.assertFalse(prepaid.enabled())
if __name__=='__main__':unittest.main()
