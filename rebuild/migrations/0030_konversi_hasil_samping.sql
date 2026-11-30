-- Multi-output conversion30. Financial cost engine29, journal engine and old receipts remain authoritative.
DO $prior$ BEGIN
 IF(SELECT md5(prosrc) FROM pg_proc WHERE oid=to_regprocedure('lajur._snapshot_konversi29(uuid,uuid,date,uuid,integer,text,numeric,text,jsonb,jsonb,bigint,bigint)')) IS DISTINCT FROM 'ffb6cd1045dfe3200cff916d1fc05721'
 OR(SELECT md5(prosrc) FROM pg_proc WHERE oid=to_regprocedure('lajur.jaga_konversi29()')) IS DISTINCT FROM 'e4d4b7b04a8272ce0eb60f8dde0d87c5' THEN RAISE EXCEPTION 'Baseline29 conversion functions changed';END IF;
END $prior$;
ALTER TABLE lajur.item_konversi_produk DROP CONSTRAINT item_konversi_produk_urutan_check;
ALTER TABLE lajur.item_konversi_produk ADD CONSTRAINT item_konversi_produk_urutan_check CHECK(urutan BETWEEN 1 AND 41);
ALTER TABLE lajur.item_konversi_produk DROP CONSTRAINT item_konversi_produk_check;
ALTER TABLE lajur.item_konversi_produk ADD CONSTRAINT item_konversi_produk_check CHECK(jenis='bahan' AND urutan<=20 OR jenis='hasil' AND urutan BETWEEN 21 AND 41);

CREATE FUNCTION lajur._basis_konversi30(p_id uuid,p_gudang uuid,p_hari date,p_produk uuid,p_revisi integer,p_ref text,p_jumlah numeric,p_satuan text,p_bahan jsonb,p_biaya jsonb,p_before bigint,p_cost_before bigint,p_legacy boolean)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;k lajur.kebijakan_biaya_stok%ROWTYPE;f lajur.produk_manufaktur%ROWTYPE;g lajur.gudang%ROWTYPE;
 raw jsonb;item jsonb;meta jsonb;out_meta jsonb;actual jsonb:='[]';rincian jsonb:='[]';line_no integer:=0;grouped jsonb;bahan jsonb:='[]';costs jsonb:='[]';
 state jsonb;used jsonb;bs jsonb;out_bs jsonb;periods jsonb;lines jsonb;qty numeric;qb numeric;output_q numeric;self_q numeric;self_v numeric;v numeric;total numeric:=0;expense numeric:=0;account lajur.rekening%ROWTYPE;
