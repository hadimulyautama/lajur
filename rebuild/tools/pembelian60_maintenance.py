"""Metadata-only 0059 -> 0060 adapter over the sealed four-sequence engine.

Unreviewed pins fail closed. This module does not replace the shared backup,
freeze, restore, quarantine or cleanup implementation and never provisions roles.
"""
import hashlib
import json
import os
import pathlib
import re
import signal
import sys
import types

CODE = pathlib.Path('/var/lib/postgresql/lajur-release-pembelian60/code')
INHERITED_SHA = '8b928c44bc94eafc86320e6f8792cd52e19de31b2d27275ef4875b0bc770afec'
CORE_SHA = '50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14'
BACKUP4_SHA = '435aec67cfb00fd0d2aa87dcdfbbfb43a36dfa092cf78af16937fb7828dcdc17'
SCOPE = {'RAILWAY_PROJECT_ID':'5518c07b-e1c9-4876-ae5c-89ac304ca476',
         'RAILWAY_ENVIRONMENT_ID':'d88245f4-e0cc-4040-83ea-4ea6406ff50b',
         'RAILWAY_SERVICE_ID':'83038144-9a2f-47f7-9644-7346cea62ea6',
         'RAILWAY_VOLUME_NAME':'lajur-postgres-beta-volume',
         'RAILWAY_VOLUME_MOUNT_PATH':'/var/lib/postgresql',
         'PGDATA':'/var/lib/postgresql/18/docker'}
SOURCE_MODULE = ['0059_biaya_berulang_ppn','b79f82daf246f90f5a7c981d2947f3632b0c323781da0861f57e8526a487d9af']
# Filled only from the reviewed final source and fresh native PostgreSQL rehearsal.
MODULE = ['0060_ppn_pembelian', '1420b1c54064729cd54fc8878f8e57020ecf833d87664816db60f84704a3e1fb']
REVIEWED_BACKEND_SHA = '34e5ee218b5a2e3eb56f20edc140aa6b57a6496e'
CATALOG60 = '50d864c4e4bade387f41478a32c86d6fb530cd042a755cb915de09172163b3c0'
SYSTEM_AFTER60 = 'cca06873da73f8f9aabbd2ecd9489b7e4033e610920c9e20c45c4b84610b80e2'
SQL_RENDER_SHA = '20398a20e987ad3bcf5d844f1ef5e25e1cf12d1d9728f0890c542c5faba9f07d'
METADATA_59_SHA = 'a39d117132252a445da7f943298631169f1b7f464da7652bf0a82747ad1b3917'
SEQUENCES = frozenset(('audit_draf_id_seq','audit_rekening_id_seq','pajak_nomor_seq',
                       'peristiwa_penjualan47_ordinal_seq'))
CHANGED_FUNCTIONS = frozenset(('normalisasi_pembelian_barang','_snapshot_pembelian26',
    '_payload_pembelian26','_catat_pembelian26','simpan_pembelian_barang',
    'simpan_koreksi_pembelian_barang','jaga_pembelian_barang26'))
NEW_FUNCTIONS = frozenset(('_normalisasi_pembelian60','_akun_masukan_pembelian60',
    '_kunci_pajak_pembelian60','_snapshot_pembelian60','_baris_pembelian60',
    'registri_ppn_pembelian60'))
_inherited = None


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None and value != '0'*64


def commit(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{40}', value) is not None and value != '0'*40


def inherited():
    """Authenticate the frozen dependency before executing or reusing its helpers."""
    global _inherited
    path = pathlib.Path(__file__).with_name('biaya69_maintenance.py')
    require(path.is_file() and not path.is_symlink(), 'Unsafe inherited operator')
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == INHERITED_SHA, 'Inherited69 source differs')
    if _inherited is None:
        namespace = {'__name__':'lajur_sealed69_dependency60', '__file__':str(path)}
        exec(compile(data, str(path), 'exec'), namespace)
        _inherited = types.SimpleNamespace(**namespace)
    require(_inherited.CORE_SHA == CORE_SHA and _inherited.BACKUP4_SHA == BACKUP4_SHA
            and _inherited.SEQUENCES == SEQUENCES and _inherited.SCOPE == SCOPE,
            'Inherited backup/target contract differs')
    return _inherited


