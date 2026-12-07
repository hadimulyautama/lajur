"""Kas dan bank pada bagan akun standar pilot, dalam satuan minor jurnal."""
from uuid import NAMESPACE_URL, uuid5

from psycopg.types.json import Jsonb

from .jurnal import JurnalTidakValid, nilai_minor

# The standard chart defines 1100 as the cash/bank group. Follow codes and
# tenant-scoped parentage, never a display name or just a numeric prefix.
KELOMPOK = """
WITH RECURSIVE kas(kode) AS (
    SELECT kode FROM lajur.rekening WHERE kode='1100' AND kategori='aset'
    UNION
    SELECT r.kode FROM lajur.rekening r JOIN kas k ON r.induk_kode=k.kode
    WHERE r.kategori='aset'
)
"""
SALDO = KELOMPOK + """
SELECT r.kode, r.nama, r.aktif, COALESCE(sum(b.debit-b.kredit),0)
FROM kas k JOIN lajur.rekening r ON r.kode=k.kode
LEFT JOIN lajur.baris_jurnal b ON b.akun=r.kode AND b.perusahaan_id=r.perusahaan_id
WHERE EXISTS (SELECT 1 FROM lajur.baris_jurnal t WHERE t.akun=r.kode)
   OR (r.kode<>'1100' AND r.aktif AND NOT EXISTS (
       SELECT 1 FROM lajur.rekening sub WHERE sub.induk_kode=r.kode AND sub.aktif))
GROUP BY r.kode,r.nama,r.aktif ORDER BY r.kode
"""
# Filter the cash-code set on journal lines so PostgreSQL can use the existing
# company/account index when selective. UNION keeps codes unique; each cash line
# remains a separate row in the date-ordered result.
MUTASI = KELOMPOK + """
SELECT j.id,j.tanggal,j.keterangan,b.akun,b.debit,b.kredit,b.urutan
FROM lajur.jurnal j JOIN lajur.baris_jurnal b
  ON (b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id) AND b.akun = ANY(ARRAY(SELECT kode FROM kas))
ORDER BY j.tanggal DESC,j.diposting_pada DESC,j.id,b.urutan LIMIT 100
"""
PILIHAN = KELOMPOK + """
SELECT r.kode,r.nama,r.kategori FROM lajur.rekening r
WHERE r.aktif AND NOT EXISTS (
    SELECT 1 FROM lajur.rekening sub WHERE sub.induk_kode=r.kode AND sub.aktif)
AND (r.kategori='beban' OR (r.kode<>'1100' AND r.kode IN (SELECT kode FROM kas)))
ORDER BY r.kode
"""


def rupiah(minor):
    minor = int(minor)
    angka, sen = divmod(abs(minor), 100)
    return ('−' if minor < 0 else '') + 'Rp' + format(angka, ',').replace(',', '.') + f',{sen:02}'


def simpan_draf(connection, session, key, sumber, beban, jumlah, keterangan):
    actor, company, _ = session
    nilai = nilai_minor(jumlah)
    if nilai <= 0 or not keterangan.strip() or len(keterangan) > 480:
        raise JurnalTidakValid('Isi keterangan dan jumlah biaya yang lebih besar dari nol.')
    ident = uuid5(NAMESPACE_URL, f'lajur/biaya-tunai/{company}/{actor}/{key}')
    deskripsi = 'Biaya tunai · ' + keterangan.strip()
    baris = [{'akun': beban, 'debit': nilai, 'kredit': 0},
             {'akun': sumber, 'debit': 0, 'kredit': nilai}]
    # Same contract as the chart and journal writers. A concurrent account
    # edit cannot slip between checking the eligible leaves and inserting.
    connection.execute('SELECT pg_catalog.pg_advisory_xact_lock_shared(714602983771::bigint)')
    pilihan = {kode: kategori for kode, _, kategori in connection.execute(PILIHAN)}
    if pilihan.get(sumber) != 'aset' or pilihan.get(beban) != 'beban':
        raise JurnalTidakValid('Pilih akun kas atau bank dan akun beban aktif dari perusahaan ini.')
    inserted = connection.execute("""
        INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
        VALUES (%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING RETURNING id
        """, (ident, company, actor, deskripsi, Jsonb(baris))).fetchone()
    if inserted is None:
        row = connection.execute("""
            SELECT keterangan,baris,dibuat_oleh,diarsipkan_pada FROM lajur.draf
            WHERE id=%s AND perusahaan_id=%s""", (ident, company)).fetchone()
        if row != (deskripsi, baris, actor, None):
            raise JurnalTidakValid('Formulir ini sudah digunakan untuk draf lain. Buka formulir baru.')
    return ident
