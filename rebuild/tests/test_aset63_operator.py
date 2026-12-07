"""Pure atomic operator tests with invented schema facts; never opens a DB."""
from contextlib import ExitStack
from copy import deepcopy
import hashlib,json,os,sys,tempfile,types,unittest
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import aset63_maintenance as op
import aset63_bundle as bundle
EMPTY=hashlib.sha256(b'').hexdigest()


def policy():
 names=set(op.PUBLIC_NAMES|op.IDENTITY_NAMES|op.SYSTEM_NAMES)
 names|={f'unit_private_{i}'for i in range(52-len(names))}
 funcs={name:name+'()'for name in names}
 definitions=[['table',name,['lajur_pilot_owner',True,True,None]]for name in sorted(op.NEW_TABLES)]
 definitions +=[['function',identity,['lajur_pilot_owner',True,['search_path=pg_catalog'],'1'*32]]for identity in sorted(funcs.values())]
 acl=[]
 for table in sorted(op.NEW_TABLES):
  for privilege in('SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER','MAINTAIN'):
   acl.append(['relation',table,'lajur_pilot_owner','lajur_pilot_owner',privilege,False])
 for name,identity in funcs.items():
  roles=['lajur_pilot_owner']
  if name in op.PUBLIC_NAMES:roles+=['lajur_pilot_a','lajur_pilot_b']
  if name in op.IDENTITY_NAMES:roles+=['lajur_pilot_identity']
  if name in op.SYSTEM_NAMES:roles+=['lajur_automation_executor']
  for role in roles:acl.append(['function',identity,role,'lajur_pilot_owner','EXECUTE',False])
 return dict(added_definitions=definitions,added_acl=acl,
  public_functions=sorted(funcs[n]for n in op.PUBLIC_NAMES),identity_functions=sorted(funcs[n]for n in op.IDENTITY_NAMES),system_functions=sorted(funcs[n]for n in op.SYSTEM_NAMES))


def snapshots(p):
 before=dict(tables={'migrasi_modul':dict(count=58,sha256='a'*64,order='PK')},
  sequences={name:[8,True]for name in op.SEQUENCES},database_locale=['unit_UTF8'],data_hash_algorithm='unit-old-facts',
  definitions=[['function',name,['lajur_pilot_owner',True,['search_path=pg_catalog'],'0'*32]]for name in sorted(op.REPLACED_FUNCTIONS)],acl=[])
 before['tables'].update({f'old_{i}':dict(count=i,sha256=str(i),order='PK')for i in range(149)})
 after=deepcopy(before);after['tables']['migrasi_modul']=dict(count=60,sha256='b'*64,order='PK')
 after['tables'].update({name:dict(count=0,sha256=EMPTY,order='PK')for name in op.NEW_TABLES})
 for row in after['definitions']:row[2][-1]='2'*32
 after['definitions']+=deepcopy(p['added_definitions']);after['acl']+=deepcopy(p['added_acl'])
 return before,after


def pinned():
 stack=ExitStack();p=policy();stack.enter_context(patch.object(op,'SCHEMA_POLICY',p))
 stack.enter_context(patch.object(op,'SCHEMA_POLICY_SHA',op.canonical_sha(op.schema_policy())))
 before,after=snapshots(p)
 for name,value in dict(SOURCE_METADATA_SHA=op.metadata_digest(before),DIRECT_GOLDEN_SHA=op.canonical_sha(op.metadata_delta(before,after)),SQL_RENDER_SHA=hashlib.sha256(b'unit sql').hexdigest()).items():stack.enter_context(patch.object(op,name,value))
 return stack


def registries():
 before=[[f'{n:04d}_unit','a'*64]for n in range(4,62)];before[-1]=op.SOURCE_MODULE[:]
 return deepcopy(before),deepcopy(before+[op.MODULES[0][:]]),deepcopy(before+op.MODULES)


