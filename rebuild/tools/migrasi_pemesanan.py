"""Commercial order44: compatible reader43, drain and verified backup precede migration."""
import hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_penanggung_biaya_dimuka import literal,condition
from migrasi_indeks_buku_besar import BASE_CATALOG,EXPECTED_BASE,INDEX_READY
VERSION='0044_pemesanan'

def migration():
    import sys
    sys.path.insert(0,str(ROOT))
    from app import penawaran_gate as prior,pemesanan_gate as successor
    raw=(ROOT/'migrations'/f'{VERSION}.sql').read_bytes();digest=hashlib.sha256(raw).hexdigest()
    if successor.MIGRATION_SHA!=digest or not successor.pinned():raise ValueError('Order44 SQL/catalogue pins are not reviewed')
    paths=sorted(p for p in(ROOT/'migrations').glob('*.sql')if 4<=int(p.name[:4])<=43)
    if len(paths)!=40:raise ValueError('Unexpected prior registry')
    expected=','.join('('+literal(p.stem)+','+literal(hashlib.sha256(p.read_bytes()).hexdigest())+')'for p in paths)
    before=' OR\n'.join(condition(q,p,v)for q,p,v in prior.checks())
    after=' OR\n'.join(condition(q,p,v)for q,p,v in successor.checks())
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $registry$
BEGIN
 IF EXISTS(WITH expected(versi,sha256)AS(VALUES {expected}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}'OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Registry atau core sebelum order44 berbeda';END IF;
END $registry$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}')AS install_order44 \\gset
\\if :install_order44
DO $prior$
BEGIN
 IF({successor.FOOTPRINT})IS DISTINCT FROM false OR {before}
 THEN RAISE EXCEPTION 'Prasyarat43 atau footprint43 tidak sesuai';END IF;
END $prior$;
{raw.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $after$
BEGIN
 IF {after}OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}'OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata atau ACL order44 tidak sesuai';END IF;
END $after$;
COMMIT;
\\echo LAJUR_MIGRATION_0044_PEMESANAN_OK
"""
if __name__=='__main__':main(migration)
