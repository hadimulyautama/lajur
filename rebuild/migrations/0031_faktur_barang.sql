-- Credit goods invoice: delivery/control/unconditional right and invoice on the same day.
-- Single SKU/warehouse; no VAT, payment, correction, return, or external integration.
CREATE TABLE lajur.nomor_faktur_barang(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),tahun smallint NOT NULL CHECK(tahun BETWEEN 1 AND 9999),
 terakhir bigint NOT NULL CHECK(terakhir>0),PRIMARY KEY(perusahaan_id,tahun)
);
CREATE TABLE lajur.faktur_barang_stok(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,nomor text NOT NULL CHECK(nomor~'^FB-[0-9]{4}-[1-9][0-9]*$'),
 ordinal bigint NOT NULL CHECK(ordinal>0),gudang_id uuid NOT NULL,pelanggan_id uuid NOT NULL,
 tanggal date NOT NULL CHECK(isfinite(tanggal)),jatuh_tempo date NOT NULL CHECK(isfinite(jatuh_tempo) AND jatuh_tempo>=tanggal),
 akun_piutang text NOT NULL,referensi text NOT NULL CHECK(referensi=btrim(referensi) AND length(referensi)<=240 AND referensi!~'[[:cntrl:]]' AND referensi!~U&'[\007F-\009F]'),
 total bigint NOT NULL CHECK(total BETWEEN 1 AND 100000000000000),total_hpp bigint NOT NULL CHECK(total_hpp BETWEEN 0 AND 100000000000000),
 jurnal_id uuid NOT NULL,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 payload jsonb NOT NULL,snapshot jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,ordinal),UNIQUE(perusahaan_id,nomor),UNIQUE(perusahaan_id,jurnal_id),
 FOREIGN KEY(perusahaan_id,gudang_id) REFERENCES lajur.gudang(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pelanggan_id) REFERENCES lajur.kontak(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_piutang) REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK(jurnal_id=id AND id<>permintaan_id AND total::numeric+total_hpp::numeric<=100000000000000)
);
CREATE INDEX faktur_barang_daftar ON lajur.faktur_barang_stok(perusahaan_id,tanggal DESC,ordinal DESC);
CREATE INDEX faktur_barang_aging ON lajur.faktur_barang_stok(perusahaan_id,jatuh_tempo,id);
CREATE TABLE lajur.item_faktur_barang_stok(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,urutan smallint NOT NULL CHECK(urutan=1),produk_id uuid NOT NULL,
 satuan text NOT NULL,jumlah numeric NOT NULL CHECK(jumlah>0 AND jumlah<=1000000000 AND scale(jumlah)<=6),
 rasio_satuan numeric NOT NULL CHECK(rasio_satuan>0 AND rasio_satuan<=1000000000 AND scale(rasio_satuan)<=6),
 rasio_dasar numeric NOT NULL CHECK(rasio_dasar>0 AND rasio_dasar<=1000000000 AND scale(rasio_dasar)<=6),
 jumlah_dasar numeric NOT NULL CHECK(jumlah_dasar>0 AND jumlah_dasar<=1000000000 AND scale(jumlah_dasar)<=6),
 harga numeric NOT NULL CHECK(harga>=0 AND harga<=1000000000000 AND scale(harga)<=2),
 nilai bigint NOT NULL CHECK(nilai BETWEEN 1 AND 100000000000000),hpp bigint NOT NULL CHECK(hpp BETWEEN 0 AND 100000000000000),
 akun_pendapatan text NOT NULL,akun_persediaan text NOT NULL,akun_hpp text NOT NULL,snapshot jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,urutan),
 FOREIGN KEY(perusahaan_id,dokumen_id) REFERENCES lajur.faktur_barang_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,produk_id) REFERENCES lajur.profil_persediaan(perusahaan_id,produk_id),
 FOREIGN KEY(perusahaan_id,satuan) REFERENCES lajur.satuan(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_pendapatan) REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_persediaan) REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_hpp) REFERENCES lajur.rekening(perusahaan_id,kode)
);
DO $rls$ DECLARE tab text;BEGIN
 FOREACH tab IN ARRAY ARRAY['nomor_faktur_barang','faktur_barang_stok','item_faktur_barang_stok'] LOOP
 EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',tab);
 EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',tab);
 EXECUTE format('CREATE POLICY batas_perusahaan ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',tab);
 IF tab<>'nomor_faktur_barang' THEN EXECUTE format('CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',tab);END IF;
 EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC',tab);END LOOP;
