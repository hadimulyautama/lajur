"""Additive master-only migration; retain schema21 journal reader semantics."""
import hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_hapus_faktur import PRIOR,MODULE,REV,SALES,TAX,EDIT,MIXED,PARTIAL,DIRECT,REMOVE,RECEIPT,INVOICE,VERSION as DELETE,_check
VERSION='0022_gudang_profil_persediaan'


def migration():
    def src(v): return (ROOT/'migrations'/f'{v}.sql').read_bytes()
    expected=','.join(f"('{v}','{hashlib.sha256(src(v)).hexdigest()}')" for v in PRIOR+MODULE+(REV,SALES,TAX,EDIT,MIXED,PARTIAL,DIRECT,REMOVE,RECEIPT,INVOICE,DELETE))
    payload=src(VERSION); digest=hashlib.sha256(payload).hexdigest()
    previous=_check('faktur_hapus_gate.py');current=_check('persediaan_gate.py')
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
 IF EXISTS(WITH expected(versi,sha256) AS(VALUES {expected}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed) UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 THEN RAISE EXCEPTION 'Prasyarat gudang/profil tidak sesuai';END IF;
 IF({previous}) IS DISTINCT FROM true THEN RAISE EXCEPTION 'Metadata/ACL/guard0021 tidak sesuai';END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_inventory_masters \\gset
\\if :install_inventory_masters
{payload.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $metadata$
BEGIN
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
 OR({previous}) IS DISTINCT FROM true OR({current}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL/guard0022 tidak sesuai';END IF;
END $metadata$;
COMMIT;
\\echo LAJUR_MIGRATION_0022_GUDANG_PROFIL_OK
"""


if __name__=='__main__': main(migration)
