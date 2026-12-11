-- Inactive read adapter. No stock, journal, counter, reservation or money write.
-- Historical identity is separate from current eligibility/capacity.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._sumber_retur_api74(t uuid,p_akar uuid,p_versi uuid DEFAULT NULL,p_kecuali uuid DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $apisource74$
DECLARE sj lajur.versi_pengiriman46%ROWTYPE;header jsonb;item jsonb;customer jsonb;warehouse jsonb;
 capacity jsonb;quota jsonb;hold text;number text;old_event lajur.peristiwa_penjualan47%ROWTYPE;old_source uuid;
BEGIN
 IF t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan sumber retur tidak sesuai';END IF;
 IF p_versi IS NULL THEN
  SELECT * INTO sj FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,akar_id)=(t,p_akar)ORDER BY revisi DESC LIMIT 1;
 ELSE
  SELECT * INTO sj FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,akar_id,id)=(t,p_akar,p_versi);
 END IF;
 IF NOT FOUND OR sj.aksi='hapus'THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Versi Pengiriman sumber tidak tersedia pada perusahaan ini';END IF;
 IF p_kecuali IS NOT NULL THEN
  SELECT * INTO old_event FROM lajur.peristiwa_penjualan47
   WHERE(perusahaan_id,akar_id,jenis)=(t,p_kecuali,'retur')ORDER BY revisi DESC LIMIT 1;
  IF NOT FOUND OR old_event.aksi IN('hapus','balik')THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengecualian kuota hanya untuk retur aktif yang dipilih';END IF;
  SELECT pengiriman46_versi_id INTO STRICT old_source FROM lajur.retur_penjualan47
   WHERE(perusahaan_id,peristiwa_id)=(t,old_event.id);
  IF old_source IS DISTINCT FROM sj.id THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Retur koreksi tidak memakai versi Pengiriman sumber ini';END IF;
 END IF;
 SELECT nomor INTO STRICT number FROM lajur.pengiriman46 WHERE(perusahaan_id,id)=(t,sj.akar_id);
 -- These fields are frozen by the shipping writer, never taken from today's
 -- product unit conversion, current contact name or a guessed stock balance.
 item:=sj.snapshot->'item';customer:=sj.snapshot->'pesanan'->'pelanggan';warehouse:=sj.snapshot->'gudang';
 IF jsonb_typeof(item)IS DISTINCT FROM'object'OR jsonb_typeof(customer)IS DISTINCT FROM'object'
 OR jsonb_typeof(warehouse)IS DISTINCT FROM'object'OR customer->>'id'IS NULL THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot identitas Pengiriman sumber belum lengkap';END IF;
 header:=jsonb_build_object('source',jsonb_build_object('kind','unbilled_delivery','document_id',sj.akar_id,'version_id',sj.id,'revision',sj.revisi),
  'number',number,'date',sj.tanggal,'customer',jsonb_build_object('value',customer->>'id','label',customer->>'nama'),'unit',sj.satuan);
 IF EXISTS(SELECT FROM lajur.versi_pengiriman46 n WHERE(n.perusahaan_id,n.akar_id)=(t,sj.akar_id)AND n.revisi>sj.revisi)THEN
  capacity:=NULL;hold:='Pengiriman sumber telah dikoreksi. Riwayat tetap tersedia; kuota versi lama tidak dinyatakan nol.';
 ELSE
  -- p_kecuali is an already-verified active return root, not an arbitrary source,
  -- invoice, event or cross-company exemption supplied by the caller.
  quota:=lajur._kuota_pengiriman_belum_tagih74(t,sj.id,NULL,NULL,p_kecuali);
  IF EXISTS(SELECT FROM lajur.cakupan_pajak_penyerahan47 c WHERE(c.perusahaan_id,c.pengiriman46_versi_id)=(t,sj.id))THEN
   hold:='Pengiriman dengan cakupan PPN DP memerlukan penyelesaian fiskal tertaut; alur ini belum tersedia.';
  ELSIF(quota->>'jumlah')::numeric=0 THEN hold:='Seluruh jumlah Pengiriman telah ditagih atau diretur.';END IF;
  capacity:=jsonb_build_object('quantity_available',quota->>'jumlah','available_minor',
   ((quota->>'neto_minor')::numeric+(quota->>'ppn_minor')::numeric)::text,'can_create',hold IS NULL);
 END IF;
 RETURN jsonb_build_object('summary',header,'current_capacity',capacity,'hold_reason',hold,
  'warehouse',jsonb_build_object('value',sj.gudang_id,'label',warehouse->>'nama'),
  'item',jsonb_build_object('source_id',md5('lajur/penyerahan47/'||t::text||'/'||sj.id::text)::uuid,
   'label',coalesce(item->'master_pesanan'->>'nama',item->>'nama'),'unit',sj.satuan,
   'base_unit',coalesce(item->'master_pesanan'->>'dasar',item->>'dasar'),'delivered_quantity',sj.jumlah::text),
  'vat_minor',coalesce(sj.snapshot->'pajak47'->>'ppn_minor','0'),'fiscal_evidence_required',
   (sj.snapshot->'pajak47'->'pajak'IS NOT NULL AND sj.snapshot->'pajak47'->'pajak'<>'null'::jsonb));