def config():
 before,middle,after=registries();a,b=snapshots(op.SCHEMA_POLICY)
 return dict(kind='fixture',status='DRAFT_NOT_FOR_BETA',operation='a'*32,budget_seconds=90,
  rollback_min_reader=op.MODULES[-1][0],modules_before=before,modules_62=middle,modules_after=after,
  tables_before=150,tables_after=172,sequence_names=sorted(op.SEQUENCES),
  checks_before=[['SELECT 1',1,'unit source']for _ in range(56)],checks_62=[['SELECT 1',1,'unit62']for _ in range(58)],checks_after=[['SELECT 1',1,'unit63']for _ in range(59)],
  system_bindings_before=[['lajur_sistem_unit_a',101,'user-a','company-a'],['lajur_sistem_unit_b',102,'user-b','company-b']],
  metadata_delta=op.metadata_delta(a,b),schema_policy_sha256=op.SCHEMA_POLICY_SHA,source_metadata_sha256=op.SOURCE_METADATA_SHA,
  direct_golden_sha256=op.DIRECT_GOLDEN_SHA,sql_sha256=op.SQL_RENDER_SHA,dependencies=op.dependencies(),main_sha256='f'*64,
  source_app_sha='c'*40,source_db_sha='d'*40,fixture_attestation=dict(status='ATTESTED_OWNED_SYNTHETIC_CONTAINER',owner='root',network_mode='none',container_id='e'*64,
   image_id='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8'))


class PinAndPolicy(unittest.TestCase):
 def test_unreviewed_direct_golden_blocks_before_engine(self):
  with pinned():
   self.assertTrue(op.pinned())
   with patch.object(op,'DIRECT_GOLDEN_SHA',None),patch.object(op,'load_engine')as engine:
    self.assertFalse(op.pinned())
    with self.assertRaisesRegex(RuntimeError,'Direct native'):op.run({},b'')
    engine.assert_not_called()

 def test_frozen_backup_is_authenticated_four_sequence_callable(self):
  paths={name:Path(op.__file__).with_name(name).read_bytes()for name in op.dependencies()}
  core,operation,backup4=op.load_engine()
  self.assertIs(backup4,operation.__globals__['backup_restore'])
  self.assertIsNot(backup4,core.backup_restore)
  for name,raw in paths.items():self.assertEqual(Path(op.__file__).with_name(name).read_bytes(),raw)

 def test_direct_transition_passes_with_old_facts_and_empty22(self):
  with pinned():
   before,after=snapshots(op.SCHEMA_POLICY)
   self.assertEqual(op.canonical_sha(op.transition(before,after)),op.DIRECT_GOLDEN_SHA)
   self.assertEqual(len(after['tables']),172)

 def test_old_facts_sequences_or_nonempty_new_asset_data_rejected(self):
  with pinned():
   before,after=snapshots(op.SCHEMA_POLICY)
   mutations=[lambda v:v['tables']['old_1'].update(sha256='altered'),lambda v:v['tables'][next(iter(op.NEW_TABLES))].update(count=1),
    lambda v:v['sequences'][next(iter(op.SEQUENCES))].__setitem__(0,9),lambda v:v['tables']['migrasi_modul'].update(count=59),
    lambda v:v['tables'].update(unknown=dict(count=0,sha256=EMPTY,order='PK'))]
   for change in mutations:
    value=deepcopy(after);change(value)
    with self.assertRaises(RuntimeError):op.transition(before,value)

 def test_union_or_unreviewed_metadata_not_adopted(self):
  with pinned():
   before,after=snapshots(op.SCHEMA_POLICY)
   with patch.object(op,'DIRECT_GOLDEN_SHA','e'*64),self.assertRaisesRegex(RuntimeError,'Direct native'):op.transition(before,after)
   before['definitions'].append(['function','foreign()',['owner',False,[],'0'*32]])
   with self.assertRaisesRegex(RuntimeError,'source61 metadata'):op.transition(before,after)

 def test_even_rehashed_policy_cannot_grant_dml_public_or_human_monthly_post(self):
  badrows=[['relation',next(iter(op.NEW_TABLES)),'lajur_pilot_a','lajur_pilot_owner','INSERT',False],
   ['function','unit_private_0()','PUBLIC','lajur_pilot_owner','EXECUTE',False],
   ['function','unit_private_0()','lajur_automation_executor','lajur_pilot_owner','EXECUTE',False]]
  for row in badrows:
   p=policy();p['added_acl'].append(row)
   with patch.object(op,'SCHEMA_POLICY',p),self.assertRaises(RuntimeError):op.schema_policy()
  p=policy();p['public_functions'].append('posting_susut62()')
  with patch.object(op,'SCHEMA_POLICY',p),self.assertRaises(RuntimeError):op.schema_policy()


