"""Fail-closed0061 adapter over the frozen0060 four-sequence maintenance engine.

Only the root-approved final0061 contract may fill the placeholders below.
No database, fixture or deployment is created when importing this module.
"""
import hashlib
import json
import os
import pathlib
import re
import signal
import sys
import types

CODE = pathlib.Path('/var/lib/postgresql/lajur-release-rekonsiliasi61/code')
DEPENDENCY60_SHA = 'e5f5154980ad52b95fe2e9463d484bbe92c99d99621da9d98f0855b1057a2930'
INHERITED69_SHA = '8b928c44bc94eafc86320e6f8792cd52e19de31b2d27275ef4875b0bc770afec'
CORE_SHA = '50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14'
BACKUP4_SHA = '435aec67cfb00fd0d2aa87dcdfbbfb43a36dfa092cf78af16937fb7828dcdc17'
SCOPE = {'RAILWAY_PROJECT_ID':'5518c07b-e1c9-4876-ae5c-89ac304ca476',
         'RAILWAY_ENVIRONMENT_ID':'d88245f4-e0cc-4040-83ea-4ea6406ff50b',
         'RAILWAY_SERVICE_ID':'83038144-9a2f-47f7-9644-7346cea62ea6',
         'RAILWAY_VOLUME_NAME':'lajur-postgres-beta-volume',
         'RAILWAY_VOLUME_MOUNT_PATH':'/var/lib/postgresql',
         'PGDATA':'/var/lib/postgresql/18/docker'}
SOURCE_MODULE = ['0060_ppn_pembelian','1420b1c54064729cd54fc8878f8e57020ecf833d87664816db60f84704a3e1fb']
SOURCE_TABLE_COUNT = 142
SOURCE_REGISTRY_COUNT = 57
SOURCE_CORE_CATALOG = '0fe37d6d51fc333a25c49cecd8627052c722fb50b5f8d43f05820e45cd7da60f'
SEQUENCES = frozenset(('audit_draf_id_seq','audit_rekening_id_seq','pajak_nomor_seq',
                       'peristiwa_penjualan47_ordinal_seq'))

# Intentionally unknown: do not copy draft counts, names, hashes or privileges.
MODULE = [None, None]
CONTRACT_MODULE = None
REVIEWED_FEATURE_SHA = None
CATALOG61 = None
SYSTEM_AFTER61 = None
CORE_AFTER61 = None
SQL_RENDER_SHA = None
METADATA_60_SHA = None
SCHEMA_POLICY_SHA = None
NEW_TABLES = None
NEW_TABLE_STATES = None
REPLACED_FUNCTIONS = None
ADDED_DEFINITIONS = None
ADDED_ACL = None
PUBLIC_FUNCTIONS = None
REGISTRY_FUNCTION = None
CONFIG_FIELDS = frozenset(('kind','status','operation','budget_seconds','rollback_min_reader',
    'module_after','modules_before','modules_after','tables_before','tables_after','checks_before',
    'checks_after','system_bindings_before','metadata_delta','sequence_names_before','sql_sha256',
    'core_sha256','backup4_sha256','dependency60_sha256','inherited69_sha256','reviewed_feature_sha',
    'schema_policy_sha256','main_sha256','core_catalog_before','core_catalog_after'))
_dependency = None


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None and value != '0'*64


