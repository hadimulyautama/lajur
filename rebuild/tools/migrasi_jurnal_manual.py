"""Install manual35 after compatible reader, drain and verified backup/restore."""
import ast,hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_pembelian_barang import constants
from migrasi_koreksi_penerimaan import _check
from migrasi_indeks_buku_besar import BASE_CATALOG,EXPECTED_BASE,INDEX_READY
VERSION='0035_jurnal_manual'
def migration():
    old=constants('formula_opsional_gate.py');new=constants('jurnal_umum_gate.py')
    if new['EXPECTED']=='0'*64:raise ValueError('Pin manual35 catalogue before installation')
    paths=sorted(p for p in (ROOT/'migrations').glob('*.sql') if 4<=int(p.name[:4])<=34)
    assert len(paths)==31
    expected=','.join(f"('{p.stem}','{hashlib.sha256(p.read_bytes()).hexdigest()}')" for p in paths)
    raw=(ROOT/'migrations'/f'{VERSION}.sql').read_bytes();digest=hashlib.sha256(raw).hexdigest()
    tree=ast.parse((ROOT/'app/jurnal_umum_gate.py').read_text())
    pin=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='MIGRATION_SHA')
    if pin!=digest:raise ValueError('Manual35 migration pin differs from reviewed SQL')
    old_ready=f"({old['ROLES']}) AND({old['CATALOG']})='{old['EXPECTED']}'"
    new_ready=f"({new['ROLES']}) AND({new['CATALOG']})='{new['EXPECTED']}'"
    base=_check('faktur_hapus_gate.py')
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
 IF EXISTS(WITH expected(versi,sha256) AS(VALUES {expected}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed) UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 THEN RAISE EXCEPTION 'Registry sebelum jurnal manual35 tidak sesuai';END IF;
 IF({old_ready}) IS DISTINCT FROM true OR({base}) IS DISTINCT FROM true
 OR({BASE_CATALOG}) IS DISTINCT FROM '{EXPECTED_BASE}' OR({INDEX_READY}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata jurnal/stock sebelum manual35 tidak sesuai';END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_manual35 \\gset
\\if :install_manual35
DO $footprint$
BEGIN
 IF({new['FOOTPRINT']}) IS DISTINCT FROM false THEN RAISE EXCEPTION 'Footprint manual35 tanpa registry; hentikan';END IF;
END $footprint$;
{raw.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $after$
BEGIN
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
 OR({new['FOOTPRINT']}) IS DISTINCT FROM true OR({new_ready}) IS DISTINCT FROM true OR({old_ready}) IS DISTINCT FROM true
 OR({base}) IS DISTINCT FROM true OR({BASE_CATALOG}) IS DISTINCT FROM '{EXPECTED_BASE}' OR({INDEX_READY}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL manual35 atau jurnal canonical tidak sesuai';END IF;
END $after$;
COMMIT;
\\echo LAJUR_MIGRATION_0035_JURNAL_MANUAL_OK
"""
if __name__=='__main__':main(migration)