END $rls$;

CREATE FUNCTION lajur._normalisasi_faktur_barang31(p_item jsonb) RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE r jsonb;q numeric;price numeric;v numeric;
BEGIN
 IF jsonb_typeof(p_item) IS DISTINCT FROM 'array' OR jsonb_array_length(p_item)<>1 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Faktur Barang tahap ini memuat tepat satu barang dari satu gudang';END IF;
 r:=p_item->0;
 IF jsonb_typeof(r) IS DISTINCT FROM 'object' OR NOT(r?&ARRAY['produk','satuan','jumlah','harga','pendapatan'])
 OR r-ARRAY['produk','satuan','jumlah','harga','pendapatan']::text[]<>'{}'
 OR EXISTS(SELECT FROM jsonb_each(r) e WHERE jsonb_typeof(e.value)<>'string')
 OR r->>'jumlah'!~'^[0-9]{1,10}([.][0-9]{1,6})?$' OR r->>'harga'!~'^[0-9]{1,13}([.][0-9]{1,2})?$'
 OR r->>'satuan'!~'^[a-z0-9][a-z0-9_-]{0,23}$' THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa barang, satuan, jumlah enam desimal dan harga dua desimal; HPP dihitung server';END IF;
 q:=(r->>'jumlah')::numeric;price:=(r->>'harga')::numeric;v:=round(q*price*100);
 IF q<=0 OR q>1000000000 OR price<0 OR price>1000000000000 OR v<1 OR v>100000000000000 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai baris penjualan setelah pembulatan minimal Rp0,01 dan dalam batas jurnal';END IF;
 RETURN jsonb_build_array(jsonb_build_object('produk',(r->>'produk')::uuid,'satuan',r->>'satuan','jumlah',trim_scale(q)::text,
 'harga',trim_scale(price)::text,'pendapatan',r->>'pendapatan'));
END $$;

