"""Pure operator contract/regression tests; never opens a DB or starts CI/deploy."""
from copy import deepcopy
import ast
import hashlib
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import biaya70_bundle as bundle
import biaya70_maintenance as operator


def snapshots():
    before=dict(tables={'migrasi_modul':{'count':55,'sha256':'old'}},sequences={name:{'value':8}for name in operator.SEQUENCES},database_locale=['C.UTF-8'],data_hash_algorithm='unchanged',definitions=[],acl=[])
    before['tables'].update({'table_'+str(i):{'count':i,'sha256':str(i)}for i in range(141)})
    for name in sorted(operator.CHANGED_FUNCTIONS):before['definitions'].append(['function',name+'(p jsonb)',['old']])
    before['definitions'].append(['constraint',operator.REASON_CONSTRAINT,['old']])
    after=deepcopy(before);after['tables']['migrasi_modul']={'count':56,'sha256':'new'}
    after['definitions']=[['function',name+'(p jsonb)',['new']]for name in sorted(operator.CHANGED_FUNCTIONS|operator.NEW_FUNCTIONS)]+[['constraint',operator.REASON_CONSTRAINT,['new']]]
    for name in sorted(operator.NEW_FUNCTIONS):
        roles={'lajur_pilot_owner'}|({'lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity','lajur_automation_executor'}if name=='registri_biaya_berulang59'else set())
        for role in sorted(roles):after['acl'].append(['function',name+'(p jsonb)',role,'lajur_pilot_owner','EXECUTE',False])
    return before,after


class Render(unittest.TestCase):
    def test_exact_source_pins_and_deterministic_atomic_script(self):
        paths,rows,contracts=bundle.sources();raw=bundle.migration().encode()
        self.assertEqual(len(paths),56);self.assertEqual(rows[-1],operator.MODULE)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),operator.SQL_RENDER_SHA)
        self.assertEqual(raw,bundle.migration().encode())
        self.assertTrue(raw.startswith(b'\\set ON_ERROR_STOP on\nBEGIN;'))
        self.assertEqual(raw.count(b'COMMIT;'),1)
        self.assertIn(b'current_database() <> \'postgres\'',raw)
        self.assertIn(b"current_setting('server_version_num') <> '180007'",raw)
        self.assertIn(b'AS apply_biaya59 \\gset',raw)
        self.assertIn(b'\\if :apply_biaya59',raw);self.assertIn(paths[-1].read_bytes(),raw)
        self.assertNotIn(b'apply_biaya57',raw);self.assertNotIn(b'apply_biaya58',raw)
        self.assertIn(contracts[0].EXPECTED.encode(),raw);self.assertIn(contracts[1].EXPECTED.encode(),raw)
    def test_prepare_remains_draft_without_automatic_release_authorization(self):
        cfg,raw=bundle.prepare('beta',{'synthetic':'binding'},operation='1'*32)
        self.assertEqual(cfg['status'],'DRAFT_NOT_FOR_BETA')
        self.assertNotIn('reader59_workers0_drained',cfg)
        self.assertNotIn('operator59_rehearsal_pass',cfg)
        self.assertEqual(cfg['rollback_min_reader'],'0059_biaya_berulang_ppn')
        self.assertEqual(len(cfg['modules_before']),55);self.assertEqual(len(cfg['modules_after']),56)
        self.assertEqual(cfg['sql_sha256'],hashlib.sha256(raw).hexdigest())
        for contract,label,checks in((bundle.contracts()[0],'source58',cfg['checks_before']),(bundle.contracts()[1],'reader59',cfg['checks_after'])):
            expected=[[bundle.bind(q,p),e,label+' '+str(i)]for i,(q,p,e)in enumerate(contract.catalogue_checks())]
            self.assertEqual(checks[:len(expected)],expected)
    def test_bootstrap_checks_sealed_dependency_before_executing_main(self):
        source=bundle.bootstrap('1'*64);compile(source,'bootstrap70','exec')
        self.assertIn('/lajur-release-biaya70/code',source)
        self.assertLess(source.index("checked('biaya69_maintenance.py'"),source.index('exec(compile(main'))
        self.assertIn(operator.INHERITED_SHA,source);self.assertIn(operator.CORE_SHA,source)
        for invalid in('', '1'*63,'x'*64, '../config'):
            with self.assertRaises(ValueError):bundle.bootstrap(invalid)
    def test_inherited_core_bytes_and_namespace_are_not_changed(self):
        root=Path(operator.__file__).parent
        original=(root/'maintenance_core.py').read_bytes();legacy=(root/'biaya69_maintenance.py').read_bytes()
        core,operation=operator.load_core()
        self.assertEqual(hashlib.sha256(original).hexdigest(),operator.CORE_SHA)
        self.assertEqual(hashlib.sha256(legacy).hexdigest(),operator.INHERITED_SHA)
        self.assertIsNot(core.backup_restore,operation.__globals__['backup_restore'])
        self.assertIs(core.frozen_operation.__globals__['backup_restore'],core.backup_restore)
        self.assertEqual((root/'maintenance_core.py').read_bytes(),original)
        self.assertEqual((root/'biaya69_maintenance.py').read_bytes(),legacy)


