"""Source-only maintenance66 guards; no DB, operator execution or native process."""
import copy
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock,patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import aset66_maintenance as op
import aset66_bundle as bundle

def snapshots():
    tables={'migrasi_modul':dict(count=62,sha256='registry65')}
    tables.update({'fact_'+str(n):dict(count=n,sha256='immutable-'+str(n))for n in range(184)})
    before=dict(tables=tables,sequences={n:dict(last_value=17,is_called=True)for n in op.shared.SEQUENCES},
                database_locale=['UTF8','C.UTF-8'],data_hash_algorithm='canonical')
    after=copy.deepcopy(before)
    after['tables']['migrasi_modul']=dict(count=63,sha256='registry66')
    after['tables']['konteks_pajak_anak66']=dict(count=0,sha256='empty')
    return before,after

class TransitionGuards(unittest.TestCase):
    def check(self,before,after,*,delta=None,expected_delta=None):
        delta={'reviewed':'definitions-and-ACL'}if delta is None else delta
        with patch.object(op,'TARGET_METADATA','a'*64),patch.object(op,'DELTA_SHA',op.canonical_sha(delta)if expected_delta is None else expected_delta),patch.object(op.shared,'metadata_digest',side_effect=[op.SOURCE_METADATA,'a'*64]),patch.object(op.shared,'metadata_delta',return_value=delta):
            return op.transition(before,after)
    def test_exact_additive_context_preserves_business_and_four_sequences(self):
        before,after=snapshots()
        self.assertEqual(self.check(before,after),{'reviewed':'definitions-and-ACL'})
        self.assertEqual(len(before['tables']),185);self.assertEqual(len(after['tables']),186)
    def test_existing_business_fact_change_is_rejected(self):
        before,after=snapshots();after['tables']['fact_18']['sha256']='changed'
        with self.assertRaisesRegex(RuntimeError,'Existing facts changed'):self.check(before,after)
    def test_private_context_must_be_empty(self):
        before,after=snapshots();after['tables']['konteks_pajak_anak66']['count']=1
        with self.assertRaisesRegex(RuntimeError,'Private VAT context'):self.check(before,after)
    def test_other_new_or_missing_table_is_rejected(self):
        before,after=snapshots();after['tables']['unexpected']=after['tables'].pop('fact_1')
        with self.assertRaisesRegex(RuntimeError,'membership'):self.check(before,after)
    def test_changed_sequence_value_is_rejected(self):
        before,after=snapshots();after['sequences'][next(iter(op.shared.SEQUENCES))]['last_value']=18
        with self.assertRaisesRegex(RuntimeError,'sequence'):self.check(before,after)
    def test_missing_raw_sequence_is_rejected(self):
        before,after=snapshots();before['sequences'].pop(next(iter(op.shared.SEQUENCES)));after['sequences']=copy.deepcopy(before['sequences'])
        with self.assertRaisesRegex(RuntimeError,'sequence'):self.check(before,after)
    def test_registry_must_advance_exactly_once(self):
        before,after=snapshots();after['tables']['migrasi_modul']['count']=64
        with self.assertRaisesRegex(RuntimeError,'Registry62-to63'):self.check(before,after)
    def test_locale_change_is_rejected(self):
        before,after=snapshots();after['database_locale']=['UTF8','C']
        with self.assertRaisesRegex(RuntimeError,'Locale'):self.check(before,after)
    def test_unreviewed_metadata_delta_is_rejected(self):
        before,after=snapshots()
        with self.assertRaisesRegex(RuntimeError,'Unreviewed'):self.check(before,after,expected_delta='b'*64)
    def test_unpinned_transition_rejects_before_inspecting_snapshot(self):
        with patch.object(op,'TARGET_METADATA',None),patch.object(op.shared,'metadata_digest')as digest:
            with self.assertRaisesRegex(RuntimeError,'Unpinned'):op.transition({}, {})
            digest.assert_not_called()