def load_core():
    return inherited().load_core()


def canonical_sha(value):
    return inherited().canonical_sha(value)


def _checks(connection, checks, label):
    return inherited()._checks(connection, checks, label)


def pinned():
    return commit(REVIEWED_BACKEND_SHA) and all(digest(v) for v in
        (SQL_RENDER_SHA, MODULE[1], SOURCE_MODULE[1], CATALOG60, SYSTEM_AFTER60))


def registry_contract(before, after):
    require(type(before) is list and type(after) is list
            and len(before) == 56 and len(after) == 57,
            'Require exact source59 and successor60')
    require(all(type(row) is list and len(row) == 2 and type(row[0]) is str
                and digest(row[1]) for row in before+after), 'Invalid module row')
    require([int(row[0][:4]) for row in before] == list(range(4,60))
            and before[-1] == SOURCE_MODULE, 'Unexpected source59 registry')
    require(after[:-1] == before and after[-1] == MODULE,
            'Existing source or successor60 registry changed')
    return 59


def _function_rows(rows):
    require(all(type(row) is list and len(row) == 3 and row[0] == 'function'
                and type(row[1]) is str and type(row[2]) is list
                and len(row[2]) == 4 for row in rows), 'Only function definitions may change')
    names = [row[1].split('(',1)[0] for row in rows]
    require(len(names) == len(set(names)), 'Unexpected function overload/duplicate')
    return {row[1].split('(',1)[0]:row for row in rows}


def _narrow_delta(delta):
    """The native golden cannot authorize unrelated metadata or permissions."""
    removed = _function_rows(delta['definitions']['removed'])
    added = _function_rows(delta['definitions']['added'])
    require(set(removed) == CHANGED_FUNCTIONS and set(added) == CHANGED_FUNCTIONS|NEW_FUNCTIONS,
            'Unexpected replaced or successor functions')
    for name in CHANGED_FUNCTIONS:
        require(removed[name][1] == added[name][1]
                and removed[name][2][:-1] == added[name][2][:-1],
                'Existing function identity/owner/security settings changed: '+name)
    for name in NEW_FUNCTIONS:
        attrs = added[name][2]
        require(attrs[:3] == ['lajur_pilot_owner', name == 'registri_ppn_pembelian60',
                              ['search_path=pg_catalog']],
                'Unexpected helper owner/security settings: '+name)
    require(delta['acl']['removed'] == [], 'Existing privileges changed')
    grants = delta['acl']['added']
    require(type(grants) is list and len(grants) == 10, 'Unexpected new privilege count')
    for name in NEW_FUNCTIONS:
        rows = [row for row in grants if type(row) is list and len(row) == 6
                and row[0] == 'function' and type(row[1]) is str
                and row[1].split('(',1)[0] == name]
        expected = {'lajur_pilot_owner'} | ({'lajur_pilot_identity','lajur_pilot_a',
                    'lajur_pilot_b','lajur_automation_executor'}
                    if name == 'registri_ppn_pembelian60' else set())
        require(len(rows) == len(expected) and {row[2] for row in rows} == expected,
                'Unexpected helper/registry grantee: '+name)
        require(all(row[3:] == ['lajur_pilot_owner','EXECUTE',False] for row in rows),
                'Unexpected grant authority or option')


def transition(before, after, expected_delta=None, *, allow_golden=False):
    require(len(before['tables']) == 142 and set(before['tables']) == set(after['tables']),
            'Require identical142 tables')
    require(before['tables']['migrasi_modul']['count'] == 56
            and after['tables']['migrasi_modul']['count'] == 57, 'Unexpected registry count')
    for name, value in before['tables'].items():
        if name != 'migrasi_modul':
            require(after['tables'][name] == value, 'Existing rows changed: '+name)
    require(set(before['sequences']) == SEQUENCES and before['sequences'] == after['sequences'],
            'All four sequence identities/values must be preserved')
    for key in ('database_locale','data_hash_algorithm'):
        require(before[key] == after[key], 'Locale/hash contract changed')
    delta = {key:{'removed':[x for x in before[key] if x not in after[key]],
                  'added':[x for x in after[key] if x not in before[key]]}
             for key in ('definitions','acl')}
    delta = json.loads(json.dumps(delta))
    _narrow_delta(delta)
    if expected_delta is None:
        require(allow_golden, 'Reviewed metadata delta required')
    else:
        require(delta == json.loads(json.dumps(expected_delta)), 'Unexpected metadata transition')
    return delta