BEGIN
 IF p_legacy IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Mode basis konversi wajib dipilih';END IF;
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF p_id IS NULL OR p_gudang IS NULL OR p_produk IS NULL OR p_revisi IS NULL OR p_ref IS NULL OR p_ref<>btrim(p_ref) OR length(p_ref)>240 OR p_ref~'[[:cntrl:]]'
 OR p_hari IS NULL OR NOT isfinite(p_hari) OR p_hari<'0001-01-01' OR p_hari>'9999-12-31' OR p_jumlah IS NULL OR p_jumlah IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR p_jumlah<=0 OR p_jumlah>1000000000 OR scale(p_jumlah)>6 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa gudang, formula, jumlah hasil, tanggal dan referensi';END IF;
 SELECT * INTO k FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;
 IF k.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih dan aktifkan metode biaya di Pengaturan sebelum konversi';END IF;
 PERFORM lajur._batas_biaya29(t,p_hari,NULL,'konversi');
 SELECT * INTO f FROM lajur.produk_manufaktur WHERE(perusahaan_id,produk_id)=(t,p_produk);
 IF f.revisi IS DISTINCT FROM p_revisi THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Formula berubah; pilih versi terbaru dan periksa bahan aktual';END IF;
 IF p_legacy AND jsonb_array_length(f.snapshot->'hasil_samping')<>0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Konversi dengan hasil samping belum didukung; aturan alokasi nilainya belum ditetapkan';END IF;
 SELECT * INTO g FROM lajur.gudang WHERE(perusahaan_id,id)=(t,p_gudang) AND aktif;IF g.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih gudang aktif milik perusahaan';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka) ORDER BY id) INTO periods FROM lajur.periode WHERE perusahaan_id=t AND p_hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal harus dalam tepat satu periode terbuka';END IF;
 IF jsonb_typeof(p_bahan) IS DISTINCT FROM 'array' OR jsonb_array_length(p_bahan) NOT BETWEEN 1 AND 20
 OR jsonb_typeof(p_biaya) IS DISTINCT FROM 'array' OR jsonb_array_length(p_biaya)>20 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa baris bahan aktual dan biaya produksi';END IF;
 out_meta:=lajur.snapshot_barang_stok26(t,p_produk,p_satuan);output_q:=lajur.konversi_jumlah_stok26(p_jumlah,(out_meta->>'rasio_satuan')::numeric,(out_meta->>'rasio_dasar')::numeric);
 FOR raw IN SELECT value FROM jsonb_array_elements(p_bahan) LOOP
 line_no:=line_no+1;
 IF jsonb_typeof(raw) IS DISTINCT FROM 'object' OR NOT(raw?&ARRAY['produk','satuan','jumlah']) OR raw-ARRAY['produk','satuan','jumlah']::text[]<>'{}'
 OR jsonb_typeof(raw->'jumlah') IS DISTINCT FROM 'string' OR raw->>'jumlah'!~'^[0-9]{1,10}([.][0-9]{1,6})?$' THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa barang bahan aktual; jumlah maksimal enam desimal';END IF;
 qty:=(raw->>'jumlah')::numeric;IF qty>1000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah bahan melebihi batas';END IF;
 IF qty=0 THEN
 -- A zero optional component has no accounting event, but still validates its unit.
 meta:=lajur.baris_manufaktur28(t,(raw->>'produk')::uuid,raw->>'satuan','0',p_produk,p_revisi,false);
 ELSE
 meta:=lajur.snapshot_barang_stok26(t,(raw->>'produk')::uuid,raw->>'satuan');
 qb:=lajur.konversi_jumlah_stok26(qty,(meta->>'rasio_satuan')::numeric,(meta->>'rasio_dasar')::numeric);
 actual:=actual||jsonb_build_array(meta||jsonb_build_object('jumlah_dasar',trim_scale(qb)::text));
 END IF;
 IF qty=0 THEN qb:=0;END IF;
 rincian:=rincian||jsonb_build_array(meta||jsonb_build_object('urutan',line_no,'jumlah',trim_scale(qty)::text,'jumlah_dasar',trim_scale(qb)::text));
 END LOOP;
 IF jsonb_array_length(actual)=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Konversi memerlukan paling sedikit satu bahan dengan jumlah positif';END IF;
 state:=lajur._state_biaya29(t,p_cost_before);
 FOR meta IN SELECT min(value::text)::jsonb||jsonb_build_object('satuan',value->>'dasar','rasio_satuan','1','rasio_dasar','1','jumlah',trim_scale(sum((value->>'jumlah_dasar')::numeric))::text,'jumlah_dasar',trim_scale(sum((value->>'jumlah_dasar')::numeric))::text)
 FROM jsonb_array_elements(actual) GROUP BY value->>'produk',value->>'dasar' ORDER BY value->>'produk' LOOP
 meta:=meta||jsonb_build_object('nama_satuan',(SELECT nama FROM lajur.satuan WHERE(perusahaan_id,kode)=(t,meta->>'dasar')));
 qty:=(meta->>'jumlah_dasar')::numeric;IF qty>1000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total bahan per barang melebihi batas';END IF;
 bs:=lajur._saldo_transfer25(t,p_gudang,(meta->>'produk')::uuid,p_id,p_before);
 IF(bs->>'terakhir')::date>p_hari THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Ada aktivitas stok lebih baru; periksa tanggal konversi';END IF;
 IF(bs->>'jumlah')::numeric<qty THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE=format('Stok %s · %s di gudang %s tidak cukup: bahan bruto %s %s, saldo %s %s. Hasil konversi belum menambah bahan.',meta->>'sku',meta->>'nama',g.kode,replace(trim_scale(qty)::text,'.',','),meta->>'dasar',replace(bs->>'jumlah','.',','),meta->>'dasar');END IF;
 IF((bs->>'jumlah')::numeric,(bs->>'nilai')::numeric) IS DISTINCT FROM(
 (SELECT coalesce(sum((value->>'jumlah')::numeric),0) FROM jsonb_array_elements(state) WHERE(value->>'gudang',value->>'produk')=(p_gudang::text,meta->>'produk')),
 (SELECT coalesce(sum((value->>'nilai')::numeric),0) FROM jsonb_array_elements(state) WHERE(value->>'gudang',value->>'produk')=(p_gudang::text,meta->>'produk'))) THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Dasar biaya tidak cocok dengan ledger stok; periksa rekonsiliasi sebelum konversi';END IF;
 used:=lajur._pakai_biaya29(state,p_gudang,(meta->>'produk')::uuid,qty,k.metode);state:=used->'sisa';v:=(used->>'nilai')::numeric;total:=total+v;
 bahan:=bahan||jsonb_build_array(meta||jsonb_build_object('nilai',v,'saldo',bs,'sesudah_jumlah',trim_scale((bs->>'jumlah')::numeric-qty)::text,'sesudah_nilai',((bs->>'nilai')::numeric-v)::text,'sumber',used->'alokasi'));
 END LOOP;
 FOR raw IN SELECT value FROM jsonb_array_elements(p_biaya) LOOP
 IF jsonb_typeof(raw) IS DISTINCT FROM 'object' OR NOT(raw?&ARRAY['akun','nilai']) OR raw-ARRAY['akun','nilai']::text[]<>'{}' OR jsonb_typeof(raw->'nilai') IS DISTINCT FROM 'number' OR raw->>'nilai'!~'^[0-9]{1,15}$' THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Konfirmasikan biaya produksi aktual dalam nilai minor yang sah';END IF;
 v:=(raw->>'nilai')::numeric;expense:=expense+v;
 SELECT * INTO account FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,raw->>'akun') AND aktif AND kategori='beban' AND saldo_normal='debit'
 AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(t,raw->>'akun') AND c.aktif);
 IF account.kode IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun biaya produksi aktif yang dapat diposting';END IF;
 costs:=costs||jsonb_build_array(jsonb_build_object('akun',account.kode,'nama',account.nama,'nilai',v));END LOOP;
 IF expense+total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai hasil konversi melebihi batas jurnal';END IF;
 IF NOT p_legacy THEN
 RETURN jsonb_build_object('id',p_id,'perusahaan',t,'pengguna',a,'tanggal',p_hari,'referensi',p_ref,'metode',k.metode,'kebijakan',k.id,'algoritme','remaining-halfup-lastcarry-v1','periode',periods,
 'gudang',jsonb_build_object('id',g.id,'kode',g.kode,'nama',g.nama,'revisi',g.revisi,'lokasi_fisik',g.lokasi_fisik),
 'formula',jsonb_build_object('produk',p_produk,'sku',f.snapshot->'produk'->>'sku','nama',f.snapshot->'produk'->>'nama','revisi',p_revisi,'snapshot',f.snapshot),
 'rincian_bahan',rincian,'bahan',bahan,'biaya',costs,'total_bahan',total,'total_biaya',expense,'total_hasil',total+expense,
 'hasil_meta',out_meta,'jumlah_hasil',trim_scale(p_jumlah)::text,'jumlah_dasar_hasil',trim_scale(output_q)::text,'satuan_hasil',p_satuan);
 END IF;
 out_bs:=lajur._saldo_transfer25(t,p_gudang,p_produk,p_id,p_before);
 IF(out_bs->>'terakhir')::date>p_hari THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Ada aktivitas hasil yang lebih baru; periksa tanggal konversi';END IF;
 WITH rawlines AS(SELECT out_meta->>'akun_persediaan' kode,total+expense signed UNION ALL SELECT value->>'akun_persediaan',-(value->>'nilai')::numeric FROM jsonb_array_elements(bahan)
 UNION ALL SELECT value->>'akun',-(value->>'nilai')::numeric FROM jsonb_array_elements(costs)),grouped AS(SELECT kode,sum(signed)v FROM rawlines GROUP BY kode HAVING sum(signed)<>0)
 SELECT coalesce(jsonb_agg(jsonb_build_object('akun',grouped.kode,'nama',r.nama,'debit',greatest(grouped.v,0),'kredit',greatest(-grouped.v,0)) ORDER BY grouped.kode),'[]') INTO lines FROM grouped JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(t,grouped.kode);
 SELECT coalesce(sum((value->>'jumlah_dasar')::numeric),0),coalesce(sum((value->>'nilai')::numeric),0) INTO self_q,self_v FROM jsonb_array_elements(bahan) WHERE value->>'produk'=p_produk::text;
 RETURN jsonb_build_object('id',p_id,'perusahaan',t,'pengguna',a,'tanggal',p_hari,'referensi',p_ref,'metode',k.metode,'kebijakan',k.id,'algoritme','remaining-halfup-lastcarry-v1','periode',periods,
 'gudang',jsonb_build_object('id',g.id,'kode',g.kode,'nama',g.nama,'revisi',g.revisi,'lokasi_fisik',g.lokasi_fisik),
 'formula',jsonb_build_object('produk',p_produk,'sku',f.snapshot->'produk'->>'sku','nama',f.snapshot->'produk'->>'nama','revisi',p_revisi,'snapshot',f.snapshot),
 'rincian_bahan',rincian,'bahan',bahan,'hasil',out_meta||jsonb_build_object('jumlah',trim_scale(p_jumlah)::text,'jumlah_dasar',trim_scale(output_q)::text,'nilai',total+expense,'saldo',out_bs,'sesudah_jumlah',trim_scale((out_bs->>'jumlah')::numeric-self_q+output_q)::text,'sesudah_nilai',((out_bs->>'nilai')::numeric-self_v+total+expense)::text),
 'biaya',costs,'total_bahan',total,'total_biaya',expense,'total_hasil',total+expense,'jurnal',lines);
