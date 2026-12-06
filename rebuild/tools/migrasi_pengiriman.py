"""Shipment46: reader46 must support45; drain and verified backup precede migration.

After installation, retain reader46/database bridge46; disabling the feature is
a code rollback, never permission to remove schema46 or its historical records."""
import hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_penanggung_biaya_dimuka import literal,condition
from migrasi_indeks_buku_besar import BASE_CATALOG,EXPECTED_BASE,INDEX_READY
VERSION='0046_pengiriman'

def migration():
    import sys
    sys.path.insert(0,str(ROOT))
    from app import dp_pemesanan_gate as prior,pengiriman_gate as successor
    if successor.VERSION!=VERSION or not successor.pinned():raise ValueError('Shipment46 SQL/catalogue pins are not reviewed')
    raw=(ROOT/'migrations'/f'{VERSION}.sql').read_bytes();digest=hashlib.sha256(raw).hexdigest()
    if successor.MIGRATION_SHA!=digest:raise ValueError('Shipment46 migration source differs from the reviewed pin')
    paths=sorted(p for p in(ROOT/'migrations').glob('*.sql')if 4<=int(p.name[:4])<=45)
    if len(paths)!=42:raise ValueError('Unexpected prior registry')
    expected=','.join('('+literal(p.stem)+','+literal(hashlib.sha256(p.read_bytes()).hexdigest())+')'for p in paths)
    before=' OR\n'.join(condition(q,p,v)for q,p,v in prior.checks())
    after=' OR\n'.join(condition(q,p,v)for q,p,v in successor.checks())
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $registry$
BEGIN
 IF EXISTS(WITH expected(versi,sha256)AS(VALUES {expected}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}'OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Registry atau core sebelum shipment46 berbeda';END IF;
END $registry$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}')AS install_shipment46 \\gset
\\if :install_shipment46
DO $prior$
BEGIN
 IF({successor.FOOTPRINT})IS DISTINCT FROM false OR {before}
 THEN RAISE EXCEPTION 'Prasyarat45 atau footprint46 tidak sesuai';END IF;
END $prior$;
{raw.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $after$
BEGIN
 IF {after}OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}'OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata atau ACL shipment46 tidak sesuai';END IF;
END $after$;
COMMIT;
\\echo LAJUR_MIGRATION_0046_PENGIRIMAN_OK
"""
if __name__=='__main__':main(migration)