def callback(core, config, sql_bytes):
    def install(connection, before, out, deadline):
        bindings = core.system_bindings41(connection)
        security = core.system_security41(connection)
        core.record(out/'migration-intent.json', dict(operation=config['operation'],
            sql_sha256=config['sql_sha256'], module=MODULE,
            reviewed_backend_sha=REVIEWED_BACKEND_SHA, backup4_sha256=BACKUP4_SHA))
        env = {'PATH':'/usr/bin:/bin',
            'PGOPTIONS':'-c default_transaction_read_only=off -c lock_timeout=5000 -c statement_timeout=30000 -c jit=off',
            'LC_ALL':'C.UTF-8'}
        with (out/'migration-stdout.private').open('xb') as stream:
            os.chmod(stream.name,0o600)
            core.run_pg(['/usr/lib/postgresql/18/bin/psql','-X','-w','-v','ON_ERROR_STOP=1',
                '-h','/var/run/postgresql','-U','postgres','-d','postgres'], out,
                'migration59to60', deadline, data=sql_bytes, stdout=stream, env=env)
        require([list(row) for row in connection.execute(
            'SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi')] == config['modules_after'],
            'Successor registry differs')
        _checks(connection, config['checks_after'], 'Reader60 readiness')
        require(core.system_bindings41(connection) == bindings
                and core.system_security41(connection) == security, 'System bindings/security changed')
        after = core.read_snapshot(connection, deadline)
        delta = transition(before, after, config.get('metadata_delta'), allow_golden=config['kind']=='fixture')
        core.record(out/'metadata-transition60.json', delta)
        core.record(out/'snapshot-after.json', after)
        proof = dict(status='PASS_SCHEMA60', operation=config['operation'], tables_before=142,
            tables_after=142, sequences_retained=4, old_rows_unchanged=True,
            system_bindings_unchanged=True, reader60_ready=True, rollback_min_reader=MODULE[0])
        core.record(out/'migration-verified.json', proof)
        return proof
    return install


def validate_config(config, sql_bytes):
    require(pinned(), 'Reviewed renderer/backend pins required')
    require(type(config) is dict and config.get('kind') in ('fixture','beta'),
            'Explicit fixture/Beta kind required')
    require(re.fullmatch('[0-9a-f]{32}',config.get('operation','')) is not None,
            'Exact operation identity required')
    source = registry_contract(config['modules_before'], config['modules_after'])
    require(config.get('module_after') == MODULE and config.get('core_sha256') == CORE_SHA
            and config.get('backup4_sha256') == BACKUP4_SHA
            and config.get('inherited69_sha256') == INHERITED_SHA
            and config.get('reviewed_backend_sha') == REVIEWED_BACKEND_SHA,
            'Frozen dependency/module/source identity differs')
    require(config.get('sql_sha256') == SQL_RENDER_SHA
            and hashlib.sha256(sql_bytes).hexdigest() == SQL_RENDER_SHA, 'Official rendered SQL differs')
    require(config.get('budget_seconds') == 90 and config.get('rollback_min_reader') == MODULE[0],
            'Unreviewed budget/rollback reader')
    names = config.get('sequence_names_before')
    require(type(names) is list and len(names) == 4 and set(names) == SEQUENCES,
            'Exact four sequences required')
    if config['kind'] == 'fixture':
        require(os.environ.get('LAJUR_PEMBELIAN60_OPERATOR_FIXTURE') == 'SYNTHETIC_CORE_ONLY'
                and not any(key.startswith('RAILWAY_') for key in os.environ),
                'Isolated synthetic operator only')
        att = config.get('fixture_attestation',{})
        require(att.get('status') == 'ATTESTED_OWNED_SYNTHETIC_CONTAINER'
                and att.get('owner') == 'root' and att.get('network_mode') == 'none'
                and re.fullmatch('[0-9a-f]{64}',att.get('container_id','')) is not None
                and att.get('image_id') == 'sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8',
                'Root-attested isolated fixture identity required')
    else:
        require(config.get('status') == 'SEALED_AFTER_EXACT_QA_AND_READER_REVIEW',
                'Beta bundle not sealed')
        target = config.get('target',{})
        require(set(target) == set(SCOPE)|{'RAILWAY_DEPLOYMENT_ID'}
                and all(target[key] == value for key,value in SCOPE.items())
                and all(os.environ.get(key) == value for key,value in target.items()),
                'Exact Beta target/deployment differs')
        require(config.get('reader60_workers0_drained') is True
                and config.get('reader60_flag0_on59_verified') is True
                and config.get('operator60_rehearsal_pass') is True,
                'Reader/drain/rehearsal evidence missing')
        require(digest(METADATA_59_SHA) and config.get('metadata_delta') is not None
                and canonical_sha(config['metadata_delta']) == METADATA_59_SHA,
                'Reviewed59 metadata golden required')
    return source


