"""Install credit goods invoice31 only after reader31/flag0, old reader drain and verified backup/restore."""
import hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_pembelian_barang import constants
from migrasi_koreksi_penerimaan import _check
VERSION='0031_faktur_barang'

def migration():
    previous=constants('konversi_samping_gate.py');current=constants('penjualan_barang_gate.py')
    if current['EXPECTED']=='0'*64:raise ValueError('Pin catalogue31 from independent fixture before installation')
    paths=sorted(p for p in(ROOT/'migrations').glob('*.sql') if 4<=int(p.name[:4])<=30)
    assert len(paths)==27
    expected=','.join(f"('{p.stem}','{hashlib.sha256(p.read_bytes()).hexdigest()}')" for p in paths)
    raw=(ROOT/'migrations'/f'{VERSION}.sql').read_bytes();digest=hashlib.sha256(raw).hexdigest()
    old=f"({previous['ROLES']}) AND({previous['CATALOG']})='{previous['EXPECTED']}'"
    new=f"({current['ROLES']}) AND({current['CATALOG']})='{current['EXPECTED']}'"
    base=_check('faktur_hapus_gate.py')
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
 IF EXISTS(WITH expected(versi,sha256) AS(VALUES {expected}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed) UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 THEN RAISE EXCEPTION 'Prasyarat sebelum faktur barang tidak sesuai';END IF;
 IF({base}) IS DISTINCT FROM true THEN RAISE EXCEPTION 'Metadata jurnal sebelumnya tidak sesuai';END IF;
 IF NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AND({old}) IS DISTINCT FROM true THEN
  RAISE EXCEPTION 'Metadata30 sebelum penjualan tidak sesuai';END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_goods_invoice31 \\gset
\\if :install_goods_invoice31
DO $footprint$
BEGIN
 IF({current['FOOTPRINT']}) IS DISTINCT FROM false THEN RAISE EXCEPTION 'Footprint31 tanpa registry; hentikan';END IF;
END $footprint$;
{raw.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $metadata$
BEGIN
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
 OR({current['FOOTPRINT']}) IS DISTINCT FROM true OR({new}) IS DISTINCT FROM true OR({base}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL/reader faktur31 tidak sesuai';END IF;
END $metadata$;
COMMIT;
\\echo LAJUR_MIGRATION_0031_FAKTUR_BARANG_OK
"""

if __name__=='__main__':main(migration)
