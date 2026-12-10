-- Inactive typed preview behind the existing authorized dispatcher56.
-- No new grant, event, numbering, payment, journal or stock writer.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._source_ref_retur_pengiriman74(t uuid,p_source jsonb)RETURNS uuid
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $ref74$
DECLARE v lajur.versi_pengiriman46%ROWTYPE;k text;BEGIN
 IF jsonb_typeof(p_source)IS DISTINCT FROM'object'OR p_source-ARRAY['kind','document_id','version_id','revision']::text[]<>'{}'
 OR NOT(p_source?&ARRAY['kind','document_id','version_id','revision'])OR p_source->>'kind'IS DISTINCT FROM'unbilled_delivery'
 OR jsonb_typeof(p_source->'revision')IS DISTINCT FROM'number'OR p_source->>'revision'!~'^[1-9][0-9]{0,8}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih sumber Pengiriman dengan versi yang sah';END IF;
 FOREACH k IN ARRAY ARRAY['document_id','version_id']LOOP
  IF jsonb_typeof(p_source->k)IS DISTINCT FROM'string'OR p_source->>k!~'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas sumber Pengiriman tidak sah';END IF;
 END LOOP;
 SELECT * INTO v FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id,akar_id,revisi)
  =(t,(p_source->>'version_id')::uuid,(p_source->>'document_id')::uuid,(p_source->>'revision')::integer);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Sumber Pengiriman tidak tersedia pada perusahaan ini';END IF;
 RETURN v.id;
END $ref74$;
REVOKE ALL ON FUNCTION lajur._source_ref_retur_pengiriman74(uuid,jsonb)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
CREATE FUNCTION lajur.pratinjau_retur_sumber74(p_source jsonb,p_akar uuid,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $preview74$
DECLARE t uuid;s jsonb;version_id uuid;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();
 version_id:=lajur._source_ref_retur_pengiriman74(t,p_source);
 IF p_akar IS NULL OR p_akar IN(version_id,(p_source->>'document_id')::uuid)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas retur harus terpisah dari Pengiriman';END IF;
 s:=lajur._snapshot_retur_inti74(t,version_id,p_akar,p_raw,NULL,NULL,NULL,NULL,'unbilled_delivery');
 RETURN jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'));
END $preview74$;
REVOKE ALL ON FUNCTION lajur.pratinjau_retur_sumber74(jsonb,uuid,jsonb)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