def run(config, sql_bytes):
    source = validate_config(config, sql_bytes)
    require((os.getuid(),os.getgid()) == (999,999) and os.path.ismount('/var/lib/postgresql'),
            'Mounted PostgreSQL identity required')
    core, operation = load_core()
    def preflight(connection):
        core.physical(connection)
        require(core.system_bindings41(connection) == config['system_bindings_before'],
                'System bindings differ')
        core.system_security41(connection)
        require(connection.execute('SELECT count(*) FROM pg_prepared_xacts').fetchone() == (0,),
                'Prepared transaction requires review')
        names = [row[0] for row in connection.execute(
            "SELECT sequencename FROM pg_sequences WHERE schemaname='lajur' ORDER BY sequencename")]
        require(names == sorted(config['sequence_names_before']), 'Unexpected sequence membership')
        _checks(connection, config['checks_before'], 'Source'+str(source)+' readiness')
    return operation(CODE.parent/'runs'/config['operation'], config['operation'],
        config['modules_before'], callback(core,config,sql_bytes), budget_seconds=90,
        restore_name='lajur_restore_indeks32_'+config['operation'][:16],
        preflight=preflight, expected_tables=142)


def private_file(name, expected):
    require(digest(expected) and pathlib.Path(name).name == name, 'Invalid sealed source identity')
    path = CODE/name
    require(path.is_file() and not path.is_symlink() and path.stat().st_uid == os.getuid()
            and not path.stat().st_mode&0o077, 'Unsafe sealed file')
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == expected, 'Sealed source differs')
    return data


def main():
    for path in (CODE.parent,CODE):
        require(path.is_dir() and not path.is_symlink() and path.stat().st_uid == os.getuid()
                and not path.stat().st_mode&0o077, 'Private operator namespace differs')
    require(len(sys.argv) == 3 and pathlib.Path(sys.argv[1]) == CODE/'config.json',
            'Expected sealed configuration')
    config = json.loads(private_file('config.json',sys.argv[2]))
    private_file('maintenance_core.py',CORE_SHA)
    private_file('biaya69_maintenance.py',INHERITED_SHA)
    private_file('pembelian60_maintenance.py',config['main_sha256'])
    sql_bytes = private_file('migration0060.sql',config['sql_sha256'])
    def interrupted(signum, frame):
        raise RuntimeError('Purchase VAT operator interrupted')
    for event in (signal.SIGHUP,signal.SIGTERM,signal.SIGINT):
        signal.signal(event,interrupted)
    result = run(config,sql_bytes)
    print(json.dumps(dict(status=result['status'],phase=result['phase'],operation=config['operation'],
        backup=result['backup']['status'],migration=result['callback']['status'],cleanup=result['cleanup']['status'])))


if __name__ == '__main__':
    main()