END $apisource74$;
REVOKE ALL ON FUNCTION lajur._sumber_retur_api74(uuid,uuid,uuid,uuid)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._daftar_sumber_retur_api74(t uuid,p_q text,p_page integer,p_size integer)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $pagesource74$
DECLARE rows jsonb:='[]';r record;source jsonb;total bigint;
BEGIN
 IF t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan daftar retur tidak sesuai';END IF;
 IF p_q IS NULL OR length(p_q)>160 OR p_page IS NULL OR p_page NOT BETWEEN 1 AND 100000
 OR p_size IS NULL OR p_size NOT IN(10,20,50,100)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih filter dan halaman retur yang sah';END IF;
 -- Count metadata independently from the selected page's costing/capacity work.
 -- Fully consumed or fiscal-held sources stay visible with their reason; this
 -- total never pretends to count only actionable rows without checking them.
 SELECT count(*)INTO total FROM lajur.pengiriman46 h
 JOIN LATERAL(SELECT v.* FROM lajur.versi_pengiriman46 v
  WHERE(v.perusahaan_id,v.akar_id)=(h.perusahaan_id,h.id)ORDER BY v.revisi DESC LIMIT 1)v ON true
 WHERE h.perusahaan_id=t AND v.aksi<>'hapus'
 AND strpos(lower(h.nomor||' '||coalesce(v.snapshot->'pesanan'->'pelanggan'->>'nama','')),lower(p_q))>0;
 FOR r IN SELECT h.id FROM lajur.pengiriman46 h
 JOIN LATERAL(SELECT v.* FROM lajur.versi_pengiriman46 v
  WHERE(v.perusahaan_id,v.akar_id)=(h.perusahaan_id,h.id)ORDER BY v.revisi DESC LIMIT 1)v ON true
 WHERE h.perusahaan_id=t AND v.aksi<>'hapus'
 AND strpos(lower(h.nomor||' '||coalesce(v.snapshot->'pesanan'->'pelanggan'->>'nama','')),lower(p_q))>0
 ORDER BY v.tanggal DESC,h.nomor DESC,h.id LIMIT p_size OFFSET((p_page-1)::bigint*p_size)
 LOOP
  source:=lajur._sumber_retur_api74(t,r.id,NULL,NULL);
  IF source->'current_capacity'IS NULL OR source->'current_capacity'='null'::jsonb THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Daftar current Pengiriman tidak mempunyai kuota yang pasti';END IF;
  rows:=rows||jsonb_build_array((source->'summary')||(source->'current_capacity')||jsonb_build_object('hold_reason',source->'hold_reason'));
 END LOOP;
 RETURN jsonb_build_object('items',rows,'pagination',jsonb_build_object('page',p_page,'per_page',p_size,'total',total,'more',p_page::bigint*p_size<total));
END $pagesource74$;
REVOKE ALL ON FUNCTION lajur._daftar_sumber_retur_api74(uuid,text,integer,integer)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
