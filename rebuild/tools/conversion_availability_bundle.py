"""Atomic, sealed read-extension installer for exact schema74.

The extension has its own signed catalogue and does not advance migrasi_modul:
registri_inti_keuangan74 deliberately seals its complete 71-row module set.
No writer, canonical registry, business table, or historical row is changed.
"""
import hashlib
from pathlib import Path
from migrasi_kontak import core_guard, main
from financial74_bundle import guard
import financial74_source as canonical

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'backend/migrations/pending_conversion_availability.sql'
SOURCE_SHA = '140e57aba9f7748af247a8efff1c8f653aa846000e86e27a3d2cb5543df1c8a4'
REGISTRY_SHA = 'dcf6aefc3771362790470239f8076054ea9f87e4d431eb906b56862c14e0604d'
EXTENSION = 'conversion-availability-read-v1'

def migration():
    import sys
    sys.path.insert(0, str(ROOT / 'rebuild'))
    from app import financial_startup74 as schema
    raw = SOURCE.read_text()
    if hashlib.sha256(raw.encode()).hexdigest() != SOURCE_SHA:
        raise ValueError('Read extension source differs from reviewed pin')
    _, module, _, before = canonical.assembled(purpose='fixture')
    if module != [schema.VERSION, schema.MIGRATION_SHA] or len(before) != 70:
        raise ValueError('Exact schema74 source required')
    rows = before + [module]
    sql = core_guard() + '\nSELECT pg_advisory_xact_lock(714602983771::bigint);\n'
    sql += guard(schema, rows, 'read_extension_before')
    sql += """
DO $read_extension_footprint$ BEGIN
 IF (to_regprocedure('lajur.registri_kesiapan_konversi()') IS NULL)
 IS DISTINCT FROM (to_regprocedure('lajur.baca_kesiapan_konversi(text,jsonb)') IS NULL)
 THEN RAISE EXCEPTION 'Incomplete conversion read extension'; END IF;
END $read_extension_footprint$;
SELECT to_regprocedure('lajur.registri_kesiapan_konversi()') IS NULL AS install_read_extension \\gset
\\if :install_read_extension
"""
    sql += raw + '\n\\endif\n'
    sql += "DO $read_extension_pin$ BEGIN IF lajur.registri_kesiapan_konversi() IS DISTINCT FROM '" + REGISTRY_SHA + "' THEN RAISE EXCEPTION 'Conversion read extension seal differs'; END IF; END $read_extension_pin$;\n"
    sql += guard(schema, rows, 'read_extension_after')
    return sql + 'COMMIT;\n\\echo LAJUR_CONVERSION_AVAILABILITY_READ_V1_VERIFIED\n'

if __name__ == '__main__':
    main(migration)
