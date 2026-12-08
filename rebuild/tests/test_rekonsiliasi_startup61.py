import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import hashlib
from pathlib import Path
import unittest
from unittest.mock import patch
from app import rekonsiliasi_bank_startup61 as frozen,pembelian_ppn60_startup as prior

class SourceContract(unittest.TestCase):
    def test_exact_predecessor_override_and_public_reader(self):
        self.assertTrue(frozen.pinned())
        old=list(prior.catalogue_checks());new=list(frozen.catalogue_checks())
        self.assertEqual(len(old),49);self.assertEqual(len(new),52)
        changed=[(hashlib.sha256(q.encode()).hexdigest(),a,b)for(q,p,a),(r,s,b)in zip(old,new)if(q,p,a)!=(r,s,b)]
        self.assertEqual(changed,[(next(iter(frozen.PRIOR_AFTER)),prior.SYSTEM_AFTER,frozen.SYSTEM_AFTER)])
        self.assertTrue(all('lajur.migrasi_modul'not in q for q,_,_ in new))
        self.assertNotIn('lajur.migrasi_modul',frozen.FOOTPRINT)
        self.assertEqual(new[-1],(frozen.REGISTRY,None,frozen.MIGRATION_SHA))
        self.assertIn((frozen.GUARD,None,True),new)
        for condition in("t.tgtype=23","t.tgenabled='O'","t.tgqual IS NULL","t.tgconstraint=0","t.tgattr::text=''","lajur.rekening"):self.assertIn(condition,frozen.GUARD)
    def test_all_reviewed_objects_in_catalogue(self):
        self.assertEqual(len(frozen.TABLES),8);self.assertEqual(len(frozen.FUNCTIONS),11)
        for name in frozen.TABLES+frozen.FUNCTIONS:self.assertIn("'"+name+"'",frozen.CATALOG)
    def test_missing_pin_or_predecessor_mismatch_fails_closed(self):
        for key in('MIGRATION_SHA','EXPECTED','SYSTEM_AFTER','CORE_AFTER'):
            with patch.object(frozen,key,'0'*64):self.assertFalse(frozen.pinned())
        with patch.object(prior,'SYSTEM_AFTER','a'*64):self.assertFalse(frozen.pinned())
    def test_sql_source_hash_is_immutable(self):
        p=Path(__file__).resolve().parents[1]/'migrations'/(frozen.VERSION+'.sql')
        if not p.exists():self.skipTest('Feature owner source not adopted yet')
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),frozen.MIGRATION_SHA)

if __name__=='__main__':unittest.main()
