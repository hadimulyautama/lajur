-- Inactive DTO adapter for native47/50, not a posting or payment engine.
-- Private; only the existing authorized dispatcher may expose closed operations.
-- Status uses READ ONLY and exact native payload proof, not current eligibility.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._intent_retur_api74(t uuid,p jsonb,p_fingerprint_required boolean)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $intent74$
DECLARE input jsonb;item jsonb;tax jsonb;raw jsonb;body jsonb;source jsonb;k text;
 request_id uuid;document_id uuid;source_id uuid;version_id uuid;revision integer;action text;fp text;
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR octet_length(p::text)>65536
 OR p-ARRAY['company_id','request_id','document_id','revision','action','source','reason','fingerprint','input']::text[]<>'{}'
 OR NOT(p?&ARRAY['company_id','request_id','document_id','revision','action','source','reason','input'])THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Format atau kolom retur tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['company_id','request_id','document_id']LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'string'OR p->>k!~'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
  OR(p->>k)::uuid='00000000-0000-0000-0000-000000000000'::uuid THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan retur tidak sah';END IF;
 END LOOP;
 IF(p->>'company_id')::uuid IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan permintaan retur tidak sesuai';END IF;
 IF jsonb_typeof(p->'revision')IS DISTINCT FROM'number'OR p->>'revision'!~'^(0|[1-9][0-9]{0,6})$'
 OR(p->>'revision')::integer>1000000 OR jsonb_typeof(p->'action')IS DISTINCT FROM'string'
 OR p->>'action'NOT IN('create','update','delete')OR jsonb_typeof(p->'reason')IS DISTINCT FROM'string'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi atau tindakan retur tidak sah';END IF;
 revision:=(p->>'revision')::integer;
 IF(p->>'action'='create')IS DISTINCT FROM(revision=0)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi dokumen retur tidak sesuai';END IF;
 source:=p->'source';version_id:=lajur._source_ref_retur_pengiriman74(t,source);
 IF(source->>'revision')::integer>1000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi sumber retur di luar batas kontrak';END IF;
 source_id:=(source->>'document_id')::uuid;request_id:=(p->>'request_id')::uuid;document_id:=(p->>'document_id')::uuid;
 IF(SELECT count(DISTINCT x)FROM unnest(ARRAY[request_id,document_id,source_id,version_id])x)<>4 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan, retur dan sumber harus terpisah';END IF;
 fp:=p->>'fingerprint';
 IF(p? 'fingerprint'AND p->'fingerprint'<>'null'::jsonb AND jsonb_typeof(p->'fingerprint')<>'string')
 OR(fp IS NOT NULL AND fp!~'^[0-9a-f]{64}$')OR(p_fingerprint_required AND fp IS NULL)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa dampak terbaru sebelum Simpan';END IF;
 input:=p->'input';
 IF jsonb_typeof(input)IS DISTINCT FROM'object'OR input-ARRAY['returned_on','items','fiscal_evidence']::text[]<>'{}'
 OR NOT(input?&ARRAY['returned_on','items'])OR jsonb_typeof(input->'returned_on')IS DISTINCT FROM'string'
 OR jsonb_typeof(input->'items')IS DISTINCT FROM'array'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa isian retur Pengiriman';END IF;
 IF jsonb_array_length(input->'items')<>1 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Satu retur memakai satu Pengiriman sumber';END IF;
 item:=input->'items'->0;
 IF jsonb_typeof(item)IS DISTINCT FROM'object'OR item-ARRAY['source_id','quantity','destination_warehouse_id']::text[]<>'{}'
 OR NOT(item?&ARRAY['source_id','quantity','destination_warehouse_id'])THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa barang dan gudang tujuan retur';END IF;
 FOREACH k IN ARRAY ARRAY['source_id','destination_warehouse_id']LOOP
  IF jsonb_typeof(item->k)IS DISTINCT FROM'string'OR item->>k!~'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
  OR(item->>k)::uuid='00000000-0000-0000-0000-000000000000'::uuid THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas barang atau gudang retur tidak sah';END IF;
 END LOOP;
 tax:=input->'fiscal_evidence';
 IF tax IS NOT NULL AND tax<>'null'::jsonb THEN
  IF jsonb_typeof(tax)IS DISTINCT FROM'object'OR tax-ARRAY['reference','document_on','confirmed']::text[]<>'{}'
  OR NOT(tax?&ARRAY['reference','document_on','confirmed'])OR jsonb_typeof(tax->'reference')IS DISTINCT FROM'string'
  OR jsonb_typeof(tax->'document_on')IS DISTINCT FROM'string'OR jsonb_typeof(tax->'confirmed')IS DISTINCT FROM'boolean'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa dokumen retur pajak';END IF;
 ELSE tax:=jsonb_build_object('reference','','document_on','','confirmed',false);END IF;
 -- One normalizer for posting, preview and exact status. It owns trim_scale,
 -- UUID/date syntax, CRLF reasons and the distinction false+fields vs null.
 raw:=lajur._isian_retur50(jsonb_build_object('tanggal',input->'returned_on','alasan',p->'reason','akun_kredit','',
  'referensi_pajak',tax->'reference','tanggal_pajak',tax->'document_on','dokumen_pajak_sah',tax->'confirmed',
  'item',jsonb_build_array(jsonb_build_object('sumber',item->'source_id','jumlah',item->'quantity','gudang',item->'destination_warehouse_id','kondisi','layak_jual'))));
 action:=CASE p->>'action'WHEN'create'THEN'buat'WHEN'update'THEN'ubah'ELSE'hapus'END;
 body:=jsonb_build_object('source',source,'akar',document_id,'aksi',action,'isian',raw,'fingerprint',fp);
 IF action<>'buat'THEN body:=body||jsonb_build_object('basis_revisi',revision);END IF;
 RETURN jsonb_build_object('source',source,'request_id',request_id,'document_id',document_id,'revision',revision,'action',action,'raw',raw,'fingerprint',fp,'native_payload',body);