CREATE FUNCTION lajur._snapshot_faktur_barang31(p_id uuid,p_gudang uuid,p_pelanggan uuid,p_hari date,p_jatuh date,p_ar text,p_ref text,p_item jsonb,p_before bigint,p_cost_before bigint)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;k lajur.kebijakan_biaya_stok%ROWTYPE;g lajur.gudang%ROWTYPE;c lajur.kontak%ROWTYPE;
 canon jsonb;r jsonb;meta jsonb;bs jsonb;state jsonb;used jsonb;periods jsonb;lines jsonb;q numeric;qb numeric;price numeric;v numeric;hpp numeric;item jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();canon:=lajur._normalisasi_faktur_barang31(p_item);r:=canon->0;
 IF p_id IS NULL OR p_gudang IS NULL OR p_pelanggan IS NULL OR p_hari IS NULL OR NOT isfinite(p_hari) OR p_hari<'0001-01-01' OR p_hari>'9999-12-31'
 OR p_jatuh IS NULL OR NOT isfinite(p_jatuh) OR p_jatuh<p_hari OR p_jatuh>'9999-12-31' OR p_ar IS NULL OR p_ref IS NULL
 OR p_ref<>btrim(p_ref) OR length(p_ref)>240 OR p_ref~'[[:cntrl:]]' OR p_ref~U&'[\007F-\009F]' THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa gudang, pelanggan, tanggal penyerahan/faktur, jatuh tempo dan referensi';END IF;
 SELECT * INTO k FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;
 IF k.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih dan aktifkan metode biaya di Pengaturan sebelum menjual barang stok';END IF;
 PERFORM lajur._batas_biaya29(t,p_hari,NULL,'penjualan',p_before);
 SELECT * INTO g FROM lajur.gudang WHERE(perusahaan_id,id)=(t,p_gudang) AND aktif;
 SELECT * INTO c FROM lajur.kontak WHERE(perusahaan_id,id)=(t,p_pelanggan) AND aktif AND 'pelanggan'=ANY(tipe);
 IF g.id IS NULL OR c.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih gudang dan pelanggan aktif milik perusahaan';END IF;
 IF NOT lajur.akun_faktur_jasa(t,p_ar,'piutang') OR EXISTS(SELECT FROM lajur.profil_persediaan WHERE perusahaan_id=t AND akun_persediaan=p_ar)
 OR EXISTS(SELECT FROM lajur.peristiwa_stok WHERE perusahaan_id=t AND akun_persediaan=p_ar) THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun kontrol piutang yang sah dan terpisah dari akun persediaan';END IF;
 IF NOT lajur.akun_faktur_jasa(t,r->>'pendapatan','pendapatan') THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun pendapatan kredit aktif yang dapat diposting';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka) ORDER BY id) INTO periods FROM lajur.periode WHERE perusahaan_id=t AND p_hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal penyerahan/faktur harus dalam tepat satu periode terbuka';END IF;
 meta:=lajur.snapshot_barang_stok26(t,(r->>'produk')::uuid,r->>'satuan');
 IF NOT EXISTS(SELECT FROM lajur.produk WHERE(perusahaan_id,id)=(t,(r->>'produk')::uuid) AND dijual) THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Barang ini belum diaktifkan untuk dijual';END IF;
 q:=(r->>'jumlah')::numeric;price:=(r->>'harga')::numeric;v:=round(q*price*100);
 qb:=lajur.konversi_jumlah_stok26(q,(meta->>'rasio_satuan')::numeric,(meta->>'rasio_dasar')::numeric);
 bs:=lajur._saldo_transfer25(t,p_gudang,(r->>'produk')::uuid,p_id,p_before);
 IF(bs->>'terakhir')::date>p_hari THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada aktivitas stok setelah tanggal penyerahan/faktur; periksa tanggal';END IF;
 IF(bs->>'jumlah')::numeric<qb THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE=format('Stok %s di gudang %s tidak cukup: perlu %s %s, tersedia %s %s',meta->>'sku',g.kode,replace(trim_scale(qb)::text,'.',','),meta->>'dasar',replace(bs->>'jumlah','.',','),meta->>'dasar');END IF;
 state:=lajur._state_biaya29(t,p_cost_before);
 IF((bs->>'jumlah')::numeric,(bs->>'nilai')::numeric) IS DISTINCT FROM(
 (SELECT coalesce(sum((value->>'jumlah')::numeric),0) FROM jsonb_array_elements(state) WHERE(value->>'gudang',value->>'produk')=(p_gudang::text,r->>'produk')),
 (SELECT coalesce(sum((value->>'nilai')::numeric),0) FROM jsonb_array_elements(state) WHERE(value->>'gudang',value->>'produk')=(p_gudang::text,r->>'produk'))) THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Dasar HPP tidak cocok dengan ledger stok; periksa rekonsiliasi';END IF;
 used:=lajur._pakai_biaya29(state,p_gudang,(r->>'produk')::uuid,qb,k.metode);hpp:=(used->>'nilai')::numeric;
 IF v+hpp>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Gabungan nilai penjualan dan HPP melebihi batas jurnal';END IF;
 WITH rawlines AS(
 SELECT p_ar kode,v signed UNION ALL SELECT r->>'pendapatan',-v
 UNION ALL SELECT meta->>'akun_hpp',hpp UNION ALL SELECT meta->>'akun_persediaan',-hpp),
 grouped AS(SELECT kode,sum(signed) signed FROM rawlines GROUP BY kode HAVING sum(signed)<>0)
 SELECT jsonb_agg(jsonb_build_object('akun',x.kode,'nama',rekening.nama,'debit',greatest(x.signed,0),'kredit',greatest(-x.signed,0)) ORDER BY x.kode)
 INTO lines FROM grouped x JOIN lajur.rekening rekening ON(rekening.perusahaan_id,rekening.kode)=(t,x.kode);
 item:=meta||jsonb_build_object('urutan',1,'jumlah',trim_scale(q)::text,'harga',trim_scale(price)::text,'jumlah_dasar',trim_scale(qb)::text,
 'pendapatan',r->>'pendapatan','nama_pendapatan',(SELECT nama FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,r->>'pendapatan')),
 'nilai',v,'hpp',hpp,'saldo',bs,'sesudah_jumlah',trim_scale((bs->>'jumlah')::numeric-qb)::text,
 'sesudah_nilai',((bs->>'nilai')::numeric-hpp)::text,'sumber',used->'alokasi');
 RETURN jsonb_build_object('kontrak','faktur-barang31-v1','id',p_id,'perusahaan',t,'pengguna',a,'tanggal',p_hari,'jatuh_tempo',p_jatuh,'referensi',p_ref,
 'cakupan','penyerahan-kendali-hak-tagih-dan-faktur-bersamaan','cara_bayar','terutang','ppn',false,'periode',periods,
 'gudang',jsonb_build_object('id',g.id,'kode',g.kode,'nama',g.nama,'revisi',g.revisi,'lokasi_fisik',g.lokasi_fisik),
 'pelanggan',jsonb_build_object('id',c.id,'nama',c.nama,'revisi',c.revisi),
 'akun_piutang',p_ar,'nama_piutang',(SELECT nama FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,p_ar)),
 'metode',k.metode,'kebijakan',k.id,'algoritme','remaining-halfup-lastcarry-v1','item',jsonb_build_array(item),'total',v,'total_hpp',hpp,'jurnal',lines);
