"""Pure0061 boundaries using invented unit schema, never the unfinished feature schema."""
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import os
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import rekonsiliasi61_bundle as bundle
import rekonsiliasi61_maintenance as operator

EMPTY = hashlib.sha256(b'').hexdigest()


def unit_policy():
    """Two arbitrary unit tables/three functions are not0061 feature expectations."""
    tables = frozenset(('unit61_rows','unit61_counter'))
    states = {name:dict(count=0,sha256=EMPTY,order='PK') for name in tables}
    definitions = [['table',name,['lajur_pilot_owner',True,True,None]] for name in sorted(tables)]
    definitions += [['column','unit61_rows.id',[1,'uuid',True,'','',None]],
        ['constraint','unit61_rows.unit_fk',['f',False,False,True,True,False,True,0,False,'FOREIGN KEY (...)']],
        ['policy','unit61_rows.tenant_scope',['PERMISSIVE',['public'],'ALL','tenant','tenant']],
        ['index','unit61_rows_key',['CREATE UNIQUE INDEX unit61_rows_key ...']]]
    function_names = ('unit61_private(p jsonb)','unit61_public(p jsonb)','unit61_registry()')
    for name in function_names:
        definitions.append(['function',name,['lajur_pilot_owner',name!='unit61_private(p jsonb)',
                                             ['search_path=pg_catalog'],'unit-new-body']])
    acl = []
    for name in sorted(tables):
        for privilege in ('SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER','MAINTAIN'):
            acl.append(['relation',name,'lajur_pilot_owner','lajur_pilot_owner',privilege,False])
    for grantee in ('lajur_pilot_a','lajur_pilot_b'):
        acl.append(['relation','unit61_rows',grantee,'lajur_pilot_owner','SELECT',False])
    for name in function_names:
        roles = ['lajur_pilot_owner']
        if name=='unit61_public(p jsonb)':roles += ['lajur_pilot_a','lajur_pilot_b']
        if name=='unit61_registry()':roles += ['lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity','lajur_automation_executor']
        for role in roles:acl.append(['function',name,role,'lajur_pilot_owner','EXECUTE',False])
    return dict(NEW_TABLES=tables,NEW_TABLE_STATES=states,
        REPLACED_FUNCTIONS=frozenset(('unit_predecessor(p jsonb)',)),ADDED_DEFINITIONS=definitions,
        ADDED_ACL=acl,PUBLIC_FUNCTIONS=frozenset(('unit61_public(p jsonb)',)),REGISTRY_FUNCTION='unit61_registry()')


def patched_policy(values=None):
    stack = ExitStack()
    for name,value in (values or unit_policy()).items():stack.enter_context(patch.object(operator,name,value))
    stack.enter_context(patch.object(operator,'SCHEMA_POLICY_SHA',operator.canonical_sha(operator.schema_policy())))
    return stack


def patched_pins():
    stack = patched_policy()
    for name,value in dict(MODULE=['0061_unit_only','b'*64],CONTRACT_MODULE='app.unit61_startup',
        REVIEWED_FEATURE_SHA='c'*40,CATALOG61='d'*64,SYSTEM_AFTER61='e'*64,CORE_AFTER61='9'*64,
        SQL_RENDER_SHA=hashlib.sha256(b'unit-only').hexdigest()).items():
        stack.enter_context(patch.object(operator,name,value))
    return stack


def snapshots():
    before = dict(tables={'migrasi_modul':dict(count=57,sha256='old',order='PK')},
        sequences={name:[8,True] for name in operator.SEQUENCES},database_locale=['C.UTF-8'],
        data_hash_algorithm='all columns raw OIDs unchanged',definitions=[['function','unit_predecessor(p jsonb)',
            ['lajur_pilot_owner',True,['search_path=pg_catalog'],'old-body']]],acl=[])
    before['tables'].update({'old_'+str(i):dict(count=i,sha256=str(i),order='PK') for i in range(141)})
    after = deepcopy(before);after['tables']['migrasi_modul']['count'] = 58
    after['tables']['migrasi_modul']['sha256'] = 'new'
    after['tables'].update(deepcopy(operator.NEW_TABLE_STATES))
    after['definitions'][0][2][-1] = 'new-body'
    after['definitions'] += deepcopy(operator.ADDED_DEFINITIONS)
    after['acl'] += deepcopy(operator.ADDED_ACL)
    return before,after


