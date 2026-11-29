"""Reader25/Transfer0 and drained reader24 are mandatory before this installer."""
import ast,hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_saldo_awal import _check
VERSION='0025_transfer_sebagian'


def footprint_sql():
    tree=ast.parse((ROOT/'app/transfer_gate.py').read_text())
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='partial_installed')
    call=next(n for n in ast.walk(fn) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='execute')
    return ast.literal_eval(call.args[0])


def migration():
    paths=sorted(p for p in (ROOT/'migrations').glob('*.sql') if 4<=int(p.name[:4])<=24)
    expected=','.join(f"('{p.stem}','{hashlib.sha256(p.read_bytes()).hexdigest()}')" for p in paths)
    assert len(paths)==21
    payload=(ROOT/'migrations'/f'{VERSION}.sql').read_bytes();digest=hashlib.sha256(payload).hexdigest()
    base=_check('faktur_hapus_gate.py');master=_check('persediaan_gate.py');stock=_check('saldo_awal_gate.py');transfer=_check('transfer_gate.py')
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
 IF EXISTS(WITH expected(versi,sha256) AS(VALUES {expected}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed) UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 THEN RAISE EXCEPTION 'Prasyarat transfer sebagian tidak sesuai';END IF;
 IF({base}) IS DISTINCT FROM true OR({master}) IS DISTINCT FROM true OR({stock}) IS DISTINCT FROM true OR({transfer}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL/reader sebelumnya tidak sesuai';END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_partial \\gset
\\if :install_partial
DO $footprint$
BEGIN
 IF({footprint_sql()}) IS DISTINCT FROM false THEN RAISE EXCEPTION 'Metadata25 tersisa tanpa registry; hentikan';END IF;
END $footprint$;
{payload.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $metadata$
BEGIN
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
 OR({footprint_sql()}) IS DISTINCT FROM true
 OR({base}) IS DISTINCT FROM true OR({master}) IS DISTINCT FROM true OR({stock}) IS DISTINCT FROM true OR({transfer}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL/reader transfer25 tidak sesuai';END IF;
END $metadata$;
COMMIT;
\\echo LAJUR_MIGRATION_0025_TRANSFER_OK
"""


if __name__=='__main__':main(migration)
