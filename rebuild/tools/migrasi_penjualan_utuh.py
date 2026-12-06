"""Render the atomic47..56 upgrade; operator owns target/backup/drain.

Import/render performs no network or database operation. Unreviewed pins keep
this renderer closed. This module deliberately exposes no direct apply CLI;
Beta execution must use the sealed shared maintenance operator.
"""
import argparse
import hashlib
import json
import sys
from migrasi_kontak import ROOT, core_guard
from migrasi_penanggung_biaya_dimuka import literal, condition
from migrasi_indeks_buku_besar import BASE_CATALOG, EXPECTED_BASE, INDEX_READY

VERSIONS = tuple(range(47,57))
APPROVED_ENTRY_ACL = (
    'GRANT EXECUTE ON FUNCTION lajur.permintaan_penjualan56(text,jsonb) '
    'TO lajur_pilot_a,lajur_pilot_b;',
    'GRANT EXECUTE ON FUNCTION lajur.kontrak_penjualan56() '
    'TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;',
)


def _condition(query, params, expected):
    if type(expected) is dict:
        if params:
            raise ValueError('Metadata contract must not take caller values')
        encoded = literal(json.dumps(expected, sort_keys=True, separators=(',',':')))
        return '('+query+') IS DISTINCT FROM '+encoded+'::jsonb'
    return condition(query,params,expected)


def _registry(rows):
    return ','.join('('+literal(version)+','+literal(digest)+')'
                    for version,digest in rows)


def migration():
    sys.path.insert(0,str(ROOT))
    from app import pengiriman_gate as prior, penjualan47_gate as successor
    from app import penjualan47_startup as frozen
    if not successor.pinned():
        raise ValueError('Sales56 SQL/catalogue pins remain unreviewed; renderer closed')
    paths = sorted(p for p in (ROOT/'migrations').glob('*.sql')
                   if 4 <= int(p.name[:4]) <= 56)
    if [int(p.name[:4]) for p in paths] != list(range(4,57)):
        raise ValueError('Require exact source registry4..56')
    rows = [(p.stem,hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths]
    before_rows, new_rows = rows[:43], rows[43:]
    if dict(new_rows) != frozen.MIGRATION_PINS:
        raise ValueError('Source47..56 differs from reviewed pins')
    before = ' OR\n'.join(_condition(q,p,v) for q,p,v in prior.checks())
    after = ' OR\n'.join(_condition(q,p,v) for q,p,v in successor.checks())
    def registry_mismatch(expected):
        return ("EXISTS(WITH expected(versi,sha256)AS(VALUES "+_registry(expected)+
                "),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul) "
                "SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL"
                "(TABLE observed EXCEPT TABLE expected))x)")
    raw = []
    for p,(version,digest) in zip(paths[43:],new_rows,strict=True):
        raw.append(p.read_text())
        raw.append('INSERT INTO lajur.migrasi_modul VALUES('+literal(version)+','+literal(digest)+');')
    return core_guard()+fr"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $registry$
BEGIN
 IF ({registry_mismatch(before_rows)})AND({registry_mismatch(rows)})
 OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}'
 OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Registry atau core sebelum Sales56 berbeda';END IF;
END $registry$;
SELECT count(*)=43 AS install_sales56 FROM lajur.migrasi_modul \gset
\if :install_sales56
DO $prior$
BEGIN
 IF({successor.FOOTPRINT})IS DISTINCT FROM false OR {before}
 THEN RAISE EXCEPTION 'Prasyarat46 atau footprint Sales56 berbeda';END IF;
END $prior$;
{chr(10).join(raw)}
{chr(10).join(APPROVED_ENTRY_ACL)}
\endif
DO $after$
BEGIN
 IF {registry_mismatch(rows)} OR {after}
 OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}'
 OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata atau ACL Sales56 berbeda';END IF;
END $after$;
COMMIT;
\echo LAJUR_MIGRATION_0047_0056_PENJUALAN_OK
"""


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sql',action='store_true',required=True)
    parser.parse_args()
    print(migration(),end='')
