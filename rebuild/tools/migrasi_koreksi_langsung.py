"""Render an additive all-cash correction capability; prior migrations remain immutable."""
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
VERSION='0017_koreksi_biaya_langsung'


def _check(name):
    tree=ast.parse((ROOT/'app'/name).read_text())
    constants={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)}
    ready=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='ready')
    call=next(n for n in ast.walk(ready) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='execute')
    query=ast.literal_eval(call.args[0])
    if 'TABLES' in constants:
        for key in ('TABLES','VIEWS','PRIVATE'):
            value='ARRAY['+','.join("'lajur."+x+"'" for x in constants[key])+']::text[]'
            query=query.replace('%s::text[]',value,1)
    else:
        for key in ('HELPER','WRITER'):query=query.replace('%s',"'"+constants[key]+"'",1)
    return query


def migration():
    def src(v):return (ROOT/'migrations'/f'{v}.sql').read_bytes()
    expected=','.join(f"('{v}','{hashlib.sha256(src(v)).hexdigest()}')" for v in PRIOR+MODULE+(REV,SALES,TAX,EDIT,MIXED,PARTIAL))
    payload=src(VERSION);digest=hashlib.sha256(payload).hexdigest()
    previous=_check('dokumen_biaya_parsial_gate.py');current=_check('dokumen_biaya_langsung_gate.py')
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
 IF EXISTS(WITH expected(versi,sha256) AS (VALUES {expected}),observed AS (SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM ((TABLE expected EXCEPT TABLE observed) UNION ALL (TABLE observed EXCEPT TABLE expected)) x)
 THEN RAISE EXCEPTION 'Prasyarat koreksi bayar langsung tidak sesuai'; END IF;
 IF ({previous}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL/guard0016 tidak sesuai sebelum0017'; END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_direct_correction \\gset
\\if :install_direct_correction
{payload.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $metadata$
BEGIN
 IF (SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
 OR ({previous}) IS DISTINCT FROM true OR ({current}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL/guard0017 tidak sesuai'; END IF;
END $metadata$;
COMMIT;
\\echo LAJUR_MIGRATION_0017_KOREKSI_LANGSUNG_OK
"""
if __name__=='__main__':main(migration)
