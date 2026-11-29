"""Deploy reader26/Purchase0 and drain reader25 before applying this installer."""
import ast,hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_saldo_awal import _check
VERSION='0026_pembelian_barang'


def constants(name='pembelian_gate.py'):
    tree=ast.parse((ROOT/'app'/name).read_text())
    return {n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('FOOTPRINT','CATALOG','EXPECTED','ROLES')}


def migration():
    paths=sorted(p for p in(ROOT/'migrations').glob('*.sql') if 4<=int(p.name[:4])<=25)
    assert len(paths)==22
    expected=','.join(f"('{p.stem}','{hashlib.sha256(p.read_bytes()).hexdigest()}')" for p in paths)
    payload=(ROOT/'migrations'/f'{VERSION}.sql').read_bytes();digest=hashlib.sha256(payload).hexdigest();c=constants()
    ready=f"({c['ROLES']}) AND ({c['CATALOG']})='{c['EXPECTED']}'"
    base=_check('faktur_hapus_gate.py');master=_check('persediaan_gate.py');stock=_check('saldo_awal_gate.py');transfer=_check('transfer_gate.py')
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
 IF EXISTS(WITH expected(versi,sha256) AS(VALUES {expected}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed) UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 THEN RAISE EXCEPTION 'Prasyarat pembelian barang tidak sesuai';END IF;
 IF({base}) IS DISTINCT FROM true THEN RAISE EXCEPTION 'Metadata jurnal sebelumnya tidak sesuai';END IF;
 IF NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') THEN
  IF({master}) IS DISTINCT FROM true OR({stock}) IS DISTINCT FROM true OR({transfer}) IS DISTINCT FROM true
  THEN RAISE EXCEPTION 'Metadata25 sebelumnya tidak sesuai';END IF;
 END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_purchase \\gset
\\if :install_purchase
DO $footprint$
BEGIN
 IF({c['FOOTPRINT']}) IS DISTINCT FROM false THEN RAISE EXCEPTION 'Metadata26 tersisa tanpa registry; hentikan';END IF;
END $footprint$;
{payload.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $metadata$
BEGIN
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
 OR({c['FOOTPRINT']}) IS DISTINCT FROM true OR({ready}) IS DISTINCT FROM true OR({base}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL/reader pembelian26 tidak sesuai';END IF;
END $metadata$;
COMMIT;
\\echo LAJUR_MIGRATION_0026_PEMBELIAN_OK
"""


if __name__=='__main__':main(migration)