END $intent74$;
REVOKE ALL ON FUNCTION lajur._intent_retur_api74(uuid,jsonb,boolean)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- VOLATILE is required to see a native write earlier in the same API command.
-- The public status lane still uses an enforced READ ONLY DAO transaction.
CREATE FUNCTION lajur._status_retur_api74(p jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $status74$
DECLARE t uuid;a uuid;role_id oid;intent jsonb;e lajur.peristiwa_penjualan47%ROWTYPE;number text;
BEGIN
 SELECT c.perusahaan_id,c.pengguna_id,c.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44()c;
 intent:=lajur._intent_retur_api74(t,p,true);
 SELECT * INTO e FROM lajur.peristiwa_penjualan47
  WHERE(perusahaan_id,permintaan_id)=(t,(intent->>'request_id')::uuid);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Bukti penyimpanan belum ditemukan; hasil permintaan belum dapat dipastikan';END IF;
 IF(e.akar_id,e.jenis,e.basis_revisi,e.aksi,e.pengguna_id,e.prinsipal,e.prinsipal_oid,e.payload,e.fingerprint)
  IS DISTINCT FROM((intent->>'document_id')::uuid,'retur'::text,(intent->>'revision')::integer,intent->>'action',a,session_user::name,role_id,intent->'native_payload',intent->>'fingerprint')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti permintaan tidak cocok dengan isian asal; pengiriman baru tetap ditahan';END IF;
 SELECT nomor INTO STRICT number FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id,jenis)=(t,e.akar_id,'retur');
 RETURN jsonb_build_object('request_id',e.permintaan_id,'document_id',e.akar_id,'event_id',e.id,'revision',e.revisi,'number',number);
END $status74$;
REVOKE ALL ON FUNCTION lajur._status_retur_api74(jsonb)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Orchestration only. Every financial/physical write remains inside the existing
-- native47/50 writer; the adapter neither commits nor allocates another number.
CREATE FUNCTION lajur._simpan_retur_api74(p jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $saveapi74$
DECLARE t uuid;intent jsonb;event_id uuid;ack jsonb;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();
 intent:=lajur._intent_retur_api74(t,p,true);
 -- All preceding work is read-only. Preserve the native fresh-RC/start guard,
 -- order/nonce/root locks, second replay, period/stock locks and deferred proof.
 IF intent->>'action'='buat'THEN
  event_id:=lajur.simpan_retur_sumber74(intent->'source',(intent->>'document_id')::uuid,
   (intent->>'request_id')::uuid,intent->'raw',intent->>'fingerprint');
 ELSE
  event_id:=lajur.simpan_koreksi_retur_sumber74(intent->'source',(intent->>'document_id')::uuid,
   (intent->>'revision')::integer,(intent->>'request_id')::uuid,intent->>'action',intent->'raw',intent->>'fingerprint');
 END IF;
 ack:=lajur._status_retur_api74(p);
 IF(ack->>'event_id')::uuid IS DISTINCT FROM event_id THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti hasil retur tidak sesuai dengan writer kanonis';END IF;
 -- The genuine-principal DAO only sends this ACK after its COMMIT succeeds.
 RETURN ack;
END $saveapi74$;
REVOKE ALL ON FUNCTION lajur._simpan_retur_api74(jsonb)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
