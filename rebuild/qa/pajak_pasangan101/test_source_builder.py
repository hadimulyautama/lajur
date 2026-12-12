"""New source-assembly deltas only; no old getter tests or database simulation."""
import hashlib,importlib.util,sys,unittest
from pathlib import Path
p=Path(__file__).with_name('source_builder.py')
s=importlib.util.spec_from_file_location('ppn101_source_builder',p)
b=importlib.util.module_from_spec(s);sys.modules[s.name]=b;s.loader.exec_module(b)

class SourceAssembly(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.before=b.authorized_map()
    def test_real_canonical_map_and_unchanged_payload(self):
        self.assertEqual(len(self.before),71)
        self.assertEqual(self.before[-1],('0074_inti_keuangan_retur_ppn',b.BASE74))
        self.assertEqual(hashlib.sha256((b.ROOT/'rebuild/qa/pajak_pasangan99/schema-draft.sql').read_bytes()).hexdigest(),b.PAYLOAD)
    def test_incomplete_or_modified_map_cannot_be_composed(self):
        variants=[self.before[:-1],self.before+(self.before[-1],),self.before[:-1]+(('foreign','f'*64),),self.before[:-1]+((self.before[-1][0],'0'*64),)]
        for value in variants:
            with self.subTest(value=value[-1]),self.assertRaises(ValueError):b.compose('draft_ppn_integrasi101',value)
        with self.assertRaises(ValueError):b.compose("draft_bad';--",self.before)
    def test_deterministic_nonselfreferential_source_boundary(self):
        one=b.compose('draft_ppn_integrasi101',self.before);two=b.compose('draft_ppn_integrasi101',self.before)
        self.assertEqual(one,two)
        self.assertEqual(one.source_sha256,hashlib.sha256(one.source.encode()).hexdigest())
        self.assertNotIn(one.source_sha256,one.source)
        self.assertNotIn('registri_inti_keuangan74()',one.source)
        self.assertNotEqual(one.source_sha256,b.compose('draft_ppn_integrasi101_next',self.before).source_sha256)
    def test_unsealed_plan_cannot_be_promoted(self):
        plan=b.compose('draft_ppn_integrasi101',self.before)
        self.assertFalse(plan.promotable or plan.bridge_complete or plan.native_verified)
        with self.assertRaisesRegex(ValueError,'Unsealed'):b.release_source(plan)

if __name__=='__main__':unittest.main(verbosity=2)