class Metadata(unittest.TestCase):
    def test_narrow_native_delta_allows_only_reviewed_shapes(self):
        before,after=snapshots();delta=operator.transition(before,after,allow_golden=True)
        self.assertEqual(len(delta['definitions']['removed']),6);self.assertEqual(len(delta['definitions']['added']),14)
        self.assertEqual(len(delta['acl']['added']),12)
        self.assertEqual(operator.transition(before,after,delta),delta)
        with self.assertRaises(RuntimeError):operator.transition(before,after)
    def test_old_facts_registry_inventory_and_all_sequences_are_preserved(self):
        before,after=snapshots()
        mutations=[lambda a:a['tables']['table_1'].update(sha256='changed'),lambda a:a['tables'].pop('table_1'),lambda a:a['tables']['migrasi_modul'].update(count=57),lambda a:a['sequences'].pop(next(iter(a['sequences']))),lambda a:a['sequences'][next(iter(a['sequences']))].update(value=99),lambda a:a.update(database_locale=['other'])]
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                changed=deepcopy(after);mutate(changed)
                with self.assertRaises(RuntimeError):operator.transition(before,changed,allow_golden=True)
    def test_new_helper_public_or_staff_execution_is_rejected(self):
        before,after=snapshots()
        for grantee in('PUBLIC','lajur_pilot_a','lajur_automation_executor'):
            changed=deepcopy(after);target=next(v for v in changed['acl']if v[1].startswith('_isian_biaya_berulang59('));target[2]=grantee
            with self.subTest(grantee=grantee),self.assertRaises(RuntimeError):operator.transition(before,changed,allow_golden=True)
        changed=deepcopy(after);changed['acl'][0][-1]=True
        with self.assertRaises(RuntimeError):operator.transition(before,changed,allow_golden=True)
    def test_unrelated_definition_or_existing_acl_cannot_be_hidden_in_golden(self):
        before,after=snapshots();after['definitions'].append(['column','jurnal.changed',['unexpected']])
        with self.assertRaises(RuntimeError):operator.transition(before,after,allow_golden=True)
        before,after=snapshots();before['acl'].append(['function','existing()','PUBLIC','owner','EXECUTE',False])
        with self.assertRaises(RuntimeError):operator.transition(before,after,allow_golden=True)
    def test_registry_rejects_other_source_or_rewrites(self):
        _,rows,_=bundle.sources();self.assertEqual(operator.registry_contract(rows[:-1],rows),58)
        for before,after in((rows[:-2],rows),(rows[:-1],rows+[['0060_extra','a'*64]])):
            with self.assertRaises(RuntimeError):operator.registry_contract(before,after)
        before=deepcopy(rows[:-1]);before[0][1]='f'*64
        with self.assertRaises(RuntimeError):operator.registry_contract(before,rows)


class RuntimeGuards(unittest.TestCase):
    def fixture_config(self):
        att=dict(status='ATTESTED_OWNED_SYNTHETIC_CONTAINER',owner='root',network_mode='none',container_id='a'*64,image_id='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8')
        return bundle.prepare('fixture',{},operation='1'*32,fixture_attestation=att)
    def test_fixture_requires_explicit_networkless_attestation_and_no_railway(self):
        cfg,raw=self.fixture_config()
        with patch.dict(os.environ,{'LAJUR_BIAYA70_OPERATOR_FIXTURE':'SYNTHETIC_CORE_ONLY'},clear=True):
            self.assertEqual(operator.validate_config(cfg,raw),58)
            for mutate in(lambda c:c['fixture_attestation'].update(network_mode='bridge'),lambda c:c.update(budget_seconds=120),lambda c:c.update(rollback_min_reader='0058_biaya_berulang'),lambda c:c.update(inherited69_sha256='a'*64)):
                changed=deepcopy(cfg);mutate(changed)
                with self.assertRaises(RuntimeError):operator.validate_config(changed,raw)
            with patch.dict(os.environ,{'RAILWAY_PROJECT_ID':operator.SCOPE['RAILWAY_PROJECT_ID']}):
                with self.assertRaises(RuntimeError):operator.validate_config(cfg,raw)
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaises(RuntimeError):operator.validate_config(cfg,raw)
    def test_beta_requires_exact_deployment_drain_rehearsal_and_nonzero_golden(self):
        cfg,raw=bundle.prepare('beta',{},operation='2'*32);target=dict(operator.SCOPE,RAILWAY_DEPLOYMENT_ID='verified-exact-deployment')
        before,after=snapshots();delta=operator.transition(before,after,allow_golden=True)
        cfg.update(status='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW',target=target,reader59_workers0_drained=True,operator59_rehearsal_pass=True,metadata_delta=delta)
        with patch.dict(os.environ,target,clear=True):
            with patch.object(operator,'METADATA_58_SHA','0'*64):
                with self.assertRaises(RuntimeError):operator.validate_config(cfg,raw)
            with patch.object(operator,'METADATA_58_SHA',operator.canonical_sha(delta)):
                self.assertEqual(operator.validate_config(cfg,raw),58)
                for field in('reader59_workers0_drained','operator59_rehearsal_pass'):
                    changed=deepcopy(cfg);changed[field]=False
                    with self.assertRaises(RuntimeError):operator.validate_config(changed,raw)
                with patch.dict(os.environ,{'RAILWAY_DEPLOYMENT_ID':'different'}):
                    with self.assertRaises(RuntimeError):operator.validate_config(cfg,raw)
    def test_uncertain_or_already_migrated_operation_is_not_reentered(self):
        cfg,raw=self.fixture_config();cfg['modules_before']=deepcopy(cfg['modules_after'])
        with patch.dict(os.environ,{'LAJUR_BIAYA70_OPERATOR_FIXTURE':'SYNTHETIC_CORE_ONLY'},clear=True):
            with self.assertRaises(RuntimeError):operator.validate_config(cfg,raw)


if __name__=='__main__':unittest.main()
