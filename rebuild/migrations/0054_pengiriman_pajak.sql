-- Actual handover VAT and explicit advance coverage. The existing46 stock,
-- costing, reversal and canonical posting engines remain the only writers.
-- New records capture a relevant-order47 ledger frontier independently of JSON;
-- legacy records remain immutable and acquire no invented advance coverage.
ALTER TABLE lajur.versi_pengiriman46 ADD COLUMN dp_event_before54 bigint CHECK(dp_event_before54>=0);

CREATE FUNCTION lajur._frontier_pesanan54(t uuid,p_order uuid)RETURNS bigint
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT coalesce(max(e.ordinal),0)+1 FROM lajur.peristiwa_penjualan47 e WHERE e.perusahaan_id=t AND(
  EXISTS(SELECT FROM lajur.penerimaan_penjualan47 r WHERE(r.perusahaan_id,r.peristiwa_id,r.pesanan_id)=(t,e.id,p_order))
  OR EXISTS(SELECT FROM lajur.penerimaan_penjualan47 r JOIN lajur.sasaran_piutang47 s ON(s.perusahaan_id,s.id)=(r.perusahaan_id,r.sasaran_piutang_id)
    JOIN lajur.tagihan_barang47 h ON(h.perusahaan_id,h.pesanan_id)=(t,p_order)
    JOIN lajur.peristiwa_penjualan47 v ON(v.perusahaan_id,v.id,v.akar_id)=(h.perusahaan_id,h.peristiwa_id,s.tagihan_akar_id)
    WHERE(r.perusahaan_id,r.peristiwa_id)=(t,e.id))
  OR EXISTS(SELECT FROM lajur.tagihan_barang47 h WHERE(h.perusahaan_id,h.peristiwa_id,h.pesanan_id)=(t,e.id,p_order))
  OR EXISTS(SELECT FROM lajur.alokasi_dp_penjualan47 d JOIN lajur.sumber_dana47 f ON(f.perusahaan_id,f.id)=(d.perusahaan_id,d.sumber_dana_id)
    WHERE(d.perusahaan_id,d.peristiwa_id,f.pesanan_id)=(t,e.id,p_order))
  OR EXISTS(SELECT FROM lajur.retur_penjualan47 r JOIN lajur.sasaran_piutang47 s ON(s.perusahaan_id,s.id)=(r.perusahaan_id,r.sasaran_piutang_id)
    JOIN lajur.tagihan_barang47 h ON(h.perusahaan_id,h.pesanan_id)=(t,p_order)
    JOIN lajur.peristiwa_penjualan47 v ON(v.perusahaan_id,v.id,v.akar_id)=(h.perusahaan_id,h.peristiwa_id,s.tagihan_akar_id)
    WHERE(r.perusahaan_id,r.peristiwa_id)=(t,e.id))
  OR EXISTS(SELECT FROM lajur.refund_penjualan47 r LEFT JOIN lajur.sumber_dana47 f ON(f.perusahaan_id,f.id)=(r.perusahaan_id,r.sumber_dana_id)
    LEFT JOIN lajur.retur_penjualan47 o ON(o.perusahaan_id,o.peristiwa_id)=(r.perusahaan_id,r.retur_peristiwa_id)
    LEFT JOIN lajur.sasaran_piutang47 s ON(s.perusahaan_id,s.id)=(o.perusahaan_id,o.sasaran_piutang_id)
    WHERE(r.perusahaan_id,r.peristiwa_id)=(t,e.id)AND(f.pesanan_id=p_order OR EXISTS(
     SELECT FROM lajur.tagihan_barang47 h JOIN lajur.peristiwa_penjualan47 v ON(v.perusahaan_id,v.id)=(h.perusahaan_id,h.peristiwa_id)
     WHERE(h.perusahaan_id,h.pesanan_id,v.akar_id)=(t,p_order,s.tagihan_akar_id)))))
$$;
CREATE FUNCTION lajur._batas_dp_pengiriman54(t uuid,p_order uuid,p_versi uuid DEFAULT NULL)RETURNS bigint
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE n bigint;BEGIN
 IF p_versi IS NULL THEN RETURN lajur._frontier_pesanan54(t,p_order);END IF;
 SELECT coalesce(dp_event_before54,0)INTO n FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id,pesanan_id)=(t,p_versi,p_order);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Batas sumber Pengiriman tidak tersedia';END IF;
 RETURN n;
END $$;