END $$;

CREATE OR REPLACE FUNCTION lajur._snapshot_konversi29(p_id uuid,p_gudang uuid,p_hari date,p_produk uuid,p_revisi integer,p_ref text,p_jumlah numeric,p_satuan text,p_bahan jsonb,p_biaya jsonb,p_before bigint,p_cost_before bigint)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 RETURN lajur._basis_konversi30(p_id,p_gudang,p_hari,p_produk,p_revisi,p_ref,p_jumlah,p_satuan,p_bahan,p_biaya,p_before,p_cost_before,true);
END $$;


-- Output identity is unique within the document; repeated input SKU rows still group in the shared basis.
CREATE FUNCTION lajur._hasil_konversi30(p_base jsonb,p_id uuid,p_gudang uuid,p_hari date,p_before bigint,p_cost_before bigint,p_samping jsonb,p_dasar text)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid:=(p_base->>'perusahaan')::uuid;raw jsonb;meta jsonb;all_out jsonb:='[]';sides jsonb:='[]';bs jsonb;state jsonb;
 q numeric;qb numeric;v numeric;side_total numeric:=0;total numeric:=(p_base->>'total_hasil')::numeric;self_q numeric;self_v numeric;idx integer:=-1;jlines jsonb;
BEGIN
 IF jsonb_typeof(p_samping) IS DISTINCT FROM 'array' OR jsonb_array_length(p_samping)>20
 OR p_dasar IS NULL OR p_dasar<>btrim(p_dasar) OR length(p_dasar)>480 OR p_dasar~'[[:cntrl:]]'
 OR((jsonb_array_length(p_samping)>0 OR jsonb_array_length(p_base->'formula'->'snapshot'->'hasil_samping')>0) AND p_dasar='') THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi dasar alokasi biaya dan paling banyak 20 hasil samping';END IF;
 FOR raw IN SELECT value FROM jsonb_array_elements(p_samping) LOOP
 IF jsonb_typeof(raw) IS DISTINCT FROM 'object' OR NOT(raw?&ARRAY['produk','satuan','jumlah','nilai']) OR raw-ARRAY['produk','satuan','jumlah','nilai']::text[]<>'{}'
 OR jsonb_typeof(raw->'jumlah') IS DISTINCT FROM 'string' OR raw->>'jumlah'!~'^[0-9]{1,10}([.][0-9]{1,6})?$'
 OR jsonb_typeof(raw->'nilai') IS DISTINCT FROM 'number' OR raw->>'nilai'!~'^[0-9]{1,15}$'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi jumlah dan nilai biaya total setiap hasil samping; nol harus ditulis, bukan kosong';END IF;
 q:=(raw->>'jumlah')::numeric;v:=(raw->>'nilai')::numeric;
 IF q>1000000000 OR v>100000000000000 OR(q=0 AND v<>0) THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Hasil nol harus berbiaya nol; periksa batas jumlah/nilai';END IF;
 side_total:=side_total+v;
 END LOOP;
 IF side_total>total THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah alokasi hasil samping melebihi biaya bahan dan biaya produksi aktual';END IF;
 IF EXISTS(SELECT FROM jsonb_array_elements(p_samping) WHERE(value->>'produk')::uuid=(p_base->'formula'->>'produk')::uuid)
 OR EXISTS(SELECT FROM jsonb_array_elements(p_samping) GROUP BY(value->>'produk')::uuid HAVING count(*)>1) THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='SKU hasil harus berbeda: jangan ulangi hasil utama atau hasil samping yang sama';END IF;
 IF EXISTS(SELECT FROM jsonb_array_elements(p_base->'formula'->'snapshot'->'hasil_samping') f WHERE NOT EXISTS(SELECT FROM jsonb_array_elements(p_samping) a WHERE(a.value->>'produk')::uuid=(f.value->>'produk')::uuid)) THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tentukan setiap hasil samping formula: isi jumlah dan biaya, atau tulis nol/nol bila tidak dihasilkan';END IF;
 state:=lajur._state_biaya29(t,p_cost_before);
 FOR raw IN SELECT value FROM jsonb_array_elements(jsonb_build_array(jsonb_build_object('produk',p_base->'formula'->>'produk','satuan',p_base->>'satuan_hasil','jumlah',p_base->>'jumlah_hasil','nilai',total-side_total))||p_samping) LOOP
 idx:=idx+1;q:=(raw->>'jumlah')::numeric;v:=(raw->>'nilai')::numeric;
 IF q=0 THEN
 meta:=lajur.baris_manufaktur28(t,(raw->>'produk')::uuid,raw->>'satuan','0',(p_base->'formula'->>'produk')::uuid,(p_base->'formula'->>'revisi')::integer,false);qb:=0;
 meta:=meta||jsonb_build_object('jumlah','0','jumlah_dasar','0','nilai',0,'urutan_hasil',idx,'peran','samping','tidak_dihasilkan',true);
 ELSE
 meta:=CASE WHEN idx=0 THEN p_base->'hasil_meta' ELSE lajur.snapshot_barang_stok26(t,(raw->>'produk')::uuid,raw->>'satuan') END;
 qb:=lajur.konversi_jumlah_stok26(q,(meta->>'rasio_satuan')::numeric,(meta->>'rasio_dasar')::numeric);
 bs:=lajur._saldo_transfer25(t,p_gudang,(raw->>'produk')::uuid,p_id,p_before);
 IF(bs->>'terakhir')::date>p_hari THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Ada aktivitas hasil lebih baru; periksa tanggal konversi';END IF;
 IF((bs->>'jumlah')::numeric,(bs->>'nilai')::numeric) IS DISTINCT FROM(
 (SELECT coalesce(sum((value->>'jumlah')::numeric),0) FROM jsonb_array_elements(state) WHERE(value->>'gudang',value->>'produk')=(p_gudang::text,(raw->>'produk')::uuid::text)),
 (SELECT coalesce(sum((value->>'nilai')::numeric),0) FROM jsonb_array_elements(state) WHERE(value->>'gudang',value->>'produk')=(p_gudang::text,(raw->>'produk')::uuid::text))) THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Dasar biaya hasil tidak cocok dengan ledger stok; rekonsiliasi dahulu';END IF;
 SELECT coalesce(sum((value->>'jumlah_dasar')::numeric),0),coalesce(sum((value->>'nilai')::numeric),0) INTO self_q,self_v FROM jsonb_array_elements(p_base->'bahan') WHERE(value->>'produk')::uuid=(raw->>'produk')::uuid;
 meta:=meta||jsonb_build_object('jumlah',trim_scale(q)::text,'jumlah_dasar',trim_scale(qb)::text,'nilai',v,'urutan_hasil',idx,'peran',CASE WHEN idx=0 THEN 'utama' ELSE 'samping' END,'saldo',bs,
 'sesudah_jumlah',trim_scale((bs->>'jumlah')::numeric-self_q+qb)::text,'sesudah_nilai',((bs->>'nilai')::numeric-self_v+v)::text);
 END IF;
 all_out:=all_out||jsonb_build_array(meta);IF idx>0 THEN sides:=sides||jsonb_build_array(meta);END IF;
 END LOOP;
 WITH rawlines AS(SELECT value->>'akun_persediaan' kode,(value->>'nilai')::numeric signed FROM jsonb_array_elements(all_out) WHERE(value->>'jumlah_dasar')::numeric>0
 UNION ALL SELECT value->>'akun_persediaan',-(value->>'nilai')::numeric FROM jsonb_array_elements(p_base->'bahan')
 UNION ALL SELECT value->>'akun',-(value->>'nilai')::numeric FROM jsonb_array_elements(p_base->'biaya')),grouped AS(SELECT kode,sum(signed)v FROM rawlines GROUP BY kode HAVING sum(signed)<>0)
 SELECT coalesce(jsonb_agg(jsonb_build_object('akun',grouped.kode,'nama',r.nama,'debit',greatest(grouped.v,0),'kredit',greatest(-grouped.v,0)) ORDER BY grouped.kode),'[]') INTO jlines FROM grouped JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(t,grouped.kode);
 RETURN(p_base-ARRAY['hasil_meta','jumlah_hasil','jumlah_dasar_hasil','satuan_hasil'])||jsonb_build_object('kontrak','konversi-multioutput30-v1','hasil',all_out->0,'hasil_samping',sides,'semua_hasil',all_out,
 'alokasi',jsonb_build_object('mode','NILAI_SAMPING_EKSPLISIT_SISA_UTAMA_V1','dasar',p_dasar,'total_samping',side_total,'nilai_utama',total-side_total),'jurnal',jlines);
