"""Install recurring36 only after reader36 drain and verified backup/restore."""
import ast,hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_pembelian_barang import constants
from migrasi_koreksi_penerimaan import _check
from migrasi_indeks_buku_besar import BASE_CATALOG,EXPECTED_BASE,INDEX_READY
VERSION='0036_jurnal_berulang'
def literals(name):
    tree=ast.parse((ROOT/'app'/name).read_text())
    return {n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('EXPECTED','MANUAL35_AFTER','MIGRATION_SHA')}
def migration():
    old=constants('jurnal_umum_gate.py');new=constants('jurnal_berulang_gate.py');pins=literals('jurnal_berulang_gate.py');manual=literals('jurnal_umum_gate.py')
    raw=(ROOT/'migrations'/f'{VERSION}.sql').read_bytes();digest=hashlib.sha256(raw).hexdigest()
    if pins['MIGRATION_SHA']!=digest or any(pins[k]=='0'*64 for k in pins):raise ValueError('Pin recurring36 differs from reviewed SQL/catalogue')
    paths=sorted(p for p in(ROOT/'migrations').glob('*.sql') if 4<=int(p.name[:4])<=35);assert len(paths)==32
    expected=','.join(f"('{p.stem}','{hashlib.sha256(p.read_bytes()).hexdigest()}')" for p in paths)
    stock=constants('formula_opsional_gate.py');stock_pin=literals('formula_opsional_gate.py')
    same=f"({stock['ROLES']}) AND({stock['CATALOG']})='{stock['EXPECTED']}' AND(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0034_formula_opsional')='{stock_pin['MIGRATION_SHA']}'"
    base=_check('faktur_hapus_gate.py')
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
 IF EXISTS(WITH expected(versi,sha256) AS(VALUES {expected}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed) UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 THEN RAISE EXCEPTION 'Registry sebelum recurring36 tidak sesuai';END IF;
 IF({same}) IS DISTINCT FROM true OR({base}) IS DISTINCT FROM true OR({BASE_CATALOG}) IS DISTINCT FROM '{EXPECTED_BASE}'
 OR({INDEX_READY}) IS DISTINCT FROM true OR(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0035_jurnal_manual') IS DISTINCT FROM '{manual['MIGRATION_SHA']}'
 THEN RAISE EXCEPTION 'Metadata sebelumnya tidak sesuai';END IF;
 IF NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') THEN
  IF({old['ROLES']}) IS DISTINCT FROM true OR({old['CATALOG']}) IS DISTINCT FROM '{old['EXPECTED']}'
  OR({new['FOOTPRINT']}) IS DISTINCT FROM false THEN
  RAISE EXCEPTION 'Metadata35 atau footprint36 sebelum instalasi tidak sesuai';END IF;
 END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_recurring36 \\gset
\\if :install_recurring36
{raw.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $after$
BEGIN
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
 OR({new['FOOTPRINT']}) IS DISTINCT FROM true OR({new['ROLES']}) IS DISTINCT FROM true
 OR({new['CATALOG']}) IS DISTINCT FROM '{new['EXPECTED']}'
 OR({old['CATALOG']}) IS DISTINCT FROM '{pins['MANUAL35_AFTER']}'
 OR({same}) IS DISTINCT FROM true OR({base}) IS DISTINCT FROM true
 OR({BASE_CATALOG}) IS DISTINCT FROM '{EXPECTED_BASE}' OR({INDEX_READY}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL recurring36 atau jurnal canonical tidak sesuai';END IF;
END $after$;
COMMIT;
\\echo LAJUR_MIGRATION_0036_JURNAL_BERULANG_OK
"""
if __name__=='__main__':main(migration)
