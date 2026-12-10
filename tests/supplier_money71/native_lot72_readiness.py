"""Genuine A/B native metadata, then consumer replay using observed values.

metadata_batch is REPEATABLE READ READ ONLY. No DB writes, permission/pin
changes or runtime activation. Replay refuses every unobserved query.
"""
import argparse
import hashlib
import json
import time

from lot72_client import Client, ROOT
from native_readiness import Observed
from biaya69_bundle import bind
from physical72_source import assembled
from app import lot_startup72 as spec, supplier_money_startup71 as money, aset_gate62 as assets
from app.health_catalogue import HealthCatalogue, _key


def main(receipt_tag=None):
    if receipt_tag not in(None,'official-install'):raise ValueError('Unknown receipt tag')
    _, module, _, _ = assembled()
    if module != [spec.VERSION, spec.MIGRATION_SHA] or not spec.pinned():
        raise ValueError('Exact source and reviewed startup72 seal required')
    suffix=''if receipt_tag is None else'-official-install'
    output = ROOT / ('docs/qa/paket-pemasok-lot71/LOT72-NATIVE-READINESS-' + spec.MIGRATION_SHA[:12] + suffix + '.json')
    if output.exists():
        raise ValueError('Readiness receipt already exists; inspect it before any repeat')
    client = Client()
    if client.manifest['module'] != module:
        raise ValueError('Native fixture differs from sealed source')
    checks = list(spec.catalogue_checks())
    if len(checks) != 65 or len({(q, json.dumps(p)) for q, p, _ in checks}) != len(checks):
        raise ValueError('Exact65 unique startup checks required')
    raw = [(q, p) for q, p, _ in checks] + [(q, None) for q in (spec.FOOTPRINT, spec.AVAILABLE, assets.FOOTPRINT)]
    queries = {hashlib.sha256(bind(q, p).encode()).hexdigest(): bind(q, p) for q, p in raw}
    roles = {}
    for who in ('a', 'b'):
        started = time.monotonic()
        values = client.metadata_batch(list(queries.items()), who=who)
        mismatches = []
        for q, p, expected in checks:
            key = hashlib.sha256(bind(q, p).encode()).hexdigest()
            if type(values[key]) is not type(expected) or values[key] != expected:
                mismatches.append(key)
        if mismatches:
            raise ValueError('Native72 expected metadata mismatch: ' + ','.join(mismatches))
        connection = Observed(values)
        assert spec.ready(connection) and spec.installed(connection)
        assert money.ready(connection)
        assert money.expected_system_catalogue(connection) == spec.SYSTEM_AFTER
        selected = assets.contract(connection)
        assert selected is spec and list(selected.catalogue_checks()) == checks
        assert assets.system_catalogue(connection) == spec.SYSTEM_AFTER
        assert assets.worker_ready(connection) and assets.automatic_ready(connection)
        assert assets.health_readiness(connection) == (True, True, True)
        cached = HealthCatalogue(connection, selected.catalogue_checks())
        assert cached.allowed == {_key(q, p) for q, p, _ in checks}
        assert assets.ready(cached) and assets.system_catalogue(cached) == spec.SYSTEM_AFTER
        bad = dict(values)
        bad[hashlib.sha256(spec.CATALOG.encode()).hexdigest()] = '0' * 64
        assert not money.ready(Observed(bad))
        try:
            assets.contract(Observed(bad))
        except ValueError:
            pass
        else:
            raise AssertionError('Partial72 accepted as legacy contract')
        roles[who] = dict(role='lajur_pilot_' + who, startup_checks_passed=len(checks),
            observed_queries=len(queries), mismatches=[],
            consumer_replay='PASS_OBSERVED_ONLY', partial_catalogue_rejected=True,
            health_allowed_query_set='EXACT72', seconds=time.monotonic() - started,
            observations=values)
        print(json.dumps(dict(role=roles[who]['role'], checks=len(checks), status='PASS')), flush=True)
    if assembled()[1] != module or not spec.pinned():
        raise ValueError('Source/seal changed during observations')
    result = dict(status='PASS_NATIVE72_METADATA_AND_CONSUMER_REPLAY', module=module,
        database=client.manifest['database'], roles=roles,
        catalogue=spec.EXPECTED, system=spec.SYSTEM_AFTER, core=spec.CORE_AFTER,
        read_only_transaction=True, financial_writes=False, beta_changes=False,
        limitations=['Native synthetic metadata and observed-value consumer replay only.',
            'HTTP startup/health process, browser, worker execution and hosted Beta not tested here.'])
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps(dict(status=result['status'], receipt=str(output), startup_checks_per_role=65,
        observed_queries_per_role=len(queries), financial_writes=False)), flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt-tag',choices=('official-install',))
    main(parser.parse_args().receipt_tag)