END $$;
CREATE FUNCTION lajur._snapshot_konversi30(p_id uuid,p_gudang uuid,p_hari date,p_produk uuid,p_revisi integer,p_ref text,p_jumlah numeric,p_satuan text,p_bahan jsonb,p_biaya jsonb,p_samping jsonb,p_dasar text,p_before bigint,p_cost_before bigint)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT lajur._hasil_konversi30(lajur._basis_konversi30(p_id,p_gudang,p_hari,p_produk,p_revisi,p_ref,p_jumlah,p_satuan,p_bahan,p_biaya,p_before,p_cost_before,false),p_id,p_gudang,p_hari,p_before,p_cost_before,p_samping,p_dasar)
$$;
CREATE FUNCTION lajur.snapshot_konversi30(p_id uuid,p_gudang uuid,p_hari date,p_produk uuid,p_revisi integer,p_ref text,p_jumlah numeric,p_satuan text,p_bahan jsonb,p_biaya jsonb,p_samping jsonb,p_dasar text)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT lajur._snapshot_konversi30(p_id,p_gudang,p_hari,p_produk,p_revisi,p_ref,p_jumlah,p_satuan,p_bahan,p_biaya,p_samping,p_dasar,NULL,NULL)
$$;
CREATE FUNCTION lajur.kutip_biaya_konversi30(p_id uuid,p_gudang uuid,p_hari date,p_produk uuid,p_revisi integer,p_ref text,p_jumlah numeric,p_satuan text,p_bahan jsonb,p_biaya jsonb)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT(lajur._basis_konversi30(p_id,p_gudang,p_hari,p_produk,p_revisi,p_ref,p_jumlah,p_satuan,p_bahan,p_biaya,NULL,NULL,false)-ARRAY['hasil_meta','jumlah_hasil','jumlah_dasar_hasil','satuan_hasil'])||jsonb_build_object('partial',true,'kind','biaya','posting_ready',false)
$$;

