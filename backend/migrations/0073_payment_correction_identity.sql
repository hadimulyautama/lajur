-- Only the new audit event identity is reserved; payment legs retain core27 IDs.
SET LOCAL ROLE lajur_pilot_owner;
DO $identity73$DECLARE src text;definition text;attrs jsonb;after_attrs jsonb;anchor text;replacement text;BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs FROM pg_proc p
 WHERE p.oid='lajur.cek_identitas_stok26(uuid,uuid[],boolean)'::regprocedure;
 anchor:='UNION ALL SELECT id FROM lajur.versi_konversi_lot72 WHERE perusahaan_id=p_t';
 replacement:=anchor||E'\n   UNION ALL SELECT id FROM lajur.koreksi_pembayaran73 WHERE perusahaan_id=p_t';
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'7494f8dc1f291add72c9488dd404598c1f5a13da794c4f60324c23114089a583'
 OR(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Exact72 global identity source required';END IF;
 EXECUTE replace(definition,src,replace(src,anchor,replacement));
 SELECT to_jsonb(p)-'prosrc'INTO STRICT after_attrs FROM pg_proc p WHERE p.oid='lajur.cek_identitas_stok26(uuid,uuid[],boolean)'::regprocedure;
 IF attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Identity73 attributes changed';END IF;
END $identity73$;
