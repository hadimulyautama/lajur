"""Add terminal removal only after a compatible reader has replaced all old workers."""
import ast
import hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_dokumen_biaya import PRIOR,MODULE
from migrasi_koreksi_item import VERSION as REV
from migrasi_faktur_jasa import VERSION as SALES
from migrasi_ppn_faktur_jasa import VERSION as TAX
from migrasi_koreksi_dokumen import VERSION as EDIT
from migrasi_koreksi_campuran import VERSION as MIXED
from migrasi_koreksi_parsial import VERSION as PARTIAL
from migrasi_koreksi_langsung import VERSION as DIRECT,_check
VERSION='0018_hapus_biaya'


def migration():
    def src(v):return (ROOT/'migrations'/f'{v}.sql').read_bytes()
    expected=','.join(f"('{v}','{hashlib.sha256(src(v)).hexdigest()}')" for v in PRIOR+MODULE+(REV,SALES,TAX,EDIT,MIXED,PARTIAL,DIRECT))
    payload=src(VERSION);digest=hashlib.sha256(payload).hexdigest()
    previous=_check('dokumen_biaya_parsial_gate.py');direct=_check('dokumen_biaya_langsung_gate.py')
    tree=ast.parse((ROOT/'app/dokumen_biaya_hapus_gate.py').read_text())
    ready=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='ready')
    call=next(n for n in ast.walk(ready) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='execute')
    current=ast.literal_eval(call.args[0])
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
 IF EXISTS(WITH expected(versi,sha256) AS (VALUES {expected}),observed AS (SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM ((TABLE expected EXCEPT TABLE observed) UNION ALL (TABLE observed EXCEPT TABLE expected)) x)
 THEN RAISE EXCEPTION 'Prasyarat Hapus biaya tidak sesuai'; END IF;
 IF ({previous}) IS DISTINCT FROM true OR ({direct}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL/guard0017 tidak sesuai sebelum0018'; END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_expense_removal \\gset
\\if :install_expense_removal
{payload.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $metadata$
BEGIN
 IF (SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
 OR ({previous}) IS DISTINCT FROM true OR ({direct}) IS DISTINCT FROM true OR ({current}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL/guard0018 tidak sesuai'; END IF;
END $metadata$;
COMMIT;
\\echo LAJUR_MIGRATION_0018_HAPUS_BIAYA_OK
"""
if __name__=='__main__':main(migration)