CREATE FUNCTION lajur.simpan_konversi30(p_id uuid,p_key uuid,p_fp text,p_gudang uuid,p_hari date,p_produk uuid,p_revisi integer,p_ref text,p_jumlah numeric,p_satuan text,p_bahan jsonb,p_biaya jsonb,p_samping jsonb,p_dasar text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;body jsonb;known lajur.konversi_produk%ROWTYPE;ids uuid[];mk bigint;h integer;pid uuid;snap jsonb;lines jsonb;item jsonb;
 j uuid;n bigint;num bigint;year smallint;idx smallint:=0;
BEGIN
 PERFORM lajur.awal_manufaktur28();PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 body:=jsonb_build_object('id',p_id,'permintaan',p_key,'fingerprint',p_fp,'gudang',p_gudang,'tanggal',p_hari,'produk',p_produk,'revisi',p_revisi,'referensi',p_ref,'jumlah',p_jumlah,'satuan',p_satuan,'bahan',p_bahan,'biaya',p_biaya,'samping',p_samping,'dasar',p_dasar,'kontrak','konversi-multioutput30-v1');
 SELECT * INTO known FROM lajur.konversi_produk WHERE perusahaan_id=t AND(id=p_id OR permintaan_id=p_key);
 IF known.id IS NOT NULL THEN IF(known.id,known.permintaan_id,known.pengguna_id,known.payload) IS DISTINCT FROM(p_id,p_key,a,body) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas konversi sudah digunakan dengan isian berbeda';END IF;RETURN known.id;END IF;
 IF p_id IS NULL OR p_key IS NULL OR p_id=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas/fingerprint konversi tidak valid';END IF;
 PERFORM lajur.kunci_request_stok26(t,ARRAY[p_key]);
 SELECT * INTO known FROM lajur.konversi_produk WHERE perusahaan_id=t AND(id=p_id OR permintaan_id=p_key);
 IF known.id IS NOT NULL THEN IF(known.id,known.permintaan_id,known.pengguna_id,known.payload) IS NOT DISTINCT FROM(p_id,p_key,a,body) THEN RETURN known.id;END IF;
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan';END IF;
 PERFORM lajur.validasi_request_stok26(t,ARRAY[p_key]);PERFORM lajur.kunci_dokumen_stok26(t,ARRAY[p_id],ARRAY[]::uuid[]);
 SELECT array_agg(DISTINCT id ORDER BY id) INTO ids FROM(SELECT p_produk id UNION ALL SELECT(value->>'produk')::uuid FROM jsonb_array_elements(p_bahan) UNION ALL SELECT(value->>'produk')::uuid FROM jsonb_array_elements(p_samping))v;
 FOR mk IN SELECT DISTINCT k FROM(SELECT hashtextextended(t::text||p_gudang::text,22) k UNION ALL SELECT hashtextextended(t::text||x::text,5) FROM unnest(ids)x)v ORDER BY k LOOP PERFORM pg_advisory_xact_lock(mk);END LOOP;
 PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,p_gudang) FOR UPDATE;
 FOREACH pid IN ARRAY ids LOOP
 PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(t,pid) FOR UPDATE;
 PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,pid) FOR UPDATE;
 END LOOP;
 FOR h IN SELECT DISTINCT hashtext(t::text||'/'||p_gudang::text||'/'||x::text) FROM unnest(ids)x ORDER BY 1 LOOP PERFORM pg_advisory_xact_lock(7146092,h);END LOOP;
 snap:=lajur.snapshot_konversi30(p_id,p_gudang,p_hari,p_produk,p_revisi,p_ref,p_jumlah,p_satuan,p_bahan,p_biaya,p_samping,p_dasar);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Formula, stok atau konteks berubah; periksa dampak terbaru';END IF;
 SELECT coalesce(jsonb_agg(value-'nama' ORDER BY value->>'akun'),'[]') INTO lines FROM jsonb_array_elements(snap->'jurnal');
 IF jsonb_array_length(lines)>0 THEN
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(p_id,t,a,'Konversi produk · '||(snap->'hasil'->>'nama'),lines);
 j:=lajur.posting_draf(p_id,1,p_hari,p_key);
 END IF;
 INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1) ON CONFLICT(perusahaan_id) DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO n;
 IF snap IS DISTINCT FROM lajur._snapshot_konversi30(p_id,p_gudang,p_hari,p_produk,p_revisi,p_ref,p_jumlah,p_satuan,p_bahan,p_biaya,p_samping,p_dasar,n,NULL) THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Urutan stok berubah sebelum konversi dicatat';END IF;
 year:=extract(year FROM p_hari)::smallint;
 INSERT INTO lajur.nomor_konversi_produk AS c VALUES(t,year,1) ON CONFLICT(perusahaan_id,tahun) DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO num;
 INSERT INTO lajur.konversi_produk VALUES(t,p_id,'KP-'||lpad(year::text,4,'0')||'-'||num::text,n,p_hari,p_gudang,p_produk,p_revisi,p_ref,snap,body,j,p_key,a,CURRENT_TIMESTAMP);
 FOR item IN SELECT value FROM jsonb_array_elements(snap->'bahan') LOOP idx:=idx+1;
 INSERT INTO lajur.item_konversi_produk VALUES(t,p_id,idx,'bahan',(item->>'produk')::uuid,(item->>'jumlah_dasar')::numeric,(item->>'nilai')::bigint,item->>'akun_persediaan',item);END LOOP;
 FOR item IN SELECT value FROM jsonb_array_elements(snap->'semua_hasil') WHERE(value->>'jumlah_dasar')::numeric>0 LOOP
 INSERT INTO lajur.item_konversi_produk VALUES(t,p_id,21+(item->>'urutan_hasil')::smallint,'hasil',(item->>'produk')::uuid,(item->>'jumlah_dasar')::numeric,(item->>'nilai')::bigint,item->>'akun_persediaan',item);END LOOP;
 PERFORM lajur._catat_biaya29(t,'konversi',p_id,'masuk',p_hari);
 RETURN p_id;
