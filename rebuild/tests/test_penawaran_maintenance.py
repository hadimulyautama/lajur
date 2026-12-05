"""Migration proof boundaries: no real filesystem/database operations."""
from pathlib import Path
import copy,hashlib,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import penawaran_maintenance as op

def before():
 tables={'old_'+str(n):dict(count=1,sha256='a'*64)for n in range(97)};tables['migrasi_modul']=dict(count=39,sha256='b'*64)
 return dict(tables=tables,sequences=dict(a=1,b=2,c=3),database_locale=['UTF8'],data_hash_algorithm='exact',definitions=[['old']],acl=[['old']])
def after(old):
 new=copy.deepcopy(old);new['tables']['migrasi_modul']=dict(count=40,sha256='c'*64)
 for name in op.NEW_TABLES:new['tables'][name]=dict(count=0,sha256=hashlib.sha256(b'').hexdigest())
 new['definitions'].append(['quote43']);new['acl'].append(['quote43'])
 return new
class MaintenanceProof(unittest.TestCase):
 def test_shared_core_bytes_match_reviewed_version(self):
  core=Path(op.__file__).with_name('maintenance_core.py');self.assertEqual(hashlib.sha256(core.read_bytes()).hexdigest(),op.CORE_SHA)
 def test_golden_is_explicit_and_beta_requires_exact_delta(self):
  old=before();new=after(old)
  with self.assertRaises(op.core.MaintenanceStopped):op.transition(old,new)
  delta=op.transition(old,new,allow_golden=True)
  self.assertEqual(op.transition(old,new,delta),delta)
  changed=copy.deepcopy(new);changed['definitions'].append(['unrelated change'])
  with self.assertRaises(op.core.MaintenanceStopped):op.transition(old,changed,delta)
 def test_every_legacy_row_sequence_and_new_table_must_match(self):
  old=before();good=after(old);delta=op.transition(old,good,allow_golden=True)
  for kind in ('row','sequence','newdata','missing','wrongregistry'):
   with self.subTest(kind=kind):
    bad=copy.deepcopy(good)
    if kind=='row':bad['tables']['old_1']['sha256']='d'*64
    if kind=='sequence':bad['sequences']['a']=2
    if kind=='newdata':bad['tables']['penawaran43']['count']=1
    if kind=='missing':del bad['tables']['old_1']
    if kind=='wrongregistry':bad['tables']['migrasi_modul']['count']=41
    with self.assertRaises(op.core.MaintenanceStopped):op.transition(old,bad,delta)
if __name__=='__main__':unittest.main()