-- Monetary fulfilment uses the contractual INPUT: net when prices exclude VAT,
-- gross when included. Actual VAT roundings must not consume another quantity's
-- input allowance. Deleted versions contribute zero, not their former input.
CREATE FUNCTION lajur._input_terkirim54(t uuid,p_order uuid,p_item uuid,p_kecuali uuid DEFAULT NULL,p_before bigint DEFAULT NULL)RETURNS numeric
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT coalesce(sum(CASE WHEN v.aksi='hapus'THEN 0 ELSE coalesce((v.snapshot->'pajak47'->>'input_minor')::numeric,v.nilai::numeric)END),0)
 FROM lajur.versi_pengiriman46 v WHERE(v.perusahaan_id,v.pesanan_id,v.item_id)=(t,p_order,p_item)AND v.id IS DISTINCT FROM p_kecuali
 AND(p_before IS NULL OR coalesce(v.ordinal_balik,v.ordinal_keluar)<p_before)
 AND NOT EXISTS(SELECT FROM lajur.versi_pengiriman46 n WHERE(n.perusahaan_id,n.akar_id)=(t,v.akar_id)AND n.revisi>v.revisi
  AND n.id IS DISTINCT FROM p_kecuali AND(p_before IS NULL OR coalesce(n.ordinal_balik,n.ordinal_keluar)<p_before))
$$;

