"""Pure operator contract tests; no database, Railway or CI process is opened."""
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import pembelian60_bundle as bundle
import pembelian60_maintenance as operator


def snapshots():
    before = dict(tables={'migrasi_modul':{'count':56,'sha256':'old'}},
        sequences={name:{'value':8} for name in operator.SEQUENCES},
        database_locale=['C.UTF-8'],data_hash_algorithm='unchanged',definitions=[],acl=[])
    before['tables'].update({'table_'+str(index):{'count':index,'sha256':str(index)}
                             for index in range(141)})
    for name in sorted(operator.CHANGED_FUNCTIONS):
        before['definitions'].append(['function',name+'(p jsonb)',
            ['lajur_pilot_owner',name.startswith('simpan'),['search_path=pg_catalog'],'old']])
    after = deepcopy(before)
    after['tables']['migrasi_modul'] = {'count':57,'sha256':'new'}
    for row in after['definitions']:
        row[2][-1] = 'new'
    for name in sorted(operator.NEW_FUNCTIONS):
        after['definitions'].append(['function',name+'(p jsonb)',
            ['lajur_pilot_owner',name=='registri_ppn_pembelian60',['search_path=pg_catalog'],'new']])
        roles = {'lajur_pilot_owner'} | ({'lajur_pilot_identity','lajur_pilot_a',
                  'lajur_pilot_b','lajur_automation_executor'}
                  if name=='registri_ppn_pembelian60' else set())
        for role in sorted(roles):
            after['acl'].append(['function',name+'(p jsonb)',role,'lajur_pilot_owner','EXECUTE',False])
    return before,after


def synthetic_registry():
    rows = [[f'{index:04d}_fixture','a'*64] for index in range(4,60)]
    rows[-1] = operator.SOURCE_MODULE[:]
    return rows,rows+[['0060_ppn_pembelian','b'*64]]


def synthetic_config(kind):
    before,after = synthetic_registry()
    return dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation='1'*32,
        modules_before=before,modules_after=after,module_after=after[-1],
        core_sha256=operator.CORE_SHA,backup4_sha256=operator.BACKUP4_SHA,
        inherited69_sha256=operator.INHERITED_SHA,reviewed_backend_sha='c'*40,
        sql_sha256=hashlib.sha256(b'unit-only').hexdigest(),budget_seconds=90,
        rollback_min_reader='0060_ppn_pembelian',sequence_names_before=sorted(operator.SEQUENCES))


def patched_unit_pins():
    """Fake pins exist only inside unit patch scopes; no migration or operator runs."""
    stack = ExitStack()
    for name,value in dict(MODULE=['0060_ppn_pembelian','b'*64],
        REVIEWED_BACKEND_SHA='c'*40,CATALOG60='d'*64,SYSTEM_AFTER60='e'*64,
        SQL_RENDER_SHA=hashlib.sha256(b'unit-only').hexdigest()).items():
        stack.enter_context(patch.object(operator,name,value))
    return stack


