"""Tax-save routing: unknown validation, canonical replay and rollback errors."""
import sys,unittest
from pathlib import Path
from unittest.mock import Mock
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parent)]
from app import biaya_berulang58_web as w
import test_biaya_berulang58_web as legacy
class TaxWrite(unittest.TestCase):
 setUp=legacy.CanonicalWriteAndReplay.setUp
 def tax_setup(self,known):
  self.raw['kontrak']=59
  self.raw['item'][0].update(mode_pajak='belum_termasuk',pajak_id='50000000-0000-0000-0000-000000000001',kredit_ppn='masukan')
  def rpc(q,args):
   if q.startswith('SELECT EXISTS'):
    self.trace.append('known-query');self.assertEqual(args,(self.company,self.key));return Mock(fetchone=Mock(return_value=(known,)))
   self.trace.append('rpc');return Mock(fetchone=Mock(return_value=(self.root,)))
  self.write.execute.side_effect=rpc
 def test_known_tax_replay_uses_writer_even_when_mutable_preview_would_fail(self):
  self.tax_setup(True)
  response=w.save_form(self.request,self.root,self.values,self.context)
  self.assertEqual(response.status_code,303);w.calculate.assert_not_called();w.read.state.assert_not_called()
  self.assertEqual(self.trace,['normalize','open-write','available','guard','known-query','rpc','commit-write'])
  self.assertEqual(self.write.execute.call_args.args[1][4].obj,self.raw)
 def test_new_tax_write_gets_real_validation_before_canonical_rpc(self):
  self.tax_setup(False)
  w.calculate.side_effect=lambda conn,values,**kwargs:(self.raw,'PREVIEW')
  response=w.save_form(self.request,self.root,self.values,self.context)
  self.assertEqual(response.status_code,303);w.calculate.assert_called_once_with(self.write,self.values,state=None)
  w.read.state.assert_called_once_with(self.write,self.root)
  self.assertIn('rpc',self.trace);self.assertIn('commit-write',self.trace)
 def test_invalid_new_tax_never_posts_and_preserves_form(self):
  self.tax_setup(False);w.calculate.side_effect=w.DokumenTidakValid('Item 1: pajak tidak berlaku.')
  before=self.copy(self.values)
  response=w.save_form(self.request,self.root,self.values,self.context)
  self.assertEqual(response.status_code,422);self.assertNotIn('rpc',self.trace);self.assertIn('rollback-write',self.trace)
  self.assertEqual(self.values,before);self.assertIn('Item 1',w.form.render_editor.call_args.kwargs['error'])
 def test_unknown_receipt_probe_result_never_reaches_writer(self):
  self.tax_setup(None)
  response=w.save_form(self.request,self.root,self.values,self.context)
  self.assertEqual(response.status_code,503);self.assertNotIn('rpc',self.trace);w.calculate.assert_not_called()
if __name__=='__main__':unittest.main()