def registry():
    before = [[f'{i:04d}_unit','a'*64] for i in range(4,61)];before[-1] = operator.SOURCE_MODULE[:]
    return before,before+[operator.MODULE[:]]


def config(kind):
    before,after = registry()
    before_snapshot,after_snapshot = snapshots()
    delta = operator.transition(before_snapshot,after_snapshot,allow_golden=True)
    result = dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation='1'*32,budget_seconds=90,
        rollback_min_reader=operator.MODULE[0],module_after=operator.MODULE[:],modules_before=before,
        modules_after=after,tables_before=142,tables_after=operator.target_table_count(),
        checks_before=[['SELECT 1',1,'unit source']],checks_after=[['SELECT 1',1,'unit successor']],
        system_bindings_before=[['unit_system',1,'user','company',1,'sistem']],metadata_delta=delta,
        sequence_names_before=sorted(operator.SEQUENCES),sql_sha256=operator.SQL_RENDER_SHA,
        core_sha256=operator.CORE_SHA,backup4_sha256=operator.BACKUP4_SHA,
        core_catalog_before=operator.SOURCE_CORE_CATALOG,core_catalog_after=operator.CORE_AFTER61,
        dependency60_sha256=operator.DEPENDENCY60_SHA,inherited69_sha256=operator.INHERITED69_SHA,
        reviewed_feature_sha=operator.REVIEWED_FEATURE_SHA,schema_policy_sha256=operator.SCHEMA_POLICY_SHA,
        main_sha256='f'*64)
    if kind=='fixture':
        result['fixture_attestation'] = dict(status='ATTESTED_OWNED_SYNTHETIC_CONTAINER',owner='root',
            network_mode='none',container_id='a'*64,
            image_id='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8')
    else:
        result.update(status='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW',
            target=dict(operator.SCOPE,RAILWAY_DEPLOYMENT_ID='11111111-2222-4333-8444-555555555555'),
            reader61_workers0_drained=True,reader61_flag0_on60_verified=True,operator61_rehearsal_pass=True)
    return result


class DraftBoundaries(unittest.TestCase):
    @patch.object(operator,'CORE_AFTER61',None)
    @patch.object(operator,'SCHEMA_POLICY_SHA',None)
    def test_unknown_final_contract_cannot_render_prepare_or_run(self):
        self.assertFalse(operator.pinned())
        self.assertFalse(operator.policy_pinned())
        for call in (bundle.contracts,lambda:bundle.prepare('beta',{}),lambda:bundle.migration()):
            with self.assertRaises(ValueError):call()
        with self.assertRaisesRegex(RuntimeError,'Final reviewed'):
            operator.validate_config({},b'')

    def test_unknown_table_or_acl_policy_cannot_be_adopted_as_golden(self):
        with patch.object(operator,'NEW_TABLES',None):
            with self.assertRaisesRegex(RuntimeError,'not reviewed'):operator.transition({}, {},allow_golden=True)
        values = unit_policy();values['ADDED_ACL'] = None
        with ExitStack() as stack:
            for name,value in values.items():stack.enter_context(patch.object(operator,name,value))
            self.assertFalse(operator.policy_pinned())
            with self.assertRaisesRegex(RuntimeError,'not reviewed'):operator.schema_policy()

    def test_frozen60_to69_core_chain_is_reused_without_edit(self):
        root = Path(operator.__file__).parent
        originals = {name:(root/name).read_bytes() for name in
                     ('pembelian60_maintenance.py','biaya69_maintenance.py','maintenance_core.py')}
        self.assertEqual(hashlib.sha256(originals['pembelian60_maintenance.py']).hexdigest(),operator.DEPENDENCY60_SHA)
        core,operation = operator.load_core()
        self.assertIsNot(core.backup_restore,operation.__globals__['backup_restore'])
        self.assertIs(core.backup_restore,core.frozen_operation.__globals__['backup_restore'])
        for name,raw in originals.items():self.assertEqual((root/name).read_bytes(),raw)
        self.assertEqual(operator.CODE,Path('/var/lib/postgresql/lajur-release-rekonsiliasi61/code'))

    def test_bootstrap_checks_every_dependency_before_executing_new_adapter(self):
        text = bundle.bootstrap('1'*64);compile(text,'bootstrap61-unit','exec')
        for name in ('maintenance_core.py','biaya69_maintenance.py','pembelian60_maintenance.py','migration0061.sql'):
            self.assertLess(text.index("checked('"+name+"'"),text.index('exec(compile(main'))
        for invalid in ('','0'*64,'x'*64,'1'*63,'../file'):
            with self.assertRaises(ValueError):bundle.bootstrap(invalid)


