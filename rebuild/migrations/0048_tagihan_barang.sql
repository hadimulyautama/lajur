-- Goods invoices in the complete Sales package. No grants/activation here.
-- Linked billing reclassifies the exact delivered rights; it never calls the
-- legacy31 physical writer. Shared posting/cost engines remain canonical.

CREATE FUNCTION lajur._isian_tagihan48(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE extra text[]:=ARRAY['mode','gudang','akun_piutang','akun_pendapatan','sumber','alokasi_dp','alasan_penyesuaian','tanggal_pajak','kejadian_pajak'];
 c jsonb;r jsonb;rows jsonb;accounts jsonb:='[]';sources jsonb:='[]';advances jsonb:='[]';k text;
 items uuid[];seen uuid[]:='{}';ships uuid[]:='{}';pairs text[]:='{}';versions jsonb:='{}';i uuid;s uuid;v uuid;q numeric;amount numeric;d date;
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&extra)OR octet_length(p::text)>131072 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian tagihan tidak lengkap atau terlalu besar';END IF;
 c:=lajur._isian_penawaran43(p-extra);
 IF c->>'jatuh_tempo'=''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi jatuh tempo tagihan';END IF;
 FOREACH k IN ARRAY ARRAY['mode','gudang','akun_piutang','alasan_penyesuaian','tanggal_pajak','kejadian_pajak']LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom tagihan harus berupa teks sah';END IF;
 END LOOP;
 IF p->>'mode'NOT IN('langsung','dari_pengiriman')OR length(btrim(p->>'akun_piutang'))NOT BETWEEN 1 AND 24
 OR(p->>'akun_piutang')~'[[:cntrl:]]'OR length(p->>'alasan_penyesuaian')>1000
 OR regexp_replace(p->>'alasan_penyesuaian',E'[\n\r\t]','','g')~'[[:cntrl:]]'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa jenis tagihan, akun piutang dan alasan penyesuaian';END IF;
 IF p->>'mode'='langsung'THEN
  PERFORM(p->>'gudang')::uuid;
  IF p->>'tanggal_pajak'<>c->>'tanggal'OR p->>'kejadian_pajak'<>'penyerahan'OR btrim(p->>'alasan_penyesuaian')<>''THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tagihan mandiri ini untuk penyerahan dan kejadian pajak pada tanggal yang sama';END IF;
 ELSE
  IF p->>'gudang'<>''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Gudang mengikuti Pengiriman sumber';END IF;
  IF(p->>'tanggal_pajak'='')IS DISTINCT FROM(p->>'kejadian_pajak'='')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal dan alasan kejadian pajak harus diisi bersama';END IF;
  IF p->>'kejadian_pajak'<>''AND(p->>'kejadian_pajak'<>'perubahan_harga'OR p->>'tanggal_pajak'<>c->>'tanggal'OR btrim(p->>'alasan_penyesuaian')='')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Perubahan kesepakatan harga memerlukan alasan dan tanggal tagihan yang sama';END IF;
 END IF;
 IF p->>'tanggal_pajak'<>''THEN
  IF p->>'tanggal_pajak'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal pajak tidak sah';END IF;
  d:=(p->>'tanggal_pajak')::date;
  IF d NOT BETWEEN DATE'0001-01-01'AND DATE'9999-12-31'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal pajak di luar batas';END IF;
 END IF;
 FOREACH k IN ARRAY ARRAY['akun_pendapatan','sumber','alokasi_dp']LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'array'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Rincian sumber, akun dan DP harus berupa baris';END IF;
  IF jsonb_array_length(p->k)>40 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Rincian tagihan maksimal40 baris';END IF;
 END LOOP;
 SELECT array_agg((value->>'id')::uuid)INTO items FROM jsonb_array_elements(c->'item');
 FOR r IN SELECT value FROM jsonb_array_elements(p->'akun_pendapatan')LOOP
  IF jsonb_typeof(r)IS DISTINCT FROM'object'OR NOT(r?&ARRAY['item','akun'])OR r-ARRAY['item','akun']::text[]<>'{}'
  OR EXISTS(SELECT FROM jsonb_each(r)e WHERE jsonb_typeof(e.value)<>'string')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa pemetaan akun pendapatan';END IF;
  i:=(r->>'item')::uuid;
  IF NOT i=ANY(items)OR i=ANY(seen)OR length(btrim(r->>'akun'))NOT BETWEEN 1 AND 24 OR(r->>'akun')~'[[:cntrl:]]'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi akun pendapatan setiap item tepat sekali';END IF;
  seen:=array_append(seen,i);accounts:=accounts||jsonb_build_array(jsonb_build_object('item',i,'akun',btrim(r->>'akun')));
 END LOOP;
 IF cardinality(seen)<>cardinality(items)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi akun pendapatan setiap item';END IF;
 seen:='{}';
 FOR r IN SELECT value FROM jsonb_array_elements(p->'sumber')LOOP
  IF jsonb_typeof(r)IS DISTINCT FROM'object'OR NOT(r?&ARRAY['item','pengiriman','jumlah'])OR r-ARRAY['item','pengiriman','jumlah']::text[]<>'{}'
  OR EXISTS(SELECT FROM jsonb_each(r)e WHERE jsonb_typeof(e.value)<>'string')OR r->>'jumlah'!~'^[0-9]{1,16}([.][0-9]{1,6})?$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa sumber versi Pengiriman dan jumlah';END IF;
  i:=(r->>'item')::uuid;s:=(r->>'pengiriman')::uuid;q:=(r->>'jumlah')::numeric;
  IF NOT i=ANY(items)OR i=ANY(seen)OR s=ANY(ships)OR q<=0 OR q>1000000000
  OR q IS DISTINCT FROM(SELECT(value->>'jumlah')::numeric FROM jsonb_array_elements(c->'item')WHERE value->>'id'=i::text)THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Setiap item harus memakai versi Pengiriman berbeda dengan jumlah yang sama';END IF;
  seen:=array_append(seen,i);ships:=array_append(ships,s);sources:=sources||jsonb_build_array(jsonb_build_object('item',i,'pengiriman',s,'jumlah',trim_scale(q)::text));
 END LOOP;
 IF(p->>'mode'='langsung'AND cardinality(seen)>0)OR(p->>'mode'='dari_pengiriman'AND cardinality(seen)<>cardinality(items))THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber tidak sesuai jenis tagihan';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(p->'alokasi_dp')LOOP
  IF jsonb_typeof(r)IS DISTINCT FROM'object'OR NOT(r?&ARRAY['sumber','versi','item','jumlah'])OR r-ARRAY['sumber','versi','item','jumlah']::text[]<>'{}'
  OR EXISTS(SELECT FROM jsonb_each(r)e WHERE jsonb_typeof(e.value)<>'string')OR r->>'jumlah'!~'^[0-9]{1,16}([.][0-9]{1,2})?$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa alokasi DP per item';END IF;
  s:=(r->>'sumber')::uuid;v:=(r->>'versi')::uuid;i:=(r->>'item')::uuid;amount:=(r->>'jumlah')::numeric;
  IF NOT i=ANY(items)OR(s::text||'/'||i::text)=ANY(pairs)OR amount<=0 OR amount*100>100000000000000
  OR(versions?s::text AND versions->>s::text<>v::text)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alokasi DP harus berbeda per item dan memakai satu versi sumber yang sama';END IF;
  pairs:=array_append(pairs,s::text||'/'||i::text);versions:=versions||jsonb_build_object(s::text,v);
  advances:=advances||jsonb_build_array(jsonb_build_object('sumber',s,'versi',v,'item',i,'jumlah',trim_scale(amount)::text));
 END LOOP;
 RETURN c||jsonb_build_object('mode',p->>'mode','gudang',CASE WHEN p->>'gudang'=''THEN''ELSE(p->>'gudang')::uuid::text END,
  'akun_piutang',btrim(p->>'akun_piutang'),'akun_pendapatan',accounts,'sumber',sources,'alokasi_dp',advances,
  'alasan_penyesuaian',btrim(replace(replace(p->>'alasan_penyesuaian',E'\r\n',E'\n'),E'\r',E'\n'),E' \n\t'),
  'tanggal_pajak',p->>'tanggal_pajak','kejadian_pajak',p->>'kejadian_pajak');
