"""Install planned quantities34 after compatible reader34, drain and verified backup/restore."""
import ast,hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_pembelian_barang import constants
from migrasi_koreksi_penerimaan import _check
from migrasi_indeks_buku_besar import BASE_CATALOG,EXPECTED_BASE,INDEX_READY
VERSION='0034_formula_opsional'

def migration():
    previous=constants('konversi_koreksi_gate.py');current=constants('formula_opsional_gate.py')
    if current['EXPECTED']=='0'*64:raise ValueError('Pin catalogue34 independently before installation')
    paths=sorted(p for p in(ROOT/'migrations').glob('*.sql') if 4<=int(p.name[:4])<=33)
    assert len(paths)==30
    expected=','.join(f"('{p.stem}','{hashlib.sha256(p.read_bytes()).hexdigest()}')" for p in paths)
    raw=(ROOT/'migrations'/f'{VERSION}.sql').read_bytes();digest=hashlib.sha256(raw).hexdigest()
    tree=ast.parse((ROOT/'app/formula_opsional_gate.py').read_text())
    pinned=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='MIGRATION_SHA')
    if pinned!=digest:raise ValueError('Registry34 pin does not match reviewed migration bytes')
    old=f"({previous['ROLES']}) AND({previous['CATALOG']})='{previous['EXPECTED']}'"
    new=f"({current['ROLES']}) AND({current['CATALOG']})='{current['EXPECTED']}'"
    base=_check('faktur_hapus_gate.py')
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
 IF EXISTS(WITH expected(versi,sha256) AS(VALUES {expected}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed) UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 THEN RAISE EXCEPTION 'Prasyarat sebelum formula opsional tidak sesuai';END IF;
 IF({base}) IS DISTINCT FROM true OR({BASE_CATALOG}) IS DISTINCT FROM '{EXPECTED_BASE}' OR({INDEX_READY}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata jurnal/indeks0032 sebelumnya tidak sesuai';END IF;
 IF NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AND({old}) IS DISTINCT FROM true THEN
  RAISE EXCEPTION 'Metadata stok0033 sebelum formula opsional tidak sesuai';END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_optional_formula34 \\gset
\\if :install_optional_formula34
DO $footprint$
BEGIN
 IF({current['FOOTPRINT']}) IS DISTINCT FROM false THEN RAISE EXCEPTION 'Footprint34 tanpa registry; hentikan';END IF;
END $footprint$;
{raw.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $metadata$
BEGIN
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
 OR({current['FOOTPRINT']}) IS DISTINCT FROM true OR({new}) IS DISTINCT FROM true OR({base}) IS DISTINCT FROM true
 OR({BASE_CATALOG}) IS DISTINCT FROM '{EXPECTED_BASE}' OR({INDEX_READY}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL/reader formula opsional34 tidak sesuai';END IF;
END $metadata$;
COMMIT;
\\echo LAJUR_MIGRATION_0034_FORMULA_OPSIONAL_OK
"""

if __name__=='__main__':main(migration)