class PolicyAndTransition(unittest.TestCase):
    def test_explicit_unit_policy_is_not_a_feature_count_assumption(self):
        with patched_policy(),patch.object(operator,'CORE_AFTER61',None):
            before,after = snapshots();delta = operator.transition(before,after,allow_golden=True)
            self.assertEqual(operator.target_table_count(),144)
            self.assertEqual(operator.transition(before,after,delta),delta)
            self.assertFalse(operator.pinned())
            with self.assertRaises(RuntimeError):operator.transition(before,after)

    def test_old_rows_or_any_sequence_must_not_change(self):
        with patched_policy():
            before,after = snapshots()
            mutations = [lambda value:value['tables']['old_1'].update(sha256='changed'),
                lambda value:value['tables'].pop('old_2'),lambda value:value['tables']['migrasi_modul'].update(count=59),
                lambda value:value['sequences'].pop(next(iter(value['sequences']))),
                lambda value:value['sequences'][next(iter(value['sequences']))].__setitem__(0,99),
                lambda value:value['sequences'].update(extra_sequence=[1,True]),
                lambda value:value.update(database_locale=['other']),
                lambda value:value.update(data_hash_algorithm='projection')]
            for mutate in mutations:
                changed = deepcopy(after);mutate(changed)
                with self.subTest(mutate=mutate),self.assertRaises(RuntimeError):
                    operator.transition(before,changed,allow_golden=True)

    def test_unexpected_new_table_row_or_metadata_is_rejected(self):
        with patched_policy():
            before,after = snapshots()
            for mutate in (lambda value:value['tables']['unit61_counter'].update(count=1),
                lambda value:value['tables'].update(extra=dict(count=0,sha256=EMPTY,order='PK')),
                lambda value:value['definitions'].append(['column','old_1.injected',[1]])):
                changed = deepcopy(after);mutate(changed)
                with self.assertRaises(RuntimeError):operator.transition(before,changed,allow_golden=True)

    def test_existing_function_security_and_old_acl_cannot_change(self):
        with patched_policy():
            before,after = snapshots();changed = deepcopy(after);changed['definitions'][0][2][1] = False
            with self.assertRaisesRegex(RuntimeError,'security settings'):
                operator.transition(before,changed,allow_golden=True)
            changed_before = deepcopy(before);changed_before['acl'].append(['function','old()', 'PUBLIC','owner','EXECUTE',False])
            with self.assertRaisesRegex(RuntimeError,'Existing privileges'):
                operator.transition(changed_before,after,allow_golden=True)

    def test_extra_acl_is_rejected_even_with_supplied_golden(self):
        with patched_policy():
            before,after = snapshots();changed = deepcopy(after)
            changed['acl'].append(['function','unit61_private(p jsonb)','lajur_pilot_a','lajur_pilot_owner','EXECUTE',False])
            with self.assertRaisesRegex(RuntimeError,'privilege addition'):
                operator.transition(before,changed,expected_delta={'not':'authorization'},allow_golden=True)

    def test_even_allowlist_cannot_authorize_public_dml_or_private_execute(self):
        for row in (
            ['function','unit61_private(p jsonb)','PUBLIC','lajur_pilot_owner','EXECUTE',False],
            ['function','unit61_private(p jsonb)','lajur_pilot_a','lajur_pilot_owner','EXECUTE',False],
            ['relation','unit61_rows','lajur_pilot_b','lajur_pilot_owner','INSERT',False],
            ['relation','unit61_rows','lajur_pilot_identity','lajur_pilot_owner','SELECT',False],
            ['function','unit61_registry()','lajur_pilot_a','lajur_pilot_owner','EXECUTE',True]):
            values = unit_policy();values['ADDED_ACL'].append(row)
            with ExitStack() as stack:
                for name,value in values.items():stack.enter_context(patch.object(operator,name,value))
                with self.subTest(row=row),self.assertRaises(RuntimeError):operator.schema_policy()

    def test_unreviewed_counter_seed_unlisted_table_and_new_sequence_are_held(self):
        for mutate in (
            lambda value:value['NEW_TABLE_STATES']['unit61_counter'].update(count=2,sha256='a'*64),
            lambda value:value['ADDED_DEFINITIONS'].append(['sequence','unit61_extra',[1,1]]),
            lambda value:value['ADDED_DEFINITIONS'].append(['table','unlisted',['lajur_pilot_owner',True,True,None]])):
            values=unit_policy();mutate(values)
            with ExitStack() as stack:
                for name,value in values.items():stack.enter_context(patch.object(operator,name,value))
                with self.assertRaises(RuntimeError):operator.schema_policy()