class Metadata(unittest.TestCase):
    def test_exact_function_only_transition(self):
        before,after = snapshots()
        delta = operator.transition(before,after,allow_golden=True)
        self.assertEqual(len(delta['definitions']['removed']),7)
        self.assertEqual(len(delta['definitions']['added']),13)
        self.assertEqual(len(delta['acl']['added']),10)
        self.assertEqual(operator.transition(before,after,delta),delta)
        with self.assertRaisesRegex(RuntimeError,'golden|delta'):
            operator.transition(before,after)

    def test_old_rows_and_every_sequence_are_immutable(self):
        before,after = snapshots()
        mutations = [lambda value:value['tables']['table_1'].update(sha256='changed'),
            lambda value:value['tables'].pop('table_1'),
            lambda value:value['tables']['migrasi_modul'].update(count=58),
            lambda value:value['sequences'].pop(next(iter(value['sequences']))),
            lambda value:value['sequences'][next(iter(value['sequences']))].update(value=99),
            lambda value:value.update(database_locale=['other']),
            lambda value:value.update(data_hash_algorithm='projection')]
        for mutate in mutations:
            changed = deepcopy(after);mutate(changed)
            with self.subTest(mutate=mutate),self.assertRaises(RuntimeError):
                operator.transition(before,changed,allow_golden=True)

    def test_definition_delta_cannot_hide_other_object_or_security_change(self):
        before,after = snapshots()
        for row in (['column','jurnal.extra',['new']],['function','unrelated(p jsonb)',
                    ['lajur_pilot_owner',False,['search_path=pg_catalog'],'new']]):
            changed = deepcopy(after);changed['definitions'].append(row)
            with self.subTest(row=row),self.assertRaises(RuntimeError):
                operator.transition(before,changed,allow_golden=True)
        changed = deepcopy(after)
        changed['definitions'][0][2][1] = not changed['definitions'][0][2][1]
        with self.assertRaisesRegex(RuntimeError,'security settings'):
            operator.transition(before,changed,allow_golden=True)
        changed = deepcopy(after)
        helper = next(row for row in changed['definitions'] if row[1].startswith('_snapshot_pembelian60('))
        helper[2][2] = ['search_path=public']
        with self.assertRaisesRegex(RuntimeError,'security settings'):
            operator.transition(before,changed,allow_golden=True)

    def test_no_public_or_application_execute_on_private_helpers(self):
        before,after = snapshots()
        for grantee in ('PUBLIC','lajur_pilot_a','lajur_automation_executor'):
            changed = deepcopy(after)
            row = next(row for row in changed['acl'] if row[1].startswith('_snapshot_pembelian60('))
            row[2] = grantee
            with self.subTest(grantee=grantee),self.assertRaises(RuntimeError):
                operator.transition(before,changed,allow_golden=True)
        changed = deepcopy(after);changed['acl'][0][-1] = True
        with self.assertRaises(RuntimeError):
            operator.transition(before,changed,allow_golden=True)
        changed = deepcopy(before);changed['acl'].append(['function','old()','PUBLIC','owner','EXECUTE',False])
        with self.assertRaises(RuntimeError):
            operator.transition(changed,after,allow_golden=True)

    def test_registry_accepts_only_intact59_plus60(self):
        before,after = synthetic_registry()
        with patch.object(operator,'MODULE',after[-1]):
            self.assertEqual(operator.registry_contract(before,after),59)
            for source,target in ((before[:-1],after),(before,after+[['0061_extra','f'*64]])):
                with self.assertRaises(RuntimeError):operator.registry_contract(source,target)
            changed = deepcopy(after);changed[0][1] = 'f'*64
            with self.assertRaises(RuntimeError):operator.registry_contract(before,changed)