class Configuration(unittest.TestCase):
 def test_closed_config_and_budget_fixed90(self):
  with pinned(),patch.dict(os.environ,{'LAJUR_ASET63_OPERATOR_FIXTURE':'SYNTHETIC_CORE_ONLY'},clear=True):
   cfg=config();op.validate_config(cfg,b'unit sql')
   for key,value in(('skip_target_restore',True),('budget_seconds',180),('rollback_min_reader',op.SOURCE_MODULE[0]),('tables_after',169),('system_bindings_before',[])):
    changed=deepcopy(cfg);changed[key]=value
    with self.subTest(key=key),self.assertRaises(RuntimeError):op.validate_config(changed,b'unit sql')
   changed=deepcopy(cfg);changed['checks_after'].pop()
   with self.assertRaises(RuntimeError):op.validate_config(changed,b'unit sql')

 def test_registry_cannot_rewrite_predecessor_or_accept62_as_source(self):
  with pinned():
   cfg=config();op.registry_contract(cfg)
   self.assertEqual(op.registry_state(cfg['modules_before'],cfg),'SOURCE61')
   self.assertEqual(op.registry_state(cfg['modules_62'],cfg),'INTERMEDIATE62_HOLD')
   self.assertEqual(op.registry_state(cfg['modules_after'],cfg),'COMMITTED63')
   self.assertEqual(op.registry_state([['foreign','e'*64]],cfg),'FOREIGN_OR_PARTIAL_HOLD')
   changed=deepcopy(cfg);changed['modules_after'][0][1]='e'*64
   with self.assertRaises(RuntimeError):op.registry_contract(changed)

 def test_beta_scope_exact_source_and_dual_restore_proof(self):
  with pinned():
   cfg=config();cfg.pop('fixture_attestation');cfg.update(kind='beta',status='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW',
    target=dict(op.SCOPE,RAILWAY_DEPLOYMENT_ID='11111111-2222-4333-8444-555555555555'),reader63_on61_flag0_verified=True,
    old_readers_drained=True,workers0_verified=True,atomic_operator_rehearsal_pass=True,two_restores_within90_verified=True)
   with patch.dict(os.environ,dict(cfg['target'],RAILWAY_GIT_COMMIT_SHA=cfg['source_db_sha']),clear=True):
    op.validate_config(cfg,b'unit sql')
    changed=deepcopy(cfg);changed['two_restores_within90_verified']=False
    with self.assertRaises(RuntimeError):op.validate_config(changed,b'unit sql')
    with patch.dict(os.environ,RAILWAY_GIT_COMMIT_SHA='e'*40),self.assertRaises(RuntimeError):op.validate_config(cfg,b'unit sql')


