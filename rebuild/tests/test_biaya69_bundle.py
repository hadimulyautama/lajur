"""Pure renderer/config tests; never install SQL, connect or invoke an operator."""
import ast
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT)]
import biaya69_bundle as bundle
import biaya69_maintenance as operator


class Render(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text=bundle.migration()
        cls.sha=hashlib.sha256(cls.text.encode()).hexdigest()

    def test_one_atomic_deterministic_script(self):
        self.assertEqual(bundle.migration(),self.text)
        self.assertEqual(self.text.count('BEGIN;'),1)
        self.assertEqual(self.text.count('COMMIT;'),1)
        self.assertTrue(self.text.startswith('\\set ON_ERROR_STOP on\nBEGIN;'))
        self.assertIn('pg_advisory_xact_lock(714602983771::bigint)',self.text)
        self.assertTrue(self.text.endswith('LAJUR_MIGRATION_0057_0058_BIAYA69_OK\n'))

    def test_only_two_new_sources_embedded_byte_exact_once(self):
        for name,sha in operator.MODULES:
            raw=(ROOT/'migrations'/(name+'.sql')).read_text()
            self.assertEqual(hashlib.sha256(raw.encode()).hexdigest(),sha)
            self.assertEqual(self.text.count(raw),1)
            self.assertEqual(self.text.count("INSERT INTO lajur.migrasi_modul VALUES('"+name+"','"+sha+"');"),1)
        self.assertEqual(self.text.count('INSERT INTO lajur.migrasi_modul VALUES('),2)
        self.assertNotIn('GRANT EXECUTE ON FUNCTION lajur.posting_multibaris_biaya',self.text)
        self.assertNotIn('GRANT EXECUTE ON FUNCTION lajur.simpan_draf_dokumen_biaya',self.text)

    def test_verified_idempotent_skip_and_before_checks_in_order(self):
        markers=['DO $registry69$','\\if :apply_biaya57','DO $before56$',(ROOT/'migrations/0057_biaya_lunas.sql').read_text(),'\\if :apply_biaya58','DO $before57$',(ROOT/'migrations/0058_biaya_berulang.sql').read_text(),'DO $after58$','COMMIT;']
        positions=[self.text.index(x)for x in markers]
        self.assertEqual(positions,sorted(positions))
        self.assertEqual(self.text.count('\\endif'),2)
        _,rows,contracts=bundle.sources()
        for length in(53,54,55):self.assertIn(bundle.registry_mismatch(rows[:length]),self.text)
        for contract in contracts:
            for query,params,expected in contract.catalogue_checks():
                self.assertIn(bundle.check_condition(query,params,expected),self.text)

    def test_changed_module_hash_or_catalogue_refuses_render(self):
        c56,c57,c58=bundle.contracts()
        with patch.object(c57,'MIGRATION_SHA','a'*64),self.assertRaisesRegex(ValueError,'module hashes'):
            bundle.migration()
        with patch.dict(c56.MIGRATION_PINS,{'0048_tagihan_barang':'b'*64}),self.assertRaisesRegex(ValueError,'hashes changed'):
            bundle.migration()
        with patch.object(c58,'EXPECTED','c'*64),self.assertRaisesRegex(ValueError,'catalogue/System'):
            bundle.migration()

    def test_static_metadata_and_binding_are_escaped(self):
        clause=bundle.check_condition('SELECT metadata',None,{'example':"a'b"})
        self.assertIn("a''b",clause);self.assertTrue(clause.endswith('::jsonb'))
        self.assertEqual(bundle.bind('SELECT %s',("a'b",)),"SELECT 'a''b'")
        with self.assertRaisesRegex(ValueError,'metadata'):bundle.check_condition('SELECT %s',('value',),{'x':1})
        with self.assertRaisesRegex(ValueError,'Unbound'):bundle.bind('SELECT %s',None)

    def test_config_has_exact_frozen_checks_and_same_render_for56_and57(self):
        with patch.object(operator,'SQL_RENDER_SHA',self.sha):
            for version in(56,57):
                cfg,raw=bundle.prepare('fixture',[],source_version=version,operation='1'*32)
                self.assertEqual(raw,self.text.encode());self.assertEqual(len(cfg['modules_before']),version-3)
                self.assertEqual(len(cfg['modules_after']),55)
                self.assertEqual(cfg['status'],'DRAFT_NOT_FOR_BETA');self.assertIsNone(cfg['metadata_delta'])
                self.assertEqual(cfg['sequence_names_before'],sorted(operator.SEQUENCES))
                self.assertEqual(cfg['rollback_min_reader'],'0058_biaya_berulang')
                source=bundle.contracts()[0 if version==56 else 1]
                self.assertEqual(cfg['checks_before'][:len(list(source.catalogue_checks()))],[[bundle.bind(q,p),v,'source'+str(version)+' '+str(i)]for i,(q,p,v)in enumerate(source.catalogue_checks())])
                cfg['modules_before'][0][1]='changed'
                self.assertNotEqual(cfg['modules_before'][0],cfg['modules_after'][0])

    def test_default_closed_and_changed_render_rejected_without_adopting_golden(self):
        with patch.object(operator,'SQL_RENDER_SHA','0'*64),self.assertRaisesRegex(ValueError,'renderer'):
            bundle.prepare('fixture',[])
        with patch.object(operator,'SQL_RENDER_SHA','f'*64),self.assertRaisesRegex(ValueError,'renderer differs'):
            bundle.prepare('fixture',[])
        self.assertEqual(operator.METADATA_56_SHA,'33e9d853cbe3f388a7245cd3f5d9b9b9f214900e4847fbdc34b0ccb428b5f19b')
        self.assertEqual(operator.METADATA_57_SHA,'0'*64)
        target=dict(operator.SCOPE,RAILWAY_DEPLOYMENT_ID='reviewed-test-deployment')
        cfg,raw=bundle.prepare('beta',[],target=target,metadata_delta={})
        with self.assertRaisesRegex(RuntimeError,'not sealed'):
            operator.validate_config(cfg,raw)
        cfg.update(status='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW',reader58_workers0_drained=True,operator58_rehearsal_pass=True)
        with patch.object(operator,'METADATA_56_SHA','0'*64),patch.dict('os.environ',target,clear=True):
            with self.assertRaisesRegex(RuntimeError,'golden required'):
                operator.validate_config(cfg,raw)
        cfg57,raw57=bundle.prepare('beta',[],source_version=57,target=target,metadata_delta={})
        cfg57.update(status='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW',reader58_workers0_drained=True,operator58_rehearsal_pass=True)
        with patch.dict('os.environ',target,clear=True),self.assertRaisesRegex(RuntimeError,'golden required'):
            operator.validate_config(cfg57,raw57)

    def test_bootstrap_checks_every_private_source_before_execution(self):
        source=bundle.bootstrap('a'*64);ast.parse(source)
        for name in('maintenance_core.py','migration0057_0058.sql','biaya69_maintenance.py'):
            self.assertLess(source.index("'"+name+"'"),source.index('exec(compile('))
        self.assertIn(operator.CORE_SHA,source)
        self.assertIn('os.getuid()',source);self.assertIn('is_symlink()',source)
        with self.assertRaisesRegex(ValueError,'digest'):bundle.bootstrap('invalid')


if __name__=='__main__':unittest.main()
