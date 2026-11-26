"""Install after exact dual23/24 reader flag0 is live and reader23 drained."""
import ast,hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_saldo_awal import PRIOR,MODULE,REV,SALES,TAX,EDIT,MIXED,PARTIAL,DIRECT,REMOVE,RECEIPT,INVOICE,DELETE,MASTER,VERSION as STOCK,_check
VERSION='0024_transfer_stok'


def installed_sql():
    tree=ast.parse((ROOT/'app/transfer_gate.py').read_text())
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='installed')
    call=next(n for n in ast.walk(fn) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='execute')
    return ast.literal_eval(call.args[0])


def migration():
    def src(v):return(ROOT/'migrations'/f'{v}.sql').read_bytes()
    versions=PRIOR+MODULE+(REV,SALES,TAX,EDIT,MIXED,PARTIAL,DIRECT,REMOVE,RECEIPT,INVOICE,DELETE,MASTER,STOCK)
    expected=','.join(f"('{v}','{hashlib.sha256(src(v)).hexdigest()}')" for v in versions)
    payload=src(VERSION);digest=hashlib.sha256(payload).hexdigest()
    base=_check('faktur_hapus_gate.py');masters=_check('persediaan_gate.py');stock=_check('saldo_awal_gate.py');transfer=_check('transfer_gate.py')
    footprint=installed_sql()
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
 IF EXISTS(WITH expected(versi,sha256) AS(VALUES {expected}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed) UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 THEN RAISE EXCEPTION 'Prasyarat transfer tidak sesuai';END IF;
 IF({base}) IS DISTINCT FROM true OR({masters}) IS DISTINCT FROM true OR({stock}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL/reader stok sebelumnya tidak sesuai';END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_transfer \\gset
\\if :install_transfer
DO $partial$
BEGIN
 IF({footprint}) IS DISTINCT FROM false THEN RAISE EXCEPTION 'Metadata transfer tersisa tanpa registry; hentikan';END IF;
END $partial$;
{payload.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $metadata$
BEGIN
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
 OR({base}) IS DISTINCT FROM true OR({masters}) IS DISTINCT FROM true OR({stock}) IS DISTINCT FROM true OR({transfer}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL/reader transfer0024 tidak sesuai';END IF;
END $metadata$;
COMMIT;
\\echo LAJUR_MIGRATION_0024_TRANSFER_OK
"""


if __name__=='__main__':main(migration)