class AtomicCallbacks(unittest.TestCase):
 def fake(self,cfg,after):
  core=Mock();core.system_bindings41.return_value=cfg['system_bindings_before'];core.system_security41.return_value={'unit':'unchanged'}
  core.read_snapshot.return_value=after;records=[];core.record.side_effect=lambda path,obj:records.append((path.name,obj))
  return core,records

 def test_success_restores_target_under_same_deadline_and_distinct_path(self):
  with pinned(),tempfile.TemporaryDirectory()as directory:
   cfg=config();before,after=snapshots(op.SCHEMA_POLICY);out=Path(directory);core,records=self.fake(cfg,after)
   proof=dict(status='PASS_INTERNAL_BACKUP_RESTORE',tables=172,sequences=4,restore_quarantined=True)
   backup=Mock(return_value=(after,proof));connection=Mock()
   with patch.object(op,'probe_state',return_value='COMMITTED63'),patch.object(op,'capacity')as capacity:
    result=op.callback(core,backup,cfg,b'unit sql')(connection,before,out,1234)
   self.assertEqual(result['status'],'PASS_ATOMIC63_AND_TARGET_RESTORE')
   self.assertEqual(backup.call_count,1);args,kwargs=backup.call_args
   self.assertEqual(args[1],out/'target63-restore');self.assertTrue(args[2].endswith('_target63'))
   self.assertEqual(args[-1],1234);self.assertEqual(kwargs,dict(expected_tables=172))
   self.assertIs(args[3],cfg['modules_after']);capacity.assert_called_once()
   self.assertIn('target63-restore-verified.json',[name for name,_ in records])
   core.run_pg.assert_called_once()

 def test_ambiguous_transport_reconciles_committed_without_sql_replay(self):
  with pinned(),tempfile.TemporaryDirectory()as directory:
   cfg=config();before,after=snapshots(op.SCHEMA_POLICY);core,records=self.fake(cfg,after);core.run_pg.side_effect=TimeoutError('unit uncertain response')
   backup=Mock(return_value=(after,dict(status='PASS_INTERNAL_BACKUP_RESTORE',tables=172,sequences=4,restore_quarantined=True)))
   with patch.object(op,'probe_state',return_value='COMMITTED63'),patch.object(op,'capacity'):
    result=op.callback(core,backup,cfg,b'unit sql')(Mock(),before,Path(directory),1234)
   self.assertEqual(result['status'],'PASS_ATOMIC63_AND_TARGET_RESTORE');core.run_pg.assert_called_once()
   self.assertTrue(next(v for n,v in records if n=='commit-reconciliation.json')['sql_must_not_be_replayed'])

 def test_failed_target_restore_records_committed63_hold_not_rollback(self):
  with pinned(),tempfile.TemporaryDirectory()as directory:
   cfg=config();before,after=snapshots(op.SCHEMA_POLICY);core,records=self.fake(cfg,after)
   backup=Mock(side_effect=RuntimeError('unit target restore failed'))
   with patch.object(op,'probe_state',return_value='COMMITTED63'),patch.object(op,'capacity'),self.assertRaisesRegex(RuntimeError,'target restore failed'):
    op.callback(core,backup,cfg,b'unit sql')(Mock(),before,Path(directory),1234)
   hold=next(v for n,v in records if n=='committed63-hold.json')
   self.assertEqual(hold['minimum_reader'],op.MODULES[-1][0]);self.assertEqual(hold['required_flag'],'0')
   self.assertTrue(hold['sql_must_not_be_replayed']);core.run_pg.assert_called_once()

 def test_restore_finished_after_deadline_is_hold_never_pass(self):
  with pinned(),tempfile.TemporaryDirectory()as directory:
   cfg=config();before,after=snapshots(op.SCHEMA_POLICY);core,records=self.fake(cfg,after);clock={'restored':False}
   def restore(*args,**kwargs):
    clock['restored']=True
    return after,dict(status='PASS_INTERNAL_BACKUP_RESTORE',tables=172,sequences=4,restore_quarantined=True)
   def check_time(deadline):
    if clock['restored']:raise RuntimeError('unit final restore exceeded90')
   core.check_time.side_effect=check_time;backup=Mock(side_effect=restore)
   with patch.object(op,'probe_state',return_value='COMMITTED63'),patch.object(op,'capacity'),self.assertRaisesRegex(RuntimeError,'exceeded90'):
    op.callback(core,backup,cfg,b'unit sql')(Mock(),before,Path(directory),1234)
   backup.assert_called_once();core.run_pg.assert_called_once()
   self.assertNotIn('target63-restore-verified.json',[n for n,v in records])
   hold=next(v for n,v in records if n=='committed63-hold.json')
   self.assertEqual(hold['minimum_reader'],op.MODULES[-1][0]);self.assertEqual(hold['required_flag'],'0')
   self.assertTrue(hold['sql_must_not_be_replayed'])

 def test_unapplied_or_partial_after_transport_never_target_restores(self):
  for state in('SOURCE61','INTERMEDIATE62_HOLD','FOREIGN_OR_PARTIAL_HOLD'):
   with pinned(),tempfile.TemporaryDirectory()as directory:
    cfg=config();before,after=snapshots(op.SCHEMA_POLICY);core,records=self.fake(cfg,after);core.run_pg.side_effect=RuntimeError('unit SQL failure');backup=Mock()
    with patch.object(op,'probe_state',return_value=state),self.assertRaises(RuntimeError):op.callback(core,backup,cfg,b'unit sql')(Mock(),before,Path(directory),1234)
    backup.assert_not_called();core.run_pg.assert_called_once()
    receipt=next(v for n,v in records if n=='commit-reconciliation.json')
    self.assertEqual(receipt['status'],'SOURCE61_OBSERVED_HOLD'if state=='SOURCE61'else state)
    self.assertEqual(receipt['observed_registry_state'],state)
    self.assertTrue(receipt['sql_must_not_be_replayed'])
    self.assertEqual(receipt['minimum_reader'],op.MODULES[-1][0])
    self.assertEqual(receipt['retry_policy'],'NO_SQL_RETRY');self.assertEqual(receipt['required_flag'],'0')
    if state=='SOURCE61':self.assertEqual(receipt['source61_recovery_requires'],'separate_installer_drain_and_stable_full_source_snapshot')