CREATE FUNCTION lajur._pajak_pengiriman54(t uuid,p_order uuid,p_order_revisi integer,p_item uuid,p_hari date,p_input numeric,p_termasuk boolean,p_versi text,
 p_event_before bigint,p_source_before bigint DEFAULT NULL,p_kecuali_source uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE plan jsonb;r jsonb;tax record;meta jsonb;n numeric;v numeric;g numeric;left_input numeric;um jsonb;BEGIN
 IF p_input IS NULL OR p_input<0 OR p_input<>trunc(p_input)OR p_input>100000000000000 OR p_termasuk IS NULL OR p_versi IS NULL
 OR p_event_before IS NULL OR p_event_before<0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Dasar penyerahan atau batas pajak tidak sah';END IF;
 plan:=lajur._cakupan_penyerahan49(t,p_order,p_order_revisi,p_item,p_hari,p_input,p_event_before,p_source_before,p_kecuali_source,
  CASE WHEN p_termasuk THEN'bruto'ELSE'neto'END);
 left_input:=p_input-(plan->>'basis_covered_minor')::numeric;
 SELECT * INTO tax FROM lajur.hitung_ppn_faktur_jasa(t,p_hari,left_input,CASE WHEN p_versi=''THEN'tanpa'WHEN p_termasuk THEN'termasuk'ELSE'belum_termasuk'END,p_versi);
 FOR r IN SELECT value FROM jsonb_array_elements(plan->'rows')LOOP
  IF coalesce(r->>'versi_pajak_id','')IS DISTINCT FROM p_versi
  OR jsonb_build_array(r->'snapshot'->'pajak'->'pajak_id',r->'snapshot'->'pajak'->'versi_id',r->'snapshot'->'pajak'->'perlakuan',r->'snapshot'->'pajak'->'metode',r->'snapshot'->'pajak'->'nominal',r->'snapshot'->'pajak'->'pembilang',r->'snapshot'->'pajak'->'penyebut',r->'snapshot'->'pajak'->'akun_katalog')
    IS DISTINCT FROM jsonb_build_array(tax.snapshot->'pajak_id',tax.snapshot->'versi_id',tax.snapshot->'perlakuan',tax.snapshot->'metode',tax.snapshot->'nominal',tax.snapshot->'pembilang',tax.snapshot->'penyebut',tax.snapshot->'akun_katalog')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi atau perlakuan PPN uang muka berbeda dari penyerahan. Transisi pajak memerlukan penanganan tersendiri';END IF;
  um:=lajur._rekening_pembayaran27(t,r->>'akun_uang_muka','utang');
  IF(r->>'ppn_minor')::numeric>0 AND r->>'akun_ppn'IS DISTINCT FROM tax.snapshot->>'akun_katalog'THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Akun PPN sumber uang muka tidak sesuai versi penyerahan';END IF;
 END LOOP;
 n:=(plan->>'covered_neto_minor')::numeric+tax.neto;v:=(plan->>'ppn_minor')::numeric+tax.pajak;g:=n+v;
 IF n<0 OR v<0 OR g>100000000000000 OR(p_termasuk AND g<>p_input)OR(NOT p_termasuk AND n<>p_input)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rekonsiliasi komponen harga penyerahan tidak sesuai';END IF;
 meta:=tax.snapshot;
 IF meta IS NOT NULL THEN meta:=meta||jsonb_build_object('tanggal_pajak',p_hari,'dpp_minor_pembilang',n*(meta->>'pembilang')::numeric,'dpp_minor_penyebut',(meta->>'penyebut')::numeric);END IF;
 RETURN jsonb_build_object('kontrak','pengiriman-pajak54-v1','input_minor',p_input,'basis',CASE WHEN p_termasuk THEN'bruto'ELSE'neto'END,
  'neto_minor',n,'ppn_minor',v,'total_minor',g,'ppn_tambahan_minor',tax.pajak,'ppn_dp_tercakup_minor',(plan->>'ppn_minor')::numeric,
  'tanggal_pajak',CASE WHEN p_versi<>''THEN p_hari END,'kejadian_pajak','penyerahan','pajak',meta,'dp_event_before',p_event_before,'dp_plan',plan);
END $$;

CREATE FUNCTION lajur._jurnal_pengiriman54(t uuid,isi jsonb,meta jsonb,pajak jsonb,p_cost numeric)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE signed jsonb;r jsonb;BEGIN
 signed:=jsonb_build_array(jsonb_build_object('akun',isi->>'akun_belum_tagih','nilai',(pajak->>'total_minor')::numeric),
  jsonb_build_object('akun',isi->>'akun_pendapatan','nilai',-(pajak->>'neto_minor')::numeric),
  jsonb_build_object('akun',meta->>'akun_hpp','nilai',p_cost),jsonb_build_object('akun',meta->>'akun_persediaan','nilai',-p_cost));
 IF(pajak->>'ppn_tambahan_minor')::numeric>0 THEN signed:=signed||jsonb_build_array(jsonb_build_object('akun',pajak->'pajak'->>'akun_katalog','nilai',-(pajak->>'ppn_tambahan_minor')::numeric));END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(pajak->'dp_plan'->'rows')LOOP
  IF(r->>'ppn_minor')::numeric>0 THEN signed:=signed||jsonb_build_array(jsonb_build_object('akun',r->>'akun_uang_muka','nilai',-(r->>'ppn_minor')::numeric));END IF;
 END LOOP;
 RETURN lajur._baris_tagihan48(t,signed);
END $$;

CREATE FUNCTION lajur._jaga_mutasi_pengiriman54(t uuid,p_versi uuid)RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE root_id uuid;BEGIN
 SELECT akar_id INTO STRICT root_id FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(t,p_versi);
 IF EXISTS(SELECT FROM lajur.item_tagihan_barang47 i JOIN lajur.sumber_penyerahan47 x ON(x.perusahaan_id,x.id)=(i.perusahaan_id,i.sumber_penyerahan_id)
  JOIN lajur.versi_pengiriman46 s ON(s.perusahaan_id,s.id)=(x.perusahaan_id,x.legacy_pengiriman46_id)
  JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(i.perusahaan_id,i.peristiwa_id)
  WHERE(s.perusahaan_id,s.akar_id)=(t,root_id)AND e.aksi NOT IN('hapus','balik')AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n
   WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengiriman sudah ditagih. Tangani salah catat dari Tagihan yang terkait terlebih dahulu; retur nyata memakai alur Retur';END IF;
 IF EXISTS(SELECT FROM lajur.item_retur_penjualan47 i JOIN lajur.sumber_penyerahan47 x ON(x.perusahaan_id,x.id)=(i.perusahaan_id,i.sumber_penyerahan_id)
  JOIN lajur.versi_pengiriman46 s ON(s.perusahaan_id,s.id)=(x.perusahaan_id,x.legacy_pengiriman46_id)
  JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(i.perusahaan_id,i.peristiwa_id)
  WHERE(s.perusahaan_id,s.akar_id)=(t,root_id)AND e.aksi NOT IN('hapus','balik')AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n
   WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengiriman memiliki retur aktif; fakta penyerahan asal tidak boleh ditulis ulang';END IF;
 IF EXISTS(SELECT FROM lajur.pemakaian_cakupan_dp47 u JOIN lajur.cakupan_pajak_penyerahan47 c ON(c.perusahaan_id,c.id)=(u.perusahaan_id,u.cakupan_id)
  JOIN lajur.versi_pengiriman46 s ON(s.perusahaan_id,s.id)=(c.perusahaan_id,c.pengiriman46_versi_id)
  JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(u.perusahaan_id,u.peristiwa_id)
  WHERE(s.perusahaan_id,s.akar_id)=(t,root_id)AND e.aksi NOT IN('hapus','balik')AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n
   WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Cakupan uang muka Pengiriman sudah dipakai oleh alokasi atau refund aktif';END IF;
END $$;

CREATE FUNCTION lajur._kunci_akun_pengiriman54(t uuid,p_order uuid,p_revisi integer,p_item uuid)RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$BEGIN
 PERFORM 1 FROM lajur.rekening r WHERE r.perusahaan_id=t AND(r.kode IN(
  SELECT a.akun_uang_muka FROM lajur.atribusi_pajak_dp47 a WHERE(a.perusahaan_id,a.pesanan_id,a.pesanan_revisi,a.pesanan_item_id)=(t,p_order,p_revisi,p_item))
  OR r.kode IN(SELECT v.akun FROM lajur.versi_pajak v JOIN lajur.versi_pemesanan44 q ON(q.perusahaan_id,q.akar_id,q.revisi)=(t,p_order,p_revisi)
   CROSS JOIN LATERAL jsonb_array_elements(q.snapshot->'isian'->'item')i WHERE i.value->>'id'=p_item::text AND v.perusahaan_id=t AND v.id::text=i.value->>'versi_ppn'))ORDER BY r.kode FOR SHARE;
END $$;

CREATE FUNCTION lajur._frontier_pengiriman54()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE n bigint;t uuid;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();
 IF NEW.perusahaan_id IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Perusahaan frontier Pengiriman tidak sesuai';END IF;
 n:=lajur._batas_dp_pengiriman54(t,NEW.pesanan_id,NEW.asal_id);
 IF NEW.snapshot->'pajak47'->>'dp_event_before'IS DISTINCT FROM n::text THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Batas uang muka Pengiriman tidak sesuai keadaan sumber saat disimpan';END IF;
 NEW.dp_event_before54:=n;RETURN NEW;
END $$;
CREATE TRIGGER frontier_pengiriman54 BEFORE INSERT ON lajur.versi_pengiriman46 FOR EACH ROW EXECUTE FUNCTION lajur._frontier_pengiriman54();

CREATE FUNCTION lajur._catat_sidecar_pengiriman54()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE sid uuid;r jsonb;BEGIN
 IF NEW.aksi='hapus'THEN RETURN NULL;END IF;
 sid:=md5('lajur/penyerahan47/'||NEW.perusahaan_id::text||'/'||NEW.id::text)::uuid;
 INSERT INTO lajur.sumber_penyerahan47(perusahaan_id,id,produk_id,gudang_id,legacy_pengiriman46_id,snapshot)
 VALUES(NEW.perusahaan_id,sid,NEW.produk_id,NEW.gudang_id,NEW.id,lajur._identitas_pengiriman48(NEW.perusahaan_id,NEW.id));
 FOR r IN SELECT value FROM jsonb_array_elements(NEW.snapshot->'pajak47'->'dp_plan'->'rows')LOOP
  INSERT INTO lajur.cakupan_pajak_penyerahan47(perusahaan_id,id,atribusi_pajak_dp_id,sumber_penyerahan_id,pengiriman46_versi_id,neto_minor,ppn_minor,total_minor,snapshot)
  VALUES(NEW.perusahaan_id,md5('lajur/cakupan54/'||NEW.perusahaan_id::text||'/'||NEW.id::text||'/'||(r->>'atribusi_pajak_dp_id'))::uuid,
   (r->>'atribusi_pajak_dp_id')::uuid,sid,NEW.id,(r->>'neto_minor')::bigint,(r->>'ppn_minor')::bigint,(r->>'total_minor')::bigint,r);
 END LOOP;
 RETURN NULL;
END $$;
CREATE TRIGGER sidecar_pengiriman54 AFTER INSERT ON lajur.versi_pengiriman46 FOR EACH ROW EXECUTE FUNCTION lajur._catat_sidecar_pengiriman54();

-- Historical eligibility and current capacity are separate. A refund recorded
-- after the original handover must not be ignored when correcting that source.
CREATE FUNCTION lajur._validasi_kapasitas_cakupan54(t uuid,p_pengiriman uuid)RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE s lajur.versi_pengiriman46%ROWTYPE;r jsonb;a lajur.atribusi_pajak_dp47%ROWTYPE;c jsonb;
 used_n numeric;used_v numeric;used_g numeric;ref_g numeric;ref_v numeric;ref_cg numeric;ref_cv numeric;cap_n numeric;cap_v numeric;cap_g numeric;BEGIN
 SELECT * INTO STRICT s FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(t,p_pengiriman);
 IF s.aksi='hapus'OR s.dp_event_before54 IS NULL OR EXISTS(SELECT FROM lajur.versi_pengiriman46 n
  WHERE(n.perusahaan_id,n.akar_id)=(t,s.akar_id)AND n.revisi>s.revisi)THEN RETURN;END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(s.snapshot->'pajak47'->'dp_plan'->'rows')LOOP
  SELECT * INTO STRICT a FROM lajur.atribusi_pajak_dp47 WHERE(perusahaan_id,id)=(t,(r->>'atribusi_pajak_dp_id')::uuid);
  -- Exclude this entire corrected source root, but include all financial
  -- consumption/refunds currently recorded. Do not reuse its old event frontier.
  c:=lajur._cakupan_aktif_dp49(t,a.id,NULL,NULL,s.ordinal_keluar,s.id);
  SELECT coalesce(sum((value->>'neto_minor')::numeric),0),coalesce(sum((value->>'ppn_minor')::numeric),0),coalesce(sum((value->>'total_minor')::numeric),0)
   INTO used_n,used_v,used_g FROM jsonb_array_elements(c);
  SELECT coalesce(sum(x.total_minor::numeric),0),coalesce(sum(x.ppn_minor::numeric),0),coalesce(sum(x.bruto_tercakup_minor::numeric),0),coalesce(sum(x.ppn_tercakup_minor::numeric),0)
   INTO ref_g,ref_v,ref_cg,ref_cv FROM lajur.atribusi_refund_penjualan47 x JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(x.perusahaan_id,x.peristiwa_id)
   WHERE(x.perusahaan_id,x.atribusi_pajak_dp_id)=(t,a.id)AND e.aksi NOT IN('hapus','balik')AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n
    WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi);
  cap_g:=a.total_minor-used_g-(ref_g-ref_cg);cap_v:=a.ppn_minor-used_v-(ref_v-ref_cv);cap_n:=a.neto_minor-used_n-((ref_g-ref_cg)-(ref_v-ref_cv));
  IF cap_g<0 OR cap_v<0 OR cap_n<0 OR(r->>'total_minor')::numeric>cap_g OR(r->>'ppn_minor')::numeric>cap_v OR(r->>'neto_minor')::numeric>cap_n THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sisa DP saat ini tidak cukup untuk koreksi Pengiriman; ada cakupan atau refund setelah sumber asal. Tidak ada jurnal atau stok yang diubah';END IF;
 END LOOP;
END $$;

CREATE FUNCTION lajur._validasi_sidecar_pengiriman54(t uuid,p_pengiriman uuid)RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE s lajur.versi_pengiriman46%ROWTYPE;sid uuid;wanted jsonb;actual jsonb;BEGIN
 SELECT * INTO STRICT s FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(t,p_pengiriman);
 sid:=md5('lajur/penyerahan47/'||t::text||'/'||p_pengiriman::text)::uuid;
 IF s.aksi='hapus'THEN
  IF EXISTS(SELECT FROM lajur.sumber_penyerahan47 WHERE(perusahaan_id,legacy_pengiriman46_id)=(t,p_pengiriman))OR
   EXISTS(SELECT FROM lajur.cakupan_pajak_penyerahan47 WHERE(perusahaan_id,pengiriman46_versi_id)=(t,p_pengiriman))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Versi Hapus Pengiriman tidak memiliki sumber fisik baru';END IF;
  RETURN;
 END IF;
 IF NOT EXISTS(SELECT FROM lajur.sumber_penyerahan47 x WHERE(x.perusahaan_id,x.id,x.produk_id,x.gudang_id,x.legacy_pengiriman46_id,x.snapshot)
  =(t,sid,s.produk_id,s.gudang_id,s.id,lajur._identitas_pengiriman48(t,s.id)))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Registry sumber Pengiriman tidak sesuai fakta fisik asal';END IF;
 IF s.dp_event_before54 IS NULL THEN
  IF EXISTS(SELECT FROM lajur.cakupan_pajak_penyerahan47 WHERE(perusahaan_id,pengiriman46_versi_id)=(t,s.id))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pengiriman lama tidak memiliki atribusi DP yang direkonstruksi';END IF;
  RETURN;
 END IF;
 IF s.snapshot->'pajak47'->>'dp_event_before'IS DISTINCT FROM s.dp_event_before54::text THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Frontier sumber Pengiriman tidak sesuai metadata immutable';END IF;
 SELECT coalesce(jsonb_agg(jsonb_build_object('id',md5('lajur/cakupan54/'||t::text||'/'||s.id::text||'/'||(value->>'atribusi_pajak_dp_id'))::uuid,
  'atribusi',(value->>'atribusi_pajak_dp_id')::uuid,'neto',(value->>'neto_minor')::bigint,'ppn',(value->>'ppn_minor')::bigint,'total',(value->>'total_minor')::bigint,'snapshot',value)ORDER BY value->>'atribusi_pajak_dp_id'),'[]')
 INTO wanted FROM jsonb_array_elements(s.snapshot->'pajak47'->'dp_plan'->'rows');
 SELECT coalesce(jsonb_agg(jsonb_build_object('id',c.id,'atribusi',c.atribusi_pajak_dp_id,'neto',c.neto_minor,'ppn',c.ppn_minor,'total',c.total_minor,'snapshot',c.snapshot)ORDER BY c.atribusi_pajak_dp_id::text),'[]')
 INTO actual FROM lajur.cakupan_pajak_penyerahan47 c WHERE(c.perusahaan_id,c.pengiriman46_versi_id,c.sumber_penyerahan_id)=(t,s.id,sid)
 AND c.peristiwa_id IS NULL AND c.tagihan_peristiwa_id IS NULL AND c.tagihan_item_id IS NULL;
 IF actual IS DISTINCT FROM wanted OR(SELECT count(*)FROM lajur.cakupan_pajak_penyerahan47 WHERE(perusahaan_id,pengiriman46_versi_id)=(t,s.id))<>jsonb_array_length(wanted)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Detail cakupan DP Pengiriman tidak sesuai perhitungan sumber';END IF;
 PERFORM lajur._validasi_kapasitas_cakupan54(t,s.id);
END $$;

-- Child details and registry rows already have deferred52 dispatch. Add a source
-- check even for zero-DP deliveries, so omitted sidecars cannot pass unnoticed.
CREATE FUNCTION lajur.jaga_sidecar_pengiriman54()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 PERFORM lajur._validasi_sidecar_pengiriman54(NEW.perusahaan_id,NEW.id);RETURN NULL;END $$;
CREATE CONSTRAINT TRIGGER bukti_sidecar_pengiriman54 AFTER INSERT ON lajur.versi_pengiriman46 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_sidecar_pengiriman54();

CREATE FUNCTION lajur._saldo_dana_pesanan54(t uuid,p_order uuid,p_event_before bigint)RETURNS numeric
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT lajur._saldo_dp_pemesanan45(t,p_order)
 +coalesce((SELECT sum(r.total_minor::numeric)FROM lajur._aktual_penjualan49(t,'uang_muka',p_event_before)e
   JOIN lajur.penerimaan_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id,r.pesanan_id)=(t,e.id,p_order)),0)
 -coalesce((SELECT sum(a.total_minor::numeric)FROM lajur._aktual_penjualan49(t,'alokasi',p_event_before)e
   JOIN lajur.alokasi_dp_penjualan47 a ON(a.perusahaan_id,a.peristiwa_id)=(t,e.id)
   JOIN lajur.sumber_dana47 f ON(f.perusahaan_id,f.id,f.pesanan_id)=(a.perusahaan_id,a.sumber_dana_id,p_order)),0)
 -coalesce((SELECT sum(a.total_minor::numeric)FROM lajur._aktual_penjualan49(t,'refund',p_event_before)e
   JOIN lajur.refund_penjualan47 a ON(a.perusahaan_id,a.peristiwa_id)=(t,e.id)
   JOIN lajur.sumber_dana47 f ON(f.perusahaan_id,f.id,f.pesanan_id)=(a.perusahaan_id,a.sumber_dana_id,p_order)),0)
$$;
CREATE FUNCTION lajur._belum_tagih_pesanan54(t uuid,p_order uuid,p_event_before bigint,p_kecuali uuid DEFAULT NULL,p_before bigint DEFAULT NULL)RETURNS numeric
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT coalesce(sum(v.nilai::numeric-(b.s->>'neto_minor')::numeric-(b.s->>'ppn_minor')::numeric),0)
 FROM lajur.versi_pengiriman46 v CROSS JOIN LATERAL(SELECT lajur._tertagih_sumber48(t,md5('lajur/penyerahan47/'||t::text||'/'||v.id::text)::uuid,NULL,p_event_before)s)b
 WHERE(v.perusahaan_id,v.pesanan_id)=(t,p_order)AND v.id IS DISTINCT FROM p_kecuali
 AND(p_before IS NULL OR coalesce(v.ordinal_balik,v.ordinal_keluar)<p_before)
 AND NOT EXISTS(SELECT FROM lajur.versi_pengiriman46 n WHERE(n.perusahaan_id,n.akar_id)=(t,v.akar_id)AND n.revisi>v.revisi
  AND n.id IS DISTINCT FROM p_kecuali AND(p_before IS NULL OR coalesce(n.ordinal_balik,n.ordinal_keluar)<p_before))
$$;

DO $snapshot54$ DECLARE src text;def text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur._snapshot_pengiriman46(uuid,uuid,integer,uuid,integer,text,jsonb,uuid,bigint,bigint)');
 anchor:=$a54_0$source_cost_n bigint;$a54_0$;
 replacement:=$r54_0$source_cost_n bigint;input_value54 numeric;previous_input54 numeric:=0;tax54 jsonb;frontier54 bigint;before_unbilled54 numeric;$r54_0$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor snapshot54/0 berubah';END IF;
 src:=replace(src,anchor,replacement);def:=replace(def,anchor,replacement);
 anchor:=$a54_1$ IF NOT lajur._tanpa_pajak_dp45(q.snapshot)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengiriman untuk pesanan dengan instruksi pajak belum didukung';END IF;$a54_1$;
 replacement:=$r54_1$ -- Actual tax is evaluated per handed-over item below, never by relabelling facilities as zero.$r54_1$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor snapshot54/1 berubah';END IF;
 src:=replace(src,anchor,replacement);def:=replace(def,anchor,replacement);
 anchor:=$a54_2$  previous_q:=s.jumlah;previous_v:=s.nilai;$a54_2$;
 replacement:=$r54_2$  previous_q:=s.jumlah;previous_v:=s.nilai;previous_input54:=coalesce((s.snapshot->'pajak47'->>'input_minor')::numeric,s.nilai::numeric);
  PERFORM lajur._jaga_mutasi_pengiriman54(t,s.id);$r54_2$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor snapshot54/2 berubah';END IF;
 src:=replace(src,anchor,replacement);def:=replace(def,anchor,replacement);
 anchor:=$a54_3$ SELECT * INTO k FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;$a54_3$;
 replacement:=$r54_3$ frontier54:=lajur._batas_dp_pengiriman54(t,p_order,coalesce(p_kecuali,s.id));
 SELECT * INTO k FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;$r54_3$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor snapshot54/3 berubah';END IF;
 src:=replace(src,anchor,replacement);def:=replace(def,anchor,replacement);
 anchor:=$a54_4$ remaining_q:=ordered-(filled->>'jumlah')::numeric+previous_q;remaining_v:=(source_item->>'neto_minor')::numeric-(filled->>'nilai')::numeric+previous_v;$a54_4$;
 replacement:=$r54_4$ remaining_q:=ordered-(filled->>'jumlah')::numeric+previous_q;
 remaining_v:=(source_item->>'bruto_minor')::numeric-(source_item->>'diskon_minor')::numeric-lajur._input_terkirim54(t,p_order,(isi->>'item')::uuid,p_kecuali,p_before)+previous_input54;$r54_4$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor snapshot54/4 berubah';END IF;
 src:=replace(src,anchor,replacement);def:=replace(def,anchor,replacement);
 anchor:=$a54_5$  v:=lajur._alokasi_biaya29(remaining_q,remaining_v,requested);$a54_5$;
 replacement:=$r54_5$  input_value54:=lajur._alokasi_biaya29(remaining_q,remaining_v,requested);
  tax54:=lajur._pajak_pengiriman54(t,p_order,p_order_revisi,(isi->>'item')::uuid,hari,input_value54,(q.snapshot->'isian'->>'harga_termasuk_pajak')::boolean,raw_item->>'versi_ppn',frontier54,p_before,s.id);v:=(tax54->>'total_minor')::numeric;$r54_5$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor snapshot54/5 berubah';END IF;
 src:=replace(src,anchor,replacement);def:=replace(def,anchor,replacement);
 anchor:=$a54_6$  IF requested<remaining_q AND v>=remaining_v THEN$a54_6$;
 replacement:=$r54_6$  IF requested<remaining_q AND input_value54>=remaining_v THEN$r54_6$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor snapshot54/6 berubah';END IF;
 src:=replace(src,anchor,replacement);def:=replace(def,anchor,replacement);
 anchor:=$a54_7$  WITH rawlines AS(SELECT isi->>'akun_belum_tagih'kode,v signed UNION ALL SELECT isi->>'akun_pendapatan',-v UNION ALL SELECT meta->>'akun_hpp',cost UNION ALL SELECT meta->>'akun_persediaan',-cost),grouped AS(SELECT kode,sum(signed)signed FROM rawlines GROUP BY kode HAVING sum(signed)<>0)
  SELECT jsonb_agg(jsonb_build_object('akun',x.kode,'nama',r.nama,'debit',greatest(x.signed,0),'kredit',greatest(-x.signed,0))ORDER BY x.kode)INTO lines FROM grouped x JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(t,x.kode);$a54_7$;
 replacement:=$r54_7$  lines:=lajur._jurnal_pengiriman54(t,isi,meta,tax54,cost);$r54_7$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor snapshot54/7 berubah';END IF;
 src:=replace(src,anchor,replacement);def:=replace(def,anchor,replacement);
 anchor:=$a54_8$ ELSE requested:=0;qb:=0;END IF;$a54_8$;
 replacement:=$r54_8$ ELSE requested:=0;qb:=0;
  tax54:=jsonb_build_object('kontrak','pengiriman-pajak54-v1','input_minor',0,'neto_minor',0,'ppn_minor',0,'total_minor',0,'ppn_tambahan_minor',0,'ppn_dp_tercakup_minor',0,
   'pajak',s.snapshot->'pajak47'->'pajak','tanggal_pajak',s.snapshot->'pajak47'->>'tanggal_pajak','kejadian_pajak','penyerahan','dp_event_before',frontier54,'dp_plan',jsonb_build_object('rows','[]'::jsonb));
 END IF;$r54_8$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor snapshot54/8 berubah';END IF;
 src:=replace(src,anchor,replacement);def:=replace(def,anchor,replacement);
 anchor:=$a54_9$ whole:=lajur._pemenuhan_pengiriman46(t,p_order,NULL,p_kecuali,p_before);ar_total:=(whole->>'nilai')::numeric-previous_v+v;$a54_9$;
 replacement:=$r54_9$ whole:=lajur._pemenuhan_pengiriman46(t,p_order,NULL,p_kecuali,p_before);before_unbilled54:=lajur._belum_tagih_pesanan54(t,p_order,frontier54,p_kecuali,p_before);ar_total:=before_unbilled54-previous_v+v;$r54_9$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor snapshot54/9 berubah';END IF;
 src:=replace(src,anchor,replacement);def:=replace(def,anchor,replacement);
 anchor:=$a54_10$ dp:=lajur._saldo_dp_pemesanan45(t,p_order);SELECT nomor$a54_10$;
 replacement:=$r54_10$ dp:=lajur._saldo_dana_pesanan54(t,p_order,frontier54);SELECT nomor$r54_10$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor snapshot54/10 berubah';END IF;
 src:=replace(src,anchor,replacement);def:=replace(def,anchor,replacement);
 anchor:=$a54_11$ RETURN jsonb_build_object('versi_kontrak',46,'isian',isi,$a54_11$;
 replacement:=$r54_11$ RETURN jsonb_build_object('versi_kontrak',46,'pajak47',tax54,'isian',isi,$r54_11$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor snapshot54/11 berubah';END IF;
 src:=replace(src,anchor,replacement);def:=replace(def,anchor,replacement);
 anchor:=$a54_12$ 'sebelum',jsonb_build_object('belum_ditagih_minor',(whole->>'nilai')::numeric,'dp_minor',dp,'neto_minor',(whole->>'nilai')::numeric-dp),$a54_12$;
 replacement:=$r54_12$ 'sebelum',jsonb_build_object('belum_ditagih_minor',before_unbilled54,'dp_minor',dp,'neto_minor',before_unbilled54-dp),$r54_12$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor snapshot54/12 berubah';END IF;
 src:=replace(src,anchor,replacement);def:=replace(def,anchor,replacement);
 EXECUTE def;
END $snapshot54$;

DO $locks54$ DECLARE src text;def text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.simpan_pengiriman46(uuid,integer,uuid,integer,uuid,text,jsonb,text)');
 anchor:=$a$ PERFORM pg_advisory_xact_lock(7146092,hashtext(t::text||'/'||(isi->>'gudang')||'/'||pid::text));$a$;
 replacement:=anchor||$r$
 PERFORM lajur._kunci_akun_pengiriman54(t,p_order,p_order_revisi,(isi->>'item')::uuid);$r$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor locks54 berubah';END IF;
 EXECUTE replace(def,anchor,replacement);
END $locks54$;

DO $acl54$ DECLARE p record;BEGIN
 FOR p IN SELECT oid::regprocedure sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname IN(
 '_frontier_pesanan54','_batas_dp_pengiriman54','_input_terkirim54','_pajak_pengiriman54','_jurnal_pengiriman54','_jaga_mutasi_pengiriman54','_kunci_akun_pengiriman54',
 '_frontier_pengiriman54','_catat_sidecar_pengiriman54','_validasi_kapasitas_cakupan54','_validasi_sidecar_pengiriman54','jaga_sidecar_pengiriman54','_saldo_dana_pesanan54','_belum_tagih_pesanan54')LOOP
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor',p.sig);
 END LOOP;
END $acl54$;
