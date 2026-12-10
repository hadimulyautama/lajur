-- Constant-size catalogue integrity, independent of tenant data/history size.
-- Expected hashes are compiled from reviewed source in an isolated rollback
-- preflight. They must never be measured from and then trusted by a request.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._pin_bersama_lot72()RETURNS text
LANGUAGE plpgsql STABLE SET search_path=pg_catalog SET DateStyle='ISO,YMD' AS $$
DECLARE n text;rel oid;relations jsonb:='[]';functions jsonb;v jsonb;required text[];
BEGIN
 FOREACH n IN ARRAY ARRAY['kebijakan_lot72','peristiwa_lot72','lot_fisik72','baris_lot72','dokumen_konversi_lot72','versi_konversi_lot72','antrean_lot72','nomor_transfer_stok']LOOP
  rel:=to_regclass('lajur.'||n);
  IF rel IS NULL OR NOT EXISTS(SELECT FROM pg_class WHERE oid=rel AND relkind='r'AND relrowsecurity AND relforcerowsecurity AND pg_get_userbyid(relowner)='lajur_pilot_owner')THEN
   RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Struktur atau pemilik catatan lot tidak sesuai';END IF;
  SELECT jsonb_build_object('name',n,
   'columns',(SELECT jsonb_agg(jsonb_build_array(a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull,a.attgenerated,a.attidentity,(SELECT pg_get_expr(d.adbin,d.adrelid)FROM pg_attrdef d WHERE(d.adrelid,d.adnum)=(a.attrelid,a.attnum)))ORDER BY a.attnum)FROM pg_attribute a WHERE a.attrelid=rel AND a.attnum>0 AND NOT a.attisdropped),
   'constraints',(SELECT coalesce(jsonb_agg(jsonb_build_array(c.conname,pg_get_constraintdef(c.oid,true),c.condeferrable,c.condeferred,c.convalidated)ORDER BY c.conname),'[]')FROM pg_constraint c WHERE c.conrelid=rel),
   'policies',(SELECT coalesce(jsonb_agg(jsonb_build_array(p.polname,p.polcmd,p.polpermissive,(SELECT jsonb_agg(CASE r WHEN 0 THEN'PUBLIC'ELSE pg_get_userbyid(r)END ORDER BY CASE r WHEN 0 THEN'PUBLIC'ELSE pg_get_userbyid(r)END)FROM unnest(p.polroles)r),pg_get_expr(p.polqual,p.polrelid),pg_get_expr(p.polwithcheck,p.polrelid))ORDER BY p.polname),'[]')FROM pg_policy p WHERE p.polrelid=rel),
   'acl',(SELECT coalesce(jsonb_agg(jsonb_build_array(pg_get_userbyid(x.grantor),CASE x.grantee WHEN 0 THEN'PUBLIC'ELSE pg_get_userbyid(x.grantee)END,x.privilege_type,x.is_grantable)ORDER BY pg_get_userbyid(x.grantor),CASE x.grantee WHEN 0 THEN'PUBLIC'ELSE pg_get_userbyid(x.grantee)END,x.privilege_type),'[]')FROM pg_class c CROSS JOIN LATERAL aclexplode(coalesce(c.relacl,acldefault('r',c.relowner)))x WHERE c.oid=rel),
   'triggers',(SELECT coalesce(jsonb_agg(jsonb_build_array(t.tgname,pg_get_triggerdef(t.oid,true),t.tgenabled,pg_get_functiondef(t.tgfoid))ORDER BY t.tgname),'[]')FROM pg_trigger t WHERE t.tgrelid=rel AND NOT t.tgisinternal))INTO v;
  relations:=relations||jsonb_build_array(v);
 END LOOP;
 required:=ARRAY['baca_konversi_lot72','pratinjau_konversi_lot72','simpan_konversi_lot72','batalkan_permintaan_konversi_lot72',
  '_cerminkan_lot72','_rencana_perintah_lot72','_selesaikan_antrean_lot72','_kunci_urutan_lot72','_jaga_pemilik_konversi_lot72','_catat_aksi_konversi_lot72','_perintah_konversi_lot72','_mulai_catatan_lot72'];
 IF EXISTS(SELECT FROM unnest(required)wanted(function_name) WHERE NOT EXISTS(SELECT FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace AND p.proname=wanted.function_name))THEN
  RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Adaptor atau pembaca konversi lot belum lengkap';END IF;
 SELECT jsonb_agg(jsonb_build_object('signature',p.oid::regprocedure::text,'definition',pg_get_functiondef(p.oid),'owner',pg_get_userbyid(p.proowner),
  'acl',(SELECT coalesce(jsonb_agg(jsonb_build_array(pg_get_userbyid(x.grantor),CASE x.grantee WHEN 0 THEN'PUBLIC'ELSE pg_get_userbyid(x.grantee)END,x.privilege_type,x.is_grantable)ORDER BY pg_get_userbyid(x.grantor),CASE x.grantee WHEN 0 THEN'PUBLIC'ELSE pg_get_userbyid(x.grantee)END,x.privilege_type),'[]')FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))x))ORDER BY p.oid::regprocedure::text)
 INTO functions FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace AND p.prokind='f'
 AND((p.proname LIKE'%lot72'AND p.proname<>'_pin_instalasi_lot72')OR p.proname LIKE'%biaya29'OR p.proname IN('_state_biaya29','_pakai_biaya29',
  'simpan_konversi30','_catat_konversi33','_basis_konversi30','_hasil_konversi30','_snapshot_konversi30','_snapshot_aksi_konversi33','simpan_aksi_konversi33','jaga_koreksi_konversi33',
  'registri_lot_fisik72','registri_uang_pemasok71','snapshot_barang_stok26','konversi_jumlah_stok26','baris_manufaktur28','snapshot_formula_manufaktur28','_mulai_request_keuangan_aset62','cek_identitas_stok26','cek_kunci_transfer'));
 RETURN lajur._hash_sumber_lot72(jsonb_build_object('contract','shared-lot-catalogue72-v1','relations',relations,'functions',functions));
END $$;
REVOKE ALL ON FUNCTION lajur._pin_bersama_lot72()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._kontrak_lot72()RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE expected jsonb;observed text;
BEGIN
 expected:=lajur._pin_instalasi_lot72();
 IF jsonb_typeof(expected)IS DISTINCT FROM'object'OR expected->>'_shared'!~'^[0-9a-f]{64}$'
 OR coalesce(lajur.registri_lot_fisik72(),'')!~'^[0-9a-f]{64}$'THEN
  RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Konversi per lot belum siap; tidak ada perubahan disimpan';END IF;
 observed:=lajur._pin_bersama_lot72();
 IF observed IS DISTINCT FROM expected->>'_shared'THEN RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Metadata konversi lot berubah; pencatatan ditahan';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._kontrak_lot72()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