END $$;
CREATE FUNCTION lajur._bukti_konversi30(p_t uuid,p_id uuid) RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h lajur.konversi_produk%ROWTYPE;cost_n bigint;snap jsonb;expected jsonb;actual jsonb;jlines jsonb;req uuid;
BEGIN
 SELECT * INTO STRICT h FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(p_t,p_id);
 SELECT ordinal INTO STRICT cost_n FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg)=(h.perusahaan_id,'konversi',h.id,'masuk');
 snap:=lajur._snapshot_konversi30(h.id,h.gudang_id,h.tanggal,h.produk_id,h.revisi_formula,h.referensi,(h.payload->>'jumlah')::numeric,h.payload->>'satuan',h.payload->'bahan',h.payload->'biaya',h.payload->'samping',h.payload->>'dasar',h.ordinal,cost_n);
 IF h.waktu<>CURRENT_TIMESTAMP OR h.snapshot IS DISTINCT FROM snap OR h.pengguna_id<>(SELECT pengguna_id FROM lajur.konteks()) OR h.payload->>'fingerprint' IS DISTINCT FROM encode(sha256(convert_to(snap::text,'UTF8')),'hex')
 OR h.payload IS DISTINCT FROM jsonb_build_object('id',h.id,'permintaan',h.permintaan_id,'fingerprint',h.payload->>'fingerprint','gudang',h.gudang_id,'tanggal',h.tanggal,'produk',h.produk_id,'revisi',h.revisi_formula,'referensi',h.referensi,'jumlah',(h.payload->>'jumlah')::numeric,'satuan',h.payload->>'satuan','bahan',h.payload->'bahan','biaya',h.payload->'biaya','samping',h.payload->'samping','dasar',h.payload->>'dasar','kontrak','konversi-multioutput30-v1') THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot/identitas konversi tidak sesuai';END IF;
 SELECT jsonb_agg(jsonb_build_object('urutan',n,'jenis','bahan','produk',value->>'produk','jumlah',value->>'jumlah_dasar','nilai',(value->>'nilai')::bigint,'akun',value->>'akun_persediaan','snapshot',value) ORDER BY n) INTO expected FROM jsonb_array_elements(snap->'bahan') WITH ORDINALITY r(value,n);
 expected:=expected||(SELECT jsonb_agg(jsonb_build_object('urutan',21+(value->>'urutan_hasil')::smallint,'jenis','hasil','produk',(value->>'produk')::uuid,'jumlah',value->>'jumlah_dasar','nilai',(value->>'nilai')::bigint,'akun',value->>'akun_persediaan','snapshot',value) ORDER BY(value->>'urutan_hasil')::integer) FROM jsonb_array_elements(snap->'semua_hasil') WHERE(value->>'jumlah_dasar')::numeric>0);
 SELECT jsonb_agg(jsonb_build_object('urutan',urutan,'jenis',jenis,'produk',produk_id,'jumlah',trim_scale(jumlah_dasar)::text,'nilai',nilai,'akun',akun_persediaan,'snapshot',snapshot) ORDER BY urutan) INTO actual FROM lajur.item_konversi_produk WHERE(perusahaan_id,dokumen_id)=(h.perusahaan_id,h.id);
 IF expected IS DISTINCT FROM actual THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Item konversi tidak sesuai snapshot';END IF;
 IF jsonb_array_length(snap->'jurnal')=0 THEN
 IF h.jurnal_id IS NOT NULL OR EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id)=(h.perusahaan_id,h.id)) THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Konversi neto nol tidak membuat jurnal buatan';END IF;
 ELSE
 SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',debit,'kredit',kredit) ORDER BY akun) INTO jlines FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(h.perusahaan_id,h.jurnal_id);
 SELECT jsonb_agg(value-'nama' ORDER BY value->>'akun') INTO expected FROM jsonb_array_elements(snap->'jurnal');
 IF h.jurnal_id IS DISTINCT FROM h.id OR jlines IS DISTINCT FROM expected OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id,tanggal)=(h.perusahaan_id,h.id,h.tanggal)) THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal konversi tidak sesuai dampak persediaan/biaya';END IF;
 END IF;
 IF split_part(h.nomor,'-',2)::integer<>extract(year FROM h.tanggal)::integer
 OR(SELECT terakhir FROM lajur.nomor_konversi_produk WHERE(perusahaan_id,tahun)=(h.perusahaan_id,extract(year FROM h.tanggal)::smallint))
 IS DISTINCT FROM(SELECT max(split_part(nomor,'-',3)::bigint) FROM lajur.konversi_produk WHERE perusahaan_id=h.perusahaan_id AND extract(year FROM tanggal)=extract(year FROM h.tanggal))
 OR(SELECT count(*) FROM lajur.konversi_produk WHERE perusahaan_id=h.perusahaan_id AND extract(year FROM tanggal)=extract(year FROM h.tanggal))
 IS DISTINCT FROM(SELECT max(split_part(nomor,'-',3)::bigint) FROM lajur.konversi_produk WHERE perusahaan_id=h.perusahaan_id AND extract(year FROM tanggal)=extract(year FROM h.tanggal)) THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nomor konversi tidak sesuai tahun atau urutan tanpa celah';END IF;
 PERFORM lajur.jaga_urutan_fisik26(h.perusahaan_id,h.ordinal);PERFORM lajur._kontrol_biaya29(h.perusahaan_id);RETURN;
