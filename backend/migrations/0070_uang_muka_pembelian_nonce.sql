-- Narrow nonce registration; preserve the existing algorithm and pg_proc
-- attributes exactly. No helper/table grants or role impersonation.
DO $nonce70$DECLARE sig text;before_hash text;after_hash text;anchor text;replacement text;
 src text;def text;attrs jsonb;after_attrs jsonb;observed text;expr text;BEGIN
 FOR sig,before_hash,after_hash,anchor,replacement IN VALUES
('lajur._mulai_request_keuangan_aset62(uuid,text,jsonb,uuid)','0330f87e4ce32a44a1f4c7fb382f7bd93f6c864e3a999dc0932ca45fc4a015f1','5ab709ae33bb1f0e0a37b3331cd028f22b06c7395913801ac91c51a9c4ec33d7',$a$'profil_akun','penyelesaian69')$a$,$r$'profil_akun','penyelesaian69','uang_muka70','uang_muka70_cancel')$r$),
('lajur.cek_identitas_stok26(uuid,uuid[],boolean)','fd43502001fdcd10e305648a2f56aac64622a3cbe55253b0bbffa3b62c164205','d397606cb92124d59bb72397abc2d0beba0d8be7667e3869869d929cbeb570ef',$a$   UNION ALL SELECT id FROM lajur.leg_penyelesaian69 WHERE perusahaan_id=p_t$a$,$r$   UNION ALL SELECT id FROM lajur.leg_penyelesaian69 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.dokumen_uang_muka70 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.versi_uang_muka70 WHERE perusahaan_id=p_t$r$),
('lajur.cek_kunci_transfer(uuid,uuid[])','290846a4c4918e91f1e3741e6ad25b8e0d1323dc5c1077259bda8bdd7aee682b','5f8f2bb0ba6c369d45045427a3419829c0ee8ffa9a8bb8a3914ca5f02a1651cf',$a$ IF EXISTS(SELECT FROM lajur.versi_penyelesaian69$a$,$r$ IF EXISTS(SELECT FROM lajur.versi_uang_muka70 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.versi_penyelesaian69$r$)
 LOOP
  SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc'INTO STRICT src,def,attrs FROM pg_proc p
   WHERE p.oid=to_regprocedure(sig)AND p.proowner='lajur_pilot_owner'::regrole AND p.proconfig=ARRAY['search_path=pg_catalog'];
  IF encode(sha256(convert_to(src,'UTF8')),'hex')<>before_hash
  OR(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 OR(length(def)-length(replace(def,src,'')))/length(src)<>1 THEN
   RAISE EXCEPTION 'Exact69 nonce source differs: %',sig;END IF;
  EXECUTE replace(def,src,replace(src,anchor,replacement));
  SELECT p.prosrc,to_jsonb(p)-'prosrc'INTO STRICT observed,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure(sig);
  IF encode(sha256(convert_to(observed,'UTF8')),'hex')<>after_hash OR after_attrs IS DISTINCT FROM attrs THEN
   RAISE EXCEPTION 'Nonce70 adapter changed unrelated attributes: %',sig;END IF;
 END LOOP;
 SELECT pg_get_expr(conbin,conrelid)INTO STRICT expr FROM pg_constraint
  WHERE conrelid='lajur.request_aset_kandidat'::regclass AND conname='request_aset_kandidat_jalur_check';
 IF encode(sha256(convert_to(expr,'UTF8')),'hex')<>'e096360b21e5bd67b7c1c35eda2bd76305ece429f1672a82614dfba75ce01eea'THEN RAISE EXCEPTION 'Exact69 request constraint differs';END IF;
 ALTER TABLE lajur.request_aset_kandidat DROP CONSTRAINT request_aset_kandidat_jalur_check;
 EXECUTE 'ALTER TABLE lajur.request_aset_kandidat ADD CONSTRAINT request_aset_kandidat_jalur_check CHECK(('||expr||')OR jalur IN(''uang_muka70'',''uang_muka70_cancel''))';
END $nonce70$;
