-- REVIEW CANDIDATE502; NOT INSTALLED. Read-only scoped classification only.
-- No direct table SELECT/grant, account/journal/asset writer or policy change.
-- Same canonical actors as existing77 readers. Installation/recovery require review.
SET LOCAL ROLE lajur_pilot_owner;
DO $eligibility_guard502$DECLARE p record;BEGIN
 IF current_user<>'lajur_pilot_owner'OR NOT EXISTS(SELECT FROM pg_locks
 WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND mode='ExclusiveLock'
 AND classid=(714602983771::bigint>>32)::oid AND objid=(714602983771::bigint&4294967295)::oid AND objsubid=1)THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Reader memerlukan installer kanonis eksklusif';END IF;
 IF to_regprocedure('lajur.serah_terima_aset_baru77(uuid,uuid)')IS NOT NULL THEN
  SELECT *INTO STRICT p FROM pg_proc WHERE oid=to_regprocedure('lajur.serah_terima_aset_baru77(uuid,uuid)');
  IF p.proowner<>current_user::regrole OR NOT p.prosecdef OR p.provolatile<>'s'
   OR p.proconfig IS DISTINCT FROM ARRAY['search_path=pg_catalog']::text[]
   OR encode(sha256(convert_to(p.prosrc,'UTF8')),'hex')<>'ef0c86f9568efa5045ee524bf5ba85cb70d994692cd899f8485b68c9eb3b48c7'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Reader existing berbeda dari kandidat; tidak diganti';END IF;
 END IF;
END $eligibility_guard502$;
CREATE OR REPLACE FUNCTION lajur.serah_terima_aset_baru77(p_doc uuid,p_version uuid)RETURNS boolean
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $reader502$
DECLARE t uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_nonstok_kandidat();
 IF p_doc IS NULL OR p_version IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi sumber wajib';END IF;
 SELECT *INTO STRICT v FROM lajur.versi_dokumen_pembelian65 x
 WHERE(x.perusahaan_id,x.dokumen_id)=(t,p_doc)ORDER BY x.revisi DESC LIMIT 1;
 IF v.id IS DISTINCT FROM p_version THEN
  RAISE EXCEPTION USING ERRCODE='40001',MESSAGE='Versi sumber berubah; buka dokumen terbaru';END IF;
 IF lajur._tujuan_dokumen_pengadaan67(t,p_doc)IS DISTINCT FROM'aset'OR v.status<>'disetujui'
 OR NOT EXISTS(SELECT FROM lajur.dokumen_pembelian65 d WHERE(d.perusahaan_id,d.id)=(t,p_doc)AND d.jenis IN('pesanan','pembelian'))THEN
  RETURN false;END IF;
 -- One mapped commercial line makes the WHOLE (including mixed) receipt
 -- ineligible for NEW-asset77 recognition. The existing invoice writer owns it.
 RETURN NOT EXISTS(SELECT FROM lajur.tujuan_perbaikan_pembelian x
 WHERE(x.perusahaan_id,x.dokumen_id,x.revisi_dokumen,x.versi_dokumen)=(t,p_doc,v.revisi,v.id));
END $reader502$;
REVOKE ALL ON FUNCTION lajur.serah_terima_aset_baru77(uuid,uuid)
 FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.serah_terima_aset_baru77(uuid,uuid)TO lajur_pilot_a,lajur_pilot_b;
