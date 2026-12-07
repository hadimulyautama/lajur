"""Pure successor/operator boundary checks; no PostgreSQL, backup or Docker."""
import ast
import copy
import hashlib
import io
import importlib.util
import json
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('biaya69_maintenance_tested',ROOT/'tools/biaya69_maintenance.py')
operator=importlib.util.module_from_spec(spec);spec.loader.exec_module(operator)
CORE=(ROOT/'tools/maintenance_core.py').read_bytes()


def facts(version=56):
    empty={'count':0,'sha256':hashlib.sha256(b'').hexdigest(),'order':'PK'}
    tables={'old'+str(i):dict(empty)for i in range(136)}
    tables['migrasi_modul']=dict(empty,count=version-3)
    before={'tables':tables,'sequences':{n:[i+7,True]for i,n in enumerate(sorted(operator.SEQUENCES))},'database_locale':['UTF8'],'data_hash_algorithm':'same','definitions':[['old definition']],'acl':[['old acl']]}
    after=copy.deepcopy(before);after['tables']['migrasi_modul']['count']=55
    after['tables'].update({n:dict(empty)for n in operator.NEW_TABLES})
    after['definitions'].append(['new definition']);after['acl'].append(['new entry'])
    return before,after


def config(kind='fixture',version=56):
    rows=[[str(v).zfill(4)+'_baseline','a'*64]for v in range(4,57)]
    after=rows+copy.deepcopy(operator.MODULES)
    before=copy.deepcopy(after[:version-3])
    data=b'exact-render'
    value={'kind':kind,'operation':'1'*32,'modules_before':before,'modules_after':after,'module_after':operator.MODULES[-1],'core_sha256':operator.CORE_SHA,'backup4_sha256':operator.BACKUP4_SHA,'sql_sha256':hashlib.sha256(data).hexdigest(),'budget_seconds':90,'rollback_min_reader':'0058_biaya_berulang','sequence_names_before':sorted(operator.SEQUENCES),'fixture_attestation':{'status':'ATTESTED_OWNED_SYNTHETIC_CONTAINER','owner':'root','network_mode':'none','container_id':'a'*64,'image_id':'sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8'}}
    return value,data


class Bridge(unittest.TestCase):
    def test_frozen_source_and_exact_two_literal_delta(self):
        changed=operator.successor_backup_source(CORE)
        text=CORE.decode();node=next(n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef)and n.name=='backup_restore')
        before='\n'.join(text.splitlines()[node.lineno-1:node.end_lineno])+'\n'
        for old,new in reversed(operator.BACKUP_ANCHORS):
            self.assertEqual(changed.count(new),1);changed=changed.replace(new,old)
        self.assertEqual(changed,before)
        self.assertEqual(hashlib.sha256(CORE).hexdigest(),operator.CORE_SHA)

    def test_changed_core_rejected_before_compilation(self):
        with self.assertRaisesRegex(ValueError,'core differs'):
            operator.successor_backup_source(CORE+b'\n')

    def test_changed_successor_pin_rejected(self):
        with patch.object(operator,'BACKUP4_SHA','f'*64),self.assertRaisesRegex(ValueError,'successor differs'):
            operator.successor_backup_source(CORE)

    def test_only_local_backup_dependency_changes_not_frozen_namespace(self):
        stub=types.ModuleType('psycopg');stub.sql=object()
        with patch.dict(sys.modules,{'psycopg':stub}):core,operation=operator.load_core()
        self.assertIs(operation.__code__,core.frozen_operation.__code__)
        self.assertIs(core.frozen_operation.__globals__['backup_restore'],core.backup_restore)
        differences={k for k in operation.__globals__ if operation.__globals__[k]is not core.frozen_operation.__globals__[k]}
        self.assertEqual(differences,{'backup_restore'})
        self.assertEqual(operation.__kwdefaults__,core.frozen_operation.__kwdefaults__)
        for name in('snapshot','read_snapshot','quarantine_restore','freeze','unfreeze','system_bindings41','system_security41'):
            self.assertIs(operation.__globals__['backup_restore'].__globals__[name],getattr(core,name))


class Transition(unittest.TestCase):
    def test_both_supported_source_versions(self):
        for version in(56,57):
            before,after=facts(version);delta=operator.transition(before,after,allow_golden=True)
            self.assertEqual(operator.transition(before,after,delta),delta)
            cfg,_=config(version=version)
            self.assertEqual(operator.registry_contract(cfg['modules_before'],cfg['modules_after']),version)

    def test_no_golden_is_not_accepted_for_promotion(self):
        with self.assertRaisesRegex(RuntimeError,'metadata delta required'):
            operator.transition(*facts())

    def test_no_fact_sequence_schema_or_acl_drift(self):
        for kind in('fact','newfact','sequence','unknownsequence','missingtable','acl','locale'):
            before,after=facts();delta=operator.transition(before,after,allow_golden=True)
            if kind=='fact':after['tables']['old0']['count']=1
            elif kind=='newfact':after['tables'][sorted(operator.NEW_TABLES)[0]]['count']=1
            elif kind=='sequence':after['sequences'][sorted(operator.SEQUENCES)[0]][0]+=1
            elif kind=='unknownsequence':
                old=sorted(operator.SEQUENCES)[0];after['sequences']['intruder']=after['sequences'].pop(old);before['sequences']['intruder']=before['sequences'].pop(old)
            elif kind=='missingtable':after['tables'].pop(sorted(operator.NEW_TABLES)[0])
            elif kind=='acl':after['acl'].append(['unexpected grant'])
            else:after['database_locale']=['other']
            with self.subTest(kind=kind),self.assertRaises(RuntimeError):operator.transition(before,after,delta)

    def test_existing_hashes_and_unknown_registry_rejected(self):
        cfg,_=config();cfg['modules_after'][0][1]='b'*64
        with self.assertRaisesRegex(RuntimeError,'source hashes changed'):operator.registry_contract(cfg['modules_before'],cfg['modules_after'])
        cfg,_=config();cfg['modules_before'].pop()
        with self.assertRaises(RuntimeError):operator.registry_contract(cfg['modules_before'],cfg['modules_after'])


