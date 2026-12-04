"""Install identities37 after compatible reader/drain and verified backup/restore; never change ledger rows."""
import ast,hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_indeks_buku_besar import BASE_CATALOG,EXPECTED_BASE,INDEX_READY
VERSION='0037_nomor_jurnal'
def literals(name):
    out={}
    for n in ast.parse((ROOT/'app'/name).read_text()).body:
        if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name):
            try:out[n.targets[0].id]=ast.literal_eval(n.value)
            except (ValueError,TypeError):pass
    return out

def migration():
    new=literals('nomor_jurnal_gate.py');old=literals('jurnal_berulang_gate.py');stock=literals('formula_opsional_gate.py');manual=literals('jurnal_umum_gate.py')
    raw=(ROOT/'migrations'/f'{VERSION}.sql').read_bytes();digest=hashlib.sha256(raw).hexdigest()
    if new['MIGRATION_SHA']!=digest or any(new[k]=='0'*64 for k in ('EXPECTED','STOCK34_AFTER','RECURRING36_AFTER')):
        raise ValueError('Number37 SQL/catalog pins must match the independently reviewed migration')
    paths=sorted(p for p in (ROOT/'migrations').glob('*.sql') if 4<=int(p.name[:4])<=36);assert len(paths)==33
    expected=','.join(f"('{p.stem}','{hashlib.sha256(p.read_bytes()).hexdigest()}')" for p in paths)
    partial=literals('dokumen_biaya_parsial_gate.py');arrays=['ARRAY['+','.join("'lajur."+v+"'" for v in partial[k])+']::text[]' for k in ('TABLES','VIEWS','PRIVATE')]
    compat=new['PARTIAL16_COMPAT'];assert compat.count('%s')==3
    for value in arrays:compat=compat.replace('%s',value,1)
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $registry$
BEGIN
 IF EXISTS(WITH expected(versi,sha256) AS(VALUES {expected}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed) UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 THEN RAISE EXCEPTION 'Registry sebelum nomor37 berbeda';END IF;
 IF({new['ROLES']}) IS DISTINCT FROM true OR({manual['CATALOG']}) IS DISTINCT FROM '{old['MANUAL35_AFTER']}'
 OR({BASE_CATALOG}) IS DISTINCT FROM '{EXPECTED_BASE}' OR({INDEX_READY}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata canonical/manual atau peran berbeda';END IF;
END $registry$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_number37 \\gset
\\if :install_number37
DO $prior$
BEGIN
 IF({stock['CATALOG']}) IS DISTINCT FROM '{stock['EXPECTED']}' OR({old['CATALOG']}) IS DISTINCT FROM '{old['EXPECTED']}'
 OR({new['FOOTPRINT']}) IS DISTINCT FROM false
 THEN RAISE EXCEPTION 'Prasyarat36 atau footprint37 tidak sesuai';END IF;
END $prior$;
{raw.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
-- Force-RLS owner cannot enumerate every tenant. This exact operator backfill is
-- performed as the verified local postgres session, never as an HTTP principal.
SET LOCAL ROLE postgres;
SET LOCAL statement_timeout='5min';
DO $backfill$
DECLARE j record;
BEGIN
 FOR j IN SELECT perusahaan_id,id FROM lajur.jurnal ORDER BY perusahaan_id,tanggal,diposting_pada,id LOOP
  PERFORM lajur._alokasi_nomor_jurnal37(j.perusahaan_id,j.id,true);
 END LOOP;
END $backfill$;
SET LOCAL ROLE lajur_pilot_owner;
SET LOCAL statement_timeout='30s';
\\endif
DO $after$
BEGIN
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
 OR({new['CATALOG']}) IS DISTINCT FROM '{new['EXPECTED']}'
 OR({stock['CATALOG']}) IS DISTINCT FROM '{new['STOCK34_AFTER']}'
 OR({old['CATALOG']}) IS DISTINCT FROM '{new['RECURRING36_AFTER']}'
 OR({manual['CATALOG']}) IS DISTINCT FROM '{old['MANUAL35_AFTER']}'
 OR({compat}) IS DISTINCT FROM true OR({BASE_CATALOG}) IS DISTINCT FROM '{EXPECTED_BASE}' OR({INDEX_READY}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL nomor37 tidak sesuai';END IF;
END $after$;
SET LOCAL ROLE postgres;
DO $coverage$
BEGIN
 IF EXISTS(SELECT FROM lajur.jurnal j LEFT JOIN lajur.nomor_jurnal37 n ON(n.perusahaan_id,n.jurnal_id)=(j.perusahaan_id,j.id) WHERE n.jurnal_id IS NULL)
 OR EXISTS(SELECT FROM lajur.antrean_nomor_jurnal37)
 THEN RAISE EXCEPTION 'Cakupan nomor jurnal atau antrean belum lengkap';END IF;
END $coverage$;
COMMIT;
\\echo LAJUR_MIGRATION_0037_NOMOR_JURNAL_OK
"""
if __name__=='__main__':main(migration)