END $$;

CREATE FUNCTION lajur.snapshot_faktur_barang31(p_id uuid,p_gudang uuid,p_pelanggan uuid,p_hari date,p_jatuh date,p_ar text,p_ref text,p_item jsonb)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();PERFORM lajur.cek_identitas_stok26(t,ARRAY[p_id],true);
 RETURN lajur._snapshot_faktur_barang31(p_id,p_gudang,p_pelanggan,p_hari,p_jatuh,p_ar,p_ref,p_item,NULL,NULL);
END $$;

CREATE FUNCTION lajur.simpan_faktur_barang31(p_id uuid,p_key uuid,p_fp text,p_gudang uuid,p_pelanggan uuid,p_hari date,p_jatuh date,p_ar text,p_ref text,p_item jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;body jsonb;canon jsonb;known lajur.faktur_barang_stok%ROWTYPE;mk bigint;snap jsonb;lines jsonb;item jsonb;n bigint;num bigint;yr smallint;j uuid;
BEGIN
 PERFORM lajur.awal_manufaktur28();PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();canon:=lajur._normalisasi_faktur_barang31(p_item);
 body:=jsonb_build_object('kontrak','faktur-barang31-v1','id',p_id,'permintaan',p_key,'fingerprint',p_fp,'gudang',p_gudang,'pelanggan',p_pelanggan,
 'tanggal',p_hari,'jatuh_tempo',p_jatuh,'akun_piutang',p_ar,'referensi',p_ref,'item',canon);
 SELECT * INTO known FROM lajur.faktur_barang_stok WHERE perusahaan_id=t AND(id=p_id OR permintaan_id=p_key);
 IF known.id IS NOT NULL THEN
 IF(known.id,known.permintaan_id,known.pengguna_id,known.payload) IS DISTINCT FROM(p_id,p_key,a,body) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas faktur barang sudah digunakan dengan isian berbeda';END IF;RETURN known.id;END IF;
 IF p_id IS NULL OR p_key IS NULL OR p_id=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas/fingerprint faktur barang belum lengkap';END IF;
 PERFORM lajur.kunci_request_stok26(t,ARRAY[p_key]);
 SELECT * INTO known FROM lajur.faktur_barang_stok WHERE perusahaan_id=t AND(id=p_id OR permintaan_id=p_key);
 IF known.id IS NOT NULL THEN
 IF(known.id,known.permintaan_id,known.pengguna_id,known.payload) IS DISTINCT FROM(p_id,p_key,a,body) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan';END IF;RETURN known.id;END IF;
 PERFORM lajur.validasi_request_stok26(t,ARRAY[p_key]);PERFORM lajur.kunci_dokumen_stok26(t,ARRAY[p_id],ARRAY[]::uuid[]);
 FOR mk IN SELECT DISTINCT key FROM(SELECT hashtextextended(t::text||p_gudang::text,22) key UNION ALL SELECT hashtextextended(t::text||(canon->0->>'produk'),5))keys ORDER BY key LOOP PERFORM pg_advisory_xact_lock(mk);END LOOP;
 PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,p_gudang) FOR UPDATE;
 PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(t,(canon->0->>'produk')::uuid) FOR UPDATE;
 PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,(canon->0->>'produk')::uuid) FOR UPDATE;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,p_pelanggan) FOR UPDATE;
 PERFORM pg_advisory_xact_lock(7146092,hashtext(t::text||'/'||p_gudang::text||'/'||(canon->0->>'produk')));
 snap:=lajur.snapshot_faktur_barang31(p_id,p_gudang,p_pelanggan,p_hari,p_jatuh,p_ar,p_ref,canon);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Master, stok atau dampak berubah; isian tetap, hitung dampak terbaru';END IF;
 SELECT jsonb_agg(value-'nama' ORDER BY value->>'akun') INTO lines FROM jsonb_array_elements(snap->'jurnal');
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(p_id,t,a,'Penjualan barang · '||(snap->'item'->0->>'nama'),lines);
 j:=lajur.posting_draf(p_id,1,p_hari,p_key);
 INSERT INTO lajur.nomor_transfer_stok AS counter VALUES(t,1) ON CONFLICT(perusahaan_id) DO UPDATE SET terakhir=counter.terakhir+1 RETURNING terakhir INTO n;
 IF snap IS DISTINCT FROM lajur._snapshot_faktur_barang31(p_id,p_gudang,p_pelanggan,p_hari,p_jatuh,p_ar,p_ref,canon,n,NULL) THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Urutan stok berubah sebelum faktur barang dicatat';END IF;
 yr:=extract(year FROM p_hari)::smallint;
 INSERT INTO lajur.nomor_faktur_barang AS counter VALUES(t,yr,1) ON CONFLICT(perusahaan_id,tahun) DO UPDATE SET terakhir=counter.terakhir+1 RETURNING terakhir INTO num;
 INSERT INTO lajur.faktur_barang_stok VALUES(t,p_id,'FB-'||lpad(yr::text,4,'0')||'-'||num::text,n,p_gudang,p_pelanggan,p_hari,p_jatuh,p_ar,p_ref,
 (snap->>'total')::bigint,(snap->>'total_hpp')::bigint,j,p_key,a,body,snap,CURRENT_TIMESTAMP);
 item:=snap->'item'->0;
 INSERT INTO lajur.item_faktur_barang_stok VALUES(t,p_id,1,(item->>'produk')::uuid,item->>'satuan',(item->>'jumlah')::numeric,
 (item->>'rasio_satuan')::numeric,(item->>'rasio_dasar')::numeric,(item->>'jumlah_dasar')::numeric,(item->>'harga')::numeric,
 (item->>'nilai')::bigint,(item->>'hpp')::bigint,item->>'pendapatan',item->>'akun_persediaan',item->>'akun_hpp',item);
 PERFORM lajur._catat_biaya29(t,'penjualan',p_id,'masuk',p_hari);
 RETURN p_id;
