-- Inactive common planner only; no new public API or event writer.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._snapshot_retur_inti74(t uuid,p_doc uuid,p_akar uuid,p_raw jsonb,p_event_before bigint,p_kecuali uuid,p_stock_before bigint,p_abaikan_akar uuid,p_kind text)RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $returncore74$
DECLARE result74 jsonb;raw jsonb;base jsonb;source jsonb;used jsonb;invoiced jsonb;item jsonb;r jsonb;tax jsonb;meta jsonb;stock jsonb;periods jsonb;policy lajur.kebijakan_biaya_stok%ROWTYPE;
 rows jsonb:='[]';signed jsonb:='[]';moves jsonb:='[]';q numeric;qb numeric;remain_q numeric;remain_cost numeric;remain_inv numeric;remain_n numeric;remain_v numeric;
 net numeric;vat numeric;cost numeric;total_n numeric:=0;total_v numeric:=0;total_cost numeric:=0;less_ar numeric:=0;credit numeric:=0;less_ar_item numeric;credit_item numeric;own_total numeric;outstanding_item numeric;dpp numeric;has_tax boolean:=false;
BEGIN
 IF p_kind IS NULL OR p_kind NOT IN('invoice','unbilled_delivery')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis sumber retur tidak sah';END IF;
 IF p_doc IS NULL OR p_akar IS NULL OR p_doc=p_akar THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas retur tidak sah';END IF;
 IF EXISTS(SELECT FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id)=(t,p_akar))AND p_kecuali IS NULL AND p_abaikan_akar IS DISTINCT FROM p_akar THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas retur sudah dipakai';END IF;
 raw:=lajur._isian_retur50(p_raw);
 IF p_kind='invoice'THEN
