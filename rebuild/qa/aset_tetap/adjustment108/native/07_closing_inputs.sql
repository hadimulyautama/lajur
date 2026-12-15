-- Raw canonical occurrence inputs for the ONE shared Closing Preview owner.
-- security_invoker keeps tenant RLS. No date expansion or second calculator.
-- The consumer MUST retain canonical journal checks and validate formula_valid.

CREATE VIEW lajur.batas_jadwal_asal_penyesuaian_aset WITH(security_invoker=true,security_barrier=true)AS
 SELECT r.perusahaan_id,r.aset_id,(date_trunc('month',r.efektif)::date+CASE WHEN extract(day FROM r.efektif)>20 THEN interval '1 month'ELSE interval '0 month'END)::date batas_awal
 FROM lajur.revisi_penyesuaian_aset_kandidat r WHERE r.versi=1;

CREATE VIEW lajur.jadwal_komponen_penyesuaian_aset WITH(security_invoker=true,security_barrier=true)AS
 SELECT 'aset_penyesuaian'::text module,p.perusahaan_id,p.aset_id parent_id,c.akar document_id,p.id version_id,birth.versi version,
 p.komponen_id,p.id rencana_id,a.nomor||' · '||c.nama label,
 CASE WHEN p.mode='dengan'AND p.mulai IS NOT NULL THEN lajur.tanggal_susut63(p.mulai,1)END mulai,p.umur months,1::integer interval_months,
 least(removed.efektif,stopped.efektif)-1 selesai,
 (p.biaya-p.akumulasi_awal)::numeric total,p.residu::numeric residual,birth.efektif berlaku_mulai
 FROM lajur.rencana_komponen_aset_kandidat p
 JOIN lajur.revisi_penyesuaian_aset_kandidat birth ON(birth.perusahaan_id,birth.aset_id,birth.id)=(p.perusahaan_id,p.aset_id,p.revisi_id)
 JOIN lajur.aset_register a ON(a.perusahaan_id,a.id)=(p.perusahaan_id,p.aset_id)
 JOIN lajur.komponen_penyesuaian_aset_kandidat c ON(c.perusahaan_id,c.aset_id,c.id)=(p.perusahaan_id,p.aset_id,p.komponen_id)
 LEFT JOIN LATERAL(
  SELECT min(r.efektif)efektif FROM lajur.revisi_penyesuaian_aset_kandidat r
  WHERE(r.perusahaan_id,r.aset_id)=(p.perusahaan_id,p.aset_id)AND r.versi>birth.versi
  AND NOT EXISTS(SELECT FROM lajur.ruang_revisi_aset_kandidat l
   WHERE(l.perusahaan_id,l.aset_id,l.revisi_id,l.komponen_id,l.rencana_id)=(p.perusahaan_id,p.aset_id,r.id,p.komponen_id,p.id))
 )removed ON true
 LEFT JOIN LATERAL(
  SELECT min(l.dihentikan)efektif FROM lajur.ruang_revisi_aset_kandidat l
  WHERE(l.perusahaan_id,l.aset_id,l.komponen_id,l.rencana_id)=(p.perusahaan_id,p.aset_id,p.komponen_id,p.id)
 )stopped ON true
 WHERE p.mode='dengan'AND p.mulai IS NOT NULL;

CREATE VIEW lajur.receipt_komponen_penyesuaian_aset WITH(security_invoker=true,security_barrier=true)AS
 SELECT 'aset_penyesuaian'::text module,e.perusahaan_id,e.aset_id parent_id,c.akar document_id,e.rencana_id version_id,
 e.komponen_id,e.ordinal,e.tanggal,CASE WHEN e.jumlah=0 THEN'nol'ELSE'berhasil'END jenis,
 e.jumlah::numeric jumlah,e.jurnal_id,''::text alasan,e.waktu,
 coalesce(p.mode='dengan'AND p.mulai IS NOT NULL AND e.ordinal<=p.umur
 AND e.tanggal=lajur.tanggal_susut63(p.mulai,e.ordinal)
 AND e.jumlah=round((p.biaya-p.akumulasi_awal-p.residu)::numeric*e.ordinal/p.umur)
             -round((p.biaya-p.akumulasi_awal-p.residu)::numeric*(e.ordinal-1)/p.umur)
 AND EXISTS(SELECT FROM lajur.ruang_revisi_aset_kandidat l
 WHERE(l.perusahaan_id,l.aset_id,l.komponen_id,l.rencana_id)=(e.perusahaan_id,e.aset_id,e.komponen_id,e.rencana_id)
 AND l.revisi_id=(SELECT r.id FROM lajur.revisi_penyesuaian_aset_kandidat r
 WHERE(r.perusahaan_id,r.aset_id)=(e.perusahaan_id,e.aset_id)AND r.efektif<=e.tanggal ORDER BY r.versi DESC LIMIT 1)
 AND(l.dihentikan IS NULL OR e.tanggal<l.dihentikan)),false)formula_valid
 FROM lajur.pelaksanaan_komponen_aset_kandidat e JOIN lajur.rencana_komponen_aset_kandidat p
 ON(p.perusahaan_id,p.aset_id,p.komponen_id,p.id)=(e.perusahaan_id,e.aset_id,e.komponen_id,e.rencana_id)
 JOIN lajur.komponen_penyesuaian_aset_kandidat c ON(c.perusahaan_id,c.aset_id,c.id)=(e.perusahaan_id,e.aset_id,e.komponen_id);

REVOKE ALL ON lajur.batas_jadwal_asal_penyesuaian_aset,lajur.jadwal_komponen_penyesuaian_aset,lajur.receipt_komponen_penyesuaian_aset
FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Sole integrator consumes the exact three private hooks in 09_integrator_hooks.sql.
-- No public worker, direct grants, shared DAO edit or independent calculator here.
