"""Install only after schema23-aware readers are deployed and schema22 readers drained."""
import hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_hapus_faktur import PRIOR,MODULE,REV,SALES,TAX,EDIT,MIXED,PARTIAL,DIRECT,REMOVE,RECEIPT,INVOICE,VERSION as DELETE,_check
from migrasi_gudang_profil import VERSION as MASTER
VERSION='0023_saldo_awal_stok'


def migration():
    def src(v):return(ROOT/'migrations'/f'{v}.sql').read_bytes()
    versions=PRIOR+MODULE+(REV,SALES,TAX,EDIT,MIXED,PARTIAL,DIRECT,REMOVE,RECEIPT,INVOICE,DELETE,MASTER)
    expected=','.join(f"('{v}','{hashlib.sha256(src(v)).hexdigest()}')" for v in versions)
    payload=src(VERSION);digest=hashlib.sha256(payload).hexdigest()
    base=_check('faktur_hapus_gate.py');masters=_check('persediaan_gate.py');stock=_check('saldo_awal_gate.py')
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
 IF EXISTS(WITH expected(versi,sha256) AS(VALUES {expected}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed) UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 THEN RAISE EXCEPTION 'Prasyarat saldo awal tidak sesuai';END IF;
 IF({base}) IS DISTINCT FROM true OR({masters}) IS DISTINCT FROM true THEN RAISE EXCEPTION 'Metadata/ACL/reader0022 tidak sesuai';END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_stock_opening \\gset
\\if :install_stock_opening
{payload.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $metadata$
BEGIN
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
 OR({base}) IS DISTINCT FROM true OR({masters}) IS DISTINCT FROM true OR({stock}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL/reader0023 tidak sesuai';END IF;
END $metadata$;
COMMIT;
\\echo LAJUR_MIGRATION_0023_SALDO_AWAL_OK
"""


if __name__=='__main__':main(migration)