END $$;
CREATE OR REPLACE FUNCTION lajur.jaga_konversi29() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h lajur.konversi_produk%ROWTYPE;cost_n bigint;snap jsonb;expected jsonb;actual jsonb;jlines jsonb;req uuid;
BEGIN
 SELECT * INTO STRICT h FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(NEW.perusahaan_id,(to_jsonb(NEW)->>CASE WHEN TG_TABLE_NAME='konversi_produk' THEN 'id' ELSE 'dokumen_id' END)::uuid);
 IF h.payload?'kontrak' AND h.payload->>'kontrak' IS DISTINCT FROM 'konversi-multioutput30-v1' THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kontrak konversi tidak dikenal';END IF;
 IF h.payload->>'kontrak'='konversi-multioutput30-v1' THEN PERFORM lajur._bukti_konversi30(h.perusahaan_id,h.id);RETURN NULL;END IF;
 SELECT ordinal INTO STRICT cost_n FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg)=(h.perusahaan_id,'konversi',h.id,'masuk');
 snap:=lajur._snapshot_konversi29(h.id,h.gudang_id,h.tanggal,h.produk_id,h.revisi_formula,h.referensi,(h.payload->>'jumlah')::numeric,h.payload->>'satuan',h.payload->'bahan',h.payload->'biaya',h.ordinal,cost_n);
 IF h.waktu<>CURRENT_TIMESTAMP OR h.snapshot IS DISTINCT FROM snap OR h.pengguna_id<>(SELECT pengguna_id FROM lajur.konteks()) OR h.payload->>'fingerprint' IS DISTINCT FROM encode(sha256(convert_to(snap::text,'UTF8')),'hex')
 OR h.payload IS DISTINCT FROM jsonb_build_object('id',h.id,'permintaan',h.permintaan_id,'fingerprint',h.payload->>'fingerprint','gudang',h.gudang_id,'tanggal',h.tanggal,'produk',h.produk_id,'revisi',h.revisi_formula,'referensi',h.referensi,'jumlah',(h.payload->>'jumlah')::numeric,'satuan',h.payload->>'satuan','bahan',h.payload->'bahan','biaya',h.payload->'biaya') THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot/identitas konversi tidak sesuai';END IF;
 SELECT jsonb_agg(jsonb_build_object('urutan',n,'jenis','bahan','produk',value->>'produk','jumlah',value->>'jumlah_dasar','nilai',(value->>'nilai')::bigint,'akun',value->>'akun_persediaan','snapshot',value) ORDER BY n) INTO expected FROM jsonb_array_elements(snap->'bahan') WITH ORDINALITY r(value,n);
 expected:=expected||jsonb_build_array(jsonb_build_object('urutan',21,'jenis','hasil','produk',h.produk_id,'jumlah',snap->'hasil'->>'jumlah_dasar','nilai',(snap->'hasil'->>'nilai')::bigint,'akun',snap->'hasil'->>'akun_persediaan','snapshot',snap->'hasil'));
 SELECT jsonb_agg(jsonb_build_object('urutan',urutan,'jenis',jenis,'produk',produk_id,'jumlah',trim_scale(jumlah_dasar)::text,'nilai',nilai,'akun',akun_persediaan,'snapshot',snapshot) ORDER BY urutan) INTO actual FROM lajur.item_konversi_produk WHERE(perusahaan_id,dokumen_id)=(h.perusahaan_id,h.id);
 IF expected IS DISTINCT FROM actual THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Item konversi tidak sesuai snapshot';END IF;
 IF jsonb_array_length(snap->'jurnal')=0 THEN
 IF h.jurnal_id IS NOT NULL OR EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id)=(h.perusahaan_id,h.id)) THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Konversi neto nol tidak membuat jurnal buatan';END IF;
 ELSE
 SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',debit,'kredit',kredit) ORDER BY akun) INTO jlines FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(h.perusahaan_id,h.jurnal_id);
 SELECT jsonb_agg(value-'nama' ORDER BY value->>'akun') INTO expected FROM jsonb_array_elements(snap->'jurnal');
 IF h.jurnal_id IS DISTINCT FROM h.id OR jlines IS DISTINCT FROM expected OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id,tanggal)=(h.perusahaan_id,h.id,h.tanggal)) THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal konversi tidak sesuai dampak persediaan/biaya';END IF;
 END IF;
 IF split_part(h.nomor,'-',2)::integer<>extract(year FROM h.tanggal)::integer
 OR(SELECT terakhir FROM lajur.nomor_konversi_produk WHERE(perusahaan_id,tahun)=(h.perusahaan_id,extract(year FROM h.tanggal)::smallint))
 IS DISTINCT FROM(SELECT max(split_part(nomor,'-',3)::bigint) FROM lajur.konversi_produk WHERE perusahaan_id=h.perusahaan_id AND extract(year FROM tanggal)=extract(year FROM h.tanggal))
 OR(SELECT count(*) FROM lajur.konversi_produk WHERE perusahaan_id=h.perusahaan_id AND extract(year FROM tanggal)=extract(year FROM h.tanggal))
 IS DISTINCT FROM(SELECT max(split_part(nomor,'-',3)::bigint) FROM lajur.konversi_produk WHERE perusahaan_id=h.perusahaan_id AND extract(year FROM tanggal)=extract(year FROM h.tanggal)) THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nomor konversi tidak sesuai tahun atau urutan tanpa celah';END IF;
 PERFORM lajur.jaga_urutan_fisik26(h.perusahaan_id,h.ordinal);PERFORM lajur._kontrol_biaya29(h.perusahaan_id);RETURN NULL;
END $$;

DO $acl$ DECLARE f record;BEGIN
 FOR f IN SELECT oid::regprocedure signature FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname IN('_basis_konversi30','_hasil_konversi30','_snapshot_konversi30','_bukti_konversi30','snapshot_konversi30','simpan_konversi30','kutip_biaya_konversi30') LOOP
 EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b',f.signature);END LOOP;
END $acl$;
GRANT EXECUTE ON FUNCTION lajur.kutip_biaya_konversi30(uuid,uuid,date,uuid,integer,text,numeric,text,jsonb,jsonb),
 lajur.snapshot_konversi30(uuid,uuid,date,uuid,integer,text,numeric,text,jsonb,jsonb,jsonb,text),
 lajur.simpan_konversi30(uuid,uuid,text,uuid,date,uuid,integer,text,numeric,text,jsonb,jsonb,jsonb,text) TO lajur_pilot_a,lajur_pilot_b;