class CoreVersionPairs(unittest.TestCase):
    def test_core_contract_requires_exact_successor_and_separate_source_pin(self):
        with patched_pins():
            successor=SimpleNamespace(CORE_AFTER=operator.CORE_AFTER61)
            self.assertEqual(bundle.core_contract(successor),(bundle.EXPECTED_BASE,'9'*64))
            for value in (None,'0'*64,bundle.EXPECTED_BASE,'8'*64):
                with self.subTest(core=value),self.assertRaises(ValueError):
                    bundle.core_contract(SimpleNamespace(CORE_AFTER=value))
            with patch.object(operator,'SOURCE_CORE_CATALOG','7'*64),self.assertRaises(ValueError):
                bundle.core_contract(successor)
            with patch.object(operator,'CORE_AFTER61',None):
                self.assertFalse(operator.pinned())
                with self.assertRaises(ValueError):bundle.core_contract(successor)
            with patch.object(operator,'CORE_AFTER61',bundle.EXPECTED_BASE):
                self.assertFalse(operator.pinned())
                with self.assertRaises(ValueError):bundle.core_contract(SimpleNamespace(CORE_AFTER=bundle.EXPECTED_BASE))

    def test_renderer_binds_each_registry_to_its_core_and_repeat_uses_after(self):
        with patched_pins():
            source=SimpleNamespace(catalogue_checks=lambda:iter([('SELECT source60',(),True)]))
            successor=SimpleNamespace(VERSION=operator.MODULE[0],MIGRATION_SHA=operator.MODULE[1],
                CORE_AFTER=operator.CORE_AFTER61,FOOTPRINT='SELECT footprint61',
                catalogue_checks=lambda:iter([('SELECT successor61',(),True)]))
            before,after=registry()
            paths=[SimpleNamespace(read_text=lambda:'-- unit-only0061 DDL')]
            with patch.object(bundle,'sources',return_value=(paths,after,(source,successor))):
                raw=bundle.migration()
                old,new=bundle.registry_mismatch(before),bundle.registry_mismatch(after)
                source_bad=bundle.state_mismatch(old,bundle.EXPECTED_BASE)
                successor_bad=bundle.state_mismatch(new,operator.CORE_AFTER61)
                initial=raw.split('DO $registry61$',1)[1].split('END $registry61$;',1)[0]
                before_sql=raw.split('DO $before60$',1)[1].split('END $before60$;',1)[0]
                after_sql=raw.split('DO $after61$',1)[1].split('END $after61$;',1)[0]
                self.assertIn('IF ('+source_bad+'AND'+successor_bad+')',initial)
                # Exercise the rendered SQL boolean predicate without a database.
                # Only static boolean/scalar subqueries are replaced; actual AND/OR
                # grouping remains, so crossed registry/core pairs cannot pass.
                predicate=initial.split('IF ',1)[1].rsplit(' THEN RAISE EXCEPTION',1)[0]
                for state in ('source60','successor61','unknown'):
                    for observed in (bundle.EXPECTED_BASE,operator.CORE_AFTER61,None,'unexpected'):
                        for index_ready in (True,False):
                            expression=predicate.replace('('+old+')',repr(state!='source60'))
                            expression=expression.replace('('+new+')',repr(state!='successor61'))
                            expression=expression.replace('('+bundle.BASE_CATALOG+')',repr(observed))
                            expression=expression.replace('('+bundle.INDEX_READY+')',repr(index_ready))
                            expression=expression.replace('IS DISTINCT FROM','!=').replace('AND',' and ').replace('OR',' or ')
                            expression=expression.replace('true','True')
                            rejected=eval('('+expression+')',{'__builtins__':{}},{})
                            valid=index_ready and ((state=='source60' and observed==bundle.EXPECTED_BASE)
                                or (state=='successor61' and observed==operator.CORE_AFTER61))
                            with self.subTest(state=state,core=observed,index_ready=index_ready):
                                self.assertEqual(rejected,not valid)
                self.assertIn('IF '+source_bad+'OR',before_sql)
                self.assertNotIn(operator.CORE_AFTER61,before_sql)
                self.assertIn('IF '+successor_bad+'OR',after_sql)
                self.assertNotIn(bundle.EXPECTED_BASE,after_sql)
                # The static target/core0001..0003 guard does not reject a valid61 core.
                prefix=bundle.core_guard()
                self.assertTrue(raw.startswith(prefix))
                self.assertNotIn(bundle.BASE_CATALOG,prefix)
                self.assertNotIn(bundle.EXPECTED_BASE,prefix)
                # An existing61 marker skips only DDL, never its exact after checks.
                self.assertLess(raw.index('\\endif'),raw.index('DO $after61$'))
                digest=hashlib.sha256(raw.encode()).hexdigest()
                with patch.object(operator,'SQL_RENDER_SHA',digest):
                    cfg,rendered=bundle.prepare('fixture',{},fixture_attestation={})
                self.assertEqual(rendered,raw.encode())
                self.assertIn([bundle.BASE_CATALOG,bundle.EXPECTED_BASE,'ledger base60'],cfg['checks_before'])
                self.assertIn([bundle.BASE_CATALOG,operator.CORE_AFTER61,'ledger base61'],cfg['checks_after'])
                self.assertNotIn([bundle.BASE_CATALOG,bundle.EXPECTED_BASE,'ledger base60'],cfg['checks_after'])
                self.assertEqual(cfg['core_catalog_before'],bundle.EXPECTED_BASE)
                self.assertEqual(cfg['core_catalog_after'],operator.CORE_AFTER61)

    def test_configuration_cannot_swap_or_widen_paired_core_pins(self):
        with patched_pins(),patch.dict(os.environ,{'LAJUR_REKONSILIASI61_OPERATOR_FIXTURE':'SYNTHETIC_CORE_ONLY'},clear=True):
            cfg=config('fixture')
            self.assertEqual(operator.validate_config(cfg,b'unit-only'),60)
            for field,wrong in (('core_catalog_before',operator.CORE_AFTER61),
                    ('core_catalog_after',operator.SOURCE_CORE_CATALOG),('core_catalog_after',None),
                    ('core_catalog_after',[operator.SOURCE_CORE_CATALOG,operator.CORE_AFTER61])):
                changed=deepcopy(cfg);changed[field]=wrong
                with self.subTest(field=field,wrong=wrong),self.assertRaisesRegex(RuntimeError,'identity differs'):
                    operator.validate_config(changed,b'unit-only')