END $$;

-- Extend canonical physical streams, retaining old shape, barriers, and tenant filters.
DO $views$ DECLARE old text;BEGIN
 SELECT pg_get_viewdef('lajur.dokumen_fisik_stok'::regclass,true) INTO old;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.dokumen_fisik_stok WITH(security_barrier=true) AS '||rtrim(old,E';\n ')||$v$
 UNION ALL SELECT h.perusahaan_id,h.ordinal,'penjualan'::text,h.id,h.tanggal FROM lajur.faktur_barang_stok h
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())$v$;
 SELECT pg_get_viewdef('lajur.peristiwa_stok'::regclass,true) INTO old;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.peristiwa_stok WITH(security_barrier=true) AS '||rtrim(old,E';\n ')||$v$
 UNION ALL SELECT h.perusahaan_id,h.gudang_id,i.produk_id,h.tanggal,1::integer,h.id,h.id,h.jurnal_id,h.nomor,1::integer,
 'penjualan_keluar'::text,-i.jumlah_dasar,-i.hpp::numeric,i.akun_persediaan,i.snapshot,h.snapshot->'gudang',h.waktu,1::smallint,h.ordinal,'penjualan'::text
 FROM lajur.faktur_barang_stok h JOIN lajur.item_faktur_barang_stok i ON(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id)
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())$v$;
END $views$;
ALTER TABLE lajur.dokumen_biaya_stok DROP CONSTRAINT dokumen_biaya_stok_modul_check;
ALTER TABLE lajur.dokumen_biaya_stok ADD CONSTRAINT dokumen_biaya_stok_modul_check CHECK(modul IN('peralihan','awal','pembelian','transfer','konversi','penjualan'));

-- Narrow bridges: old branches stay byte-for-byte, and shared allocation is not copied.
DO $bridge$ DECLARE src text;decl text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur._generasi_biaya29(uuid,text,uuid,text,bigint)');
 anchor:=$a$ ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Modul sumber biaya belum tersedia';END IF;$a$;
 replacement:=$r$ ELSIF p_mod='penjualan' THEN
 SELECT tanggal INTO STRICT d FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(p_t,p_doc);
 IF p_leg IS DISTINCT FROM 'masuk' THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Leg penjualan belum didukung';END IF;
 SELECT jsonb_agg(jsonb_build_object('aksi','pakai','gudang',sale_header.gudang_id,'produk',i.produk_id,'jumlah',i.jumlah_dasar::text) ORDER BY i.urutan) INTO moves
 FROM lajur.faktur_barang_stok sale_header JOIN lajur.item_faktur_barang_stok i ON(i.perusahaan_id,i.dokumen_id)=(sale_header.perusahaan_id,sale_header.id) WHERE(sale_header.perusahaan_id,sale_header.id)=(p_t,p_doc);
