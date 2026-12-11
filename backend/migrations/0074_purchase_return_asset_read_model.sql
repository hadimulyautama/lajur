-- Read projection only. No writable balance, copies, or register mutation.
-- Access is granted only as a separately reviewed public read surface; private
-- unit/return tables and helpers remain unavailable to application principals.
SET LOCAL ROLE lajur_pilot_owner;
CREATE VIEW lajur.retur_aset_efektif74 WITH(security_barrier=true)AS
 SELECT i.perusahaan_id,unit_identity.aset_id,unit_identity.perolehan_id,
  h.id AS retur_id,h.nomor AS nomor_retur,leaf.id AS versi_retur,leaf.revisi,leaf.tanggal,
  (i.snapshot->>'value_minor')::bigint AS biaya_perolehan,
  (i.snapshot->>'accumulated_minor')::bigint AS akumulasi_dilepas,
  (i.snapshot->>'carrying_minor')::bigint AS nilai_buku_dilepas,
  (i.snapshot->>'gain_minor')::bigint AS laba,
  (i.snapshot->>'input_vat_minor')::bigint AS ppn_dikembalikan
 FROM lajur.item_retur_aset74 i JOIN lajur.identitas_unit_pembelian65 unit_identity
 ON(unit_identity.perusahaan_id,unit_identity.dokumen_id,unit_identity.unit_id)=(i.perusahaan_id,i.tagihan_id,i.unit_id)
 JOIN lajur.dokumen_penyelesaian69 h ON(h.perusahaan_id,h.id,h.sumber_tagihan65)=(i.perusahaan_id,i.dokumen_id,i.tagihan_id)
 JOIN LATERAL(SELECT *FROM lajur.versi_penyelesaian69 leaf
  WHERE(leaf.perusahaan_id,leaf.dokumen_id)=(h.perusahaan_id,h.id)ORDER BY leaf.revisi DESC LIMIT 1)leaf
 ON leaf.status='aktif'AND leaf.revisi=i.revisi
 WHERE i.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND h.jenis='return'
  AND leaf.payload->'source'->>'kind'='asset_invoice';
REVOKE ALL ON lajur.retur_aset_efektif74 FROM PUBLIC;
-- Public, tenant-filtered READ projection only; private tables/helpers unchanged.
GRANT SELECT ON lajur.retur_aset_efektif74 TO lajur_pilot_a,lajur_pilot_b;
