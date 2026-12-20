"""Composer boundary tests with explicit synthetic definitions, not native proof."""
import copy,hashlib,importlib.util,unittest
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'qa/purchasing224/compose_default_guard.py'
spec=importlib.util.spec_from_file_location('composer224',p);c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)

def metadata():
 functions={}
 for signature,(anchor,insert,replay)in c.SPECS.items():
  definition='CREATE OR REPLACE FUNCTION '+signature.split('(')[0]+'()\nRETURNS void AS $$\nBEGIN\n -- synthetic replay: '+replay+'\n PERFORM 1 '+c.ACCOUNT_LOCK+'\n'+anchor+'\nEND $$'
  functions[signature]=dict(definition=definition,sha256=hashlib.sha256(definition.encode()).hexdigest(),owner='lajur_pilot_owner',acl=[['synthetic','EXECUTE']],attributes=dict(volatility='v',security_definer=True))
 capture=dict(base_sha=c.BASE,functions=functions)
 pins=copy.deepcopy(capture)
 for value in pins['functions'].values():del value['definition']
 return capture,pins

class Composition224(unittest.TestCase):
 def test_only_guard_is_inserted_after_replay_without_activating_any_sql(self):
  capture,pins=metadata();result=c.compose(capture,pins)
  self.assertFalse(result['release_ready']);self.assertEqual(len(result['functions']),3)
  for signature,(anchor,insert,replay)in c.SPECS.items():
   original=capture['functions'][signature]['definition']
   changed=original.replace(anchor,insert+anchor)
   self.assertIn(changed,result['sql']);self.assertEqual(changed.replace(insert,'',1),original)
   self.assertLess(changed.index(replay),changed.index(insert))
 def test_other_function_cannot_use_a_valid_body_pin(self):
  capture,pins=metadata();first=next(iter(c.SPECS))
  capture['functions'][first]['definition']=capture['functions'][first]['definition'].replace(first.split('(')[0],'lajur.unrelated_function')
  h=hashlib.sha256(capture['functions'][first]['definition'].encode()).hexdigest()
  capture['functions'][first]['sha256']=h;pins['functions'][first]['sha256']=h
  with self.assertRaises(c.CompositionError):c.compose(capture,pins)
 def test_stale_source_or_semantic_pin_is_rejected(self):
  capture,pins=metadata();first=next(iter(c.SPECS))
  for field,value in(('definition',capture['functions'][first]['definition']+' -- altered'),('owner','other_owner'),('acl',[]),('attributes',dict(security_definer=False))):
   altered=copy.deepcopy(capture);altered['functions'][first][field]=value
   with self.assertRaises(c.CompositionError):c.compose(altered,pins)
 def test_unreviewed_base_missing_pin_or_duplicate_anchor_is_rejected(self):
  capture,pins=metadata()
  bad=copy.deepcopy(pins);bad['base_sha']='other'
  with self.assertRaises(c.CompositionError):c.compose(capture,bad)
  bad=copy.deepcopy(pins);bad['functions'].pop(next(iter(c.SPECS)))
  with self.assertRaises(c.CompositionError):c.compose(capture,bad)
  first=next(iter(c.SPECS));anchor=c.SPECS[first][0]
  capture['functions'][first]['definition']+=anchor
  h=hashlib.sha256(capture['functions'][first]['definition'].encode()).hexdigest()
  capture['functions'][first]['sha256']=h;pins['functions'][first]['sha256']=h
  with self.assertRaises(c.CompositionError):c.compose(capture,pins)
 def test_guard_cannot_precede_the_existing_account_lock(self):
  capture,pins=metadata();first=next(iter(c.SPECS))
  capture['functions'][first]['definition']=capture['functions'][first]['definition'].replace(c.ACCOUNT_LOCK,'no lock')+'\n '+c.ACCOUNT_LOCK
  h=hashlib.sha256(capture['functions'][first]['definition'].encode()).hexdigest()
  capture['functions'][first]['sha256']=h;pins['functions'][first]['sha256']=h
  with self.assertRaises(c.CompositionError):c.compose(capture,pins)
 def test_guard_cannot_move_ahead_of_canonical_replay(self):
  capture,pins=metadata();first=next(iter(c.SPECS));marker=c.SPECS[first][2]
  capture['functions'][first]['definition']=capture['functions'][first]['definition'].replace(marker,'no replay')+'\n -- '+marker
  h=hashlib.sha256(capture['functions'][first]['definition'].encode()).hexdigest()
  capture['functions'][first]['sha256']=h;pins['functions'][first]['sha256']=h
  with self.assertRaises(c.CompositionError):c.compose(capture,pins)

if __name__=='__main__':unittest.main()
