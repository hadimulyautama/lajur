"""Prepare/compare read-only native metadata; never connect, install or seal.

`plan` prints the exact queries for the integrator's existing isolated native
runner. Save observations as {module, source_input_sha256,
pin_receipt_sha256, values:{query_key:value}}. `compare` checks two such
receipts against the CURRENT assembled source. A successful comparison is
review evidence, not permission to edit startup constants or activate Beta.
No credentials, operational rows, DB drivers, subprocesses or file writes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'rebuild'), str(ROOT / 'rebuild/tools')]
from app import lot_startup72 as target
from physical72_source import assembled, probe_source, PIN_PATH
from migrasi_indeks_buku_besar import BASE_CATALOG


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def plan():
    # assembled() refuses a stale/unreviewed source-pin receipt. Do not use
    # old installed metadata or probe hashes as the final assembled hash.
    _, module, _, _ = assembled()
    _, source_input, _, _ = probe_source()
    pin_sha = hashlib.sha256(PIN_PATH.read_bytes()).hexdigest()
    prior = target.prior
    if not prior.pinned() or prior.MIGRATION_SHA != target.PRIOR_MIGRATION_SHA:
        raise ValueError('Exact sealed71 predecessor required')
    checks = list(prior.catalogue_checks())
    before = [dict(key=sha(q), query=q, params=p, expected=e) for q, p, e in checks]
    before.append(dict(key='core', query=BASE_CATALOG, params=None, expected=prior.CORE_AFTER))
    if len({row['key'] for row in before}) != len(before):
        raise ValueError('Ambiguous predecessor queries')
    system_keys = [row['key'] for row in before if row['expected'] == prior.SYSTEM_AFTER]
    if len(system_keys) != 1:
        raise ValueError('Exact inherited System catalogue query is ambiguous')
    after = [dict(key=row['key'], query=row['query'], params=row['params']) for row in before]
    after += [dict(key='new_catalogue', query=target.CATALOG, params=None),
              dict(key='new_registry', query=target.REGISTRY, params=None)]
    return dict(format='LOT72_READONLY_CALIBRATION_V1', module=module,
                predecessor=[prior.VERSION, prior.MIGRATION_SHA],
                source_input_sha256=source_input, pin_receipt_sha256=pin_sha,
                catalogue_query_sha256=sha(target.CATALOG),
                system_query_key=system_keys[0],
                before=before, after=after)


def exact(left, right):
    return type(left) is type(right) and left == right


def compare(spec, before, after):
    for receipt, module, queries in ((before, spec['predecessor'], spec['before']),
                                      (after, spec['module'], spec['after'])):
        if receipt.get('module') != module:
            raise ValueError('Observed source version differs; collect fresh metadata')
        for key in ('source_input_sha256', 'pin_receipt_sha256'):
            if receipt.get(key) != spec[key]:
                raise ValueError('Observed source/pin receipt is stale')
        values = receipt.get('values')
        if type(values) is not dict or set(values) != {q['key'] for q in queries}:
            raise ValueError('Missing/extra metadata query results')
    baseline = before['values']
    observed = after['values']
    for row in spec['before']:
        if not exact(baseline[row['key']], row['expected']):
            raise ValueError('Predecessor metadata mismatch: ' + row['key'])
    if observed['new_registry'] != spec['module'][1]:
        raise ValueError('New registry does not match assembled source')
    if observed[target.PRIOR_REGISTRY_SHA] != spec['predecessor'][1]:
        raise ValueError('Exact71 compatibility registry changed')
    if any(not target.digest(observed[key])
           for key in ('new_catalogue', 'core', spec['system_query_key'])):
        raise ValueError('Native catalogue/System/core digest required')
    changed = {}
    for row in spec['before']:
        key = row['key']
        if exact(baseline[key], observed[key]):
            continue
        if not target.digest(baseline[key]) or not target.digest(observed[key]):
            raise ValueError('Role/boolean/non-digest contract changed: ' + key)
        changed[key] = dict(before=baseline[key], after=observed[key])
    # An altered canonical core is NOT automatically accepted as a seal.
    core_changed = 'core' in changed
    deltas = {k: v for k, v in changed.items() if k != 'core'}
    return dict(status=('REVIEW_REQUIRED_CANONICAL_CORE_CHANGED' if core_changed
                        else 'PASS_READONLY_METADATA_REVIEW_REQUIRED'),
                module=spec['module'], source_input_sha256=spec['source_input_sha256'],
                pin_receipt_sha256=spec['pin_receipt_sha256'],
                catalogue_query_sha256=spec['catalogue_query_sha256'],
                changed_predecessor_queries=changed,
                proposed_metadata=dict(MIGRATION_SHA=spec['module'][1],
                    EXPECTED=observed['new_catalogue'], CORE_AFTER=observed['core'],
                    SYSTEM_AFTER=observed[spec['system_query_key']],
                    PRIOR_BEFORE={k: v['before'] for k, v in deltas.items()},
                    PRIOR_AFTER={k: v['after'] for k, v in deltas.items()}),
                system_query_key=spec['system_query_key'],
                financial_writes=False, database_connections=0, sealed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('plan', 'compare'))
    parser.add_argument('--before', type=Path)
    parser.add_argument('--after', type=Path)
    args = parser.parse_args()
    current = plan()
    if args.mode == 'plan':
        if args.before or args.after:
            parser.error('plan takes no observations')
        result = current
    else:
        if not args.before or not args.after:
            parser.error('compare requires both metadata receipts')
        result = compare(current, json.loads(args.before.read_text()), json.loads(args.after.read_text()))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