base:=lajur._saldo_piutang49(t,p_doc,(raw->>'tanggal')::date,p_kecuali,p_event_before);
 PERFORM lajur._jaga_urutan_retur50(t,(base->>'sasaran_id')::uuid,(raw->>'tanggal')::date,p_event_before,p_abaikan_akar);
 IF base->>'aksi'IN('hapus','balik')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan yang dihapus tidak menerima retur';END IF;
 IF(raw->>'tanggal')::date<(base->>'tanggal')::date THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Retur dari tagihan ini tidak boleh mendahului tanggal tagihan; retur sebelum penagihan memakai alur sumber penyerahan tersendiri';END IF;
 ELSE
  base:=lajur._dasar_retur_pengiriman74(t,p_doc,raw,p_event_before,p_kecuali,p_abaikan_akar,p_stock_before);
  IF(raw->>'tanggal')::date<(base->>'tanggal')::date THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal retur tidak boleh mendahului Pengiriman sumber';END IF;
 END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods FROM lajur.periode
  WHERE perusahaan_id=t AND(raw->>'tanggal')::date BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal retur harus berada dalam tepat satu periode terbuka';END IF;
 SELECT * INTO policy FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dasar biaya persediaan perusahaan belum siap';END IF;
 PERFORM lajur._batas_biaya29(t,(raw->>'tanggal')::date,NULL,'retur47');
 FOR r IN SELECT value FROM jsonb_array_elements(raw->'item')LOOP
  source:=CASE WHEN p_kind='invoice'THEN lajur._penyerahan_retur47(t,(r->>'sumber')::uuid,p_doc)ELSE lajur._penyerahan_retur_fisik74(t,(r->>'sumber')::uuid,p_doc,CASE WHEN p_event_before IS NOT NULL THEN p_stock_before END)END;
  IF EXISTS(SELECT FROM lajur.item_retur_penjualan47 i JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(i.perusahaan_id,i.peristiwa_id)
   WHERE(i.perusahaan_id,i.sumber_penyerahan_id)=(t,(r->>'sumber')::uuid)AND e.tanggal>(raw->>'tanggal')::date AND e.aksi NOT IN('hapus','balik')
   AND e.id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR e.ordinal<p_event_before)AND(p_abaikan_akar IS NULL OR e.akar_id<>p_abaikan_akar)
   AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi
    AND n.id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR n.ordinal<p_event_before)))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber fisik sudah memiliki retur bertanggal sesudahnya; urutan pembagian HPP tidak diubah diam-diam';END IF;
  IF(source->>'pelanggan_id')::uuid IS DISTINCT FROM(base->>'pelanggan_id')::uuid OR(raw->>'tanggal')::date<(source->>'tanggal')::date THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pelanggan atau tanggal tidak sesuai penyerahan asal';END IF;
  IF p_kind='invoice'THEN
  SELECT value INTO item FROM jsonb_array_elements(base->'item')WHERE value->>'sumber_penyerahan_id'=r->>'sumber'
   OR(base->>'mode'='langsung'AND(source->>'tagihan_akar_id')::uuid=p_doc AND value->>'id'=source->>'sumber_item_id');
  IF item IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber fisik bukan item tagihan yang dipilih';END IF;
  ELSE item:=base->'item'->0;END IF;
  IF source->>'satuan'IS DISTINCT FROM item->>'satuan'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Satuan retur tidak sama dengan sumber tagihan';END IF;
  q:=(r->>'jumlah')::numeric;qb:=lajur.konversi_jumlah_stok26(q,(source->>'rasio_satuan')::numeric,(source->>'rasio_dasar')::numeric);
  used:=lajur._jumlah_retur_sumber50(t,(r->>'sumber')::uuid,NULL,NULL,p_event_before,p_kecuali,p_abaikan_akar);
  IF p_kind='invoice'THEN
  invoiced:=lajur._jumlah_retur_sumber50(t,(r->>'sumber')::uuid,(base->>'sasaran_id')::uuid,(item->>'id')::uuid,p_event_before,p_kecuali,p_abaikan_akar);
  ELSE invoiced:=lajur._retur_pengiriman_belum_tagih74(t,p_doc,NULL,p_event_before,p_kecuali,p_abaikan_akar);END IF;
  remain_q:=(source->>'jumlah_dasar')::numeric-(used->>'jumlah_dasar')::numeric;remain_cost:=(source->>'hpp_minor')::numeric-(used->>'hpp_minor')::numeric;
  remain_inv:=(item->>'jumlah')::numeric-(invoiced->>'jumlah')::numeric;remain_n:=(item->>'neto_minor')::numeric-(invoiced->>'neto_minor')::numeric;
  remain_v:=(item->>'ppn_minor')::numeric-(invoiced->>'ppn_minor')::numeric;
  IF remain_q<=0 OR remain_cost<0 OR qb>remain_q OR remain_inv<=0 OR q>remain_inv OR remain_n<0 OR remain_v<0 THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah atau nilai retur melebihi sisa sumber fisik atau tagihan';END IF;
  cost:=lajur._alokasi_biaya29(remain_q,remain_cost,qb);net:=lajur._alokasi_biaya29(remain_inv,remain_n,q);vat:=lajur._alokasi_biaya29(remain_inv,remain_v,q);
  IF p_kind='invoice'THEN
  -- Credit belongs to this returned item. An unpaid neighbouring item cannot
  -- absorb the excess of an already-paid item without an explicit allocation.
  IF item->>'sisa_minor'IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo piutang per item retur belum lengkap';END IF;
  own_total:=0;
  IF p_abaikan_akar IS NOT NULL THEN
   SELECT coalesce(sum(i.total_minor::numeric),0)INTO own_total FROM lajur.item_retur_penjualan47 i
    JOIN lajur.retur_penjualan47 rr ON(rr.perusahaan_id,rr.peristiwa_id)=(i.perusahaan_id,i.peristiwa_id)
    JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(i.perusahaan_id,i.peristiwa_id)
    WHERE(e.perusahaan_id,e.akar_id)=(t,p_abaikan_akar)AND rr.sasaran_piutang_id=(base->>'sasaran_id')::uuid
    AND coalesce(i.tagihan_item_id,lajur._item_lama_penjualan47(t,i.legacy_faktur31_id,i.legacy_item31_urutan))=(item->>'id')::uuid
    AND e.id IS DISTINCT FROM p_kecuali AND e.aksi NOT IN('hapus','balik')AND(p_event_before IS NULL OR e.ordinal<p_event_before)
    AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi
     AND n.id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR n.ordinal<p_event_before));
  END IF;
  IF item->>'retur_minor'IS NULL OR item->>'dibayar_minor'IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rincian pembayaran dan retur per item belum lengkap';END IF;
  outstanding_item:=greatest((item->>'total_minor')::numeric-(item->>'dibayar_minor')::numeric-(item->>'retur_minor')::numeric+own_total,0);
  less_ar_item:=least(net+vat,outstanding_item);credit_item:=net+vat-less_ar_item;
  less_ar:=less_ar+less_ar_item;credit:=credit+credit_item;
  ELSE less_ar_item:=0;credit_item:=0;END IF;
  PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,(r->>'gudang')::uuid)AND aktif;
  IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih gudang tujuan aktif perusahaan ini';END IF;
  meta:=lajur.snapshot_barang_stok26(t,(source->>'produk')::uuid,source->>'satuan');
  IF meta->>'akun_persediaan'IS DISTINCT FROM source->>'akun_persediaan'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun persediaan sumber dan tujuan perlu direkonsiliasi sebelum retur';END IF;
  stock:=lajur._saldo_transfer25(t,(r->>'gudang')::uuid,(source->>'produk')::uuid,NULL,p_stock_before);
  IF(stock->>'terakhir')::date>(raw->>'tanggal')::date THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal retur mendahului aktivitas stok tujuan terakhir';END IF;
  tax:=item->'pajak';
  IF vat>0 AND(tax IS NULL OR tax='null'::jsonb)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot pajak sumber retur tidak lengkap';END IF;
  IF tax IS NOT NULL AND tax<>'null'::jsonb THEN
   IF jsonb_typeof(tax)IS DISTINCT FROM'object'OR NOT(tax?&ARRAY['versi_id','pajak_id','perlakuan','metode','pembilang','penyebut','akun_katalog'])
   OR tax->>'perlakuan'IS NULL OR tax->>'perlakuan'NOT IN('terutang','nol')OR tax->>'metode'IS NULL OR tax->>'metode'NOT IN('umum','nilai_lain')
   OR tax->>'pembilang'IS NULL OR tax->>'penyebut'IS NULL OR(tax->>'pembilang')::numeric<=0 OR(tax->>'penyebut')::numeric<=0 THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot pajak sumber retur belum didukung atau tidak lengkap';END IF;
   has_tax:=true;
   IF raw->>'referensi_pajak'=''OR raw->'dokumen_pajak_sah'<>'true'::jsonb OR raw->>'tanggal_pajak'<>raw->>'tanggal'THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengurangan PPN belum dapat dicatat: dokumen retur pajak eksternal belum dikonfirmasi lengkap.';END IF;
   dpp:=round(net*(tax->>'pembilang')::numeric/(tax->>'penyebut')::numeric);
   tax:=tax||jsonb_build_object('dpp_minor_pembilang',net*(tax->>'pembilang')::numeric,'tanggal_pajak',raw->>'tanggal_pajak','referensi_retur',raw->>'referensi_pajak');
  ELSE dpp:=net;END IF;
  total_n:=total_n+net;total_v:=total_v+vat;total_cost:=total_cost+cost;
  signed:=signed||jsonb_build_array(jsonb_build_object('akun',coalesce(item->>'akun_pendapatan',item->>'pendapatan'),'nilai',net),
   jsonb_build_object('akun',source->>'akun_persediaan','nilai',cost),jsonb_build_object('akun',source->>'akun_hpp','nilai',-cost));
  IF vat>0 THEN signed:=signed||jsonb_build_array(jsonb_build_object('akun',tax->>'akun_katalog','nilai',vat));END IF;
  moves:=moves||jsonb_build_array(jsonb_build_object('aksi','terima','gudang',r->>'gudang','produk',source->>'produk','jumlah',qb::text,'nilai',cost));
  rows:=rows||jsonb_build_array(jsonb_build_object('id',(item->>'id')::uuid,'urutan',jsonb_array_length(rows)+1,'sumber_penyerahan_id',r->>'sumber',
   'produk',source->>'produk','gudang_id',r->>'gudang','satuan',source->>'satuan','rasio_satuan',source->>'rasio_satuan','rasio_dasar',source->>'rasio_dasar',
   'jumlah',q::text,'jumlah_dasar',qb::text,'neto_minor',net,'dpp_minor',dpp,'ppn_minor',vat,'total_minor',net+vat,
   'kurang_piutang_minor',less_ar_item,'kredit_pelanggan_minor',credit_item,'hpp_minor',cost,
   'dokumen_biaya_asal_id',source->>'dokumen_biaya_asal_id','source',source,'sumber_fisik_jumlah_sebelum',remain_q::text,'sumber_fisik_hpp_sebelum',remain_cost,
   'sumber_fisik_jumlah_sesudah',(remain_q-qb)::text,'sumber_fisik_hpp_sesudah',remain_cost-cost,'tagihan_jumlah_sebelum',remain_inv::text,'tagihan_neto_sebelum',remain_n,'tagihan_ppn_sebelum',remain_v,
   'tagihan_peristiwa_id',base->'peristiwa_id','tagihan_item_id',CASE WHEN base->>'peristiwa_id'IS NOT NULL THEN item->>'id'END,
   'legacy_faktur31_id',CASE WHEN p_kind='invoice'AND base->>'peristiwa_id'IS NULL THEN p_doc END,'legacy_item31_urutan',CASE WHEN p_kind='invoice'AND base->>'peristiwa_id'IS NULL THEN(item->>'urutan')::integer END,
   'kondisi','layak_jual','akun_pendapatan',coalesce(item->>'akun_pendapatan',item->>'pendapatan'),'akun_persediaan',source->>'akun_persediaan','akun_hpp',source->>'akun_hpp',
   'pajak',tax,'sumber_biaya_asal',source->'sumber','metode',policy.metode,'kebijakan',policy.id,'umur_fifo_retur','tanggal_retur_baru','stok_tujuan_sebelum',stock));
  IF p_kind='unbilled_delivery'THEN
   rows:=jsonb_set(rows,ARRAY[(jsonb_array_length(rows)-1)::text],
    (rows->(jsonb_array_length(rows)-1))-ARRAY['tagihan_jumlah_sebelum','tagihan_neto_sebelum','tagihan_ppn_sebelum']::text[]
    ||jsonb_build_object('pengiriman46_versi_id',p_doc,'kurang_belum_tagih_minor',net+vat,
     'pengiriman_jumlah_sebelum',remain_inv::text,'pengiriman_neto_sebelum',remain_n,'pengiriman_ppn_sebelum',remain_v));
  END IF;
 END LOOP;
 IF NOT has_tax AND(raw->>'referensi_pajak'<>''OR raw->>'tanggal_pajak'<>''OR raw->'dokumen_pajak_sah'<>'false'::jsonb)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Retur tanpa PPN tidak memakai pernyataan dokumen pajak';END IF;
 IF p_kind='invoice'AND less_ar+credit<>total_n+total_v THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rekonsiliasi kredit retur per item tidak seimbang';END IF;
 IF credit>0 THEN
  IF raw->>'akun_kredit'=''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun kewajiban kredit pelanggan untuk nilai retur melebihi sisa piutang';END IF;
  PERFORM lajur._rekening_pembayaran27(t,raw->>'akun_kredit','utang');
  IF EXISTS(SELECT FROM lajur.versi_pajak v JOIN lajur.pajak p ON(p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)
   WHERE v.perusahaan_id=t AND p.arah='jual'AND v.akun=raw->>'akun_kredit')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun kredit pelanggan harus terpisah dari kewajiban PPN';END IF;
 END IF;
 IF total_n+total_v+total_cost>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Gabungan nilai retur dan HPP melebihi batas jurnal';END IF;
 IF p_kind='invoice'THEN
  signed:=signed||jsonb_build_array(jsonb_build_object('akun',base->>'akun_piutang','nilai',-less_ar));
 ELSE
  signed:=signed||jsonb_build_array(jsonb_build_object('akun',base->>'akun_belum_tagih','nilai',-total_n-total_v));
 END IF;
 IF credit>0 THEN signed:=signed||jsonb_build_array(jsonb_build_object('akun',raw->>'akun_kredit','nilai',-credit));END IF;
 result74:=jsonb_build_object('versi_kontrak',50,'aksi','buat','id',p_akar,'isian',raw,'tagihan',base-'snapshot','tanggal',raw->>'tanggal','periode',periods,
  'pelanggan_id',base->>'pelanggan_id','sasaran_piutang_id',base->>'sasaran_id','item',rows,'neto_minor',total_n,'ppn_minor',total_v,'total_minor',total_n+total_v,'total_hpp_minor',total_cost,
  'kurang_piutang_minor',less_ar,'kredit_pelanggan_minor',credit,'akun_piutang',base->>'akun_piutang','akun_kredit_pelanggan',CASE WHEN credit>0 THEN raw->>'akun_kredit'END,
  'gerakan_biaya',moves,'metode',policy.metode,'kebijakan',policy.id,'algoritme','remaining-halfup-lastcarry-v1','berpajak',has_tax,
  'pernyataan_operator_pajak',CASE WHEN has_tax THEN jsonb_build_object('aksi','retur','referensi',raw->>'referensi_pajak','tanggal',raw->>'tanggal_pajak','dikonfirmasi',raw->'dokumen_pajak_sah','status','pernyataan_operator_bukan_verifikasi_DJP')END,
  'expected_jurnal',jsonb_build_object('catat',lajur._baris_tagihan48(t,signed)));
 IF p_kind='unbilled_delivery'THEN
  result74:=(result74-'tagihan')||jsonb_build_object('source_kind','unbilled_delivery','source',base->'source',
   'pengiriman',base,'pengiriman46_versi_id',p_doc,'akun_belum_tagih',base->>'akun_belum_tagih',
   'kurang_belum_tagih_minor',total_n+total_v);
 END IF;
 RETURN result74;