class Configuration(unittest.TestCase):
    def test_fixture_has_exact_identity_and_cannot_carry_unknown_fields(self):
        with patched_pins(),patch.dict(os.environ,{'LAJUR_REKONSILIASI61_OPERATOR_FIXTURE':'SYNTHETIC_CORE_ONLY'},clear=True):
            cfg=config('fixture');self.assertEqual(operator.validate_config(cfg,b'unit-only'),60)
            for key,value in (('unknown_writer','anything'),('target',dict(operator.SCOPE))):
                changed=deepcopy(cfg);changed[key]=value
                with self.assertRaisesRegex(RuntimeError,'unknown'):operator.validate_config(changed,b'unit-only')
            changed=deepcopy(cfg);changed['kind']='production'
            with self.assertRaises(RuntimeError):operator.validate_config(changed,b'unit-only')
            changed=deepcopy(cfg);changed['fixture_attestation']['network_mode']='bridge'
            with self.assertRaises(RuntimeError):operator.validate_config(changed,b'unit-only')
            with patch.dict(os.environ,{'RAILWAY_PROJECT_ID':operator.SCOPE['RAILWAY_PROJECT_ID']}),self.assertRaises(RuntimeError):
                operator.validate_config(cfg,b'unit-only')

    def test_beta_requires_actual_deployment_drain_golden_and_reader61(self):
        with patched_pins():
            cfg=config('beta');golden=operator.canonical_sha(cfg['metadata_delta'])
            with patch.object(operator,'METADATA_60_SHA',golden),patch.dict(os.environ,cfg['target'],clear=True):
                self.assertEqual(operator.validate_config(cfg,b'unit-only'),60)
                mutations=[lambda value:value.update(rollback_min_reader=operator.SOURCE_MODULE[0]),
                    lambda value:value.update(budget_seconds=91),lambda value:value.update(status='DRAFT_NOT_FOR_BETA'),
                    lambda value:value.update(tables_after=148),lambda value:value.update(reader61_flag0_on60_verified=False),
                    lambda value:value.update(reader61_workers0_drained=False),lambda value:value.update(operator61_rehearsal_pass=False),
                    lambda value:value['target'].update(RAILWAY_DEPLOYMENT_ID=None),
                    lambda value:value['target'].update(RAILWAY_SERVICE_ID='other')]
                for mutate in mutations:
                    changed=deepcopy(cfg);mutate(changed)
                    with self.subTest(mutate=mutate),self.assertRaises(RuntimeError):operator.validate_config(changed,b'unit-only')
                changed=deepcopy(cfg);changed['metadata_delta']['acl']['added'][0][-1]=True
                with self.assertRaises(RuntimeError):operator.validate_config(changed,b'unit-only')

    def test_missing_maintenance_preparation_stops_before_frozen_engine(self):
        with patched_pins(),patch.dict(os.environ,{'LAJUR_REKONSILIASI61_OPERATOR_FIXTURE':'SYNTHETIC_CORE_ONLY'},clear=True):
            cfg=config('fixture');engine=Mock()
            with patch.object(operator,'load_core',return_value=(Mock(),engine)), \
                 patch.object(operator,'_shared_namespace',side_effect=RuntimeError('Namespace not prepared')), \
                 patch.object(operator.os,'getuid',return_value=999), \
                 patch.object(operator.os,'getgid',return_value=999), \
                 patch.object(operator.os.path,'ismount',return_value=True):
                with self.assertRaisesRegex(RuntimeError,'not prepared'):operator.run(cfg,b'unit-only')
            engine.assert_not_called()

    def test_registry_keeps_all57_source_hashes_and_one_exact61_marker(self):
        with patched_pins():
            before,after=registry();self.assertEqual(operator.registry_contract(before,after),60)
            for source,target in ((before[:-1],after),(before,after+[['0062_other','f'*64]])):
                with self.assertRaises(RuntimeError):operator.registry_contract(source,target)
            changed=deepcopy(after);changed[0][1]='e'*64
            with self.assertRaises(RuntimeError):operator.registry_contract(before,changed)


