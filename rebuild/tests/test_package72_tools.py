"""Pure combined-wrapper/renderer invariants. No DB, operator run or file writes."""
import copy
import hashlib
import os
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import package72_maintenance as op
import package72_bundle as bundle


def snapshots():
    tables={name:dict(count=0,sha256='context',order='PK')for name in op.EMPTY_CONTEXTS}
    tables['migrasi_modul']=dict(count=67,sha256='registry70',order='PK')
    tables.update({'fact_'+str(i):dict(count=i,sha256='all-original-columns',order='PK')for i in range(197)})
    before=dict(tables=tables,sequences={name:[17,True]for name in op.shared.SEQUENCES},
        database_locale=['UTF8','C.UTF-8'],data_hash_algorithm='canonical')
    after=copy.deepcopy(before)
    after['tables']['migrasi_modul']=dict(count=69,sha256='registry72',order='PK')
    after['tables'].update({name:dict(count=0,sha256=hashlib.sha256(b'').hexdigest(),order='PK')for name in op.NEW_TABLES})
    return before,after


class Transition(unittest.TestCase):
    def check(self,before,after,delta=None):
        delta=delta or dict(definitions=dict(removed=[],added=[]),acl=dict(removed=[],added=[]))
        with patch.object(op,'TARGET_METADATA','a'*64),patch.object(op,'DELTA_SHA',op.canonical_sha(delta)),\
             patch.object(op.shared,'metadata_digest',side_effect=[op.SOURCE_METADATA,'a'*64]),\
             patch.object(op.shared,'metadata_delta',return_value=delta):
            return op.transition(before,after)

    def test_200_to212_preserves_all_old_facts_and_four_sequences(self):
        before,after=snapshots()
        self.assertEqual((len(before['tables']),len(after['tables'])),(200,212))
        self.assertEqual((len(op.FINANCIAL_TABLES),len(op.LOT_TABLES)),(5,7))
        self.check(before,after)

    def test_every_existing_table_fact_is_compared_without_projection(self):
        before,after=snapshots();after['tables']['fact_7']['new_unprojected_field']='modified'
        with self.assertRaisesRegex(RuntimeError,'Existing facts changed'):self.check(before,after)

    def test_all_twelve_new_tables_must_start_empty(self):
        for name in op.NEW_TABLES:
            with self.subTest(table=name):
                before,after=snapshots();after['tables'][name]['count']=1
                with self.assertRaisesRegex(RuntimeError,'must start empty'):self.check(before,after)

    def test_new_table_hash_and_missing_original_membership_are_not_ignored(self):
        before,after=snapshots();after['tables'][next(iter(op.NEW_TABLES))]['sha256']='fake-empty'
        with self.assertRaisesRegex(RuntimeError,'must start empty'):self.check(before,after)
        before,after=snapshots();del after['tables']['fact_0']
        with self.assertRaisesRegex(RuntimeError,'membership'):self.check(before,after)

    def test_sequences_registry_and_private_contexts_are_preserved(self):
        before,after=snapshots();after['sequences'][next(iter(op.shared.SEQUENCES))][0]=18
        with self.assertRaisesRegex(RuntimeError,'sequence'):self.check(before,after)
        before,after=snapshots();before['sequences']['extra_seq']=after['sequences']['extra_seq']=[1,False]
        with self.assertRaisesRegex(RuntimeError,'sequence'):self.check(before,after)
        before,after=snapshots();after['tables']['migrasi_modul']['count']=68
        with self.assertRaisesRegex(RuntimeError,'Registry67-to69'):self.check(before,after)
        before,after=snapshots();after['tables'][next(iter(op.EMPTY_CONTEXTS))]['count']=1
        with self.assertRaisesRegex(RuntimeError,'context'):self.check(before,after)

    def test_locale_or_hash_algorithm_change_is_a_hold(self):
        before,after=snapshots();after['data_hash_algorithm']='other'
        with self.assertRaisesRegex(RuntimeError,'Locale/hash'):self.check(before,after)

    def test_unreviewed_metadata_delta_stays_closed(self):
        before,after=snapshots()
        with patch.object(op,'TARGET_METADATA','a'*64),patch.object(op,'DELTA_SHA','b'*64),\
             patch.object(op.shared,'metadata_digest',side_effect=[op.SOURCE_METADATA,'a'*64]),\
             patch.object(op.shared,'metadata_delta',return_value=dict(definitions=dict(removed=[],added=[]),acl=dict(removed=[],added=[]))):
            with self.assertRaisesRegex(RuntimeError,'Unreviewed schema or ACL delta'):op.transition(before,after)


