-- Inventory source adapter. Reads immutable26/60 facts only; no posting or
-- fabricated receipt/order, and no recalculation from today's product/tax master.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._sumber_retur_stok74(t uuid,src jsonb) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $stock74$
DECLARE h lajur.pembelian_barang_stok%ROWTYPE;i lajur.item_pembelian_barang_stok%ROWTYPE;
 rows jsonb:='[]';net bigint;vat bigint;gross bigint;recoverable bigint;
 total_credit numeric:=0;total_cost numeric:=0;tax_account text;registry_kind text;
BEGIN
 IF jsonb_typeof(src) IS DISTINCT FROM 'object' OR src->>'kind' IS DISTINCT FROM 'direct_invoice'
 OR src->>'document_id' IS NULL OR src->>'version_id' IS NULL OR src->>'revision' IS NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber retur pembelian langsung tidak sesuai';
 END IF;
 SELECT * INTO h FROM lajur.pembelian_barang_stok
 WHERE (perusahaan_id,id)=(t,(src->>'version_id')::uuid);
 IF h.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 SELECT jenis INTO registry_kind FROM lajur.tagihan_pembelian65 WHERE(perusahaan_id,id)=(t,h.id);
 IF registry_kind IS DISTINCT FROM 'stok' OR h.jenis<>'masuk'
 OR (h.akar_id,h.versi) IS DISTINCT FROM ((src->>'document_id')::uuid,(src->>'revision')::integer)
 OR EXISTS(SELECT FROM lajur.pembelian_barang_stok x
  WHERE(x.perusahaan_id,x.asal_id)=(t,h.id))
 OR EXISTS(SELECT FROM lajur.pembelian_barang_stok x
  WHERE(x.perusahaan_id,x.akar_id)=(t,h.akar_id) AND x.jenis='masuk' AND x.versi>h.versi) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan versi tagihan pembelian langsung yang masih aktif';
 END IF;
 IF (h.snapshot->'pemasok'->>'id')::uuid IS DISTINCT FROM h.pemasok_id
 OR (h.snapshot->'gudang'->>'id')::uuid IS DISTINCT FROM h.gudang_id THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas snapshot sumber pembelian berbeda';
 END IF;
 FOR i IN SELECT * FROM lajur.item_pembelian_barang_stok
 WHERE(perusahaan_id,dokumen_id)=(t,h.id) ORDER BY urutan LOOP
  net:=coalesce((i.snapshot->>'nilai_dasar')::bigint,i.nilai);
  vat:=coalesce((i.snapshot->>'ppn')::bigint,0);
  gross:=coalesce((i.snapshot->>'bruto')::bigint,i.nilai);
  tax_account:=i.snapshot->>'akun_pajak';
  recoverable:=CASE WHEN tax_account IS NULL THEN 0 ELSE vat END;
  PERFORM lajur._komponen_pajak74(net,vat,gross,i.nilai,CASE WHEN tax_account IS NOT NULL THEN'separate'WHEN i.snapshot?'data_pajak'THEN'capitalized'ELSE'none'END,tax_account);
  IF net<0 OR vat<0 OR gross<>net+vat OR gross>100000000000000
  OR i.nilai<>gross-recoverable
  OR (i.produk_id,i.satuan_input,i.jumlah_input,i.rasio_satuan,i.rasio_dasar,i.jumlah_dasar,i.nilai,i.akun_persediaan,i.akun_hpp,i.urutan)
   IS DISTINCT FROM ((i.snapshot->>'produk')::uuid,i.snapshot->>'satuan',(i.snapshot->>'jumlah')::numeric,
    (i.snapshot->>'rasio_satuan')::numeric,(i.snapshot->>'rasio_dasar')::numeric,
    (i.snapshot->>'jumlah_dasar')::numeric,(i.snapshot->>'nilai')::bigint,
    i.snapshot->>'akun_persediaan',i.snapshot->>'akun_hpp',(i.snapshot->>'urutan')::smallint) THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nilai atau komponen sumber pembelian tidak cocok';
  END IF;
  rows:=rows||jsonb_build_array(jsonb_build_object(
   'order_item_id',lajur._id_baris_retur74(t,h.id,i.urutan),'source_ordinal',i.urutan,
   'product_id',i.produk_id,'warehouse_id',h.gudang_id,'label',i.snapshot->>'nama',
   'source_unit',i.satuan_input,'base_unit',i.snapshot->>'dasar',
   'quantity',trim_scale(i.jumlah_input)::text,'base_quantity',trim_scale(i.jumlah_dasar)::text,
   'ratio_source',trim_scale(i.rasio_satuan)::text,'ratio_base',trim_scale(i.rasio_dasar)::text,
   'value_minor',i.nilai::text,'input_vat_minor',recoverable::text,'credit_minor',gross::text,
   'inventory_account',i.akun_persediaan,'input_vat_account',tax_account,
   'source_snapshot',i.snapshot,'tax_snapshot',i.snapshot->'data_pajak'));
  total_credit:=total_credit+gross;total_cost:=total_cost+i.nilai;
 END LOOP;
 IF jsonb_array_length(rows) NOT BETWEEN 1 AND 20 OR total_credit IS DISTINCT FROM h.total::numeric THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Total sumber pembelian langsung tidak cocok';
 END IF;
 RETURN jsonb_build_object('source_kind','direct_invoice','invoice_registry_id',h.id,
  'source_document',h.akar_id,'source_version',h.id,'source_revision',h.versi,
  'native_root_id',h.akar_id,'native_stock_version_id',h.id,
  'source_number',h.nomor,'source_date',h.tanggal,'invoice_date',h.tanggal_faktur,
  'supplier',h.snapshot->'pemasok','warehouse',h.snapshot->'gudang','stock_leg',h.id,
  'source_total_minor',h.total::text,'source_inventory_minor',total_cost::text,
  'source_snapshot',h.snapshot,'items',rows);
END $stock74$;
REVOKE ALL ON FUNCTION lajur._sumber_retur_stok74(uuid,jsonb) FROM PUBLIC;
