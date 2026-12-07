"""Independent startup/epoch QA for the root-owned, network-none operator clone.

No import-time I/O. The coordinator calls these helpers, persists their reports,
then owns migration/backup/cleanup. This file neither connects nor grants rights.
All negative cases are metadata-only and forcibly rolled back. No financial RPC
is invoked. ``source_root`` is the sealed ``rebuild`` directory (or its parent);
``body_profiles`` maps integer epochs to the native collector's BODY JSON objects.
Optional official57 rehearsal is deliberately delegated to the root installer:
its owner-role transition is not implemented or bypassed by this QA checker.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import time

import psycopg
from psycopg.pq import TransactionStatus

IMAGE = 'sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8'
SHARED = (
    'lajur.kunci_request_biaya(uuid,uuid[])',
    'lajur.posting_draf(uuid,integer,date,uuid)',
    'lajur.validasi_request_stok26(uuid,uuid[])',
    'lajur._kunci_request_transfer25(uuid,uuid[])',
)
WRITER57 = 'lajur.ubah_dokumen_biaya(uuid,integer,uuid,text,jsonb,text)'
SEQUENCES = frozenset(('audit_draf_id_seq', 'audit_rekening_id_seq',
                       'pajak_nomor_seq', 'peristiwa_penjualan47_ordinal_seq'))
CORE_FILES = ('0001_draf.sql', '0002_sesi_rekening.sql', '0003_jurnal.sql')


class EpochCheckFailed(RuntimeError):
    """Caller should persist ``report`` before stopping the operator."""

    def __init__(self, message, report):
        super().__init__(message)
        self.report = report


def _require(condition, message):
    if not condition:
        raise AssertionError(message)


def _sha(value):
    return hashlib.sha256(value).hexdigest()


def _canonical(value):
    return _sha(json.dumps(value, sort_keys=True, separators=(',', ':')).encode())


def _digest(value):
    return (type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None
            and value != '0' * 64)


def _guard(conn, core, attestation):
    _require(os.environ.get('LAJUR_BIAYA69_OPERATOR_FIXTURE') == 'SYNTHETIC_CORE_ONLY',
             'Synthetic operator environment required')
    _require(not any(k.startswith('RAILWAY_') for k in os.environ), 'Railway prohibited')
    _require((os.getuid(), os.getgid()) == (999, 999), 'Actual postgres OS identity required')
    _require(os.path.ismount('/var/lib/postgresql'), 'Mounted isolated PostgreSQL required')
    _require(type(attestation) is dict, 'Root attestation required')
    _require(attestation.get('status') == 'ATTESTED_OWNED_SYNTHETIC_CONTAINER'
             and attestation.get('owner') == 'root'
             and attestation.get('network_mode') == 'none'
             and re.fullmatch('[0-9a-f]{64}', attestation.get('container_id', '')) is not None
             and attestation.get('image_id') == IMAGE, 'Unexpected fixture attestation')
    _require(conn.autocommit is True and conn.info.transaction_status == TransactionStatus.IDLE,
             'Idle autocommit connection required; no caller transaction')
    core.physical(conn)
    physical = conn.execute("SELECT current_database(),session_user,current_user,"
                            "current_setting('server_version_num'),inet_server_addr() IS NULL").fetchone()
    _require(physical == ('postgres', 'postgres', 'postgres', '180007', True),
             'Actual local postgres18.7 connection required')


def _sources(source_root):
    root = Path(source_root).resolve(strict=True)
    if not (root / 'app').is_dir() and (root / 'rebuild' / 'app').is_dir():
        root = root / 'rebuild'
    _require((root / 'app').is_dir() and (root / 'migrations').is_dir(), 'Invalid source root')
    modules = {}
    for name in ('verify_pilot', 'biaya_berulang58_startup', 'biaya_lunas57_startup',
                 'biaya_berulang58_gate', 'penjualan47_gate', 'penjualan47_startup'):
        module = importlib.import_module('app.' + name)
        _require(Path(module.__file__).resolve() == root / 'app' / (name + '.py'),
                 'Imported application is not the sealed source root: ' + name)
        modules[name] = module
    core_sources = [(root / 'migrations' / name).read_bytes() for name in CORE_FILES]
    _require(all(core_sources), 'Core source bytes missing')
    return root, modules, core_sources


def _profiles(body_profiles):
    _require(type(body_profiles) is dict, 'Native body profiles required')
    result = {}
    for epoch in (42, 45, 46, 56):
        profile = body_profiles.get(epoch)
        _require(type(profile) is dict and profile.get('epoch') == epoch,
                 'Missing exact native epoch profile: ' + str(epoch))
        _require(_digest(profile.get('source_manifest_sha256')), 'Unpinned profile source manifest')
        functions = profile.get('functions')
        _require(type(functions) is dict and set(functions) == set(SHARED) | {WRITER57},
                 'Closed five-function profile required')
        result[epoch] = {}
        for signature, item in functions.items():
            _require(type(item) is dict and type(item.get('body')) is str
                     and 0 < len(item['body'].encode()) < 1024 * 1024,
                     'Invalid native body profile')
            _require(_digest(item.get('sha256')) and _sha(item['body'].encode()) == item['sha256'],
                     'Native body checksum differs')
            result[epoch][signature] = item['body']
    manifests = {body_profiles[epoch]['source_manifest_sha256'] for epoch in result}
    _require(len(manifests) == 1, 'Historical profiles must share the reviewed source manifest')
    return result


def _transaction(conn, callback, *, readonly):
    # A new top-level transaction only; callers use _probe for nested verifiers.
    _require(conn.info.transaction_status == TransactionStatus.IDLE, 'Unexpected outer transaction')
    with conn.transaction(force_rollback=True):
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ ' +
                     ('READ ONLY' if readonly else 'READ WRITE'))
        conn.execute("SET LOCAL lock_timeout='3s'")
        conn.execute("SET LOCAL statement_timeout='20s'")
        if readonly:
            _require(conn.execute("SELECT current_setting('transaction_read_only'),"
                                  "pg_current_xact_id_if_assigned() IS NULL").fetchone() == ('on', True),
                     'Read-only verifier transaction must start XID-null')
        result = callback()
        if readonly:
            _require(conn.execute("SELECT current_setting('transaction_read_only'),"
                                  "pg_current_xact_id_if_assigned() IS NULL").fetchone() == ('on', True),
                     'Read-only verifier assigned XID or changed transaction mode')
        return result


def _probe(conn, callback, *, reject):
    # Savepoint recovers SQL errors without undoing the deliberate outer mutation.
    try:
        with conn.transaction(force_rollback=True):
            result = callback()
    except (ValueError, psycopg.Error) as exc:
        if not reject:
            raise
        return {'rejected': True, 'error_type': type(exc).__name__,
                'sqlstate': getattr(exc, 'sqlstate', None)}
    _require(not reject, 'Invalid metadata accepted by verifier')
    return {'accepted': True, 'returns_true': result is True, 'returns_none': result is None}


def _flags(conn, s58):
    app = conn.execute(s58.FOOTPRINT).fetchone()
    startup = conn.execute(s58.STARTUP_FOOTPRINT).fetchone()
    _require(app in ((True,), (False,)) and startup in ((True,), (False,)),
             'Non-boolean footprint')
    return {'app': app[0], 'startup': startup[0]}


def _full_verifiers(conn, modules, core_sources, *, reject):
    verifier = modules['verify_pilot']
    result = {
        'bridge': _probe(conn, lambda: verifier.verify_company_bridge(conn), reject=reject),
        'full': _probe(conn, lambda: verifier.verify(conn, core_sources), reject=reject),
    }
    if not reject:
        _require(result['bridge']['returns_none'] and result['full']['returns_true'],
                 'Unexpected positive verifier return contract')
    return result


def _negative(conn, modules, core_sources, *, marker_only=False):
    s58 = modules['biaya_berulang58_startup']
    flags = _flags(conn, s58)
    # Marker-only is intentionally absent from APP detection; STARTUP must see it.
    _require(flags['startup'] is True, 'STARTUP detector missed invalid58 state')
    if not marker_only:
        _require(flags['app'] is True, 'APP detector missed incompatible/partial58 state')
    result = {'footprint': flags}
    result['catalogue'] = _probe(conn, lambda: s58.expected_system_catalogue(conn), reject=True)
    result.update(_full_verifiers(conn, modules, core_sources, reject=True))
    return result


def _body(conn, signature):
    row = conn.execute('SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-\'prosrc\' '
                       'FROM pg_proc p WHERE p.oid=to_regprocedure(%s)', (signature,)).fetchone()
    _require(row is not None, 'Missing expected shared function')
    return row


def _replace_body(conn, signature, replacement):
    _require(signature in SHARED, 'Cannot mutate financial writer57 or an unlisted function')
    old, definition, attrs = _body(conn, signature)
    _require(old != replacement and definition.count(old) == 1, 'Ambiguous function body anchor')
    # pg_get_functiondef normally uses $function$; determine the actual delimiter
    # and reject collision rather than silently changing declaration/attributes.
    match = re.search(r'\bAS (\$[A-Za-z_0-9]*\$)', definition)
    _require(match is not None and match.group(1) not in replacement,
             'Unsafe function body delimiter')
    conn.execute(definition.replace(old, replacement, 1))
    after, _, after_attrs = _body(conn, signature)
    _require(after == replacement and attrs == after_attrs,
             'Body transplant changed pg_proc attributes/owner/ACL/OID')
    return {'signature': signature, 'before_sha256': _sha(old.encode()),
            'after_sha256': _sha(after.encode()), 'all_other_pg_proc_attrs_equal': True}


def _snapshot(conn, core, deadline):
    _require(time.monotonic() < deadline, 'Checker time budget exhausted')
    snapshot = core.read_snapshot(conn, deadline)
    _require(set(snapshot['sequences']) == SEQUENCES, 'Exact four sequence states required')
    return snapshot


def _case(conn, core, deadline, baseline, report, name, callback, *, readonly=False):
    entry = {'name': name, 'status': 'STARTED'}
    report['cases'].append(entry)
    failure = None
    try:
        entry['proof'] = _transaction(conn, callback, readonly=readonly)
        entry['transaction'] = {'isolation': 'REPEATABLE READ',
                                'read_only': readonly, 'forced_rollback': True}
        if readonly:
            entry['transaction'].update(xid_null_before=True, xid_null_after=True,
                                        read_only_before='on', read_only_after='on')
    except Exception as exc:
        failure = exc
        entry['error_type'] = type(exc).__name__
    # This runs after forced rollback, including assertion/SQL failure. Never
    # repair/reset anything if equality fails; the coordinator must stop.
    restored = _snapshot(conn, core, deadline)
    entry['snapshot_after_sha256'] = _canonical(restored)
    entry['whole_snapshot_restored'] = restored == baseline
    _require(entry['whole_snapshot_restored'], 'Whole snapshot not restored after ' + name)
    if failure is not None:
        entry['status'] = 'FAIL'
        raise failure
    entry['status'] = 'PASS'


def _report(phase, root, modules, attestation, baseline):
    return {'phase': phase, 'status': 'STARTED', 'scope': 'owned network-none synthetic only',
            'container_id': attestation['container_id'],
            'source_root': str(root),
            'checker_sha256': _sha(Path(__file__).read_bytes()),
            'source_sha256': {name: _sha(Path(module.__file__).read_bytes())
                              for name, module in modules.items()},
            'snapshot_before_sha256': _canonical(baseline),
            'table_count': len(baseline['tables']), 'sequences': sorted(SEQUENCES),
            'financial_rpc_calls': 0, 'persistent_acl_changes': 0,
            'acl_scope': 'No new EXECUTE grants; new private helper PUBLIC revoke is rollback-only',
            'cases': []}


def before_migration(conn, source_root, core, body_profiles, attestation):
    """Full56 positive, strict physical-epoch negatives, each forced rollback.

    Raises EpochCheckFailed with partial report on a failed case. Does not own
    fixture lifecycle or install57/58. Official57 owner choreography is root-owned.
    """
    _guard(conn, core, attestation)
    root, modules, core_sources = _sources(source_root)
    profiles = _profiles(body_profiles)
    deadline = time.monotonic() + 90
    baseline = _snapshot(conn, core, deadline)
    report = _report('before56_to58', root, modules, attestation, baseline)
    s58 = modules['biaya_berulang58_startup']
    s57 = modules['biaya_lunas57_startup']
    report['native_profile_source_manifest_sha256'] = body_profiles[56]['source_manifest_sha256']
    report['native_body_profile_sha256'] = {str(epoch): _canonical(body_profiles[epoch])
                                            for epoch in profiles}
    try:
        _require(len(baseline['tables']) == 137, 'Full56 must contain exactly137 tables')
        _require(attestation.get('include57_rollback') is not True,
                 'Optional57 is not supported here; use the root-owned official installer')
        def positive56():
            sales = modules['penjualan47_startup']
            registry = conn.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi').fetchall()
            _require(len(registry) == 53 and registry[-1] ==
                     (sales.VERSION, sales.MIGRATION_PINS[sales.VERSION]), 'Exact installed56 marker required')
            _require(_flags(conn, s58) == {'app': False, 'startup': False}, 'Full56 misdetected as58')
            _require(conn.execute(s57.STARTUP_FOOTPRINT).fetchone() == (False,), '57 not absent')
            _require(s58.expected_system_catalogue(conn) is None, '58 catalogue not absent')
            _require(conn.execute(s58.PREDECESSOR_SQL).fetchone() == (53,),
                     'Full56 physical sentinel must select53')
            for signature in SHARED:
                _require(_body(conn, signature)[0] == profiles[56][signature],
                         'Actual full56 differs from native profile')
            _require(_body(conn, WRITER57)[0] == profiles[56][WRITER57], 'Writer57 baseline differs')
            return {'physical_epoch': 53, 'footprint': _flags(conn, s58),
                    **_full_verifiers(conn, modules, core_sources, reject=False)}
        _case(conn, core, deadline, baseline, report, 'full56_readonly_positive', positive56, readonly=True)

        def transplant42():
            changed = [_replace_body(conn, sig, profiles[42][sig]) for sig in SHARED
                       if profiles[42][sig] != profiles[56][sig]]
            _require(conn.execute(s58.PREDECESSOR_SQL).fetchone() == (53,), 'Sentinel53 changed')
            _require(all(_body(conn, sig)[0] == profiles[42][sig] for sig in SHARED),
                     'Whole42 four-tuple not installed')
            return {'transplants': changed, 'whole_four_tuple': 42,
                    **_negative(conn, modules, core_sources)}
        _case(conn, core, deadline, baseline, report, 'whole42_on_physical53_rejected', transplant42)

        def mixed():
            changed = [_replace_body(conn, SHARED[0], profiles[45][SHARED[0]]),
                       _replace_body(conn, SHARED[1], profiles[46][SHARED[1]])]
            return {'transplants': changed, **_negative(conn, modules, core_sources)}
        _case(conn, core, deadline, baseline, report, 'mixed45K_46P_rejected', mixed)

        def unknown():
            old = _body(conn, SHARED[0])[0]
            changed = _replace_body(conn, SHARED[0], old + '\n-- qa69 unknown metadata body\n')
            return {'transplant': changed, **_negative(conn, modules, core_sources)}
        _case(conn, core, deadline, baseline, report, 'unknown_shared_body_rejected', unknown)

        def missing():
            _require(conn.execute("SELECT to_regprocedure('lajur.qa69_missing_kunci(uuid,uuid[])')").fetchone() == (None,),
                     'QA rename collision')
            conn.execute('ALTER FUNCTION lajur.kunci_request_biaya(uuid,uuid[]) RENAME TO qa69_missing_kunci')
            return _negative(conn, modules, core_sources)
        _case(conn, core, deadline, baseline, report, 'missing_shared_function_rejected', missing)

        def partial_helper():
            conn.execute('CREATE FUNCTION lajur._parent_biaya_berulang58(uuid,uuid[]) RETURNS boolean '
                         'LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$SELECT false$$')
            # New test helper is private; no granted privilege or API execution.
            conn.execute('REVOKE ALL ON FUNCTION lajur._parent_biaya_berulang58(uuid,uuid[]) FROM PUBLIC')
            return {'temporary_private_helper_revoke_rollback_only': True,
                    **_negative(conn, modules, core_sources)}
        _case(conn, core, deadline, baseline, report, 'partial58_private_helper_rejected', partial_helper)

        def partial_table():
            conn.execute('CREATE TABLE lajur.jadwal_biaya_berulang58 (_qa_metadata_only boolean)')
            return _negative(conn, modules, core_sources)
        _case(conn, core, deadline, baseline, report, 'partial58_empty_table_rejected', partial_table)

        def marker_only():
            conn.execute('INSERT INTO lajur.migrasi_modul(versi,sha256) VALUES(%s,%s)',
                         (s58.VERSION, s58.MIGRATION_SHA))
            return _negative(conn, modules, core_sources, marker_only=True)
        _case(conn, core, deadline, baseline, report, 'orphan58_marker_startup_rejected', marker_only)

        report['optional57'] = 'NOT_TESTED here; requires the official owner-role installer, not a QA identity switch'
        report['status'] = 'PASS'
        return report
    except Exception as exc:
        report['status'] = 'FAIL'
        report['error_type'] = type(exc).__name__
        raise EpochCheckFailed('Before-migration startup epoch QA failed', report) from exc


def after_migration(conn, source_root, core, body_profiles, attestation):
    """Only read-only startup/bridge/public-gate checks after root installs58."""
    _guard(conn, core, attestation)
    root, modules, core_sources = _sources(source_root)
    deadline = time.monotonic() + 45
    baseline = _snapshot(conn, core, deadline)
    report = _report('after58_readonly', root, modules, attestation, baseline)
    s58 = modules['biaya_berulang58_startup']
    try:
        _require(len(baseline['tables']) == 142, 'Installed58 must contain exactly142 tables')
        def positive58():
            _require(_flags(conn, s58) == {'app': True, 'startup': True}, 'Installed58 footprint differs')
            _require(conn.execute('SELECT sha256 FROM lajur.migrasi_modul WHERE versi=%s',
                                 (s58.VERSION,)).fetchone() == (s58.MIGRATION_SHA,), 'Marker58 differs')
            _require(s58.ready(conn) is True, 'Startup58 not ready')
            _require(s58.expected_system_catalogue(conn) == s58.SYSTEM_AFTER, 'System catalogue58 differs')
            _require(modules['biaya_berulang58_gate'].ready(conn) is True, 'Public58 gate not ready')
            _require(modules['penjualan47_gate'].ready(conn) is True, 'Sales successor gate not ready')
            return {'footprint': _flags(conn, s58), 'ready58': True, 'public_gate58': True,
                    'sales_gate': True, **_full_verifiers(conn, modules, core_sources, reject=False)}
        _case(conn, core, deadline, baseline, report, 'installed58_readonly_positive', positive58, readonly=True)
        report['status'] = 'PASS'
        report['limits'] = ['No financial RPC/worker executed',
                            'Golden migration delta/backup/restore owned by root operator']
        return report
    except Exception as exc:
        report['status'] = 'FAIL'
        report['error_type'] = type(exc).__name__
        raise EpochCheckFailed('After-migration startup QA failed', report) from exc
