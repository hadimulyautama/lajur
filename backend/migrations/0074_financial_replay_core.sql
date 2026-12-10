-- Private shared replay policy. No claims, locks, balance changes or journal writes.
-- Callers own authentication, typed payload construction and native lock order.
-- VOLATILE: a second call after waiting must see the committed RC winner.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._replay_pelunasan74(p_kind text,p_t uuid,p_a uuid,p_key uuid,p_expected jsonb,p_phase text DEFAULT 'before_lock')
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $replay74$
DECLARE actual jsonb;result uuid;arity integer;actor_index integer;message text;state text:='P0003';
BEGIN
 IF p_t IS NULL OR p_a IS NULL OR p_key IS NULL OR p_phase IS NULL OR p_phase NOT IN('before_lock','after_lock')
 OR jsonb_typeof(p_expected) IS DISTINCT FROM 'array' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas replay pembayaran tidak lengkap';END IF;
 CASE p_kind
 WHEN 'expense_pay' THEN
  arity:=5;actor_index:=3;
  SELECT jsonb_build_array(c.jenis,c.dokumen_id,c.urutan,c.pengguna_id,c.payload),c.jurnal_id INTO actual,result
  FROM lajur.konteks_pembayaran_biaya c WHERE(c.perusahaan_id,c.permintaan_id)=(p_t,p_key);
 WHEN 'expense_reverse' THEN
  arity:=5;actor_index:=3;
  SELECT jsonb_build_array(c.jenis,c.dokumen_id,c.pembayaran_id,c.pengguna_id,c.payload),c.jurnal_id INTO actual,result
  FROM lajur.konteks_pembayaran_biaya c WHERE(c.perusahaan_id,c.permintaan_id)=(p_t,p_key);
 WHEN 'purchase_payment' THEN
  arity:=2;actor_index:=0;
  SELECT jsonb_build_array(c.pengguna_id,c.payload),c.id INTO actual,result
  FROM lajur.pembayaran_pembelian c WHERE(c.perusahaan_id,c.permintaan_id)=(p_t,p_key);
 WHEN 'service_receive' THEN
  arity:=4;actor_index:=1;
  SELECT jsonb_build_array(c.faktur_id,c.pengguna_id,c.aksi,c.payload),c.hasil_id INTO actual,result
  FROM lajur.audit_faktur_jasa c WHERE(c.perusahaan_id,c.permintaan_id)=(p_t,p_key);
 WHEN 'service_correct' THEN
  arity:=2;actor_index:=0;
  SELECT jsonb_build_array(c.pengguna_id,c.payload),c.pengganti_id INTO actual,result
  FROM lajur.koreksi_penerimaan_jasa c WHERE(c.perusahaan_id,c.permintaan_id)=(p_t,p_key);
 WHEN 'sales_receive' THEN
  arity:=6;actor_index:=3;
  SELECT jsonb_build_array(c.akar_id,c.jenis,c.payload,c.pengguna_id,c.prinsipal,c.prinsipal_oid),c.id INTO actual,result
  FROM lajur.peristiwa_penjualan47 c WHERE(c.perusahaan_id,c.permintaan_id)=(p_t,p_key);
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis replay pembayaran tidak didukung';
 END CASE;
 IF jsonb_array_length(p_expected)<>arity OR(p_expected->>actor_index)IS DISTINCT FROM p_a::text THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tuple replay pembayaran tidak sesuai adaptor';END IF;
 IF actual IS NULL THEN RETURN NULL;END IF;
 IF actual IS DISTINCT FROM p_expected THEN
  message:=CASE p_kind
   WHEN 'expense_pay' THEN 'Kunci pembayaran sudah digunakan untuk tindakan lain'
   WHEN 'expense_reverse' THEN 'Kunci koreksi sudah digunakan'
   WHEN 'purchase_payment' THEN 'Request pembayaran sudah dipakai untuk isian lain'
   WHEN 'service_receive' THEN 'Permintaan sudah dipakai untuk transaksi lain'
   WHEN 'service_correct' THEN CASE WHEN p_phase='after_lock' THEN 'Permintaan sudah digunakan'ELSE 'Permintaan sudah digunakan untuk koreksi lain'END
   WHEN 'sales_receive' THEN CASE WHEN p_phase='after_lock' THEN 'Permintaan Penerimaan sudah dipakai'ELSE 'Permintaan Penerimaan dipakai untuk tindakan atau isian lain'END END;
  -- Preserve the legacy service-correction second-read SQLSTATE too.
  IF p_kind='service_correct'AND p_phase='after_lock'THEN state:='P0001';END IF;
  RAISE EXCEPTION USING ERRCODE=state,MESSAGE=message;
 END IF;
 IF result IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hasil replay pembayaran tidak lengkap';END IF;
 RETURN result;
END $replay74$;
REVOKE ALL ON FUNCTION lajur._replay_pelunasan74(text,uuid,uuid,uuid,jsonb,text)FROM PUBLIC;

-- Fail closed if cluster default ACLs would expose this new private helper.
DO $private_replay74$
DECLARE f oid:='lajur._replay_pelunasan74(text,uuid,uuid,uuid,jsonb,text)'::regprocedure;owner_id oid;
BEGIN
 SELECT proowner INTO STRICT owner_id FROM pg_proc WHERE oid=f;
 IF pg_get_userbyid(owner_id)<>'lajur_pilot_owner'
 OR EXISTS(SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a
  WHERE p.oid=f AND a.privilege_type='EXECUTE'AND a.grantee<>owner_id)
 OR EXISTS(SELECT FROM pg_roles r WHERE r.rolcanlogin AND NOT r.rolsuper AND r.oid<>owner_id AND has_function_privilege(r.oid,f,'EXECUTE'))THEN
  RAISE EXCEPTION 'Private replay74 ACL differs; no application grants are introduced';END IF;
END $private_replay74$;
