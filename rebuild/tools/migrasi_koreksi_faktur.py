"""Install invoice lineage only after deploying/draining schema20-aware readers."""
import hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_dokumen_biaya import PRIOR,MODULE
from migrasi_koreksi_item import VERSION as REV
from migrasi_faktur_jasa import VERSION as SALES
from migrasi_ppn_faktur_jasa import VERSION as TAX
from migrasi_koreksi_dokumen import VERSION as EDIT
from migrasi_koreksi_campuran import VERSION as MIXED
from migrasi_koreksi_parsial import VERSION as PARTIAL
from migrasi_koreksi_langsung import VERSION as DIRECT
from migrasi_hapus_biaya import VERSION as REMOVE
from migrasi_koreksi_penerimaan import VERSION as RECEIPT,_check
VERSION='0020_koreksi_faktur_jasa'


def migration():
    def src(v):return(ROOT/'migrations'/f'{v}.sql').read_bytes()
    expected=','.join(f"('{v}','{hashlib.sha256(src(v)).hexdigest()}')" for v in PRIOR+MODULE+(REV,SALES,TAX,EDIT,MIXED,PARTIAL,DIRECT,REMOVE,RECEIPT))
    payload=src(VERSION);digest=hashlib.sha256(payload).hexdigest()
    previous=_check('penerimaan_koreksi_gate.py');current=_check('faktur_koreksi_gate.py')
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
 IF EXISTS(WITH expected(versi,sha256) AS(VALUES {expected}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed) UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 THEN RAISE EXCEPTION 'Prasyarat koreksi faktur tidak sesuai';END IF;
 IF({previous}) IS DISTINCT FROM true THEN RAISE EXCEPTION 'Metadata/ACL/guard0019 tidak sesuai';END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_invoice_correction \\gset
\\if :install_invoice_correction
{payload.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $metadata$
BEGIN
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
 OR({previous}) IS DISTINCT FROM true OR({current}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL/guard0020 tidak sesuai';END IF;
END $metadata$;
COMMIT;
\\echo LAJUR_MIGRATION_0020_KOREKSI_FAKTUR_OK
"""


if __name__=='__main__':main(migration)
