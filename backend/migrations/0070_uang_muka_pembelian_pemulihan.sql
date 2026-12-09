-- Resolving an uncertain command does not erase a transaction. If applied,
-- return the immutable financial receipt. Otherwise reserve the SAME canonical
-- nonce as a terminal cancellation, preventing any late original POST.
CREATE FUNCTION lajur._status_permintaan_uang70(t uuid,a uuid,role_id oid,key uuid,p_expected jsonb DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE v lajur.versi_uang_muka70%ROWTYPE;h lajur.dokumen_uang_muka70%ROWTYPE;r lajur.request_aset_kandidat%ROWTYPE;
BEGIN
 SELECT *INTO v FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,permintaan_id)=(t,key);
 IF FOUND THEN
  IF(v.pengguna_id,v.prinsipal,v.prinsipal_oid)IS DISTINCT FROM(a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Akses permintaan tidak sesuai';END IF;
  IF p_expected IS NOT NULL AND v.payload IS DISTINCT FROM p_expected THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan telah tercatat dengan isian berbeda. Periksa detail transaksi';END IF;
  SELECT *INTO STRICT h FROM lajur.dokumen_uang_muka70 WHERE(perusahaan_id,id)=(t,v.dokumen_id);
  RETURN jsonb_build_object('document_id',h.id,'event_id',v.id,'revision',v.revisi,'number',h.nomor,'replayed',true);
 END IF;
 SELECT *INTO r FROM lajur.request_aset_kandidat WHERE(perusahaan_id,permintaan_id,jalur)=(t,key,'uang_muka70_cancel');
 IF FOUND THEN
  IF(r.pengguna_id,r.payload->>'principal',(r.payload->>'principal_oid')::oid)IS DISTINCT FROM(a,session_user::text,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Akses permintaan tidak sesuai';END IF;
  IF p_expected IS NOT NULL AND r.payload->'original_command'IS DISTINCT FROM p_expected THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah ditutup dengan isian berbeda';END IF;
  RETURN jsonb_build_object('state','cancelled','request_id',key);
 END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur._status_permintaan_uang70(uuid,uuid,oid,uuid,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.batalkan_permintaan_uang_muka70(p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p jsonb:=lajur._perintah_uang70(p_raw);t uuid;a uuid;role_id oid;key uuid:=(p->>'request_id')::uuid;known jsonb;payload jsonb;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed'OR current_setting('transaction_read_only')<>'off'THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Pemulihan memerlukan transaksi READ COMMITTED baru';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF t::text IS DISTINCT FROM p->>'company_id'THEN RAISE NO_DATA_FOUND;END IF;
 IF jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR(p->>'fingerprint')!~'^[0-9a-f]{64}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian permintaan asli dan pratinjaunya wajib';END IF;
 -- Same lock order as Save70. A commit/rollback already in progress resolves
 -- first; VOLATILE SPI reads use a fresh RC snapshot after the wait.
 PERFORM lajur._kunci_request_aset62(t,ARRAY[key]);PERFORM lajur.kunci_request_stok26(t,ARRAY[key]);
 known:=lajur._status_permintaan_uang70(t,a,role_id,key,p);
 IF known IS NOT NULL THEN RETURN known;END IF;
 PERFORM lajur.validasi_request_stok26(t,ARRAY[key]);
 PERFORM lajur.cek_identitas_stok26(t,ARRAY[(p->>'event_id')::uuid],true);
 payload:=jsonb_build_object('purpose','cancel_unconfirmed_advance_command','original_command',p,
  'principal',session_user::text,'principal_oid',role_id);
 IF NOT lajur.klaim_request_aset_kandidat(key,'uang_muka70_cancel',payload,(p->>'event_id')::uuid)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan pemulihan tidak dapat direkonsiliasi';END IF;
 RETURN jsonb_build_object('state','cancelled','request_id',key);
END $$;
REVOKE ALL ON FUNCTION lajur.batalkan_permintaan_uang_muka70(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
