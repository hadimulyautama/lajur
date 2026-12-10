"""Collect only native metadata through existing genuine A/B client sessions.

No DDL/DML/grants/activation/pin edits. metadata_batch uses one REPEATABLE READ
READ ONLY transaction per observation. Results contain catalogue hashes and
booleans, never credentials or operational records. An interrupted run resumes
only missing observations from its source-bound local evidence file.
"""
import argparse
import json
import time

from calibrate_lot72_catalogue import ROOT, compare, exact, plan
from native_client import Client as NativeClient
from lot72_client import Client as LotClient
from biaya69_bundle import bind


def collect(expected_source, receipt_tag=None):
    if receipt_tag not in(None,'official-install'):raise ValueError('Unknown receipt tag')
    spec = json.loads(json.dumps(plan()))
    if spec['module'][1] != expected_source:
        raise ValueError('Final assembled source differs from authorized calibration')
    suffix=''if receipt_tag is None else'-official-install'
    output = ROOT / ('docs/qa/paket-pemasok-lot71/LOT72-CATALOGUE-CALIBRATION-' + expected_source[:12] + suffix + '.json')
    if output.exists():
        evidence = json.loads(output.read_text())
        if evidence.get('plan') != spec:
            raise ValueError('Prior calibration source/query plan differs; do not overwrite')
        if evidence.get('status') == 'PASS_NATIVE_READONLY_CALIBRATION_REVIEW_REQUIRED':
            print(json.dumps(dict(status=evidence['status'], reused=True, receipt=str(output))))
            return
    else:
        evidence = dict(status='COLLECTING_READONLY_METADATA', plan=spec,
                        observations={}, comparisons={}, financial_writes=False,
                        beta_changes=False, sealed=False)
    # Re-read only exact fixture manifests; each genuine client verifies TLS,
    # non-impersonated principal and its actual public module registry.
    before = NativeClient()
    after = LotClient()
    if before.manifest['module'] != spec['predecessor'] or after.manifest['module'] != spec['module']:
        raise ValueError('Native fixture manifest version differs')
    evidence['fixtures'] = dict(before=dict(database=before.manifest['database'], container=before.manifest['container']),
                                after=dict(database=after.manifest['database'], container=after.manifest['container']))
    for phase, client, module in (('before', before, spec['predecessor']), ('after', after, spec['module'])):
        for who in ('a', 'b'):
            name = phase + '_' + who
            if name in evidence['observations']:
                if phase == 'before' and any(not exact(evidence['observations'][name]['values'][row['key']], row['expected'])
                                             for row in spec['before']):
                    raise ValueError('Retained native71 baseline mismatch; no after collection')
                continue
            queries = [(row['key'], bind(row['query'], row['params'])) for row in spec[phase]]
            started = time.monotonic()
            values = client.metadata_batch(queries, who=who)
            observation = dict(module=module, source_input_sha256=spec['source_input_sha256'],
                pin_receipt_sha256=spec['pin_receipt_sha256'], values=values,
                role='lajur_pilot_' + who, transaction='REPEATABLE READ READ ONLY',
                query_count=len(queries), seconds=time.monotonic() - started)
            evidence['observations'][name] = observation
            if phase == 'before':
                mismatches = [row['key'] for row in spec['before'] if not exact(values[row['key']], row['expected'])]
                observation['mismatches'] = mismatches
                if mismatches:
                    evidence['status'] = 'FAIL_NATIVE71_PREREGISTERED_METADATA'
                    output.write_text(json.dumps(evidence, indent=2, sort_keys=True) + '\n')
                    raise ValueError('Native71 baseline mismatch; retained evidence, no after collection')
            output.write_text(json.dumps(evidence, indent=2, sort_keys=True) + '\n')
            print(json.dumps(dict(observation=name, queries=len(queries), seconds=observation['seconds'])), flush=True)
    # Source cannot change while collection is in flight and become a seal.
    if json.loads(json.dumps(plan())) != spec:
        raise ValueError('Source/pins changed during collection; observations are not promotable')
    for who in ('a', 'b'):
        evidence['comparisons'][who] = compare(spec, evidence['observations']['before_' + who], evidence['observations']['after_' + who])
    proposals = [evidence['comparisons'][who]['proposed_metadata'] for who in ('a', 'b')]
    if proposals[0] != proposals[1]:
        raise ValueError('A/B metadata differs; no common seal can be proposed')
    if any(row['status'] != 'PASS_READONLY_METADATA_REVIEW_REQUIRED' for row in evidence['comparisons'].values()):
        evidence['status'] = 'REVIEW_REQUIRED_NATIVE_CORE_CHANGE'
    else:
        evidence['status'] = 'PASS_NATIVE_READONLY_CALIBRATION_REVIEW_REQUIRED'
    evidence['proposed_metadata'] = proposals[0]
    evidence['limitations'] = ['Synthetic native metadata only; not hosted/Beta readiness or release authorization.',
        'No financial transaction assertions, concurrency, browser, recovery or runtime worker proof in this receipt.',
        'Source pins and application startup constants were not edited.']
    output.write_text(json.dumps(evidence, indent=2, sort_keys=True) + '\n')
    print(json.dumps(dict(status=evidence['status'], receipt=str(output), changed_predecessor_queries=len(proposals[0]['PRIOR_AFTER']),
                          query_count_total=sum(o['query_count'] for o in evidence['observations'].values()), sealed=False)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expected-source', required=True)
    parser.add_argument('--receipt-tag',choices=('official-install',))
    args=parser.parse_args()
    collect(args.expected_source,args.receipt_tag)