class Wrapper(unittest.TestCase):
    def test_dependencies_are_exact_unchanged_frozen_files(self):
        op.inherited()
        for name,digest in op.dependencies().items():
            self.assertEqual(hashlib.sha256(Path(op.__file__).with_name(name).read_bytes()).hexdigest(),digest,name)
        self.assertEqual(op.SOURCE_METADATA,op.predecessor.TARGET_METADATA)

    def test_unassigned_operator_pins_stop_before_engine_or_db_access(self):
        with patch.object(op,'TARGET_METADATA',None),patch.object(op.shared,'load_engine',side_effect=AssertionError('No engine load')):
            self.assertFalse(op.pinned())
            with self.assertRaisesRegex(RuntimeError,'Unpinned combined72'):op.run({},b'')

    def test_no_uncertain_or_intermediate_state_authorizes_sql_retry(self):
        for state in ('SOURCE70','INTERMEDIATE71_HOLD','COMMITTED72','FOREIGN_OR_PARTIAL_HOLD','UNKNOWN_HOLD'):
            receipt=op.recovery_receipt(state,TimeoutError())
            self.assertTrue(receipt['sql_must_not_be_replayed'])
            self.assertEqual(receipt['retry_policy'],'NO_SQL_RETRY')
            self.assertEqual(receipt['minimum_reader'],'0072_lot_fisik')
            self.assertEqual(receipt['required_flag'],'0')

    def test_exact_marker_states_and_intermediate71_hold(self):
        raw71,raw72,before,after,_,_=bundle.sources()
        config=dict(modules_before=before,modules_after=after,checks_before=[],checks_after=[])
        parent=op.inherited().inherited()
        class Connection:
            def __init__(self,rows):self.rows=rows
            def execute(self,query):return self.rows
        with patch.object(parent,'_checks')as check:
            self.assertEqual(op.state(Connection(before),config),'SOURCE70')
            self.assertEqual(op.state(Connection(after),config),'COMMITTED72')
            self.assertEqual(op.state(Connection(before+[op.MODULES[0]]),config),'INTERMEDIATE71_HOLD')
            self.assertEqual(op.state(Connection([]),config),'FOREIGN_OR_PARTIAL_HOLD')
            self.assertEqual(check.call_count,2)


class Renderer(unittest.TestCase):
    def test_one_transaction_contains_exact71_then_marker_then72_then_marker(self):
        raw71,raw72,before,after,source,target=bundle.sources();sql=bundle.migration()
        self.assertEqual((len(before),len(after)),(67,69))
        self.assertEqual(sql.count(raw71),1);self.assertEqual(sql.count(raw72),1)
        m71=bundle.marker(op.MODULES[0]);m72=bundle.marker(op.MODULES[1])
        self.assertLess(sql.index(raw71),sql.index(m71))
        self.assertLess(sql.index(m71),sql.index(raw72))
        self.assertLess(sql.index(raw72),sql.index(m72))
        self.assertEqual(len(re.findall(r'^COMMIT;$',sql,re.M)),1)
        self.assertEqual(len(re.findall(r'^BEGIN;$',sql,re.M)),1)
        self.assertEqual(len(bundle.checks(source)),64);self.assertEqual(len(bundle.checks(target)),67)

    def test_prepare_is_draft_and_every_beta_gate_defaults_false(self):
        config,sql=bundle.prepare('beta',[[1,2,3,4]],source_app_sha='1'*40,source_db_sha='2'*40,operation='3'*32,target={})
        self.assertEqual(config['status'],'DRAFT_NOT_FOR_BETA')
        self.assertEqual(config['rollback_min_reader'],'0072_lot_fisik')
        self.assertEqual(config['sql_sha256'],hashlib.sha256(sql).hexdigest())
        for key in ('reader72_on70_flag0_verified','featureflags0_verified','old_readers_drained','workers0_verified','operator_rehearsal_pass','source_target_restore_pass'):
            self.assertIs(config[key],False,key)
        with patch.object(op,'TARGET_METADATA',None):
            with self.assertRaisesRegex(RuntimeError,'Unpinned combined72'):op.validate(config,sql)
        # A structurally valid sealed-looking Beta config still cannot pass
        # while reader/feature0/drain/worker/restore gates remain false.
        target=dict(op.shared.SCOPE,RAILWAY_DEPLOYMENT_ID='12345678-1234-4234-9234-123456789abc')
        config.update(status='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW',target=target)
        with patch.dict(os.environ,dict(target,RAILWAY_GIT_COMMIT_SHA=config['source_db_sha'])):
            with self.assertRaisesRegex(RuntimeError,'gates incomplete'):op.validate(config,sql)


if __name__=='__main__':unittest.main()