def commit(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{40}',value) is not None and value != '0'*40


def canonical_sha(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def inherited():
    """Verify0060 before using its already-reviewed69/core dependency chain."""
    global _dependency
    path = pathlib.Path(__file__).with_name('pembelian60_maintenance.py')
    require(path.is_file() and not path.is_symlink(),'Unsafe frozen0060 dependency')
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == DEPENDENCY60_SHA,'Frozen0060 dependency differs')
    if _dependency is None:
        namespace = {'__name__':'lajur_sealed60_dependency61','__file__':str(path)}
        exec(compile(raw,str(path),'exec'),namespace)
        _dependency = types.SimpleNamespace(**namespace)
    require(_dependency.CORE_SHA == CORE_SHA and _dependency.BACKUP4_SHA == BACKUP4_SHA
            and _dependency.INHERITED_SHA == INHERITED69_SHA and _dependency.SCOPE == SCOPE
            and _dependency.SEQUENCES == SEQUENCES and _dependency.MODULE == SOURCE_MODULE,
            'Frozen backup/source/target contract differs')
    _dependency.inherited()
    return _dependency


def load_core():
    return inherited().load_core()


def _checks(connection, checks, label):
    return inherited()._checks(connection,checks,label)


def _rows(value, width, label):
    require(type(value) in (list,tuple),label+' not reviewed')
    result = json.loads(json.dumps(value))
    require(all(type(row) is list and len(row) == width for row in result),label+' shape differs')
    return result


def _sorted_rows(rows):
    return sorted(rows,key=lambda row:json.dumps(row,sort_keys=True,separators=(',',':')))


def schema_policy():
    """Explicit allowlist, independent of observed metadata or a supplied golden."""
    require(type(NEW_TABLES) is frozenset and all(type(x) is str and re.fullmatch('[a-z_][a-z0-9_]*',x)
            for x in NEW_TABLES),'Final new table names are not reviewed')
    require(type(NEW_TABLE_STATES) is dict and set(NEW_TABLE_STATES) == NEW_TABLES,
            'Final initial table states are not reviewed')
    for name,state in NEW_TABLE_STATES.items():
        require(type(state) is dict and set(state) == {'count','sha256','order'}
                and type(state['count']) is int and state['count'] == 0
                and state['sha256'] == hashlib.sha256(b'').hexdigest() and state['order'] == 'PK',
                'Nonempty or unkeyed initialization needs a separate reviewed contract: '+name)
    require(type(REPLACED_FUNCTIONS) is frozenset and all(type(x) is str and '(' in x
            and x.endswith(')') for x in REPLACED_FUNCTIONS),'Final replaced functions are not reviewed')
    added = _rows(ADDED_DEFINITIONS,3,'Added definitions')
    keys = [(row[0],row[1]) for row in added]
    require(len(keys) == len(set(keys)),'Duplicate added metadata key')
    require(all(type(kind) is str and type(name) is str and type(attrs) is list
                and kind in ('table','column','constraint','index','trigger','policy','function','view')
                for kind,name,attrs in added),'Unsupported added metadata kind')
    by_key = {(row[0],row[1]):row[2] for row in added}
    for name in NEW_TABLES:
        require(('table',name) in by_key and by_key['table',name][:3] == ['lajur_pilot_owner',True,True],
                'New tenant table must keep owner and forced RLS: '+name)
    relations = {name for kind,name,_ in added if kind == 'table'}
    for name in relations-NEW_TABLES:
        require(('view',name) in by_key,'Unlisted physical table or unsupported relation: '+name)
    functions = {name:attrs for kind,name,attrs in added if kind == 'function'}
    for name,attrs in functions.items():
        require(len(attrs) == 4 and attrs[0] == 'lajur_pilot_owner'
                and type(attrs[1]) is bool and type(attrs[2]) is list
                and 'search_path=pg_catalog' in attrs[2]
                and all(type(value) is str and (value == 'search_path=pg_catalog' or value.startswith('lajur.')) for value in attrs[2]),
                'New function owner or search path differs: '+name)
    require(type(REGISTRY_FUNCTION) is str and REGISTRY_FUNCTION in functions,
            'Final registry function is not reviewed')
    require(type(PUBLIC_FUNCTIONS) is frozenset and PUBLIC_FUNCTIONS <= set(functions),
            'Final public function allowlist is not reviewed')
    acl = _rows(ADDED_ACL,6,'Added ACL')
    require(len(acl) == len({tuple(row) for row in acl}),'Duplicate added ACL row')
    owner_relation = {'SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER','MAINTAIN'}
    for kind,name,grantee,grantor,privilege,grantable in acl:
        require(grantor == 'lajur_pilot_owner' and grantable is False
                and grantee in ('lajur_pilot_owner','lajur_pilot_a','lajur_pilot_b',
                                'lajur_pilot_identity','lajur_automation_executor'),
                'Public, foreign or grant-option privilege is unsupported')
        require((kind == 'relation' and name in relations) or (kind == 'function' and name in functions),
                'ACL may not change an existing or unreviewed object')
        if grantee == 'lajur_pilot_owner':
            require((kind == 'relation' and privilege in owner_relation)
                    or (kind == 'function' and privilege == 'EXECUTE'),'Unsupported owner privilege')
        elif grantee in ('lajur_pilot_a','lajur_pilot_b'):
            require((kind == 'relation' and privilege == 'SELECT')
                    or (kind == 'function' and privilege == 'EXECUTE'
                        and name in PUBLIC_FUNCTIONS|{REGISTRY_FUNCTION}),
                    'Application DML or private helper execution is unsupported')
        else:
            require(kind == 'function' and name == REGISTRY_FUNCTION and privilege == 'EXECUTE',
                    'Identity/System may receive only the metadata registry capability')
    return dict(new_tables=sorted(NEW_TABLES),new_table_states=NEW_TABLE_STATES,
        replaced_functions=sorted(REPLACED_FUNCTIONS),added_definitions=_sorted_rows(added),
        added_acl=_sorted_rows(acl),public_functions=sorted(PUBLIC_FUNCTIONS),registry_function=REGISTRY_FUNCTION)


def policy_pinned():
    try:
        return digest(SCHEMA_POLICY_SHA) and canonical_sha(schema_policy()) == SCHEMA_POLICY_SHA
    except (RuntimeError,TypeError,ValueError,KeyError):
        return False


def pinned():
    return (type(MODULE) is list and len(MODULE) == 2 and type(MODULE[0]) is str
        and re.fullmatch('0061_[a-z0-9_]+',MODULE[0]) is not None
        and type(CONTRACT_MODULE) is str and re.fullmatch(r'app\.[a-z_][a-z0-9_]*',CONTRACT_MODULE) is not None
        and commit(REVIEWED_FEATURE_SHA) and all(digest(value) for value in
            (MODULE[1],SOURCE_MODULE[1],CATALOG61,SYSTEM_AFTER61,SQL_RENDER_SHA,CORE_AFTER61))
        and CORE_AFTER61 != SOURCE_CORE_CATALOG and policy_pinned())


def target_table_count():
    return SOURCE_TABLE_COUNT + len(schema_policy()['new_tables'])


def registry_contract(before, after):
    require(type(before) is list and type(after) is list and len(before) == SOURCE_REGISTRY_COUNT
            and len(after) == SOURCE_REGISTRY_COUNT+1,'Require exact source60 and successor61')
    require(all(type(row) is list and len(row) == 2 and type(row[0]) is str and digest(row[1])
                for row in before+after),'Invalid module row')
    require([int(row[0][:4]) for row in before] == list(range(4,61)) and before[-1] == SOURCE_MODULE,
            'Unexpected source60 registry')
    require(after[:-1] == before and after[-1] == MODULE,'Existing module or successor61 registry changed')
    return 60


def _narrow_delta(delta):
    policy = schema_policy()
    removed = _rows(delta['definitions']['removed'],3,'Removed definitions')
    require(all(row[0] == 'function' for row in removed)
            and {row[1] for row in removed} == REPLACED_FUNCTIONS and len(removed) == len(REPLACED_FUNCTIONS),
            'Only explicitly reviewed function bodies may be replaced')
    added = _rows(delta['definitions']['added'],3,'Observed added definitions')
    replacements = [row for row in added if row[0] == 'function' and row[1] in REPLACED_FUNCTIONS]
    require(len(replacements) == len(REPLACED_FUNCTIONS),'Replacement function missing or duplicated')
    old = {row[1]:row[2] for row in removed}
    for _,name,attrs in replacements:
        require(type(attrs) is list and len(attrs) == 4 and type(old[name]) is list
                and len(old[name]) == 4 and old[name][:-1] == attrs[:-1],
                'Existing function owner/security settings changed: '+name)
    remaining = [row for row in added if not(row[0] == 'function' and row[1] in REPLACED_FUNCTIONS)]
    require(_sorted_rows(remaining) == policy['added_definitions'],'Unreviewed new metadata definition')
    require(delta['acl']['removed'] == [],'Existing privileges changed')
    require(_sorted_rows(_rows(delta['acl']['added'],6,'Observed ACL')) == policy['added_acl'],
            'Unreviewed privilege addition')


def transition(before, after, expected_delta=None, *, allow_golden=False):
    policy = schema_policy()
    require(len(before['tables']) == SOURCE_TABLE_COUNT
            and set(after['tables']) == set(before['tables'])|NEW_TABLES
            and not set(before['tables'])&NEW_TABLES,'Unexpected source or successor table membership')
    require(before['tables']['migrasi_modul']['count'] == SOURCE_REGISTRY_COUNT
            and after['tables']['migrasi_modul']['count'] == SOURCE_REGISTRY_COUNT+1,'Unexpected registry count')
    for name,value in before['tables'].items():
        if name != 'migrasi_modul':
            require(after['tables'][name] == value,'Existing rows changed: '+name)
    for name in policy['new_tables']:
        require(after['tables'][name] == NEW_TABLE_STATES[name],'Unexpected initial new-table contents: '+name)
    require(set(before['sequences']) == SEQUENCES and before['sequences'] == after['sequences'],
            'All four sequence identities/values must be preserved')
    for key in ('database_locale','data_hash_algorithm'):
        require(before[key] == after[key],'Locale/hash contract changed')
    delta = {key:{'removed':[row for row in before[key] if row not in after[key]],
                  'added':[row for row in after[key] if row not in before[key]]} for key in ('definitions','acl')}
    delta = json.loads(json.dumps(delta));_narrow_delta(delta)
    if expected_delta is None:
        require(allow_golden,'Reviewed metadata delta required')
    else:
        require(delta == json.loads(json.dumps(expected_delta)),'Unexpected metadata transition')
    return delta


def callback(core, config, sql_bytes):
    def install(connection, before, out, deadline):
        bindings = core.system_bindings41(connection);security = core.system_security41(connection)
        core.record(out/'migration-intent.json',dict(operation=config['operation'],module=MODULE,
            sql_sha256=config['sql_sha256'],reviewed_feature_sha=REVIEWED_FEATURE_SHA,
            schema_policy_sha256=SCHEMA_POLICY_SHA,backup4_sha256=BACKUP4_SHA))
        env = {'PATH':'/usr/bin:/bin','PGOPTIONS':'-c default_transaction_read_only=off -c lock_timeout=5000 -c statement_timeout=30000 -c jit=off','LC_ALL':'C.UTF-8'}
        with (out/'migration-stdout.private').open('xb') as stream:
            os.chmod(stream.name,0o600)
            core.run_pg(['/usr/lib/postgresql/18/bin/psql','-X','-w','-v','ON_ERROR_STOP=1',
                '-h','/var/run/postgresql','-U','postgres','-d','postgres'],out,
                'migration60to61',deadline,data=sql_bytes,stdout=stream,env=env)
        require([list(row) for row in connection.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi')]
                == config['modules_after'],'Successor registry differs')
        _checks(connection,config['checks_after'],'Reader61 readiness')
        require(core.system_bindings41(connection) == bindings and core.system_security41(connection) == security,
                'System bindings/security changed')
        after = core.read_snapshot(connection,deadline)
        delta = transition(before,after,config.get('metadata_delta'),allow_golden=config['kind']=='fixture')
        core.record(out/'metadata-transition61.json',delta);core.record(out/'snapshot-after.json',after)
        proof = dict(status='PASS_SCHEMA61',operation=config['operation'],tables_before=SOURCE_TABLE_COUNT,
            tables_after=target_table_count(),sequences_retained=4,old_rows_unchanged=True,
            system_bindings_unchanged=True,reader61_ready=True,rollback_min_reader=MODULE[0])
        core.record(out/'migration-verified.json',proof)
        return proof
    return install


def validate_config(config, sql_bytes):
    require(pinned(),'Final reviewed0061 source, schema policy and renderer pins required')
    require(type(config) is dict and config.get('kind') in ('fixture','beta'),'Explicit fixture/Beta kind required')
    extra = {'fixture_attestation'} if config['kind'] == 'fixture' else {
        'target','reader61_workers0_drained','reader61_flag0_on60_verified','operator61_rehearsal_pass'}
    require(set(config) == CONFIG_FIELDS|extra,'Missing or unknown operator configuration field')
    require(type(config['operation']) is str and re.fullmatch('[0-9a-f]{32}',config['operation']) is not None,
            'Exact operation identity required')
    require(digest(config['main_sha256']),'Exact adapter source identity required')
    for key in ('checks_before','checks_after'):
        require(type(config[key]) is list and config[key] and all(type(row) is list and len(row) == 3
                and type(row[0]) is str and type(row[2]) is str for row in config[key]),
                'Sealed readiness checks are missing or malformed')
    source = registry_contract(config['modules_before'],config['modules_after'])
    require(config.get('module_after') == MODULE and config.get('core_sha256') == CORE_SHA
        and config.get('backup4_sha256') == BACKUP4_SHA and config.get('dependency60_sha256') == DEPENDENCY60_SHA
        and config.get('inherited69_sha256') == INHERITED69_SHA and config.get('reviewed_feature_sha') == REVIEWED_FEATURE_SHA
        and config.get('schema_policy_sha256') == SCHEMA_POLICY_SHA
        and config.get('core_catalog_before') == SOURCE_CORE_CATALOG
        and config.get('core_catalog_after') == CORE_AFTER61,'Frozen source or policy identity differs')
    require(config.get('sql_sha256') == SQL_RENDER_SHA and hashlib.sha256(sql_bytes).hexdigest() == SQL_RENDER_SHA,
            'Official rendered SQL differs')
    require(config.get('budget_seconds') == 90 and config.get('rollback_min_reader') == MODULE[0]
            and config.get('tables_before') == SOURCE_TABLE_COUNT and config.get('tables_after') == target_table_count(),
            'Unreviewed budget, footprint or rollback reader')
    names = config.get('sequence_names_before')
    require(type(names) is list and len(names) == 4 and set(names) == SEQUENCES,'Exact four sequences required')
    if config['kind'] == 'fixture':
        require(os.environ.get('LAJUR_REKONSILIASI61_OPERATOR_FIXTURE') == 'SYNTHETIC_CORE_ONLY'
                and not any(key.startswith('RAILWAY_') for key in os.environ),'Isolated synthetic operator only')
        att = config.get('fixture_attestation',{})
        require(att.get('status') == 'ATTESTED_OWNED_SYNTHETIC_CONTAINER' and att.get('owner') == 'root'
            and att.get('network_mode') == 'none' and re.fullmatch('[0-9a-f]{64}',att.get('container_id','')) is not None
            and att.get('image_id') == 'sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8',
            'Root-attested isolated fixture identity required')
    else:
        require(config.get('status') == 'SEALED_AFTER_EXACT_QA_AND_READER_REVIEW','Beta bundle not sealed')
        target = config.get('target',{})
        require(type(target) is dict and set(target) == set(SCOPE)|{'RAILWAY_DEPLOYMENT_ID'}
            and type(target['RAILWAY_DEPLOYMENT_ID']) is str and re.fullmatch('[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}',target['RAILWAY_DEPLOYMENT_ID']) is not None
            and all(target[key] == value for key,value in SCOPE.items())
            and all(os.environ.get(key) == value for key,value in target.items()),'Exact Beta target/deployment differs')
        require(config.get('reader61_workers0_drained') is True and config.get('reader61_flag0_on60_verified') is True
                and config.get('operator61_rehearsal_pass') is True,'Reader/drain/rehearsal evidence missing')
        require(digest(METADATA_60_SHA) and config.get('metadata_delta') is not None
                and canonical_sha(config['metadata_delta']) == METADATA_60_SHA,'Reviewed60 metadata golden required')
    return source


def _shared_namespace(core, config):
    """Require preparation before the frozen engine can claim a maintenance lease."""
    path = core.GLOBAL_OWNER.parent;require(path == pathlib.Path('/var/lib/postgresql/lajur-maintenance'),
                                         'Frozen maintenance namespace differs')
    require(path.is_dir() and not path.is_symlink() and (path.stat().st_uid,path.stat().st_gid) == (999,999)
            and path.stat().st_mode&0o777 == 0o700,'Maintenance namespace not privately prepared')
    marker = path/'scope.json'
    require(marker.is_file() and not marker.is_symlink() and (marker.stat().st_uid,marker.stat().st_gid) == (999,999)
            and marker.stat().st_mode&0o777 == 0o600 and marker.stat().st_nlink == 1,'Maintenance scope marker differs')
    scope = json.loads(marker.read_text())
    require(scope.get('purpose') == 'LAJUR_INTERNAL_MAINTENANCE' and scope.get('version') == 1,
            'Maintenance scope purpose differs')
    if config['kind'] == 'beta':
        require(scope.get('target') == SCOPE,'Maintenance namespace belongs to another target')
    else:
        target = scope.get('target',{});att = config['fixture_attestation']
        require(target.get('kind') == 'fixture' and target.get('owner') == 'root'
                and target.get('container_id') == att['container_id'],'Maintenance namespace belongs to another fixture')


def run(config, sql_bytes):
    source = validate_config(config,sql_bytes)
    require((os.getuid(),os.getgid()) == (999,999) and os.path.ismount('/var/lib/postgresql'),
            'Mounted PostgreSQL identity required')
    core,operation = load_core();_shared_namespace(core,config)
    def preflight(connection):
        core.physical(connection)
        require(core.system_bindings41(connection) == config['system_bindings_before'],'System bindings differ')
        core.system_security41(connection)
        require(connection.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone() == (0,),
                'Prepared transaction requires review')
        names = [row[0] for row in connection.execute("SELECT sequencename FROM pg_sequences WHERE schemaname='lajur' ORDER BY sequencename")]
        require(names == sorted(config['sequence_names_before']),'Unexpected sequence membership')
        _checks(connection,config['checks_before'],'Source'+str(source)+' readiness')
    return operation(CODE.parent/'runs'/config['operation'],config['operation'],config['modules_before'],
        callback(core,config,sql_bytes),budget_seconds=90,restore_name='lajur_restore_indeks32_'+config['operation'][:16],
        preflight=preflight,expected_tables=SOURCE_TABLE_COUNT)


def private_file(name, expected):
    require(digest(expected) and pathlib.Path(name).name == name,'Invalid sealed source identity')
    path = CODE/name
    require(path.is_file() and not path.is_symlink() and path.stat().st_uid == os.getuid()
            and not path.stat().st_mode&0o077,'Unsafe sealed file')
    raw = path.read_bytes();require(hashlib.sha256(raw).hexdigest() == expected,'Sealed source differs')
    return raw


def main():
    for path in (CODE.parent,CODE):
        require(path.is_dir() and not path.is_symlink() and path.stat().st_uid == os.getuid()
                and not path.stat().st_mode&0o077,'Private operator namespace differs')
    require(len(sys.argv) == 3 and pathlib.Path(sys.argv[1]) == CODE/'config.json','Expected sealed configuration')
    config = json.loads(private_file('config.json',sys.argv[2]))
    for name,pin in (('maintenance_core.py',CORE_SHA),('biaya69_maintenance.py',INHERITED69_SHA),
                     ('pembelian60_maintenance.py',DEPENDENCY60_SHA),('rekonsiliasi61_maintenance.py',config['main_sha256'])):
        private_file(name,pin)
    sql_bytes = private_file('migration0061.sql',config['sql_sha256'])
    def interrupted(signum,frame):
        raise RuntimeError('Reconciliation61 operator interrupted')
    for event in (signal.SIGHUP,signal.SIGTERM,signal.SIGINT):
        signal.signal(event,interrupted)
    result = run(config,sql_bytes)
    print(json.dumps(dict(status=result['status'],phase=result['phase'],operation=config['operation'],
        backup=result['backup']['status'],migration=result['callback']['status'],cleanup=result['cleanup']['status'])))


if __name__ == '__main__':
    main()