class RuntimeBoundaries(unittest.TestCase):
    def test_unpinned_source_cannot_prepare_or_run(self):
        with patch.object(operator,'REVIEWED_BACKEND_SHA',None):
            self.assertFalse(operator.pinned())
            with self.assertRaises(ValueError):bundle.prepare('beta',{})
            with self.assertRaisesRegex(RuntimeError,'pins'):
                operator.validate_config({},b'')
        for name in ('CATALOG60','SYSTEM_AFTER60','SQL_RENDER_SHA'):
            with patched_unit_pins(),patch.object(operator,name,None):
                self.assertFalse(operator.pinned())

    def test_fixture_requires_root_networkless_identity_and_no_railway(self):
        config = synthetic_config('fixture')
        config['fixture_attestation'] = dict(status='ATTESTED_OWNED_SYNTHETIC_CONTAINER',owner='root',
            network_mode='none',container_id='a'*64,
            image_id='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8')
        env = {'LAJUR_PEMBELIAN60_OPERATOR_FIXTURE':'SYNTHETIC_CORE_ONLY'}
        with patched_unit_pins(),patch.dict(os.environ,env,clear=True):
            self.assertEqual(operator.validate_config(config,b'unit-only'),59)
            for field,value in (('owner','other'),('network_mode','bridge'),('image_id','other')):
                changed = deepcopy(config);changed['fixture_attestation'][field] = value
                with self.subTest(field=field),self.assertRaises(RuntimeError):
                    operator.validate_config(changed,b'unit-only')
            with patch.dict(os.environ,{'RAILWAY_PROJECT_ID':operator.SCOPE['RAILWAY_PROJECT_ID']}),self.assertRaises(RuntimeError):
                operator.validate_config(config,b'unit-only')

    def test_beta_needs_fresh_reader_drain_and_reviewed_native_golden(self):
        before,after = snapshots()
        delta = operator.transition(before,after,allow_golden=True)
        config = synthetic_config('beta')
        config.update(status='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW',
            target=dict(operator.SCOPE,RAILWAY_DEPLOYMENT_ID='exact-deployment'),
            reader60_workers0_drained=True,reader60_flag0_on59_verified=True,
            operator60_rehearsal_pass=True,metadata_delta=delta)
        with patched_unit_pins(),patch.object(operator,'METADATA_59_SHA',operator.canonical_sha(delta)),patch.dict(os.environ,config['target'],clear=True):
            self.assertEqual(operator.validate_config(config,b'unit-only'),59)
            for field in ('reader60_workers0_drained','reader60_flag0_on59_verified','operator60_rehearsal_pass'):
                changed = deepcopy(config);changed[field] = False
                with self.subTest(field=field),self.assertRaises(RuntimeError):
                    operator.validate_config(changed,b'unit-only')
            for field,value in (('budget_seconds',91),('rollback_min_reader','0059_biaya_berulang_ppn'),
                                ('status','DRAFT_NOT_FOR_BETA'),('reviewed_backend_sha','f'*40)):
                changed = deepcopy(config);changed[field] = value
                with self.subTest(field=field),self.assertRaises(RuntimeError):
                    operator.validate_config(changed,b'unit-only')
            changed = deepcopy(config);changed['metadata_delta']['acl']['added'][0][-1] = True
            with self.assertRaises(RuntimeError):operator.validate_config(changed,b'unit-only')
            with patch.dict(os.environ,{'RAILWAY_ENVIRONMENT_ID':'other'}),self.assertRaises(RuntimeError):
                operator.validate_config(config,b'unit-only')

    def test_sealed_core_and_namespace_are_reused_without_mutation(self):
        root = Path(operator.__file__).parent
        original = (root/'maintenance_core.py').read_bytes()
        inherited = (root/'biaya69_maintenance.py').read_bytes()
        core,operation = operator.load_core()
        self.assertEqual(hashlib.sha256(original).hexdigest(),operator.CORE_SHA)
        self.assertEqual(hashlib.sha256(inherited).hexdigest(),operator.INHERITED_SHA)
        self.assertIsNot(core.backup_restore,operation.__globals__['backup_restore'])
        self.assertIs(core.frozen_operation.__globals__['backup_restore'],core.backup_restore)
        self.assertEqual((root/'maintenance_core.py').read_bytes(),original)
        self.assertEqual((root/'biaya69_maintenance.py').read_bytes(),inherited)
        self.assertEqual(operator.CODE,Path('/var/lib/postgresql/lajur-release-pembelian60/code'))

    def test_bootstrap_checks_every_sealed_dependency_before_execution(self):
        source = bundle.bootstrap('1'*64)
        compile(source,'bootstrap60','exec')
        self.assertIn('/lajur-release-pembelian60/code',source)
        self.assertLess(source.index("checked('biaya69_maintenance.py'"),source.index('exec(compile(main'))
        self.assertIn('migration0060.sql',source)
        for invalid in ('','1'*63,'x'*64,'0'*64,'../config'):
            with self.assertRaises(ValueError):bundle.bootstrap(invalid)


class FinalSource(unittest.TestCase):
    def test_reviewed_source_render_is_atomic_exact_and_deterministic(self):
        if not operator.pinned():
            self.skipTest('Final native source/renderer pins are not available yet')
        paths,rows,contracts = bundle.sources()
        raw = bundle.migration().encode()
        self.assertEqual(len(paths),57)
        self.assertEqual(rows[-1],operator.MODULE)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),operator.SQL_RENDER_SHA)
        self.assertEqual(raw,bundle.migration().encode())
        self.assertTrue(raw.startswith(b'\\set ON_ERROR_STOP on\nBEGIN;'))
        self.assertEqual(raw.count(b'COMMIT;'),1)
        self.assertIn(b"current_database() <> 'postgres'",raw)
        self.assertIn(b"current_setting('server_version_num') <> '180007'",raw)
        self.assertIn(b'AS apply_pembelian60 \\gset',raw)
        self.assertIn(paths[-1].read_bytes(),raw)
        self.assertIn(contracts[0].EXPECTED.encode(),raw)
        self.assertIn(contracts[1].EXPECTED.encode(),raw)

    def test_final_prepare_stays_draft_without_claiming_promotion(self):
        if not operator.pinned():
            self.skipTest('Final native source/renderer pins are not available yet')
        config,raw = bundle.prepare('beta',{'synthetic':'binding'},operation='1'*32)
        self.assertEqual(config['status'],'DRAFT_NOT_FOR_BETA')
        self.assertEqual(len(config['modules_before']),56)
        self.assertEqual(len(config['modules_after']),57)
        self.assertEqual(config['rollback_min_reader'],'0060_ppn_pembelian')
        for field in ('reader60_workers0_drained','reader60_flag0_on59_verified','operator60_rehearsal_pass'):
            self.assertNotIn(field,config)
        self.assertEqual(config['sql_sha256'],hashlib.sha256(raw).hexdigest())


if __name__ == '__main__':
    unittest.main()
