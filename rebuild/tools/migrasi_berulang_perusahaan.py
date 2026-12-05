"""Company recurring42: compatible reader/drain/backup precede this transaction."""
import hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_penanggung_biaya_dimuka import literal,condition
from migrasi_indeks_buku_besar import BASE_CATALOG,EXPECTED_BASE,INDEX_READY
VERSION='0042_berulang_perusahaan'

def migration():
    import sys
    sys.path.insert(0,str(ROOT))
    from app import otomasi_perusahaan_gate as prior,berulang_perusahaan_gate as successor
    raw=(ROOT/'migrations'/f'{VERSION}.sql').read_bytes();digest=hashlib.sha256(raw).hexdigest()
    if successor.MIGRATION_SHA!=digest or not successor.pinned():raise ValueError('Recurring42 SQL/catalogue pins are not reviewed')
    paths=sorted(p for p in(ROOT/'migrations').glob('*.sql')if 4<=int(p.name[:4])<=41)
    if len(paths)!=38:raise ValueError('Unexpected prior registry')
    expected=','.join('('+literal(p.stem)+','+literal(hashlib.sha256(p.read_bytes()).hexdigest())+')'for p in paths)
    before=' OR\n'.join(condition(q,p,v)for q,p,v in prior.checks())
    after=' OR\n'.join(condition(q,p,v)for q,p,v in successor.checks())
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $registry$
BEGIN
 IF EXISTS(WITH expected(versi,sha256)AS(VALUES {expected}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}'OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Registry atau core sebelum recurring42 berbeda';END IF;
END $registry$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}')AS install_recurring42 \\gset
\\if :install_recurring42
DO $prior$
BEGIN
 IF({successor.FOOTPRINT})IS DISTINCT FROM false OR {before}
 THEN RAISE EXCEPTION 'Prasyarat41 atau footprint42 tidak sesuai';END IF;
END $prior$;
{raw.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $after$
BEGIN
 IF {after}OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}'OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata atau ACL recurring42 tidak sesuai';END IF;
END $after$;
COMMIT;
\\echo LAJUR_MIGRATION_0042_BERULANG_PERUSAHAAN_OK
"""
if __name__=='__main__':main(migration)
