-- Private successor component. No new SELECT/EXECUTE grants, no ledger writes.
-- The existing public read facade preserves its OID/ACL and authorization.
CREATE FUNCTION lajur._cash_supplier71_projection(t uuid,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE ids uuid[];s date;e date;rows jsonb;
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['company_id','journal_ids','from','cutoff'])
 OR p-ARRAY['company_id','journal_ids','from','cutoff']::text[]<>'{}'OR p->>'company_id'IS DISTINCT FROM t::text
 OR jsonb_typeof(p->'journal_ids')IS DISTINCT FROM'array'OR jsonb_array_length(p->'journal_ids')NOT BETWEEN 1 AND 500 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Projection kas memerlukan batch tenant yang sah';END IF;
 SELECT array_agg(lajur._id_penerimaan68(x))INTO ids FROM jsonb_array_elements_text(p->'journal_ids')x;
 IF cardinality(ids)<>(SELECT count(DISTINCT x)FROM unnest(ids)x)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jurnal batch tidak boleh berulang';END IF;
 s:=lajur._tanggal_penerimaan68(p->>'from');e:=lajur._tanggal_penerimaan68(p->>'cutoff');
 IF s>e THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Rentang projection tidak sah';END IF;
 WITH selected AS(
  SELECT q.*,v.revisi,v.snapshot FROM lajur.leg_uang_pemasok71 q
  JOIN lajur.versi_uang_pemasok71 v ON(v.perusahaan_id,v.id)=(q.perusahaan_id,q.versi_id)
  JOIN lajur.jurnal j ON(j.perusahaan_id,j.id,j.tanggal)=(q.perusahaan_id,q.jurnal_id,q.tanggal)
  WHERE q.perusahaan_id=t AND q.jurnal_id=ANY(ids)AND j.tanggal BETWEEN s AND e AND j.diposting_pada IS NOT NULL
 ),all_legs AS(
  SELECT z.*,false anchor_only FROM selected z
  UNION
  SELECT q.*,v.revisi,v.snapshot,true FROM lajur.leg_uang_pemasok71 q
  JOIN lajur.versi_uang_pemasok71 v ON(v.perusahaan_id,v.id)=(q.perusahaan_id,q.versi_id)
  WHERE q.perusahaan_id=t AND q.id IN(SELECT asal_id FROM selected WHERE asal_id IS NOT NULL) AND NOT EXISTS(SELECT FROM selected z WHERE z.id=q.id)
 ),facts AS(
  SELECT q.*,coalesce(a.allocations,'[]')allocations,coalesce(a.allocated,0)allocated,
   coalesce(b.debit,0)debit,coalesce(b.credit,0)credit,
   CASE WHEN q.asal_id IS NULL THEN 0 ELSE q.jumlah END::numeric expected_debit,
   CASE WHEN q.asal_id IS NULL THEN q.jumlah ELSE 0 END::numeric expected_credit
  FROM all_legs q
  LEFT JOIN LATERAL(SELECT sum(x.jumlah::numeric)allocated,jsonb_agg(jsonb_build_object(
   'allocation_id',x.id,'source_document_id',x.tagihan_id,'source_event_id',x.sumber->>'version_id',
   'source_revision',x.sumber->'revision','source_scope',x.sumber->>'scope',
   'registry_kind',CASE WHEN i.jenis='aset'AND x.sumber->>'scope'='asset_purchase'THEN'aset'
    WHEN i.jenis='stok'AND x.sumber->>'scope'='direct_goods'THEN'stok'
    WHEN i.jenis='stok'AND x.sumber->>'scope'='receipt_invoice'THEN'penerimaan'END,
   'economic_type',CASE WHEN i.jenis='aset'AND x.sumber->>'scope'='asset_purchase'THEN'fixed_asset'
    WHEN i.jenis='stok'AND x.sumber->>'scope'IN('direct_goods','receipt_invoice')THEN'goods'ELSE'unknown'END,
   'amount_minor',x.jumlah::text,'source_fingerprint',encode(sha256(convert_to(jsonb_build_array(x.id,x.tagihan_id,x.sumber,x.akun_utang,x.jumlah)::text,'UTF8')),'hex'),
   'origin_allocation_id',x.asal_id)ORDER BY x.tagihan_id,x.id)allocations
   FROM lajur.alokasi_bayar_pemasok71 x LEFT JOIN lajur.tagihan_pembelian65 i ON(i.perusahaan_id,i.id)=(x.perusahaan_id,x.tagihan_id)
   WHERE(x.perusahaan_id,x.leg_id)=(t,q.id))a ON true
  LEFT JOIN LATERAL(SELECT sum(b.debit::numeric)debit,sum(b.kredit::numeric)credit FROM lajur.baris_jurnal b
   WHERE(b.perusahaan_id,b.jurnal_id,b.akun)=(t,q.jurnal_id,q.akun_kas))b ON true
 )SELECT coalesce(jsonb_agg(CASE WHEN jenis<>'batch_payment'OR allocated<>jumlah OR debit<>expected_debit OR credit<>expected_credit
  THEN jsonb_build_object('state','unavailable','company_id',t,'journal_id',jurnal_id,'reason','Bukti alokasi historis belum lengkap atau belum didukung')
  ELSE jsonb_build_object('state','available','company_id',t,'journal_id',jurnal_id,'journal_on',tanggal,
   'cash_leg_id',id,'source_module','supplier71','source_kind',jenis,'owner_document_id',dokumen_id,'owner_event_id',versi_id,'owner_revision',revisi,
   'cash_account',akun_kas,'cash_debit_minor',debit::text,'cash_credit_minor',credit::text,'allocations',allocations,
   'snapshot_fingerprint',encode(sha256(convert_to(jsonb_build_array(id,versi_id,revisi,jurnal_id,tanggal,akun_kas,debit,credit,allocations)::text,'UTF8')),'hex'),
   'leg_kind',CASE WHEN asal_id IS NULL THEN'normal'ELSE'reverse'END,'predecessor_event_id',CASE WHEN asal_id IS NOT NULL THEN(SELECT z.versi_id FROM lajur.leg_uang_pemasok71 z WHERE(z.perusahaan_id,z.id)=(t,f.asal_id))END,
   'original_leg_id',asal_id,'historical_mode','owner_version','allocation_coverage','complete','anchor_only',anchor_only)
 END ORDER BY jurnal_id,anchor_only),'[]')INTO rows FROM facts f;
 RETURN jsonb_build_object('company_id',t,'from',s,'cutoff',e,'items',rows);
END $$;
REVOKE ALL ON FUNCTION lajur._cash_supplier71_projection(uuid,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Extend only the existing authorized read entrypoint; no replacement OID/ACL.
DO $projection_bridge$
DECLARE body text;anchor text:='SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44()k;';
BEGIN
 body:=pg_get_functiondef('lajur.baca_uang_pemasok71(text,jsonb)'::regprocedure);
 IF strpos(body,'_cash_supplier71_projection')>0 OR(length(body)-length(replace(body,anchor,'')))/length(anchor)<>1 THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Reader pemasok tidak cocok dengan basis projection';END IF;
 body:=replace(body,anchor,anchor||E'\n IF p_kind=''cash_projection''THEN RETURN lajur._cash_supplier71_projection(t,p);END IF;');
 EXECUTE body;
END $projection_bridge$;
