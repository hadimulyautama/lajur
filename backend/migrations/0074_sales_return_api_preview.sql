-- Inactive projection of canonical native47/50 preview. No money is accepted
-- from the client; before/after are contributions of this return, not stock totals.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._pratinjau_retur_api74(p jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $apipreview74$
DECLARE t uuid;intent jsonb;native jsonb;s jsonb;source jsonb;old_header lajur.retur_penjualan47%ROWTYPE;
 before_doc jsonb;after_doc jsonb;delta_doc jsonb;journal jsonb:='[]';lines jsonb;leg text;q numeric;oldq numeric;remaining numeric;k text;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();
 intent:=lajur._intent_retur_api74(t,p,false);
 IF intent->>'action'='buat'THEN
  native:=lajur.pratinjau_retur_sumber74(intent->'source',(intent->>'document_id')::uuid,intent->'raw');
 ELSE
  native:=lajur.pratinjau_koreksi_retur_sumber74(intent->'source',(intent->>'document_id')::uuid,
   (intent->>'revision')::integer,intent->>'action',intent->'raw');
 END IF;
 s:=native->'snapshot';
 IF s->>'source_kind'IS DISTINCT FROM'unbilled_delivery'OR s->'source'IS DISTINCT FROM intent->'source'
 OR(s->>'id')::uuid IS DISTINCT FROM(intent->>'document_id')::uuid THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas pratinjau retur tidak sesuai sumber';END IF;
 before_doc:=jsonb_build_object('quantity','0','net_minor','0','vat_minor','0','gross_minor','0','inventory_minor','0','unbilled_minor','0');
 IF intent->>'action'<>'buat'THEN
  SELECT * INTO STRICT old_header FROM lajur.retur_penjualan47
   WHERE(perusahaan_id,peristiwa_id)=(t,(s->'sebelum'->>'peristiwa_id')::uuid);
  SELECT coalesce(sum(jumlah),0)INTO oldq FROM lajur.item_retur_penjualan47
   WHERE(perusahaan_id,peristiwa_id)=(t,old_header.peristiwa_id);
  before_doc:=jsonb_build_object('quantity',trim_scale(oldq)::text,'net_minor',old_header.neto_minor::text,
   'vat_minor',old_header.ppn_minor::text,'gross_minor',old_header.total_minor::text,
   'inventory_minor',old_header.hpp_minor::text,'unbilled_minor',old_header.kurang_belum_tagih_minor::text);
 END IF;
 SELECT coalesce(sum((value->>'jumlah')::numeric),0)INTO q FROM jsonb_array_elements(s->'item');
 after_doc:=jsonb_build_object('quantity',trim_scale(q)::text,'net_minor',s->>'neto_minor','vat_minor',s->>'ppn_minor',
  'gross_minor',s->>'total_minor','inventory_minor',s->>'total_hpp_minor','unbilled_minor',s->>'kurang_belum_tagih_minor');
 delta_doc:='{}';
 FOREACH k IN ARRAY ARRAY['quantity','net_minor','vat_minor','gross_minor','inventory_minor','unbilled_minor']LOOP
  IF after_doc->>k IS NULL OR before_doc->>k IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Komponen pratinjau retur belum lengkap';END IF;
  delta_doc:=delta_doc||jsonb_build_object(k,trim_scale((after_doc->>k)::numeric-(before_doc->>k)::numeric)::text);
 END LOOP;
 source:=lajur._sumber_retur_api74(t,(intent->'source'->>'document_id')::uuid,(intent->'source'->>'version_id')::uuid,
  CASE WHEN intent->>'action'<>'buat'THEN(intent->>'document_id')::uuid END);
 IF source->'current_capacity'IS NULL OR source->'current_capacity'='null'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kuota Pengiriman telah berubah; periksa sumber sebelum Simpan';END IF;
 remaining:=(source->'current_capacity'->>'quantity_available')::numeric-q;
 IF remaining<0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah retur melampaui kuota Pengiriman';END IF;
 IF(s->'expected_jurnal')-ARRAY['balik','catat']::text[]<>'{}'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kaki jurnal retur tidak dikenal';END IF;
 FOREACH leg IN ARRAY ARRAY['balik','catat']LOOP
  SELECT coalesce(jsonb_agg(jsonb_build_object('account',x.value->>'akun','label',coalesce(x.value->>'nama',a.nama),
   'debit_minor',x.value->>'debit','credit_minor',x.value->>'kredit')ORDER BY x.ord),'[]')INTO lines
  FROM jsonb_array_elements(coalesce(s->'expected_jurnal'->leg,'[]'))WITH ORDINALITY x(value,ord)
  JOIN lajur.rekening a ON(a.perusahaan_id,a.kode)=(t,x.value->>'akun');
  IF jsonb_array_length(lines)<>jsonb_array_length(coalesce(s->'expected_jurnal'->leg,'[]'))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Akun jurnal pratinjau retur belum lengkap';END IF;
  IF jsonb_array_length(lines)>0 THEN journal:=journal||jsonb_build_array(jsonb_build_object('kind',CASE leg WHEN'balik'THEN'inverse'ELSE'replacement'END,'lines',lines));END IF;
 END LOOP;
 RETURN jsonb_build_object('fingerprint',native->>'fingerprint','before',before_doc,'after',after_doc,'delta',delta_doc,
  'remaining_after',trim_scale(remaining)::text,'unit',source->'summary'->>'unit','journal',journal,
  'message',CASE intent->>'action'WHEN'hapus'THEN'Catatan retur dibalik pada tanggal asal. Pengiriman dan jurnal asal tetap tersimpan; kas tidak berubah.'
   WHEN'ubah'THEN'Catatan retur lama dibalik dan diganti secara atomik. Periksa perubahan persediaan dan penjualan belum ditagih.'
   ELSE'Barang kembali ke persediaan dan mengurangi penjualan belum ditagih. Retur ini tidak mencatat kas atau kredit pelanggan.'END);
END $apipreview74$;
REVOKE ALL ON FUNCTION lajur._pratinjau_retur_api74(jsonb)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