class FinalStaticContract(unittest.TestCase):
    def test_reviewed_native_policy_has_only_sql_declared_surface(self):
        self.assertTrue(operator.pinned())
        source,successor=bundle.contracts()
        self.assertEqual(source.VERSION,operator.SOURCE_MODULE[0])
        self.assertEqual(successor.CORE_AFTER,operator.CORE_AFTER61)
        raw=(bundle.ROOT/'migrations'/str(operator.MODULE[0]+'.sql')).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),operator.MODULE[1])
        policy=operator.schema_policy()
        self.assertEqual(len(policy['new_tables']),8)
        self.assertEqual(len(policy['added_definitions']),270)
        self.assertEqual(len(policy['added_acl']),98)
        self.assertEqual(policy['replaced_functions'],[])
        self.assertEqual({name.split('(',1)[0]for name in policy['public_functions']},
            {'kas_bank_manual7','kas_bank_cocok7','kas_bank_batal7','kas_bank_bukti_ubah7'})
        functions={row[1].split('(',1)[0]for row in policy['added_definitions']if row[0]=='function'}
        self.assertEqual(len(functions),11)
        self.assertTrue(all(not(row[2]=='lajur_automation_executor')for row in policy['added_acl']))

    def test_final_renderer_and_golden_are_exact_and_missing_guard_fails(self):
        raw=bundle.migration().encode()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),operator.SQL_RENDER_SHA)
        # Golden consists only of the source-reviewed additions, no old mutation.
        golden=dict(definitions=dict(removed=[],added=deepcopy(operator.ADDED_DEFINITIONS)),
                    acl=dict(removed=[],added=deepcopy(operator.ADDED_ACL)))
        operator._narrow_delta(golden)
        # Stored golden also binds the actual canonical engine row order.
        self.assertEqual(operator.canonical_sha(golden),operator.METADATA_60_SHA)
        damaged=deepcopy(golden)
        damaged['definitions']['added']=[r for r in damaged['definitions']['added']
            if(r[0],r[1])!=('trigger','rekening.kas_bank_jaga_induk7')]
        with self.assertRaisesRegex(RuntimeError,'Unreviewed new metadata'):operator._narrow_delta(damaged)
        damaged=deepcopy(golden)
        damaged['acl']['added'].append(['function','_kas_bank_nomor7(t uuid, d date, k text)',
            'lajur_pilot_a','lajur_pilot_owner','EXECUTE',False])
        with self.assertRaisesRegex(RuntimeError,'Unreviewed privilege'):operator._narrow_delta(damaged)


if __name__=='__main__':
    unittest.main()