$r$||anchor;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Bridge31 generation anchor changed';END IF;EXECUTE replace(decl,anchor,replacement);
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur.jaga_dokumen_biaya29()');
 anchor:=$a$ ELSE SELECT tanggal,NULL::uuid,'masuk' INTO STRICT day,parent,leg FROM lajur.konversi_produk$a$;
 replacement:=$r$ ELSIF d.modul='penjualan' THEN
 SELECT tanggal,NULL::uuid,'masuk' INTO STRICT day,parent,leg FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(d.perusahaan_id,d.dokumen_id);
$r$||anchor;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Bridge31 cost proof anchor changed';END IF;EXECUTE replace(decl,anchor,replacement);
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur.cek_identitas_stok26(uuid,uuid[],boolean)');
 anchor:=$a$   UNION ALL SELECT id FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=p_t$a$;
 replacement:=anchor||$r$
   UNION ALL SELECT id FROM lajur.faktur_barang_stok WHERE perusahaan_id=p_t$r$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Bridge31 document identity anchor changed';END IF;EXECUTE replace(decl,anchor,replacement);
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur.cek_kunci_transfer(uuid,uuid[])');
 anchor:=$a$ IF EXISTS(SELECT FROM lajur.konversi_produk$a$;
 replacement:=$r$ IF EXISTS(SELECT FROM lajur.faktur_barang_stok WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.konversi_produk$r$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Bridge31 nonce anchor changed';END IF;EXECUTE replace(decl,anchor,replacement);
END $bridge$;

CREATE FUNCTION lajur.jaga_faktur_barang31() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h lajur.faktur_barang_stok%ROWTYPE;cost_n bigint;snap jsonb;canon jsonb;expected jsonb;actual jsonb;jlines jsonb;
BEGIN
 SELECT * INTO STRICT h FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(NEW.perusahaan_id,(to_jsonb(NEW)->>CASE WHEN TG_TABLE_NAME='faktur_barang_stok' THEN 'id' ELSE 'dokumen_id' END)::uuid);
 SELECT ordinal INTO STRICT cost_n FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg)=(h.perusahaan_id,'penjualan',h.id,'masuk');
 canon:=lajur._normalisasi_faktur_barang31(h.payload->'item');
 snap:=lajur._snapshot_faktur_barang31(h.id,h.gudang_id,h.pelanggan_id,h.tanggal,h.jatuh_tempo,h.akun_piutang,h.referensi,canon,h.ordinal,cost_n);
 IF h.waktu<>CURRENT_TIMESTAMP OR h.snapshot IS DISTINCT FROM snap OR(h.total,h.total_hpp,h.pengguna_id) IS DISTINCT FROM((snap->>'total')::bigint,(snap->>'total_hpp')::bigint,(snap->>'pengguna')::uuid)
 OR h.payload->>'fingerprint' IS DISTINCT FROM encode(sha256(convert_to(snap::text,'UTF8')),'hex')
 OR h.payload IS DISTINCT FROM jsonb_build_object('kontrak','faktur-barang31-v1','id',h.id,'permintaan',h.permintaan_id,'fingerprint',h.payload->>'fingerprint','gudang',h.gudang_id,
 'pelanggan',h.pelanggan_id,'tanggal',h.tanggal,'jatuh_tempo',h.jatuh_tempo,'akun_piutang',h.akun_piutang,'referensi',h.referensi,'item',canon) THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas, payload atau snapshot faktur barang tidak sesuai';END IF;
 SELECT jsonb_agg(jsonb_build_object('urutan',urutan,'produk',produk_id,'satuan',satuan,'jumlah',trim_scale(jumlah)::text,'rasio_satuan',trim_scale(rasio_satuan)::text,
 'rasio_dasar',trim_scale(rasio_dasar)::text,'jumlah_dasar',trim_scale(jumlah_dasar)::text,'harga',trim_scale(harga)::text,'nilai',nilai,'hpp',hpp,'pendapatan',akun_pendapatan,'persediaan',akun_persediaan,'akun_hpp',akun_hpp,'snapshot',snapshot) ORDER BY urutan)
 INTO actual FROM lajur.item_faktur_barang_stok WHERE(perusahaan_id,dokumen_id)=(h.perusahaan_id,h.id);
 SELECT jsonb_agg(jsonb_build_object('urutan',1,'produk',value->>'produk','satuan',value->>'satuan','jumlah',value->>'jumlah','rasio_satuan',value->>'rasio_satuan',
 'rasio_dasar',value->>'rasio_dasar','jumlah_dasar',value->>'jumlah_dasar','harga',value->>'harga','nilai',(value->>'nilai')::bigint,'hpp',(value->>'hpp')::bigint,'pendapatan',value->>'pendapatan','persediaan',value->>'akun_persediaan','akun_hpp',value->>'akun_hpp','snapshot',value))
 INTO expected FROM jsonb_array_elements(snap->'item');
 IF expected IS DISTINCT FROM actual THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Item faktur barang tidak sama dengan snapshot';END IF;
 SELECT jsonb_agg(value-'nama' ORDER BY value->>'akun') INTO expected FROM jsonb_array_elements(snap->'jurnal');
 SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',debit,'kredit',kredit) ORDER BY akun) INTO jlines FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(h.perusahaan_id,h.id);
 IF h.jurnal_id<>h.id OR expected IS DISTINCT FROM jlines OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id,tanggal,permintaan_id,diposting_oleh)=(h.perusahaan_id,h.id,h.tanggal,h.permintaan_id,h.pengguna_id))
 OR NOT EXISTS(SELECT FROM lajur.audit_posting WHERE(perusahaan_id,jurnal_id,pengguna_id)=(h.perusahaan_id,h.id,h.pengguna_id)) THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal atau audit faktur barang tidak sesuai pendapatan/piutang/HPP';END IF;
 IF split_part(h.nomor,'-',2)::integer<>extract(year FROM h.tanggal)::integer
 OR(SELECT terakhir FROM lajur.nomor_faktur_barang WHERE(perusahaan_id,tahun)=(h.perusahaan_id,extract(year FROM h.tanggal)::smallint))
 IS DISTINCT FROM(SELECT max(split_part(nomor,'-',3)::bigint) FROM lajur.faktur_barang_stok WHERE perusahaan_id=h.perusahaan_id AND extract(year FROM tanggal)=extract(year FROM h.tanggal))
 OR(SELECT count(*) FROM lajur.faktur_barang_stok WHERE perusahaan_id=h.perusahaan_id AND extract(year FROM tanggal)=extract(year FROM h.tanggal))
 IS DISTINCT FROM(SELECT max(split_part(nomor,'-',3)::bigint) FROM lajur.faktur_barang_stok WHERE perusahaan_id=h.perusahaan_id AND extract(year FROM tanggal)=extract(year FROM h.tanggal)) THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nomor faktur barang tidak sesuai tahun atau urutan tanpa celah';END IF;
 PERFORM lajur.cek_identitas_stok26(h.perusahaan_id,ARRAY[h.id],false);
 PERFORM lajur.jaga_urutan_fisik26(h.perusahaan_id,h.ordinal);PERFORM lajur._kontrol_biaya29(h.perusahaan_id);RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER bukti_faktur_barang AFTER INSERT ON lajur.faktur_barang_stok DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_faktur_barang31();
CREATE CONSTRAINT TRIGGER bukti_item_faktur_barang AFTER INSERT ON lajur.item_faktur_barang_stok DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_faktur_barang31();

DO $acl$ DECLARE f record;BEGIN
 FOR f IN SELECT oid::regprocedure signature FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname IN('_normalisasi_faktur_barang31','_snapshot_faktur_barang31','snapshot_faktur_barang31','simpan_faktur_barang31','jaga_faktur_barang31') LOOP
 EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b',f.signature);END LOOP;
END $acl$;
GRANT SELECT ON lajur.faktur_barang_stok,lajur.item_faktur_barang_stok TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.snapshot_faktur_barang31(uuid,uuid,uuid,date,date,text,text,jsonb),
 lajur.simpan_faktur_barang31(uuid,uuid,text,uuid,uuid,date,date,text,text,jsonb) TO lajur_pilot_a,lajur_pilot_b;
