-- Typed77 receipt accrual classification correction527, not a guard waiver.
-- No business DML, new role, grant, table, identity, or journal writer.
-- Caller must hold the existing maintenance fence and enforce lifecycle.
DO $pre527$BEGIN
 IF current_setting('server_version_num')<>'180007' OR
 encode(sha256(convert_to(pg_get_viewdef('lajur.akun_kontrol_pemasok68'::regclass,true),'UTF8')),'hex')<>'5f14922cfa4bfc189a832e537b8cca36a6ed3c0d17eb27f3ca2197381589ba97' THEN
 RAISE EXCEPTION 'Exact existing AP-role view predecessor required';END IF;
 IF to_regclass('lajur.unit_serah_terima77')IS NULL OR to_regclass('lajur.pengakuan_serah_terima77')IS NULL
 OR to_regclass('lajur.identitas_unit_pembelian65')IS NULL THEN
 RAISE EXCEPTION 'Canonical typed77 receipt binding required';END IF;
END $pre527$;
CREATE OR REPLACE VIEW lajur.akun_kontrol_pemasok68 WITH(security_barrier=true)AS
 WITH RECURSIVE kelompok(perusahaan_id,kode)AS(
  SELECT perusahaan_id,kode FROM lajur.rekening WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND kode='2100'AND kategori='liabilitas'
  UNION SELECT r.perusahaan_id,r.kode FROM lajur.rekening r JOIN kelompok k ON(r.perusahaan_id,r.induk_kode)=(k.perusahaan_id,k.kode)WHERE r.kategori='liabilitas'
 ),ap(perusahaan_id,kode)AS(
  SELECT perusahaan_id,kode FROM kelompok
  UNION SELECT perusahaan_id,akun_utang FROM lajur.biaya_terutang
  UNION SELECT perusahaan_id,akun_lawan FROM lajur.item_dokumen_biaya WHERE mode_bayar='terutang'
  UNION SELECT perusahaan_id,akun_utang FROM lajur.pembelian_barang_stok
  UNION SELECT perusahaan_id,akun_utang FROM lajur.pembayaran_pembelian
  UNION SELECT perusahaan_id,detail->>'akun_utang'FROM lajur.kontak WHERE'pemasok'=ANY(tipe)
  UNION SELECT perusahaan_id,akun_utang FROM lajur.profil_nonstok_kandidat
  UNION SELECT perusahaan_id,akun_utang FROM lajur.profil_akun_aset62
  UNION SELECT b.perusahaan_id,b.akun FROM lajur.event_nonstok_kandidat e
   JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(e.perusahaan_id,e.jurnal_id)
   JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)WHERE r.kategori='liabilitas'
   -- Only the original typed77 receipt accrual is GRNI, not invoice AP.
   -- Keep every other event, profile, supplier, tax and historical AP source.
   AND NOT EXISTS(
    SELECT FROM lajur.unit_serah_terima77 u
    JOIN lajur.pengakuan_serah_terima77 receipt
      ON(receipt.perusahaan_id,receipt.dokumen_id)=(u.perusahaan_id,u.dokumen_id)
    JOIN lajur.identitas_unit_pembelian65 identity
      ON(identity.perusahaan_id,identity.dokumen_id,identity.unit_id,identity.aset_id,identity.perolehan_id)
       =(u.perusahaan_id,u.dokumen_id,u.unit_id,u.aset_id,u.perolehan_id)
    WHERE(u.perusahaan_id,u.perolehan_id,u.pengakuan_id)=(e.perusahaan_id,e.perolehan_id,e.id)
      AND e.asal_id IS NULL
      AND e.jenis='akui' AND e.tanggal=receipt.tanggal AND e.jumlah=u.jumlah
      AND(e.snapshot->>'debit',e.snapshot->>'kredit')=(u.akun_aset,u.akun_akrual)
      AND(b.akun,b.debit,b.kredit)=(u.akun_akrual,0,u.jumlah)
      AND u.akun_akrual<>u.akun_utang)
  UNION SELECT b.perusahaan_id,b.akun FROM lajur.peristiwa_pembelian_aset65 e
   JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(e.perusahaan_id,e.jurnal_id)
   JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)WHERE r.kategori='liabilitas'
 )
 SELECT DISTINCT ap.perusahaan_id,ap.kode,'utang_pemasok'::text AS peran FROM ap JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(ap.perusahaan_id,ap.kode)
 WHERE ap.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND ap.kode IS NOT NULL
 UNION SELECT perusahaan_id,akun,'pajak'::text FROM lajur.versi_pajak
 WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND akun IS NOT NULL;
