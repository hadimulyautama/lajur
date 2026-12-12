"""Only new bridge source/manifest deltas; not a PostgreSQL behavioral oracle."""
import dataclasses,hashlib,re,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bridge_source as b

class BridgeSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.plan=b.compose_bridge('draft_ppn_integrasi101',b.base.authorized_map())
    def test_explicit_two_digest_convention_is_reproducible(self):
        p=self.plan
        self.assertTrue(b.verify(p));self.assertEqual(p.convention,'private-template-sha256-v1')
        self.assertEqual(p.template.count(b.TOKEN),1)
        self.assertEqual(hashlib.sha256(p.template.encode()).hexdigest(),p.contract_sha256)
        self.assertEqual(hashlib.sha256(p.rendered_sql.encode()).hexdigest(),p.rendered_sha256)
        self.assertNotEqual(p.contract_sha256,p.rendered_sha256)
        self.assertEqual(p.rendered_sql.replace(p.contract_sha256,b.TOKEN),p.template)
    def test_source_or_seal_tamper_cannot_reuse_manifest(self):
        for changed in[dataclasses.replace(self.plan,rendered_sql=self.plan.rendered_sql+'\n-- changed'),dataclasses.replace(self.plan,contract_sha256='0'*64),dataclasses.replace(self.plan,native_verified=True),dataclasses.replace(self.plan,promotable=True)]:
            with self.subTest(changed=changed.contract_sha256),self.assertRaises(ValueError):b.verify(changed)
    def test_registry_dependency_is_one_way(self):
        p=self.plan
        body=re.search(r'CREATE FUNCTION lajur\.registri_ppn_penerus_kandidat\(\).*?AS \$\$(.*?)\$\$;',p.rendered_sql,re.S).group(1)
        self.assertNotIn('registri_inti_keuangan74()',body)
        self.assertIn("EXECUTE 'SELECT lajur.registri_ppn_penerus_kandidat()'",p.rendered_sql)
        self.assertNotIn(b.TOKEN,p.rendered_sql)
        # Baseline and successor use distinct count/closure contracts.
        self.assertIn('count(*)FROM lajur.migrasi_modul)=72',body)
        self.assertIn('count(*)FROM lajur.migrasi_modul)<>71',p.rendered_sql)
    def test_rollback_retains_bridge_history_and_requires_native(self):
        r=b.rollback_requirements(self.plan)
        self.assertTrue(r['preserve_registry74_bridge']and r['preserve_pair_tables_versions_history'])
        self.assertEqual(r['native_system_reader_restore_proof'],'required')
        self.assertFalse(r['promotable'])
    def test_bridge_code_does_not_authorize_release(self):
        self.assertTrue(self.plan.bridge_complete)
        self.assertFalse(self.plan.native_verified or self.plan.promotable)
        with self.assertRaisesRegex(ValueError,'Unsealed'):b.release_source(self.plan)

if __name__=='__main__':unittest.main(verbosity=2)