END $returncore74$;
REVOKE ALL ON FUNCTION lajur._snapshot_retur_inti74(uuid,uuid,uuid,jsonb,bigint,uuid,bigint,uuid,text)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
DO $bridge_return74$
DECLARE c jsonb;before_attrs jsonb;after_attrs jsonb;semantic_attrs jsonb;source text;definition text;f oid;
BEGIN
 FOR c IN SELECT * FROM jsonb_array_elements($payload_return74$[{"signature": "lajur._snapshot_retur50(uuid,uuid,uuid,jsonb,bigint,uuid,bigint,uuid)", "old": "\nDECLARE raw jsonb;base jsonb;source jsonb;used jsonb;invoiced jsonb;item jsonb;r jsonb;tax jsonb;meta jsonb;stock jsonb;periods jsonb;policy lajur.kebijakan_biaya_stok%ROWTYPE;\n rows jsonb:='[]';signed jsonb:='[]';moves jsonb:='[]';q numeric;qb numeric;remain_q numeric;remain_cost numeric;remain_inv numeric;remain_n numeric;remain_v numeric;\n net numeric;vat numeric;cost numeric;total_n numeric:=0;total_v numeric:=0;total_cost numeric:=0;less_ar numeric:=0;credit numeric:=0;less_ar_item numeric;credit_item numeric;own_total numeric;outstanding_item numeric;dpp numeric;has_tax boolean:=false;\nBEGIN\n IF p_doc IS NULL OR p_akar IS NULL OR p_doc=p_akar THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas retur tidak sah';END IF;\n IF EXISTS(SELECT FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id)=(t,p_akar))AND p_kecuali IS NULL AND p_abaikan_akar IS DISTINCT FROM p_akar THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas retur sudah dipakai';END IF;\n raw:=lajur._isian_retur50(p_raw);base:=lajur._saldo_piutang49(t,p_doc,(raw->>'tanggal')::date,p_kecuali,p_event_before);\n PERFORM lajur._jaga_urutan_retur50(t,(base->>'sasaran_id')::uuid,(raw->>'tanggal')::date,p_event_before,p_abaikan_akar);\n IF base->>'aksi'IN('hapus','balik')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan yang dihapus tidak menerima retur';END IF;\n IF(raw->>'tanggal')::date<(base->>'tanggal')::date THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Retur dari tagihan ini tidak boleh mendahului tanggal tagihan; retur sebelum penagihan memakai alur sumber penyerahan tersendiri';END IF;\n SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods FROM lajur.periode\n  WHERE perusahaan_id=t AND(raw->>'tanggal')::date BETWEEN awal AND akhir;\n IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN\n  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal retur harus berada dalam tepat satu periode terbuka';END IF;\n SELECT * INTO policy FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;\n IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dasar biaya persediaan perusahaan belum siap';END IF;\n PERFORM lajur._batas_biaya29(t,(raw->>'tanggal')::date,NULL,'retur47');\n FOR r IN SELECT value FROM jsonb_array_elements(raw->'item')LOOP\n  source:=lajur._penyerahan_retur47(t,(r->>'sumber')::uuid,p_doc);\n  IF EXISTS(SELECT FROM lajur.item_retur_penjualan47 i JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(i.perusahaan_id,i.peristiwa_id)\n   WHERE(i.perusahaan_id,i.sumber_penyerahan_id)=(t,(r->>'sumber')::uuid)AND e.tanggal>(raw->>'tanggal')::date AND e.aksi NOT IN('hapus','balik')\n   AND e.id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR e.ordinal<p_event_before)AND(p_abaikan_akar IS NULL OR e.akar_id<>p_abaikan_akar)\n   AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi\n    AND n.id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR n.ordinal<p_event_before)))THEN\n   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber fisik sudah memiliki retur bertanggal sesudahnya; urutan pembagian HPP tidak diubah diam-diam';END IF;\n  IF(source->>'pelanggan_id')::uuid IS DISTINCT FROM(base->>'pelanggan_id')::uuid OR(raw->>'tanggal')::date<(source->>'tanggal')::date THEN\n   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pelanggan atau tanggal tidak sesuai penyerahan asal';END IF;\n  SELECT value INTO item FROM jsonb_array_elements(base->'item')WHERE value->>'sumber_penyerahan_id'=r->>'sumber'\n   OR(base->>'mode'='langsung'AND(source->>'tagihan_akar_id')::uuid=p_doc AND value->>'id'=source->>'sumber_item_id');\n  IF item IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber fisik bukan item tagihan yang dipilih';END IF;\n  IF source->>'satuan'IS DISTINCT FROM item->>'satuan'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Satuan retur tidak sama dengan sumber tagihan';END IF;\n  q:=(r->>'jumlah')::numeric;qb:=lajur.konversi_jumlah_stok26(q,(source->>'rasio_satuan')::numeric,(source->>'rasio_dasar')::numeric);\n  used:=lajur._jumlah_retur_sumber50(t,(r->>'sumber')::uuid,NULL,NULL,p_event_before,p_kecuali,p_abaikan_akar);\n  invoiced:=lajur._jumlah_retur_sumber50(t,(r->>'sumber')::uuid,(base->>'sasaran_id')::uuid,(item->>'id')::uuid,p_event_before,p_kecuali,p_abaikan_akar);\n  remain_q:=(source->>'jumlah_dasar')::numeric-(used->>'jumlah_dasar')::numeric;remain_cost:=(source->>'hpp_minor')::numeric-(used->>'hpp_minor')::numeric;\n  remain_inv:=(item->>'jumlah')::numeric-(invoiced->>'jumlah')::numeric;remain_n:=(item->>'neto_minor')::numeric-(invoiced->>'neto_minor')::numeric;\n  remain_v:=(item->>'ppn_minor')::numeric-(invoiced->>'ppn_minor')::numeric;\n  IF remain_q<=0 OR remain_cost<0 OR qb>remain_q OR remain_inv<=0 OR q>remain_inv OR remain_n<0 OR remain_v<0 THEN\n   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah atau nilai retur melebihi sisa sumber fisik atau tagihan';END IF;\n  cost:=lajur._alokasi_biaya29(remain_q,remain_cost,qb);net:=lajur._alokasi_biaya29(remain_inv,remain_n,q);vat:=lajur._alokasi_biaya29(remain_inv,remain_v,q);\n  -- Credit belongs to this returned item. An unpaid neighbouring item cannot\n  -- absorb the excess of an already-paid item without an explicit allocation.\n  IF item->>'sisa_minor'IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo piutang per item retur belum lengkap';END IF;\n  own_total:=0;\n  IF p_abaikan_akar IS NOT NULL THEN\n   SELECT coalesce(sum(i.total_minor::numeric),0)INTO own_total FROM lajur.item_retur_penjualan47 i\n    JOIN lajur.retur_penjualan47 rr ON(rr.perusahaan_id,rr.peristiwa_id)=(i.perusahaan_id,i.peristiwa_id)\n    JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(i.perusahaan_id,i.peristiwa_id)\n    WHERE(e.perusahaan_id,e.akar_id)=(t,p_abaikan_akar)AND rr.sasaran_piutang_id=(base->>'sasaran_id')::uuid\n    AND coalesce(i.tagihan_item_id,lajur._item_lama_penjualan47(t,i.legacy_faktur31_id,i.legacy_item31_urutan))=(item->>'id')::uuid\n    AND e.id IS DISTINCT FROM p_kecuali AND e.aksi NOT IN('hapus','balik')AND(p_event_before IS NULL OR e.ordinal<p_event_before)\n    AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi\n     AND n.id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR n.ordinal<p_event_before));\n  END IF;\n  IF item->>'retur_minor'IS NULL OR item->>'dibayar_minor'IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rincian pembayaran dan retur per item belum lengkap';END IF;\n  outstanding_item:=greatest((item->>'total_minor')::numeric-(item->>'dibayar_minor')::numeric-(item->>'retur_minor')::numeric+own_total,0);\n  less_ar_item:=least(net+vat,outstanding_item);credit_item:=net+vat-less_ar_item;\n  less_ar:=less_ar+less_ar_item;credit:=credit+credit_item;\n  PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,(r->>'gudang')::uuid)AND aktif;\n  IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih gudang tujuan aktif perusahaan ini';END IF;\n  meta:=lajur.snapshot_barang_stok26(t,(source->>'produk')::uuid,source->>'satuan');\n  IF meta->>'akun_persediaan'IS DISTINCT FROM source->>'akun_persediaan'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun persediaan sumber dan tujuan perlu direkonsiliasi sebelum retur';END IF;\n  stock:=lajur._saldo_transfer25(t,(r->>'gudang')::uuid,(source->>'produk')::uuid,NULL,p_stock_before);\n  IF(stock->>'terakhir')::date>(raw->>'tanggal')::date THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal retur mendahului aktivitas stok tujuan terakhir';END IF;\n  tax:=item->'pajak';\n  IF vat>0 AND(tax IS NULL OR tax='null'::jsonb)THEN\n   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot pajak sumber retur tidak lengkap';END IF;\n  IF tax IS NOT NULL AND tax<>'null'::jsonb THEN\n   IF jsonb_typeof(tax)IS DISTINCT FROM'object'OR NOT(tax?&ARRAY['versi_id','pajak_id','perlakuan','metode','pembilang','penyebut','akun_katalog'])\n   OR tax->>'perlakuan'IS NULL OR tax->>'perlakuan'NOT IN('terutang','nol')OR tax->>'metode'IS NULL OR tax->>'metode'NOT IN('umum','nilai_lain')\n   OR tax->>'pembilang'IS NULL OR tax->>'penyebut'IS NULL OR(tax->>'pembilang')::numeric<=0 OR(tax->>'penyebut')::numeric<=0 THEN\n    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot pajak sumber retur belum didukung atau tidak lengkap';END IF;\n   has_tax:=true;\n   IF raw->>'referensi_pajak'=''OR raw->'dokumen_pajak_sah'<>'true'::jsonb OR raw->>'tanggal_pajak'<>raw->>'tanggal'THEN\n    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengurangan PPN belum dapat dicatat: dokumen retur pajak eksternal belum dikonfirmasi lengkap.';END IF;\n   dpp:=round(net*(tax->>'pembilang')::numeric/(tax->>'penyebut')::numeric);\n   tax:=tax||jsonb_build_object('dpp_minor_pembilang',net*(tax->>'pembilang')::numeric,'tanggal_pajak',raw->>'tanggal_pajak','referensi_retur',raw->>'referensi_pajak');\n  ELSE dpp:=net;END IF;\n  total_n:=total_n+net;total_v:=total_v+vat;total_cost:=total_cost+cost;\n  signed:=signed||jsonb_build_array(jsonb_build_object('akun',coalesce(item->>'akun_pendapatan',item->>'pendapatan'),'nilai',net),\n   jsonb_build_object('akun',source->>'akun_persediaan','nilai',cost),jsonb_build_object('akun',source->>'akun_hpp','nilai',-cost));\n  IF vat>0 THEN signed:=signed||jsonb_build_array(jsonb_build_object('akun',tax->>'akun_katalog','nilai',vat));END IF;\n  moves:=moves||jsonb_build_array(jsonb_build_object('aksi','terima','gudang',r->>'gudang','produk',source->>'produk','jumlah',qb::text,'nilai',cost));\n  rows:=rows||jsonb_build_array(jsonb_build_object('id',(item->>'id')::uuid,'urutan',jsonb_array_length(rows)+1,'sumber_penyerahan_id',r->>'sumber',\n   'produk',source->>'produk','gudang_id',r->>'gudang','satuan',source->>'satuan','rasio_satuan',source->>'rasio_satuan','rasio_dasar',source->>'rasio_dasar',\n   'jumlah',q::text,'jumlah_dasar',qb::text,'neto_minor',net,'dpp_minor',dpp,'ppn_minor',vat,'total_minor',net+vat,\n   'kurang_piutang_minor',less_ar_item,'kredit_pelanggan_minor',credit_item,'hpp_minor',cost,\n   'dokumen_biaya_asal_id',source->>'dokumen_biaya_asal_id','source',source,'sumber_fisik_jumlah_sebelum',remain_q::text,'sumber_fisik_hpp_sebelum',remain_cost,\n   'sumber_fisik_jumlah_sesudah',(remain_q-qb)::text,'sumber_fisik_hpp_sesudah',remain_cost-cost,'tagihan_jumlah_sebelum',remain_inv::text,'tagihan_neto_sebelum',remain_n,'tagihan_ppn_sebelum',remain_v,\n   'tagihan_peristiwa_id',base->'peristiwa_id','tagihan_item_id',CASE WHEN base->>'peristiwa_id'IS NOT NULL THEN item->>'id'END,\n   'legacy_faktur31_id',CASE WHEN base->>'peristiwa_id'IS NULL THEN p_doc END,'legacy_item31_urutan',CASE WHEN base->>'peristiwa_id'IS NULL THEN(item->>'urutan')::integer END,\n   'kondisi','layak_jual','akun_pendapatan',coalesce(item->>'akun_pendapatan',item->>'pendapatan'),'akun_persediaan',source->>'akun_persediaan','akun_hpp',source->>'akun_hpp',\n   'pajak',tax,'sumber_biaya_asal',source->'sumber','metode',policy.metode,'kebijakan',policy.id,'umur_fifo_retur','tanggal_retur_baru','stok_tujuan_sebelum',stock));\n END LOOP;\n IF NOT has_tax AND(raw->>'referensi_pajak'<>''OR raw->>'tanggal_pajak'<>''OR raw->'dokumen_pajak_sah'<>'false'::jsonb)THEN\n  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Retur tanpa PPN tidak memakai pernyataan dokumen pajak';END IF;\n IF less_ar+credit<>total_n+total_v THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rekonsiliasi kredit retur per item tidak seimbang';END IF;\n IF credit>0 THEN\n  IF raw->>'akun_kredit'=''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun kewajiban kredit pelanggan untuk nilai retur melebihi sisa piutang';END IF;\n  PERFORM lajur._rekening_pembayaran27(t,raw->>'akun_kredit','utang');\n  IF EXISTS(SELECT FROM lajur.versi_pajak v JOIN lajur.pajak p ON(p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)\n   WHERE v.perusahaan_id=t AND p.arah='jual'AND v.akun=raw->>'akun_kredit')THEN\n   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun kredit pelanggan harus terpisah dari kewajiban PPN';END IF;\n END IF;\n IF total_n+total_v+total_cost>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Gabungan nilai retur dan HPP melebihi batas jurnal';END IF;\n signed:=signed||jsonb_build_array(jsonb_build_object('akun',base->>'akun_piutang','nilai',-less_ar));\n IF credit>0 THEN signed:=signed||jsonb_build_array(jsonb_build_object('akun',raw->>'akun_kredit','nilai',-credit));END IF;\n RETURN jsonb_build_object('versi_kontrak',50,'aksi','buat','id',p_akar,'isian',raw,'tagihan',base-'snapshot','tanggal',raw->>'tanggal','periode',periods,\n  'pelanggan_id',base->>'pelanggan_id','sasaran_piutang_id',base->>'sasaran_id','item',rows,'neto_minor',total_n,'ppn_minor',total_v,'total_minor',total_n+total_v,'total_hpp_minor',total_cost,\n  'kurang_piutang_minor',less_ar,'kredit_pelanggan_minor',credit,'akun_piutang',base->>'akun_piutang','akun_kredit_pelanggan',CASE WHEN credit>0 THEN raw->>'akun_kredit'END,\n  'gerakan_biaya',moves,'metode',policy.metode,'kebijakan',policy.id,'algoritme','remaining-halfup-lastcarry-v1','berpajak',has_tax,\n  'pernyataan_operator_pajak',CASE WHEN has_tax THEN jsonb_build_object('aksi','retur','referensi',raw->>'referensi_pajak','tanggal',raw->>'tanggal_pajak','dikonfirmasi',raw->'dokumen_pajak_sah','status','pernyataan_operator_bukan_verifikasi_DJP')END,\n  'expected_jurnal',jsonb_build_object('catat',lajur._baris_tagihan48(t,signed)));\nEND ", "new": "\nBEGIN RETURN lajur._snapshot_retur_inti74(t,p_doc,p_akar,p_raw,p_event_before,p_kecuali,p_stock_before,p_abaikan_akar,'invoice');END \n", "old_sha256": "6eba2ab6a38102ee8f3c97becc78d82967a6c7278731363ea1f98b0b49f70b1a", "semantic_attributes": {"proacl": ["lajur_pilot_owner=X/lajur_pilot_owner"], "probin": null, "procost": 100, "prokind": "f", "proname": "_snapshot_retur50", "prorows": 0, "pronargs": 8, "proconfig": ["search_path=pg_catalog"], "proretset": false, "prosecdef": false, "prosqlbody": null, "prosupport": "-", "proargmodes": null, "proargnames": ["t", "p_doc", "p_akar", "p_raw", "p_event_before", "p_kecuali", "p_stock_before", "p_abaikan_akar"], "proisstrict": false, "proparallel": "u", "protrftypes": null, "provariadic": "0", "provolatile": "v", "proleakproof": false, "proargdefaults": "({CONST :consttype 20 :consttypmod -1 :constcollid 0 :constlen 8 :constbyval true :constisnull true :location -1 :constvalue <>} {CONST :consttype 2950 :consttypmod -1 :constcollid 0 :constlen 16 :constbyval false :constisnull true :location -1 :constvalue <>} {CONST :consttype 20 :consttypmod -1 :constcollid 0 :constlen 8 :constbyval true :constisnull true :location -1 :constvalue <>} {CONST :consttype 2950 :consttypmod -1 :constcollid 0 :constlen 16 :constbyval false :constisnull true :location -1 :constvalue <>})", "pronargdefaults": 4}, "owner": "lajur_pilot_owner", "language": "plpgsql", "result": "jsonb"}]$payload_return74$::jsonb)LOOP
  SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-'prosrc'INTO STRICT source,definition,before_attrs
   FROM pg_proc p WHERE oid=to_regprocedure(c->>'signature');
  f:=to_regprocedure(c->>'signature');
  SELECT(to_jsonb(p)-ARRAY['oid','pronamespace','proowner','prolang','prorettype','proargtypes','proallargtypes','proacl','prosrc'])
   ||jsonb_build_object('proacl',ARRAY(SELECT a::text FROM unnest(coalesce(p.proacl,acldefault('f',p.proowner)))a ORDER BY a::text))
   INTO STRICT semantic_attrs FROM pg_proc p WHERE p.oid=f;
  IF semantic_attrs IS DISTINCT FROM c->'semantic_attributes'
   OR(SELECT pg_get_userbyid(proowner)FROM pg_proc WHERE oid=f)IS DISTINCT FROM c->>'owner'
   OR(SELECT l.lanname FROM pg_proc p JOIN pg_language l ON l.oid=p.prolang WHERE p.oid=f)IS DISTINCT FROM c->>'language'
   OR pg_get_function_result(f)IS DISTINCT FROM c->>'result'THEN
    RAISE EXCEPTION 'Return74 predecessor semantic attributes drifted: %',c->>'signature';END IF;
  IF source IS DISTINCT FROM c->>'old'OR encode(sha256(convert_to(source,'UTF8')),'hex')IS DISTINCT FROM c->>'old_sha256'THEN
   RAISE EXCEPTION 'Exact73 return body differs: %',c->>'signature';END IF;
  EXECUTE replace(definition,source,c->>'new');
  SELECT to_jsonb(p)-'prosrc'INTO STRICT after_attrs FROM pg_proc p WHERE oid=to_regprocedure(c->>'signature');
  IF before_attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Return74 function attributes changed: %',c->>'signature';END IF;
 END LOOP;
END $bridge_return74$;