class SealedManifestGuards(unittest.TestCase):
    def config(self,kind='fixture'):
        raw=b'SOURCE-ONLY-UNIT-DATA-NOT-SQL'
        before=[[str(n).zfill(4)+'_module','1'*64]for n in range(4,66)]
        before[-1]=list(op.SOURCE_MODULE)
        checks_before=[['SELECT true',True,'source65']]
        checks_after=[['SELECT true',True,'target66']]
        cfg=dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation='e'*32,budget_seconds=90,
                 rollback_min_reader=op.MODULE[0],modules_before=before,modules_after=before+[list(op.MODULE)],
                 checks_before=checks_before,checks_after=checks_after,dependencies=op.dependencies(),
                 main_sha256='2'*64,sql_sha256=__import__('hashlib').sha256(raw).hexdigest(),
                 source_app_sha='3'*40,source_db_sha='4'*40,
                 system_bindings_before=[['lajur_sistem_a',123,'actor','company']])
        if kind=='fixture':
            cfg['fixture_attestation']=dict(status='ATTESTED_OWNED_SYNTHETIC_CONTAINER',owner='root',network_mode='none',
                container_id='5'*64,image_id='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8')
        else:
            cfg.update(status='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW',
                       target=dict(op.shared.SCOPE,RAILWAY_DEPLOYMENT_ID='12345678-1234-1234-1234-123456789abc'),
                       reader66_on65_flag0_verified=True,old_readers_drained=True,workers0_verified=True,
                       operator_rehearsal_pass=True,source_target_restore_pass=True)
        return cfg,raw
    def validate(self,cfg,raw):
        env={'LAJUR_ASET66_OPERATOR_FIXTURE':'SYNTHETIC_CORE_ONLY'}if cfg['kind']=='fixture'else dict(cfg['target'],RAILWAY_GIT_COMMIT_SHA=cfg['source_db_sha'])
        with patch.dict(os.environ,env,clear=True),patch.object(op,'pinned',return_value=True),patch.object(op,'CHECKS_BEFORE_SHA',op.canonical_sha(cfg['checks_before'])),patch.object(op,'CHECKS_AFTER_SHA',op.canonical_sha(cfg['checks_after'])),patch.object(op,'SQL_RENDER_SHA',__import__('hashlib').sha256(raw).hexdigest()):
            op.validate(cfg,raw)
    def test_unassigned_pin_stops_before_any_engine_is_loaded(self):
        with patch.object(op,'TARGET_METADATA',None),patch.object(op.shared,'load_engine')as engine:
            with self.assertRaisesRegex(RuntimeError,'Unpinned'):op.run({},b'')
            engine.assert_not_called()
    def test_only_exact_fixture_scope_is_accepted(self):
        cfg,raw=self.config();self.validate(cfg,raw)
        cfg['fixture_attestation']['network_mode']='bridge'
        with self.assertRaisesRegex(RuntimeError,'attestation'):self.validate(cfg,raw)
    def test_each_beta_gate_is_mandatory(self):
        for key in('reader66_on65_flag0_verified','old_readers_drained','workers0_verified','operator_rehearsal_pass','source_target_restore_pass'):
            with self.subTest(gate=key):
                cfg,raw=self.config('beta');cfg[key]=False
                with self.assertRaisesRegex(RuntimeError,'gates incomplete'):self.validate(cfg,raw)
    def test_source_registry_cannot_skip_or_duplicate_a_migration(self):
        cfg,raw=self.config();cfg['modules_before'].pop()
        with self.assertRaisesRegex(RuntimeError,'predecessor registry'):self.validate(cfg,raw)
    def test_schema65_is_not_an_allowed_rollback_reader(self):
        cfg,raw=self.config();cfg['rollback_min_reader']=op.SOURCE_MODULE[0]
        with self.assertRaisesRegex(RuntimeError,'minimum reader'):self.validate(cfg,raw)
    def test_beta_target_is_pinned_to_the_existing_accounting_database(self):
        cfg,raw=self.config('beta');cfg['target']['RAILWAY_SERVICE_ID']='another-service'
        with self.assertRaisesRegex(RuntimeError,'Beta target'):self.validate(cfg,raw)
    def test_wrapped_sql_or_dependency_change_cannot_reuse_seal(self):
        cfg,raw=self.config();cfg['dependencies']['maintenance_core.py']='f'*64
        with self.assertRaisesRegex(RuntimeError,'Sealed source'):self.validate(cfg,raw)
    def test_draft_beta_is_never_approved_implicitly(self):
        cfg,raw=self.config('beta');cfg['status']='DRAFT_NOT_FOR_BETA'
        with self.assertRaisesRegex(RuntimeError,'Beta not sealed'):self.validate(cfg,raw)

if __name__=='__main__':unittest.main()