class Renderer(unittest.TestCase):
 def test_atomic_stage_order_with_exactly_one_commit_and_no_skip_branch(self):
  def stage(module):return types.SimpleNamespace(VERSION=module[0],MIGRATION_SHA=module[1],FOOTPRINT='SELECT unit_'+module[0],catalogue_checks=lambda:iter([('SELECT true',None,True)]))
  stages=(stage(op.SOURCE_MODULE),stage(op.MODULES[0]),stage(op.MODULES[1]));before,middle,after=registries()
  paths=[types.SimpleNamespace(read_text=lambda:'-- UNIT DDL62'),types.SimpleNamespace(read_text=lambda:'-- UNIT DDL63')]
  with patch.object(bundle,'sources',return_value=(paths,after,stages)):
   text=bundle.migration()
  self.assertEqual(text.count('\nCOMMIT;\n'),1);self.assertNotIn('\\if',text)
  self.assertLess(text.index('-- UNIT DDL62'),text.index('DO $ready62_inside_atomic$'))
  self.assertLess(text.index('END $ready62_inside_atomic$'),text.index('-- UNIT DDL63'))
  self.assertLess(text.index('END $ready63_before_only_commit$'),text.index('\nCOMMIT;\n'))

 def test_bootstrap_authenticates_all_frozen_layers_before_new_exec(self):
  text=bundle.bootstrap('e'*64);compile(text,'bootstrap-assets-unit','exec')
  self.assertIn('rekonsiliasi61_maintenance.py',text);self.assertIn('pembelian60_maintenance.py',text)
  self.assertLess(text.index("checked('migration0062_0063.sql'"),text.index('exec(compile(main'))
  with self.assertRaises(RuntimeError):bundle.bootstrap('0'*64)


if __name__=='__main__':unittest.main()