class Sealing(unittest.TestCase):
    def test_unreviewed_default_cannot_run_or_touch_core(self):
        with patch.object(operator,'SQL_RENDER_SHA','0'*64):
            self.assertFalse(operator.pinned())
            with patch.object(operator,'load_core')as load,self.assertRaisesRegex(RuntimeError,'renderer pins'):
                operator.run({},b'')
        load.assert_not_called()

    def test_fixture_needs_attestation_and_no_railway(self):
        cfg,data=config()
        with patch.object(operator,'SQL_RENDER_SHA',cfg['sql_sha256']),patch.dict(os.environ,{'LAJUR_BIAYA69_OPERATOR_FIXTURE':'SYNTHETIC_CORE_ONLY'},clear=True):
            self.assertEqual(operator.validate_config(cfg,data),56)
            cfg['fixture_attestation']['network_mode']='bridge'
            with self.assertRaisesRegex(RuntimeError,'attested'):operator.validate_config(cfg,data)
            cfg,data=config()
            with patch.dict(os.environ,{'RAILWAY_PROJECT_ID':'anything'}),self.assertRaisesRegex(RuntimeError,'synthetic'):operator.validate_config(cfg,data)

    def test_source_sql_rollback_and_unknown_sequence_rejected(self):
        cfg,data=config()
        with patch.object(operator,'SQL_RENDER_SHA',cfg['sql_sha256']),patch.dict(os.environ,{'LAJUR_BIAYA69_OPERATOR_FIXTURE':'SYNTHETIC_CORE_ONLY'},clear=True):
            with self.assertRaisesRegex(RuntimeError,'rendered SQL'):operator.validate_config(cfg,data+b'changed')
            cfg['rollback_min_reader']='0056_penjualan_entrypoint'
            with self.assertRaisesRegex(RuntimeError,'rollback reader'):operator.validate_config(cfg,data)
            cfg,data=config();cfg['sequence_names_before'][0]='unknown'
            with self.assertRaisesRegex(RuntimeError,'baseline sequence'):operator.validate_config(cfg,data)

    def test_beta_requires_exact_target_drain_rehearsal_and_source_golden(self):
        cfg,data=config('beta');cfg.update(status='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW',target=dict(operator.SCOPE,RAILWAY_DEPLOYMENT_ID='exact'),reader58_workers0_drained=True,operator58_rehearsal_pass=True,metadata_delta={'fixture':'reviewed'})
        with patch.object(operator,'SQL_RENDER_SHA',cfg['sql_sha256']),patch.dict(os.environ,cfg['target'],clear=True):
            with self.assertRaisesRegex(RuntimeError,'golden'):operator.validate_config(cfg,data)
            with patch.object(operator,'METADATA_56_SHA',operator.canonical_sha(cfg['metadata_delta'])):
                self.assertEqual(operator.validate_config(cfg,data),56)
                cfg['reader58_workers0_drained']=False
                with self.assertRaisesRegex(RuntimeError,'drain'):operator.validate_config(cfg,data)
                cfg['reader58_workers0_drained']=True;cfg['target']['RAILWAY_SERVICE_ID']='other'
                with self.assertRaisesRegex(RuntimeError,'service/deployment'):operator.validate_config(cfg,data)


class MigrationProcess(unittest.TestCase):
    def test_jit_disabled_only_on_migration_child_with_same_sql_and_timeouts(self):
        class Observed(RuntimeError):pass
        class PrivateOutput:
            def __truediv__(self,name):
                self.name=name;return self
            def open(self,mode):
                self.assert_mode=mode;stream=io.BytesIO();stream.name='mock-private-output';return stream
        out=PrivateOutput()
        run_pg=Mock(side_effect=Observed)
        core=types.SimpleNamespace(system_bindings41=Mock(return_value=[]),
            system_security41=Mock(return_value={}),record=Mock(),run_pg=run_pg)
        cfg,_=config()
        with patch.object(operator.os,'chmod'),self.assertRaises(Observed):
            operator.callback(core,cfg,b'exact-sealed-sql')(None,{},out,123.0)
        self.assertEqual(run_pg.call_count,1)
        args,kwargs=run_pg.call_args
        self.assertEqual(args[2:4],('migration57to58',123.0))
        self.assertEqual(kwargs['data'],b'exact-sealed-sql')
        self.assertEqual(kwargs['env'],{'PATH':'/usr/bin:/bin',
            'PGOPTIONS':'-c default_transaction_read_only=off -c lock_timeout=5000 -c statement_timeout=30000 -c jit=off',
            'LC_ALL':'C.UTF-8'})
        self.assertEqual(args[0],['/usr/lib/postgresql/18/bin/psql','-X','-w','-v',
            'ON_ERROR_STOP=1','-h','/var/run/postgresql','-U','postgres','-d','postgres'])
        self.assertEqual(out.assert_mode,'xb')
        self.assertTrue(kwargs['stdout'].closed)


if __name__=='__main__':unittest.main()