END $$;
REVOKE ALL ON FUNCTION lajur._isian_tagihan48(jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Internal signed lines use one grouping rule, dropping actual zero nets only.
CREATE FUNCTION lajur._baris_tagihan48(t uuid,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE lines jsonb;wanted integer;actual integer;BEGIN
 WITH grouped AS(SELECT value->>'akun'akun,sum((value->>'nilai')::numeric)nilai FROM jsonb_array_elements(p)GROUP BY value->>'akun'HAVING sum((value->>'nilai')::numeric)<>0)
 SELECT count(*),count(r.kode),coalesce(jsonb_agg(jsonb_build_object('akun',g.akun,'nama',r.nama,'debit',greatest(g.nilai,0),'kredit',greatest(-g.nilai,0))ORDER BY g.akun),'[]')
 INTO wanted,actual,lines FROM grouped g LEFT JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(t,g.akun);
 IF wanted<>actual THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Akun kaki jurnal tagihan tidak lengkap';END IF;
 -- Preview enforces the same canonical 50-account limit as posting_draf.
 PERFORM lajur._baris_penjualan47(lines);
 RETURN lines;
END $$;
REVOKE ALL ON FUNCTION lajur._baris_tagihan48(uuid,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Quantities/rights already billed by effective invoice versions. Excluding an
-- event restores the prior version solely for the deferred proof of that event.
CREATE FUNCTION lajur._tertagih_sumber48(t uuid,p_sumber uuid,p_kecuali uuid DEFAULT NULL,p_event_before bigint DEFAULT NULL,p_abaikan_akar uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('jumlah',coalesce(sum(i.jumlah),0)::text,'neto_minor',coalesce(sum(i.neto_sumber_minor::numeric),0),
  'ppn_minor',coalesce(sum((i.snapshot->>'sumber_ppn_minor')::numeric),0))
 FROM lajur.item_tagihan_barang47 i JOIN lajur.peristiwa_penjualan47 v ON(v.perusahaan_id,v.id)=(i.perusahaan_id,i.peristiwa_id)
 WHERE(i.perusahaan_id,i.sumber_penyerahan_id)=(t,p_sumber)AND v.id IS DISTINCT FROM p_kecuali AND v.aksi NOT IN('hapus','balik')
 AND(p_event_before IS NULL OR v.ordinal<p_event_before)AND(p_abaikan_akar IS NULL OR v.akar_id<>p_abaikan_akar)
 AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(v.perusahaan_id,v.akar_id)AND n.revisi>v.revisi AND n.id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR n.ordinal<p_event_before))
$$;
REVOKE ALL ON FUNCTION lajur._tertagih_sumber48(uuid,uuid,uuid,bigint,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Shared immutable identity body for lazy registration and delivery tax coverage.
CREATE FUNCTION lajur._identitas_pengiriman48(t uuid,p_id uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE sj lajur.versi_pengiriman46%ROWTYPE;BEGIN
 SELECT * INTO STRICT sj FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(t,p_id);
 RETURN jsonb_build_object('pengiriman',sj.id,'akar',sj.akar_id,'pesanan',sj.pesanan_id,'sumber_pesanan',sj.sumber_id,'item_pesanan',sj.item_id,
  'tanggal',sj.tanggal,'jumlah',sj.jumlah::text,'jumlah_dasar',sj.jumlah_dasar::text,'nilai',sj.nilai,'hpp',sj.hpp,'snapshot',sj.snapshot);
END $$;
REVOKE ALL ON FUNCTION lajur._identitas_pengiriman48(uuid,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_tagihan48(t uuid,p_akar uuid,p_revisi integer,p_raw jsonb,p_kecuali uuid DEFAULT NULL,p_cost_before bigint DEFAULT NULL,p_stock_before bigint DEFAULT NULL,p_event_before bigint DEFAULT NULL,p_abaikan_akar uuid DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE isi jsonb;comm jsonb;r jsonb;calc jsonb;meta jsonb;master jsonb;raw_source jsonb;source_tax jsonb;source_snap jsonb;source_link jsonb;
 sj lajur.versi_pengiriman46%ROWTYPE;order_row lajur.versi_pemesanan44%ROWTYPE;policy lajur.kebijakan_biaya_stok%ROWTYPE;
 period_rows jsonb;customer jsonb;warehouse jsonb;state jsonb;used jsonb;bs jsonb;items jsonb:='[]';moves jsonb:='[]';billing jsonb:='[]';adjust jsonb:='[]';physical jsonb:='[]';
 src uuid;order_id uuid;warehouse_id uuid;account text;qb numeric;take numeric;remaining_q numeric;remaining_n numeric;remaining_v numeric;source_n numeric;source_v numeric;
 net numeric;vat numeric;gross numeric;cost numeric;gross_input numeric;discount numeric;prior_qty numeric;prior_cost numeric;pool_qty numeric;pool_cost numeric;
 total_n numeric:=0;total_v numeric:=0;total_hpp numeric:=0;delta_n numeric;delta_v numeric;changed boolean;tax record;master_key bigint;row_no integer:=0;
BEGIN
 IF p_akar IS NULL OR p_revisi IS DISTINCT FROM 0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Gunakan tindakan Tambah Tagihan; koreksi mempunyai alur tersendiri';END IF;
 IF EXISTS(SELECT FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id)=(t,p_akar))AND p_kecuali IS NULL AND p_abaikan_akar IS DISTINCT FROM p_akar THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas tagihan sudah dipakai';END IF;
 isi:=lajur._isian_tagihan48(p_raw);
 IF NOT lajur.akun_faktur_jasa(t,isi->>'akun_piutang','piutang')OR EXISTS(SELECT FROM lajur.profil_persediaan WHERE perusahaan_id=t AND akun_persediaan=isi->>'akun_piutang')
 OR EXISTS(SELECT FROM lajur.peristiwa_stok WHERE perusahaan_id=t AND akun_persediaan=isi->>'akun_piutang')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun kontrol piutang aktif yang terpisah dari persediaan';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO period_rows FROM lajur.periode
 WHERE perusahaan_id=t AND(isi->>'tanggal')::date BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(period_rows,'[]'))<>1 OR(period_rows->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal tagihan harus berada dalam tepat satu periode terbuka';END IF;
 IF isi->>'mode'='langsung'THEN
  SELECT * INTO policy FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;
  IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Aktifkan metode biaya persediaan sebelum penjualan barang';END IF;
  PERFORM lajur._batas_biaya29(t,(isi->>'tanggal')::date,NULL,'tagihan47',p_stock_before);
  SELECT jsonb_build_object('id',id,'kode',kode,'nama',nama,'revisi',revisi,'lokasi_fisik',lokasi_fisik)INTO warehouse FROM lajur.gudang
   WHERE(perusahaan_id,id)=(t,(isi->>'gudang')::uuid)AND aktif;
  IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih gudang aktif perusahaan ini';END IF;
  comm:=lajur._snapshot_penawaran43(t,isi-ARRAY['mode','gudang','akun_piutang','akun_pendapatan','sumber','alokasi_dp','alasan_penyesuaian','tanggal_pajak','kejadian_pajak']::text[],'{}');
  customer:=comm->'pelanggan';state:=lajur._state_biaya29(t,p_cost_before);
 END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(isi->'item')LOOP
  row_no:=row_no+1;source_n:=0;source_v:=0;delta_n:=0;delta_v:=0;cost:=0;src:=NULL;source_snap:=NULL;source_tax:=NULL;changed:=false;
  SELECT value->>'akun'INTO STRICT account FROM jsonb_array_elements(isi->'akun_pendapatan')WHERE value->>'item'=r->>'id';
  IF NOT lajur.akun_faktur_jasa(t,account,'pendapatan')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun pendapatan aktif setiap item';END IF;
  IF isi->>'mode'='langsung'THEN
   SELECT value INTO STRICT calc FROM jsonb_array_elements(comm->'item')WHERE value->>'id'=r->>'id';
   meta:=lajur.snapshot_barang_stok26(t,(r->>'produk')::uuid,r->>'satuan');master:=calc->'master';
   IF(master->>'rasio_satuan',master->>'rasio_dasar',master->>'dasar')IS DISTINCT FROM(meta->>'rasio_satuan',meta->>'rasio_dasar',meta->>'dasar')THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Makna satuan produk berubah; pilih ulang produk';END IF;
   warehouse_id:=(isi->>'gudang')::uuid;take:=(r->>'jumlah')::numeric;
   qb:=lajur.konversi_jumlah_stok26(take,(meta->>'rasio_satuan')::numeric,(meta->>'rasio_dasar')::numeric);
   bs:=lajur._saldo_transfer25(t,warehouse_id,(r->>'produk')::uuid,NULL,p_stock_before);
   IF(bs->>'terakhir')::date>(isi->>'tanggal')::date THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal penjualan mendahului aktivitas stok terakhir';END IF;
   SELECT coalesce(sum((value->>'jumlah_dasar')::numeric),0),coalesce(sum((value->>'hpp_minor')::numeric),0)INTO prior_qty,prior_cost FROM jsonb_array_elements(items)
    WHERE(value->>'gudang_id',value->>'produk')=(warehouse_id::text,r->>'produk');
   SELECT coalesce(sum((value->>'jumlah')::numeric),0),coalesce(sum((value->>'nilai')::numeric),0)INTO pool_qty,pool_cost FROM jsonb_array_elements(state)
    WHERE(value->>'gudang',value->>'produk')=(warehouse_id::text,r->>'produk');
   IF(pool_qty+prior_qty,pool_cost+prior_cost)IS DISTINCT FROM((bs->>'jumlah')::numeric,(bs->>'nilai')::numeric)THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Dasar HPP tidak cocok dengan ledger stok';END IF;
   IF qb>pool_qty THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Stok gudang tidak cukup untuk jumlah tagihan';END IF;
   used:=lajur._pakai_biaya29(state,warehouse_id,(r->>'produk')::uuid,qb,policy.metode);state:=used->'sisa';cost:=(used->>'nilai')::numeric;
   net:=(calc->>'neto_minor')::numeric;vat:=(calc->>'ppn_minor')::numeric;source_tax:=calc->'pajak';
   moves:=moves||jsonb_build_array(jsonb_build_object('aksi','pakai','gudang',warehouse_id,'produk',r->>'produk','jumlah',trim_scale(qb)::text));
   physical:=physical||jsonb_build_array(jsonb_build_object('akun',isi->>'akun_piutang','nilai',net+vat),jsonb_build_object('akun',account,'nilai',-net),
    jsonb_build_object('akun',meta->>'akun_hpp','nilai',cost),jsonb_build_object('akun',meta->>'akun_persediaan','nilai',-cost));
   IF vat>0 THEN physical:=physical||jsonb_build_array(jsonb_build_object('akun',source_tax->>'akun_katalog','nilai',-vat));END IF;
   calc:=calc||jsonb_build_object('sumber_biaya',used->'alokasi','stok_sebelum',jsonb_build_object('jumlah',pool_qty::text,'nilai',pool_cost),
    'stok_sesudah',jsonb_build_object('jumlah',(pool_qty-qb)::text,'nilai',pool_cost-cost));
  ELSE
   SELECT value INTO STRICT source_link FROM jsonb_array_elements(isi->'sumber')WHERE value->>'item'=r->>'id';
   SELECT * INTO sj FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(t,(source_link->>'pengiriman')::uuid);
   IF NOT FOUND OR sj.aksi='hapus'OR EXISTS(SELECT FROM lajur.versi_pengiriman46 n WHERE(n.perusahaan_id,n.akar_id)=(t,sj.akar_id)AND n.revisi>sj.revisi)THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi Pengiriman berubah atau dihapus; pilih sumber aktif';END IF;
   IF(isi->>'tanggal')::date<sj.tanggal THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal tagihan tidak boleh sebelum penyerahan sumber';END IF;
   SELECT * INTO STRICT order_row FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,id)=(t,sj.sumber_id);
   IF order_id IS NOT NULL AND order_id<>sj.pesanan_id THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Satu tagihan bersumber memakai Pengiriman dari satu pesanan yang sama';END IF;
   order_id:=sj.pesanan_id;customer:=order_row.snapshot->'pelanggan';
   IF isi->>'pelanggan'<>order_row.snapshot->'isian'->>'pelanggan'OR isi->'harga_termasuk_pajak'IS DISTINCT FROM order_row.snapshot->'isian'->'harga_termasuk_pajak'THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pelanggan dan cara harga mengikuti Pengiriman sumber';END IF;
   SELECT value INTO STRICT raw_source FROM jsonb_array_elements(order_row.snapshot->'isian'->'item')WHERE value->>'id'=sj.item_id::text;
   master:=sj.snapshot->'item'->'master_pesanan';meta:=sj.snapshot->'item';warehouse_id:=sj.gudang_id;warehouse:=sj.snapshot->'gudang';
   IF(r->>'produk',r->>'produk_revisi',r->>'satuan')IS DISTINCT FROM(raw_source->>'produk',raw_source->>'produk_revisi',raw_source->>'satuan')THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Produk, versi dan satuan mengikuti snapshot Pengiriman; tidak dipilih ulang';END IF;
   IF account<>sj.akun_pendapatan THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun pendapatan tagihan bersumber mengikuti Pengiriman';END IF;
   src:=md5('lajur/penyerahan47/'||t::text||'/'||sj.id::text)::uuid;
   source_snap:=lajur._identitas_pengiriman48(t,sj.id);
   bs:=lajur._tertagih_sumber48(t,src,p_kecuali,p_event_before,p_abaikan_akar);take:=(r->>'jumlah')::numeric;remaining_q:=sj.jumlah-(bs->>'jumlah')::numeric;
   remaining_n:=coalesce((sj.snapshot->'pajak47'->>'neto_minor')::numeric,sj.nilai::numeric)-(bs->>'neto_minor')::numeric;
   remaining_v:=coalesce((sj.snapshot->'pajak47'->>'ppn_minor')::numeric,0)-(bs->>'ppn_minor')::numeric;
   IF remaining_q<=0 OR take>remaining_q OR remaining_n<0 OR remaining_v<0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah melebihi sisa Pengiriman yang belum ditagih';END IF;
   source_n:=lajur._alokasi_biaya29(remaining_q,remaining_n,take);source_v:=lajur._alokasi_biaya29(remaining_q,remaining_v,take);
   qb:=lajur.konversi_jumlah_stok26(take,sj.rasio_satuan,sj.rasio_dasar);
   source_tax:=sj.snapshot->'pajak47'->'pajak';net:=source_n;vat:=source_v;
   changed:=(r->>'harga',r->>'diskon_jenis',r->>'diskon',r->>'versi_ppn')IS DISTINCT FROM(raw_source->>'harga',raw_source->>'diskon_jenis',raw_source->>'diskon',coalesce(source_tax->>'versi_id',''));
   IF changed THEN
    IF source_tax IS NOT NULL AND source_tax<>'null'::jsonb AND EXISTS(SELECT FROM lajur.cakupan_pajak_penyerahan47 c
     WHERE(c.perusahaan_id,c.pengiriman46_versi_id)=(t,sj.id))THEN
     RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Perubahan kesepakatan harga Pengiriman berpajak yang memakai DP memerlukan koreksi fiskal terpisah; PPN DP asal tidak dihitung ulang';END IF;
    IF isi->>'alasan_penyesuaian'=''OR isi->>'kejadian_pajak'<>'perubahan_harga'OR isi->>'tanggal_pajak'<>isi->>'tanggal'THEN
     RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Perubahan harga sumber memerlukan alasan dan tanggal kesepakatan baru; salah catat sumber dikoreksi dari sumbernya';END IF;
    IF r->>'versi_ppn'IS DISTINCT FROM coalesce(source_tax->>'versi_id','')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Perubahan perlakuan atau versi PPN lintas kejadian belum didukung';END IF;
    gross_input:=round(take*(r->>'harga')::numeric*100);
    discount:=CASE WHEN r->>'diskon_jenis'='persen'THEN round(gross_input*(r->>'diskon')::numeric/100)ELSE round((r->>'diskon')::numeric*100)END;
    IF discount>gross_input OR gross_input>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Diskon melebihi nilai baris atau harga terlalu besar';END IF;
    SELECT * INTO tax FROM lajur.hitung_ppn_faktur_jasa(t,(isi->>'tanggal')::date,gross_input-discount,
     CASE WHEN r->>'versi_ppn'=''THEN'tanpa'WHEN(isi->>'harga_termasuk_pajak')::boolean THEN'termasuk'ELSE'belum_termasuk'END,r->>'versi_ppn');
    net:=tax.neto;vat:=tax.pajak;source_tax:=tax.snapshot;delta_n:=net-source_n;delta_v:=vat-source_v;
    adjust:=adjust||jsonb_build_array(jsonb_build_object('akun',sj.akun_belum_tagih,'nilai',delta_n+delta_v),jsonb_build_object('akun',sj.akun_pendapatan,'nilai',-delta_n));
    IF delta_v<>0 THEN adjust:=adjust||jsonb_build_array(jsonb_build_object('akun',source_tax->>'akun_katalog','nilai',-delta_v));END IF;
   END IF;
   billing:=billing||jsonb_build_array(jsonb_build_object('akun',isi->>'akun_piutang','nilai',net+vat),jsonb_build_object('akun',sj.akun_belum_tagih,'nilai',-net-vat));
   calc:=jsonb_build_object('master',master,'pajak',source_tax,'sumber_biaya','[]'::jsonb,'sumber_jumlah_sebelum',remaining_q::text,'sumber_neto_sebelum',remaining_n,
    'sumber_ppn_sebelum',remaining_v,'sumber_jumlah_sesudah',(remaining_q-take)::text,'sumber_neto_sesudah',remaining_n-source_n,'sumber_ppn_sesudah',remaining_v-source_v,
    'sumber_hpp_minor',sj.hpp,'sumber_teralokasi_minor',source_n+source_v,'pajak_sumber',sj.snapshot->'pajak47'->'pajak');
  END IF;
  IF source_tax IS NOT NULL AND source_tax<>'null'::jsonb THEN
   -- A partial invoice retains the original tax event/rate but its own exact
   -- rational DPP, not the whole shipment's DPP. Fiscal export is a separate scope.
   source_tax:=source_tax||jsonb_build_object('dpp_minor_pembilang',net*(source_tax->>'pembilang')::numeric,
    'tanggal_pajak',CASE WHEN changed THEN isi->>'tanggal_pajak'WHEN isi->>'mode'='langsung'THEN isi->>'tanggal_pajak'ELSE sj.snapshot->'pajak47'->>'tanggal_pajak'END);
  END IF;
  IF net<1 OR net+vat>100000000000000 OR cost+net+vat>100000000000000 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai neto baris setelah pembulatan minimal satu sen dan dalam batas jurnal';END IF;
  total_n:=total_n+net;total_v:=total_v+vat;total_hpp:=total_hpp+cost;
  items:=items||jsonb_build_array(meta||calc||jsonb_build_object('id',r->>'id','urutan',row_no,'produk',r->>'produk','gudang_id',warehouse_id,'gudang',warehouse,'satuan',r->>'satuan',
   'rasio_satuan',meta->>'rasio_satuan','rasio_dasar',meta->>'rasio_dasar','jumlah',r->>'jumlah','jumlah_dasar',trim_scale(qb)::text,'harga',r->>'harga',
   'diskon_jenis',r->>'diskon_jenis','diskon',r->>'diskon','sumber_penyerahan_id',src,'sumber_penyerahan',source_snap,'sumber_ppn_minor',source_v,
   'neto_sumber_minor',source_n,'penyesuaian_neto_minor',delta_n,'neto_minor',net,'ppn_minor',vat,'total_minor',net+vat,'hpp_minor',cost,
   'akun_pendapatan',account,'akun_belum_tagih',CASE WHEN isi->>'mode'='dari_pengiriman'THEN sj.akun_belum_tagih END,'pajak',source_tax,
   'tanggal_pajak',coalesce(source_tax->>'tanggal_pajak',CASE WHEN isi->>'mode'='dari_pengiriman'THEN sj.snapshot->'pajak47'->>'tanggal_pajak'ELSE isi->>'tanggal_pajak'END)));
 END LOOP;
 IF total_n+total_v+total_hpp>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Gabungan tagihan dan HPP melebihi batas jurnal';END IF;
 RETURN lajur._dp_pratinjau_tagihan49(t,isi,jsonb_build_object('versi_kontrak',48,'id',p_akar,'perusahaan',t,'isian',isi,'pelanggan',customer,'gudang',CASE WHEN isi->>'mode'='langsung'THEN warehouse END,
  'gudang_sumber',(SELECT jsonb_agg(DISTINCT value->'gudang')FROM jsonb_array_elements(items)),'pesanan_id',order_id,
  'tanggal',isi->>'tanggal','jatuh_tempo',isi->>'jatuh_tempo','periode',period_rows,'item',items,'neto_minor',total_n,'ppn_minor',total_v,'total_minor',total_n+total_v,'total_hpp_minor',total_hpp,
  'metode',policy.metode,'kebijakan',policy.id,'algoritme','remaining-halfup-lastcarry-v1','gerakan_biaya',moves,
  'expected_jurnal',jsonb_build_object('harga',lajur._baris_tagihan48(t,adjust),'catat',lajur._baris_tagihan48(t,CASE WHEN isi->>'mode'='langsung'THEN physical ELSE billing END))),p_event_before);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_tagihan48(uuid,uuid,integer,jsonb,uuid,bigint,bigint,bigint,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_tagihan47(p_akar uuid,p_revisi integer,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;s jsonb;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();
 s:=lajur._snapshot_tagihan48(t,p_akar,p_revisi,p_raw);
 RETURN jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'));
END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_tagihan47(uuid,integer,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Installed as fail-closed until49 supplies the transaction-local composer.
CREATE FUNCTION lajur._dp_tagihan48(t uuid,p_event uuid,p_parent uuid,p_raw jsonb,p_snap jsonb)RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$BEGIN
 IF jsonb_array_length(p_raw->'alokasi_dp')<>0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Perhitungan DP tagihan belum siap; tidak ada perubahan disimpan';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._dp_tagihan48(uuid,uuid,uuid,jsonb,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- One typed detail writer reused by create, correction and tombstone events.
-- It does not issue identities, post journals or decide business eligibility.
CREATE FUNCTION lajur._tulis_detail_tagihan48(t uuid,event_id uuid,snap jsonb)RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE isi jsonb:=snap->'isian';r jsonb;sid uuid;source_info jsonb;BEGIN
 INSERT INTO lajur.tagihan_barang47(perusahaan_id,peristiwa_id,mode,pelanggan_id,pesanan_id,jatuh_tempo,akun_piutang,neto_minor,ppn_minor,total_minor,harga_termasuk_pajak,referensi)
 VALUES(t,event_id,isi->>'mode',(isi->>'pelanggan')::uuid,(snap->>'pesanan_id')::uuid,(isi->>'jatuh_tempo')::date,isi->>'akun_piutang',(snap->>'neto_minor')::bigint,(snap->>'ppn_minor')::bigint,(snap->>'total_minor')::bigint,(isi->>'harga_termasuk_pajak')::boolean,isi->>'referensi');
 FOR r IN SELECT value FROM jsonb_array_elements(snap->'item')LOOP
  sid:=(r->>'sumber_penyerahan_id')::uuid;
  IF sid IS NOT NULL THEN
   source_info:=r->'sumber_penyerahan';
   INSERT INTO lajur.sumber_penyerahan47(perusahaan_id,id,produk_id,gudang_id,legacy_pengiriman46_id,snapshot)
   VALUES(t,sid,(r->>'produk')::uuid,(r->>'gudang_id')::uuid,(source_info->>'pengiriman')::uuid,source_info)ON CONFLICT(perusahaan_id,legacy_pengiriman46_id)DO NOTHING;
   IF NOT EXISTS(SELECT FROM lajur.sumber_penyerahan47 x WHERE(x.perusahaan_id,x.id,x.legacy_pengiriman46_id,x.produk_id,x.gudang_id,x.snapshot)
     =(t,sid,(source_info->>'pengiriman')::uuid,(r->>'produk')::uuid,(r->>'gudang_id')::uuid,source_info))THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas sumber penyerahan tidak sesuai fakta asal';END IF;
  END IF;
  INSERT INTO lajur.item_tagihan_barang47(perusahaan_id,peristiwa_id,id,urutan,produk_id,gudang_id,satuan,rasio_satuan,rasio_dasar,jumlah,jumlah_dasar,harga,diskon_jenis,diskon,
   sumber_penyerahan_id,neto_sumber_minor,penyesuaian_neto_minor,neto_minor,dpp_minor,ppn_minor,total_minor,hpp_minor,akun_pendapatan,akun_persediaan,akun_hpp,akun_belum_tagih,akun_ppn,pajak_id,versi_pajak_id,perlakuan_pajak,tanggal_pajak,snapshot)
  VALUES(t,event_id,(r->>'id')::uuid,(r->>'urutan')::integer,(r->>'produk')::uuid,(r->>'gudang_id')::uuid,r->>'satuan',(r->>'rasio_satuan')::numeric,(r->>'rasio_dasar')::numeric,
   (r->>'jumlah')::numeric,(r->>'jumlah_dasar')::numeric,(r->>'harga')::numeric,r->>'diskon_jenis',(r->>'diskon')::numeric,sid,(r->>'neto_sumber_minor')::bigint,(r->>'penyesuaian_neto_minor')::bigint,
   (r->>'neto_minor')::bigint,CASE WHEN r->'pajak'IS NULL OR r->'pajak'='null'::jsonb THEN(r->>'neto_minor')::bigint ELSE round((r->'pajak'->>'dpp_minor_pembilang')::numeric/(r->'pajak'->>'dpp_minor_penyebut')::numeric)::bigint END,
   (r->>'ppn_minor')::bigint,(r->>'total_minor')::bigint,(r->>'hpp_minor')::bigint,r->>'akun_pendapatan',r->>'akun_persediaan',r->>'akun_hpp',r->>'akun_belum_tagih',r->'pajak'->>'akun_katalog',
   (r->'pajak'->>'pajak_id')::uuid,(r->'pajak'->>'versi_id')::uuid,coalesce(r->'pajak'->>'perlakuan','tanpa_pajak'),(r->>'tanggal_pajak')::date,r);
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur._tulis_detail_tagihan48(uuid,uuid,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.simpan_tagihan47(p_akar uuid,p_revisi integer,p_key uuid,p_raw jsonb,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;isi jsonb;body jsonb;snap jsonb;known lajur.peristiwa_penjualan47%ROWTYPE;event_id uuid:=gen_random_uuid();keys jsonb;
 orders uuid[];dp_roots uuid[];mk bigint;r jsonb;source_info jsonb;num record;sid uuid;discard uuid;
BEGIN
 PERFORM lajur.awal_manufaktur28();SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 PERFORM pg_advisory_xact_lock_shared(7146094,hashtext(t::text));
 IF p_key IS NULL OR p_akar IS NULL OR p_key=p_akar OR p_revisi IS DISTINCT FROM 0 OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, versi atau ringkasan tagihan tidak sah';END IF;
 isi:=lajur._isian_tagihan48(p_raw);body:=jsonb_build_object('akar',p_akar,'basis_revisi',p_revisi,'aksi','buat','isian',isi,'fingerprint',p_fp);
 SELECT array_agg(DISTINCT o.id ORDER BY o.id)INTO orders FROM(
  SELECT sj.pesanan_id id FROM jsonb_array_elements(isi->'sumber')s JOIN lajur.versi_pengiriman46 sj
   ON(sj.perusahaan_id,sj.id)=(t,(s->>'pengiriman')::uuid)
  UNION SELECT(lajur._dana_penjualan49(t,(d->>'sumber')::uuid,(d->>'versi')::uuid)->>'pesanan_id')::uuid
   FROM jsonb_array_elements(isi->'alokasi_dp')d)o;
 PERFORM lajur._kunci_pesanan47(t,coalesce(orders,'{}'));
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'tagihan',body,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan tagihan dipakai untuk tindakan atau isian lain';END IF;RETURN known.id;
 END IF;
 dp_roots:=lajur._kunci_dp_tagihan49(t,p_key,isi);
 keys:=lajur._kunci_operasi_penjualan47(t,p_key,ARRAY['harga','catat']);
 PERFORM lajur._kunci_akar_penjualan47(t,ARRAY[p_akar]||coalesce(dp_roots,'{}'::uuid[]));
 -- Replay is checked again after waiting for all namespace locks.
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'tagihan',body,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan tagihan sudah dipakai';END IF;RETURN known.id;
 END IF;
 -- Nonce locks precede replay; namespace validation follows replay so an exact
 -- concurrent retry can return its committed receipt rather than a collision.
 PERFORM lajur._validasi_kunci_penjualan47(t,keys);
 PERFORM lajur._validasi_dp_tagihan49(t,p_key,isi);
 IF EXISTS(SELECT FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id)=(t,p_akar))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas tagihan sudah dipakai';END IF;
 PERFORM lajur.kunci_dokumen_stok26(t,ARRAY[event_id],ARRAY[]::uuid[]);
 FOR mk IN SELECT DISTINCT k FROM(
  SELECT hashtextextended(t::text||(value->>'produk')::uuid::text,5)k FROM jsonb_array_elements(isi->'item')
  UNION ALL SELECT hashtextextended(t::text||nullif(isi->>'gudang','')::uuid::text,22)WHERE isi->>'mode'='langsung')x ORDER BY k LOOP
  PERFORM pg_advisory_xact_lock(mk);
 END LOOP;
 IF isi->>'mode'='langsung'THEN
  PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,(isi->>'gudang')::uuid)FOR UPDATE;
  PERFORM 1 FROM lajur.produk WHERE perusahaan_id=t AND id IN(SELECT(value->>'produk')::uuid FROM jsonb_array_elements(isi->'item'))ORDER BY id FOR UPDATE;
  PERFORM 1 FROM lajur.profil_persediaan WHERE perusahaan_id=t AND produk_id IN(SELECT(value->>'produk')::uuid FROM jsonb_array_elements(isi->'item'))ORDER BY produk_id FOR UPDATE;
  FOR r IN SELECT DISTINCT jsonb_build_object('produk',value->>'produk')FROM jsonb_array_elements(isi->'item')ORDER BY 1 LOOP
   PERFORM pg_advisory_xact_lock(7146092,hashtext(t::text||'/'||(isi->>'gudang')||'/'||(r->>'produk')));
  END LOOP;
 END IF;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(isi->>'pelanggan')::uuid)FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t AND(isi->>'tanggal')::date BETWEEN awal AND akhir ORDER BY id FOR SHARE;
 -- Tax13 locks its catalogue. Every account involved is share-locked before
 -- the final snapshot so a concurrent deactivation cannot invalidate posting.
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND(kode=isi->>'akun_piutang'OR kode IN(SELECT value->>'akun'FROM jsonb_array_elements(isi->'akun_pendapatan'))
  OR kode IN(SELECT akun_persediaan FROM lajur.profil_persediaan WHERE perusahaan_id=t AND produk_id IN(SELECT(value->>'produk')::uuid FROM jsonb_array_elements(isi->'item')))
  OR kode IN(SELECT akun_hpp FROM lajur.profil_persediaan WHERE perusahaan_id=t AND produk_id IN(SELECT(value->>'produk')::uuid FROM jsonb_array_elements(isi->'item')))
  OR kode IN(SELECT sj.akun_belum_tagih FROM lajur.versi_pengiriman46 sj WHERE sj.perusahaan_id=t AND sj.id IN(SELECT(value->>'pengiriman')::uuid FROM jsonb_array_elements(isi->'sumber'))))ORDER BY kode FOR SHARE;
 snap:=lajur._snapshot_tagihan48(t,p_akar,p_revisi,isi);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber, stok, pajak atau dampak berubah; isian tetap, hitung kembali';END IF;
 SELECT * INTO STRICT num FROM lajur._nomor_penjualan47(t,'tagihan',(isi->>'tanggal')::date);
 INSERT INTO lajur.akar_penjualan47(perusahaan_id,id,jenis,tahun,urutan,nomor)VALUES(t,p_akar,'tagihan',num.tahun,num.urutan,num.nomor);
 INSERT INTO lajur.peristiwa_penjualan47(perusahaan_id,id,akar_id,jenis,revisi,basis_revisi,asal_id,aksi,tanggal,pengguna_id,prinsipal,prinsipal_oid,permintaan_id,payload,fingerprint,snapshot)
 VALUES(t,event_id,p_akar,'tagihan',1,0,NULL,'buat',(isi->>'tanggal')::date,a,session_user,role_id,p_key,body,p_fp,snap);
 PERFORM lajur._tulis_detail_tagihan48(t,event_id,snap);
 INSERT INTO lajur.sasaran_piutang47(perusahaan_id,id,pelanggan_id,tagihan_akar_id,snapshot)
 VALUES(t,md5('lajur/piutang47/'||t::text||'/'||p_akar::text)::uuid,(isi->>'pelanggan')::uuid,p_akar,jsonb_build_object('tagihan',p_akar));
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'harga',(isi->>'tanggal')::date,snap->'expected_jurnal'->'harga',(keys->>'harga')::uuid);
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'catat',(isi->>'tanggal')::date,snap->'expected_jurnal'->'catat',(keys->>'catat')::uuid);
 IF isi->>'mode'='langsung'THEN PERFORM lajur._catat_tagihan_fisik47(t,event_id);END IF;
 PERFORM lajur._reservasi_penjualan47(t,event_id,keys);
 PERFORM lajur._dp_tagihan48(t,event_id,p_key,isi,snap);
 RETURN event_id;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_tagihan47(uuid,integer,uuid,jsonb,text)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
