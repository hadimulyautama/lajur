-- Inactive, private source adapter for the common native47/50 return planner.
-- A shipment is never registered as an invoice, AR target or customer credit.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._dasar_retur_pengiriman74(t uuid,p_version uuid,p_raw jsonb,
 p_event_before bigint,p_kecuali uuid,p_abaikan_akar uuid,p_stock_before bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $source74$
DECLARE sj lajur.versi_pengiriman46%ROWTYPE;src uuid;physical jsonb;billed jsonb;item jsonb;
BEGIN
 SELECT * INTO sj FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(t,p_version);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Pengiriman sumber tidak tersedia pada perusahaan ini';END IF;
 IF p_event_before IS NOT NULL AND(p_stock_before IS NULL OR sj.ordinal_keluar>=p_stock_before)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Batas fisik untuk membuktikan sumber historis retur tidak lengkap';END IF;
 IF sj.aksi='hapus'OR EXISTS(SELECT FROM lajur.versi_pengiriman46 n
  WHERE(n.perusahaan_id,n.akar_id)=(t,sj.akar_id)AND n.revisi>sj.revisi
   AND(p_event_before IS NULL OR coalesce(n.ordinal_balik,n.ordinal_keluar)<p_stock_before))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi Pengiriman sumber telah dibalik atau diganti';END IF;
 src:=md5('lajur/penyerahan47/'||t::text||'/'||sj.id::text)::uuid;
 IF jsonb_array_length(p_raw->'item')<>1 OR p_raw->'item'->0->>'sumber'IS DISTINCT FROM src::text
 OR p_raw->>'akun_kredit'<>''THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Retur belum ditagih memakai satu Pengiriman sumber; tidak membuat kredit pelanggan';END IF;
 -- Coverage/cancellation belongs to the PPN/DP event graph. Do not infer it
 -- from a scalar balance or silently reverse actual DP when goods return.
 IF EXISTS(SELECT FROM lajur.cakupan_pajak_penyerahan47 c
  WHERE(c.perusahaan_id,c.pengiriman46_versi_id)=(t,sj.id))THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengiriman dengan cakupan PPN DP memerlukan penyelesaian fiskal tertaut; belum dapat diretur melalui alur ini';END IF;
 physical:=lajur._penyerahan_retur_fisik74(t,src,NULL,CASE WHEN p_event_before IS NOT NULL THEN p_stock_before END);
 billed:=lajur._tertagih_sumber48(t,src,NULL,p_event_before);
 item:=jsonb_build_object('id',sj.item_id,'satuan',sj.satuan,
  'jumlah',(sj.jumlah-(billed->>'jumlah')::numeric)::text,
  'neto_minor',coalesce((sj.snapshot->'pajak47'->>'neto_minor')::numeric,sj.nilai::numeric)-(billed->>'neto_minor')::numeric,
  'ppn_minor',coalesce((sj.snapshot->'pajak47'->>'ppn_minor')::numeric,0)-(billed->>'ppn_minor')::numeric,
  'akun_pendapatan',sj.akun_pendapatan,'pajak',sj.snapshot->'pajak47'->'pajak');
 RETURN jsonb_build_object('source_kind','unbilled_delivery','pengiriman46_versi_id',sj.id,
  'source',jsonb_build_object('kind','unbilled_delivery','document_id',sj.akar_id,'version_id',sj.id,'revision',sj.revisi),
  'source_identity',lajur._identitas_pengiriman48(t,sj.id),'pelanggan_id',physical->>'pelanggan_id',
  'pesanan_id',sj.pesanan_id,'tanggal',sj.tanggal,'akun_belum_tagih',sj.akun_belum_tagih,'item',jsonb_build_array(item));
END $source74$;
REVOKE ALL ON FUNCTION lajur._dasar_retur_pengiriman74(uuid,uuid,jsonb,bigint,uuid,uuid,bigint)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
