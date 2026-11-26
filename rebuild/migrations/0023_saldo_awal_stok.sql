-- Opening balances only; no purchases, transfers, withdrawals or cost formula.
CREATE TABLE lajur.nomor_saldo_awal_stok (
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),tahun smallint NOT NULL CHECK(tahun BETWEEN 1 AND 9999),
 terakhir bigint NOT NULL CHECK(terakhir>0),PRIMARY KEY(perusahaan_id,tahun)
);
CREATE TABLE lajur.saldo_awal_stok (
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,akar_id uuid NOT NULL,asal_id uuid,
 versi integer NOT NULL CHECK(versi BETWEEN 1 AND 1000000),nomor text NOT NULL CHECK(nomor ~ '^SA-[0-9]{4}-[1-9][0-9]*$'),
 gudang_id uuid NOT NULL,tanggal date NOT NULL CHECK(isfinite(tanggal)),referensi text NOT NULL CHECK(length(referensi)<=240 AND referensi=btrim(referensi) AND referensi !~ '[[:cntrl:]]'),
 akun_ekuitas text NOT NULL,total bigint NOT NULL CHECK(total BETWEEN 1 AND 100000000000000),jurnal_id uuid NOT NULL,pembalik_id uuid,
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,jurnal_id),UNIQUE(perusahaan_id,pembalik_id),
 UNIQUE(perusahaan_id,asal_id),UNIQUE(perusahaan_id,akar_id,versi),UNIQUE(perusahaan_id,nomor,versi),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.saldo_awal_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id) REFERENCES lajur.saldo_awal_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,gudang_id) REFERENCES lajur.gudang(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_ekuitas) REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),
 FOREIGN KEY(pembalik_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK(jurnal_id=id AND permintaan_id<>id),
 CHECK((versi=1 AND asal_id IS NULL AND pembalik_id IS NULL AND akar_id=id)
 OR(versi>1 AND asal_id IS NOT NULL AND pembalik_id IS NOT NULL AND akar_id<>id AND asal_id<>id AND pembalik_id<>id))
);
CREATE INDEX saldo_awal_daftar ON lajur.saldo_awal_stok(perusahaan_id,tanggal DESC,nomor,versi);
CREATE TABLE lajur.item_saldo_awal_stok (
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,urutan smallint NOT NULL CHECK(urutan BETWEEN 1 AND 20),produk_id uuid NOT NULL,
 satuan_input text NOT NULL,jumlah_input numeric NOT NULL CHECK(jumlah_input>0 AND jumlah_input<=1000000000 AND scale(jumlah_input)<=6),
 rasio_satuan numeric NOT NULL CHECK(rasio_satuan>0 AND rasio_satuan<=1000000000 AND scale(rasio_satuan)<=6),
 rasio_dasar numeric NOT NULL CHECK(rasio_dasar>0 AND rasio_dasar<=1000000000 AND scale(rasio_dasar)<=6),
 jumlah_dasar numeric NOT NULL CHECK(jumlah_dasar>0 AND jumlah_dasar<=1000000000 AND scale(jumlah_dasar)<=6),
 nilai bigint NOT NULL CHECK(nilai BETWEEN 1 AND 100000000000000),akun_persediaan text NOT NULL,akun_hpp text NOT NULL,
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),PRIMARY KEY(perusahaan_id,dokumen_id,urutan),UNIQUE(perusahaan_id,dokumen_id,produk_id),
 FOREIGN KEY(perusahaan_id,dokumen_id) REFERENCES lajur.saldo_awal_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,produk_id) REFERENCES lajur.profil_persediaan(perusahaan_id,produk_id),
 FOREIGN KEY(perusahaan_id,satuan_input) REFERENCES lajur.satuan(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_persediaan) REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_hpp) REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(jumlah_input*rasio_dasar=jumlah_dasar*rasio_satuan)
);
CREATE TABLE lajur.akar_saldo_awal_stok (
 perusahaan_id uuid NOT NULL,produk_id uuid NOT NULL,gudang_id uuid NOT NULL,akar_id uuid NOT NULL,
 PRIMARY KEY(perusahaan_id,produk_id,gudang_id),
 FOREIGN KEY(perusahaan_id,produk_id) REFERENCES lajur.profil_persediaan(perusahaan_id,produk_id),
 FOREIGN KEY(perusahaan_id,gudang_id) REFERENCES lajur.gudang(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.saldo_awal_stok(perusahaan_id,id)
);
CREATE TABLE lajur.reservasi_saldo_awal_stok (
 perusahaan_id uuid NOT NULL,permintaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('posting','induk','balik','ganti')),
 PRIMARY KEY(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,dokumen_id,jenis),
 FOREIGN KEY(perusahaan_id,dokumen_id) REFERENCES lajur.saldo_awal_stok(perusahaan_id,id)
);
DO $scope$
DECLARE n text;
BEGIN
 FOREACH n IN ARRAY ARRAY['nomor_saldo_awal_stok','saldo_awal_stok','item_saldo_awal_stok','akar_saldo_awal_stok','reservasi_saldo_awal_stok'] LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  IF n<>'nomor_saldo_awal_stok' THEN
   EXECUTE format('CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  END IF;
 END LOOP;
END $scope$;
REVOKE ALL ON lajur.nomor_saldo_awal_stok,lajur.saldo_awal_stok,lajur.item_saldo_awal_stok,lajur.akar_saldo_awal_stok,lajur.reservasi_saldo_awal_stok FROM PUBLIC;

CREATE FUNCTION lajur.normalisasi_saldo_awal(p_item jsonb) RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE x jsonb;q numeric;n numeric;pid uuid;hasil jsonb:='[]';seen uuid[]:='{}';
BEGIN
 IF p_item IS NULL OR jsonb_typeof(p_item)<>'array' OR jsonb_array_length(p_item) NOT BETWEEN 1 AND 20 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi satu sampai 20 barang berbeda';END IF;
 FOR x IN SELECT value FROM jsonb_array_elements(p_item) LOOP
  IF jsonb_typeof(x)<>'object' OR NOT(x ?& ARRAY['produk','satuan','jumlah','nilai']) OR x-ARRAY['produk','satuan','jumlah','nilai']::text[]<>'{}'
  OR jsonb_typeof(x->'produk')<>'string' OR (x->>'produk')!~'^[0-9a-fA-F-]{36}$'
  OR jsonb_typeof(x->'satuan')<>'string' OR (x->>'satuan')!~'^[a-z0-9][a-z0-9_-]{0,23}$'
  OR jsonb_typeof(x->'jumlah')<>'string' OR (x->>'jumlah')!~'^[0-9]{1,10}(\.[0-9]{1,6})?$'
  OR jsonb_typeof(x->'nilai')<>'number' OR (x->>'nilai')!~'^[1-9][0-9]{0,14}$'
  THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa barang, satuan, jumlah enam desimal dan nilai total dua desimal';END IF;
  pid:=(x->>'produk')::uuid;q:=(x->>'jumlah')::numeric;n:=(x->>'nilai')::numeric;
  IF q<=0 OR q>1000000000 OR n>100000000000000 OR pid=ANY(seen) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah/nilai harus positif dalam batas dan barang tidak boleh berulang';END IF;
  seen:=array_append(seen,pid);
  hasil:=hasil||jsonb_build_array(jsonb_build_object('produk',pid,'satuan',x->>'satuan','jumlah',trim_scale(q)::text,'nilai',n::bigint));
 END LOOP;
 IF(SELECT sum((v->>'nilai')::numeric) FROM jsonb_array_elements(hasil)v)>100000000000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total saldo awal melebihi Rp1.000.000.000.000,00';END IF;
 RETURN hasil;
END $$;
REVOKE ALL ON FUNCTION lajur.normalisasi_saldo_awal(jsonb) FROM PUBLIC;

CREATE FUNCTION lajur.kunci_anak_saldo_awal(p_key uuid,p_jenis text) RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur/saldo-awal/v1/'||p_key::text||'/'||p_jenis)::uuid
$$;
REVOKE ALL ON FUNCTION lajur.kunci_anak_saldo_awal(uuid,text) FROM PUBLIC;
CREATE FUNCTION lajur.cek_kunci_saldo_awal(p_tenant uuid,p_keys uuid[]) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF EXISTS(SELECT FROM lajur.reservasi_saldo_awal_stok WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys)) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan untuk saldo awal persediaan';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur.cek_kunci_saldo_awal(uuid,uuid[]) FROM PUBLIC;

CREATE FUNCTION lajur.snapshot_saldo_awal(p_id uuid,p_asal uuid,p_gudang uuid,p_hari date,p_ekuitas text,p_ref text,p_item jsonb) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;g lajur.gudang%ROWTYPE;s lajur.saldo_awal_stok%ROWTYPE;e lajur.rekening%ROWTYPE;
 p lajur.produk%ROWTYPE;f lajur.profil_persediaan%ROWTYPE;u lajur.satuan%ROWTYPE;item jsonb;old_item jsonb;items jsonb:='[]';canon jsonb;
 rs numeric;rd numeric;q numeric;micro numeric;qb numeric;meta jsonb;warehouse jsonb;periode jsonb;idx integer:=0;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF p_id IS NULL OR p_gudang IS NULL OR p_hari IS NULL OR NOT isfinite(p_hari) OR p_ekuitas IS NULL OR p_ref IS NULL
 OR p_hari<'0001-01-01'::date OR p_hari>'9999-12-31'::date
 OR p_ref<>btrim(p_ref) OR length(p_ref)>240 OR p_ref~'[[:cntrl:]]' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa identitas, gudang, tanggal, referensi dan ekuitas';END IF;
 canon:=lajur.normalisasi_saldo_awal(p_item);
 IF EXISTS(SELECT FROM lajur.saldo_awal_stok WHERE(perusahaan_id,id)=(t,p_id)) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas saldo awal sudah digunakan; periksa riwayat';END IF;
 SELECT * INTO e FROM lajur.rekening WHERE perusahaan_id=t AND kode=p_ekuitas AND aktif AND kategori='ekuitas' AND saldo_normal='kredit'
  AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE c.perusahaan_id=t AND c.induk_kode=p_ekuitas AND c.aktif);
 IF e.kode IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun ekuitas/kredit aktif yang dapat diposting';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka) ORDER BY id) INTO periode
  FROM lajur.periode WHERE perusahaan_id=t AND p_hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periode,'[]'))<>1 OR (periode->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal pembukaan harus dalam tepat satu periode terbuka';END IF;
 SELECT * INTO g FROM lajur.gudang WHERE(perusahaan_id,id)=(t,p_gudang);
 IF g.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF p_asal IS NULL THEN
  IF NOT g.aktif THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih gudang aktif';END IF;
  warehouse:=jsonb_build_object('id',g.id,'revisi',g.revisi,'kode',g.kode,'nama',g.nama,'lokasi_fisik',g.lokasi_fisik);
 ELSE
  SELECT * INTO s FROM lajur.saldo_awal_stok WHERE(perusahaan_id,id)=(t,p_asal);
  IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF(s.gudang_id,s.tanggal) IS DISTINCT FROM(p_gudang,p_hari) OR s.versi>=1000000
  OR EXISTS(SELECT FROM lajur.saldo_awal_stok WHERE(perusahaan_id,asal_id)=(t,p_asal)) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi memerlukan versi terbaru dengan gudang dan tanggal asal tetap';END IF;
  IF EXISTS(SELECT FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,s.jurnal_id) AND NOT EXISTS(
    SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,b.akun) AND r.aktif AND NOT EXISTS(
     SELECT FROM lajur.rekening c WHERE c.perusahaan_id=t AND c.induk_kode=r.kode AND c.aktif))) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun jurnal asal tidak aktif/dapat diposting; koreksi tidak mengganti akun asal diam-diam';END IF;
  IF(SELECT jsonb_agg(v->>'produk' ORDER BY ord) FROM jsonb_array_elements(canon) WITH ORDINALITY x(v,ord))
   IS DISTINCT FROM(SELECT jsonb_agg(i.produk_id::text ORDER BY i.urutan) FROM lajur.item_saldo_awal_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(t,p_asal)) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Daftar dan urutan barang koreksi harus tetap';END IF;
  warehouse:=s.snapshot->'gudang';
 END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(canon) LOOP
  idx:=idx+1;q:=(item->>'jumlah')::numeric;
  IF p_asal IS NULL THEN
   SELECT * INTO p FROM lajur.produk WHERE perusahaan_id=t AND id=(item->>'produk')::uuid AND aktif AND jenis='barang';
   SELECT * INTO f FROM lajur.profil_persediaan WHERE perusahaan_id=t AND produk_id=p.id AND aktif;
   IF p.id IS NULL OR f.produk_id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih Barang aktif berprofil persediaan milik perusahaan';END IF;
   IF EXISTS(SELECT FROM lajur.akar_saldo_awal_stok WHERE(perusahaan_id,produk_id,gudang_id)=(t,p.id,p_gudang)) THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Barang ini sudah memiliki saldo awal di gudang tersebut',
      DETAIL=(SELECT akar_id::text FROM lajur.akar_saldo_awal_stok WHERE(perusahaan_id,produk_id,gudang_id)=(t,p.id,p_gudang));END IF;
   IF EXISTS(SELECT FROM(VALUES(f.akun_persediaan,'aset'),(f.akun_hpp,'beban'))v(kode,kat) WHERE NOT EXISTS(
    SELECT FROM lajur.rekening r WHERE r.perusahaan_id=t AND r.kode=v.kode AND r.kategori=v.kat AND r.saldo_normal='debit' AND r.aktif
     AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE c.perusahaan_id=t AND c.induk_kode=r.kode AND c.aktif))) THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa akun aset persediaan dan HPP pada profil';END IF;
   SELECT * INTO u FROM lajur.satuan WHERE(perusahaan_id,kode)=(t,item->>'satuan');
   IF u.kode IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Satuan tidak tersedia';END IF;
   IF u.kode=p.dasar THEN rs:=1;rd:=1;
   ELSE
    SELECT qty_satuan,qty_dasar INTO rs,rd FROM lajur.konversi_satuan WHERE(perusahaan_id,produk_id,satuan)=(t,p.id,u.kode);
    IF rs IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Satuan bukan satuan barang ini';END IF;
   END IF;
   meta:=jsonb_build_object('produk',p.id,'sku',p.sku,'nama',p.nama,'produk_revisi',p.revisi,'profil_revisi',f.revisi,
    'dasar',p.dasar,'satuan',u.kode,'nama_satuan',u.nama,'rasio_satuan',trim_scale(rs)::text,'rasio_dasar',trim_scale(rd)::text,
    'akun_persediaan',f.akun_persediaan,'akun_hpp',f.akun_hpp,
    'nama_aset',(SELECT nama FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,f.akun_persediaan)),
    'nama_hpp',(SELECT nama FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,f.akun_hpp)));
  ELSE
   SELECT snapshot INTO STRICT old_item FROM lajur.item_saldo_awal_stok WHERE(perusahaan_id,dokumen_id,urutan)=(t,p_asal,idx);
   IF old_item->>'satuan' IS DISTINCT FROM item->>'satuan' THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Satuan input koreksi harus tetap; gunakan rasio snapshot asal';END IF;
   rs:=(old_item->>'rasio_satuan')::numeric;rd:=(old_item->>'rasio_dasar')::numeric;
   meta:=old_item-ARRAY['jumlah','jumlah_dasar','nilai','urutan']::text[];
  END IF;
  micro:=q*rd*1000000;
  IF mod(micro,rs)<>0 OR micro/rs>1000000000000000 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah tidak dapat dikonversi tepat ke satuan dasar enam desimal atau melebihi batas';END IF;
  qb:=trim_scale((micro/rs)/1000000);
  IF qb<=0 OR scale(qb)>6 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah dasar harus positif dan tepat';END IF;
  items:=items||jsonb_build_array(meta||jsonb_build_object('urutan',idx,'jumlah',trim_scale(q)::text,'jumlah_dasar',qb::text,'nilai',(item->>'nilai')::bigint));
 END LOOP;
 RETURN jsonb_build_object('perusahaan',t,'pengguna',a,'id',p_id,'asal',p_asal,'akar',coalesce(s.akar_id,p_id),'versi',coalesce(s.versi,0)+1,
  'gudang',warehouse,'tanggal',p_hari,'referensi',p_ref,'ekuitas',jsonb_build_object('kode',e.kode,'nama',e.nama),
  'periode',periode,'input',canon,'item',items,'total',(SELECT sum((v->>'nilai')::numeric) FROM jsonb_array_elements(items)v));
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_saldo_awal(uuid,uuid,uuid,date,text,text,jsonb) FROM PUBLIC;

CREATE VIEW lajur.peristiwa_stok WITH(security_barrier=true) AS
 SELECT h.perusahaan_id,h.gudang_id,i.produk_id,h.tanggal,h.versi*2-1 AS urutan_efektif,h.id AS dokumen_id,h.akar_id,h.jurnal_id,h.nomor,h.versi,
  CASE WHEN h.versi=1 THEN 'awal' ELSE 'ganti' END AS jenis,i.jumlah_dasar AS perubahan_jumlah,i.nilai::numeric AS perubahan_nilai,
  i.akun_persediaan,i.snapshot,h.snapshot->'gudang' AS gudang_snapshot,h.waktu
 FROM lajur.saldo_awal_stok h JOIN lajur.item_saldo_awal_stok i ON(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id)
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
 UNION ALL
 SELECT h.perusahaan_id,s.gudang_id,i.produk_id,h.tanggal,h.versi*2-2,h.id,h.akar_id,h.pembalik_id,h.nomor,h.versi,'balik',
  -i.jumlah_dasar,-i.nilai::numeric,i.akun_persediaan,i.snapshot,s.snapshot->'gudang',h.waktu
 FROM lajur.saldo_awal_stok h JOIN lajur.saldo_awal_stok s ON(s.perusahaan_id,s.id)=(h.perusahaan_id,h.asal_id)
 JOIN lajur.item_saldo_awal_stok i ON(i.perusahaan_id,i.dokumen_id)=(s.perusahaan_id,s.id)
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks());
REVOKE ALL ON lajur.peristiwa_stok FROM PUBLIC;

CREATE FUNCTION lajur.simpan_saldo_awal(p_id uuid,p_asal uuid,p_key uuid,p_fp text,p_gudang uuid,p_hari date,p_ekuitas text,p_ref text,p_item jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;canon jsonb;isi jsonb;receipt lajur.saldo_awal_stok%ROWTYPE;s lajur.saldo_awal_stok%ROWTYPE;snap jsonb;
 keys uuid[];key uuid;h integer;master_key bigint;pid uuid;line_item jsonb;lines jsonb;rev uuid;postkey uuid;number text;no_seq bigint;year_seq smallint;
BEGIN
 IF p_id IS NULL OR p_key IS NULL OR p_id=p_key OR p_asal=p_id OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan atau dampak belum lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 canon:=lajur.normalisasi_saldo_awal(p_item);p_ref:=btrim(coalesce(p_ref,''));
 isi:=jsonb_build_object('id',p_id,'asal',p_asal,'gudang',p_gudang,'tanggal',p_hari,'ekuitas',p_ekuitas,'referensi',p_ref,'item',canon,'fingerprint',p_fp);
 SELECT * INTO receipt FROM lajur.saldo_awal_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,isi) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off' THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Simpan memerlukan transaksi READ COMMITTED baru';END IF;
 keys:=CASE WHEN p_asal IS NULL THEN ARRAY[p_key] ELSE ARRAY[p_key,lajur.kunci_anak_saldo_awal(p_key,'balik'),lajur.kunci_anak_saldo_awal(p_key,'ganti')] END;
 IF(SELECT count(DISTINCT x) FROM unnest(keys)x)<>array_length(keys,1)
 OR EXISTS(SELECT FROM pg_locks l WHERE l.pid=pg_backend_pid() AND l.locktype='advisory' AND l.granted AND l.objsubid=2 AND l.classid IN(7146072,7146081,7146092))
 OR EXISTS(SELECT FROM pg_locks l WHERE l.pid=pg_backend_pid() AND l.locktype='advisory' AND l.granted AND l.objsubid=1 AND l.mode='ExclusiveLock') THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Simpan memerlukan request baru sebelum kunci dokumen';END IF;
 FOR h IN SELECT DISTINCT hashtext(t::text||'/'||x::text)n FROM unnest(keys)x ORDER BY n LOOP PERFORM pg_advisory_xact_lock(7146071,h);END LOOP;
 SELECT * INTO receipt FROM lajur.saldo_awal_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,isi) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 PERFORM lajur.kunci_request_biaya(t,keys);
 FOREACH key IN ARRAY keys LOOP
  PERFORM lajur.cek_request_baru_biaya(t,key);
  IF EXISTS(SELECT FROM lajur.audit_faktur_jasa WHERE(perusahaan_id,permintaan_id)=(t,key))
  OR EXISTS(SELECT FROM lajur.audit_biaya_terutang WHERE(perusahaan_id,permintaan_id)=(t,key)) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah digunakan modul lain';END IF;
 END LOOP;
 IF p_asal IS NOT NULL THEN
  SELECT * INTO s FROM lajur.saldo_awal_stok WHERE(perusahaan_id,id)=(t,p_asal);
  IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 END IF;
 PERFORM pg_advisory_xact_lock(7146081,hashtext(t::text||'/'||coalesce(s.akar_id,p_id)::text));
 FOR h IN SELECT DISTINCT hashtext(t::text||'/'||x::text)n FROM unnest(ARRAY[p_id,p_asal])x WHERE x IS NOT NULL ORDER BY n LOOP PERFORM pg_advisory_xact_lock(7146072,h);END LOOP;
 -- Existing master writers acquire one of these same bigint locks. Sort the
 -- actual keys (including warehouse+products) before taking any master rows.
 FOR master_key IN SELECT DISTINCT k FROM(
  SELECT hashtextextended(t::text||p_gudang::text,22)k
  UNION ALL SELECT hashtextextended(t::text||(v->>'produk'),5) FROM jsonb_array_elements(canon)v
 )x ORDER BY k LOOP PERFORM pg_advisory_xact_lock(master_key);END LOOP;
 PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,p_gudang) FOR UPDATE;
 FOR pid IN SELECT(v->>'produk')::uuid FROM jsonb_array_elements(canon)v ORDER BY(v->>'produk')::uuid LOOP
  PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(t,pid) FOR UPDATE;
  PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,pid) FOR UPDATE;
 END LOOP;
 FOR h IN SELECT DISTINCT hashtext(t::text||'/'||p_gudang::text||'/'||(v->>'produk'))n FROM jsonb_array_elements(canon)v ORDER BY n LOOP PERFORM pg_advisory_xact_lock(7146092,h);END LOOP;
 IF p_asal IS NOT NULL AND EXISTS(SELECT FROM lajur.item_saldo_awal_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(t,p_asal)
 AND(SELECT max(e.urutan_efektif) FROM lajur.peristiwa_stok e WHERE(e.perusahaan_id,e.gudang_id,e.produk_id)=(t,s.gudang_id,i.produk_id)) IS DISTINCT FROM s.versi*2-1) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo awal bukan peristiwa terakhir pada seluruh barang';END IF;
 snap:=lajur.snapshot_saldo_awal(p_id,p_asal,p_gudang,p_hari,p_ekuitas,p_ref,canon);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Master atau dampak berubah. Isian tetap; hitung dampak terbaru sebelum Simpan';END IF;
 IF p_asal IS NOT NULL AND(s.referensi,s.akun_ekuitas,s.snapshot->'input') IS NOT DISTINCT FROM(p_ref,p_ekuitas,canon) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah, nilai, referensi dan ekuitas belum berubah';END IF;
 IF p_asal IS NULL THEN
  year_seq:=extract(year FROM p_hari)::smallint;
  INSERT INTO lajur.nomor_saldo_awal_stok AS n VALUES(t,year_seq,1) ON CONFLICT(perusahaan_id,tahun) DO UPDATE SET terakhir=n.terakhir+1 RETURNING terakhir INTO no_seq;
  number:='SA-'||lpad(year_seq::text,4,'0')||'-'||no_seq::text;postkey:=p_key;
 ELSE
  number:=s.nomor;postkey:=keys[3];
  rev:=lajur.balik_jurnal_berjejak(s.jurnal_id,gen_random_uuid(),keys[2],s.tanggal,'Pembalik saldo awal · '||number);
 END IF;
 SELECT jsonb_agg(jsonb_build_object('akun',kode,'debit',nilai,'kredit',0) ORDER BY kode) INTO lines FROM(
  SELECT v->>'akun_persediaan' kode,sum((v->>'nilai')::numeric)::bigint nilai FROM jsonb_array_elements(snap->'item')v GROUP BY v->>'akun_persediaan')x;
 lines:=lines||jsonb_build_array(jsonb_build_object('akun',p_ekuitas,'debit',0,'kredit',(snap->>'total')::bigint));
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(p_id,t,a,'Saldo awal persediaan · '||number,lines);
 PERFORM lajur.posting_draf(p_id,1,p_hari,postkey);
 INSERT INTO lajur.saldo_awal_stok(perusahaan_id,id,akar_id,asal_id,versi,nomor,gudang_id,tanggal,referensi,akun_ekuitas,total,jurnal_id,pembalik_id,permintaan_id,pengguna_id,payload,snapshot)
 VALUES(t,p_id,coalesce(s.akar_id,p_id),p_asal,coalesce(s.versi,0)+1,number,p_gudang,p_hari,p_ref,p_ekuitas,(snap->>'total')::bigint,p_id,rev,p_key,a,isi,snap);
 FOR line_item IN SELECT value FROM jsonb_array_elements(snap->'item') LOOP
  INSERT INTO lajur.item_saldo_awal_stok VALUES(t,p_id,(line_item->>'urutan')::smallint,(line_item->>'produk')::uuid,line_item->>'satuan',
   (line_item->>'jumlah')::numeric,(line_item->>'rasio_satuan')::numeric,(line_item->>'rasio_dasar')::numeric,(line_item->>'jumlah_dasar')::numeric,(line_item->>'nilai')::bigint,
   line_item->>'akun_persediaan',line_item->>'akun_hpp',line_item);
  IF p_asal IS NULL THEN INSERT INTO lajur.akar_saldo_awal_stok VALUES(t,(line_item->>'produk')::uuid,p_gudang,p_id);END IF;
 END LOOP;
 IF p_asal IS NULL THEN INSERT INTO lajur.reservasi_saldo_awal_stok VALUES(t,p_key,p_id,'posting');
 ELSE INSERT INTO lajur.reservasi_saldo_awal_stok VALUES(t,keys[1],p_id,'induk'),(t,keys[2],p_id,'balik'),(t,keys[3],p_id,'ganti');END IF;
 RETURN p_id;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_saldo_awal(uuid,uuid,uuid,text,uuid,date,text,text,jsonb) FROM PUBLIC;

CREATE FUNCTION lajur.jaga_saldo_awal() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h lajur.saldo_awal_stok%ROWTYPE;s lajur.saldo_awal_stok%ROWTYPE;doc uuid;expected jsonb;actual jsonb;mirror jsonb;cnt integer;
BEGIN
 IF TG_TABLE_NAME='saldo_awal_stok' THEN doc:=NEW.id;
 ELSIF TG_TABLE_NAME='akar_saldo_awal_stok' THEN doc:=NEW.akar_id;
 ELSE doc:=NEW.dokumen_id;END IF;
 SELECT * INTO STRICT h FROM lajur.saldo_awal_stok WHERE(perusahaan_id,id)=(NEW.perusahaan_id,doc);
 SELECT count(*),jsonb_agg(i.snapshot ORDER BY i.urutan) INTO cnt,actual FROM lajur.item_saldo_awal_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id);
 IF cnt NOT BETWEEN 1 AND 20 OR actual IS DISTINCT FROM h.snapshot->'item'
 OR (h.snapshot->>'id')::uuid IS DISTINCT FROM h.id OR (h.snapshot->>'perusahaan')::uuid IS DISTINCT FROM h.perusahaan_id
 OR (h.snapshot->>'pengguna')::uuid IS DISTINCT FROM h.pengguna_id OR (h.snapshot->>'akar')::uuid IS DISTINCT FROM h.akar_id
 OR (h.snapshot->>'asal')::uuid IS DISTINCT FROM h.asal_id OR (h.snapshot->>'versi')::integer IS DISTINCT FROM h.versi
 OR (h.snapshot->'gudang'->>'id')::uuid IS DISTINCT FROM h.gudang_id OR (h.snapshot->>'tanggal')::date IS DISTINCT FROM h.tanggal
 OR h.snapshot->>'referensi' IS DISTINCT FROM h.referensi OR h.snapshot->'ekuitas'->>'kode' IS DISTINCT FROM h.akun_ekuitas
 OR (h.snapshot->>'total')::numeric IS DISTINCT FROM h.total
 OR (SELECT sum(nilai::numeric) FROM lajur.item_saldo_awal_stok WHERE(perusahaan_id,dokumen_id)=(h.perusahaan_id,h.id)) IS DISTINCT FROM h.total::numeric
 OR h.payload->>'fingerprint' IS DISTINCT FROM encode(sha256(convert_to(h.snapshot::text,'UTF8')),'hex')
 OR h.payload->'item' IS DISTINCT FROM h.snapshot->'input'
 OR (SELECT jsonb_agg(jsonb_build_object('produk',i.produk_id,'satuan',i.satuan_input,'jumlah',trim_scale(i.jumlah_input)::text,'nilai',i.nilai) ORDER BY i.urutan)
  FROM lajur.item_saldo_awal_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id)) IS DISTINCT FROM h.snapshot->'input'
 OR h.payload->'id' IS DISTINCT FROM h.snapshot->'id' OR h.payload->'asal' IS DISTINCT FROM h.snapshot->'asal'
 OR h.payload->>'gudang' IS DISTINCT FROM h.snapshot->'gudang'->>'id' OR h.payload->>'tanggal' IS DISTINCT FROM h.snapshot->>'tanggal'
 OR h.payload->>'referensi' IS DISTINCT FROM h.referensi OR h.payload->>'ekuitas' IS DISTINCT FROM h.akun_ekuitas
 OR EXISTS(SELECT FROM lajur.item_saldo_awal_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id) AND
  ROW(i.produk_id,i.satuan_input,i.jumlah_input,i.rasio_satuan,i.rasio_dasar,i.jumlah_dasar,i.nilai,i.akun_persediaan,i.akun_hpp,i.urutan) IS DISTINCT FROM
  ROW((i.snapshot->>'produk')::uuid,i.snapshot->>'satuan',(i.snapshot->>'jumlah')::numeric,(i.snapshot->>'rasio_satuan')::numeric,
   (i.snapshot->>'rasio_dasar')::numeric,(i.snapshot->>'jumlah_dasar')::numeric,(i.snapshot->>'nilai')::bigint,
   i.snapshot->>'akun_persediaan',i.snapshot->>'akun_hpp',(i.snapshot->>'urutan')::smallint))
 OR EXISTS(SELECT FROM lajur.item_saldo_awal_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id) AND NOT EXISTS(
  SELECT FROM lajur.akar_saldo_awal_stok r WHERE(r.perusahaan_id,r.produk_id,r.gudang_id,r.akar_id)=(h.perusahaan_id,i.produk_id,h.gudang_id,h.akar_id)))
 OR(SELECT count(*) FROM lajur.akar_saldo_awal_stok WHERE(perusahaan_id,akar_id)=(h.perusahaan_id,h.akar_id))<>cnt
 OR NOT EXISTS(SELECT FROM lajur.jurnal j WHERE(j.perusahaan_id,j.id,j.tanggal,j.diposting_oleh)=(h.perusahaan_id,h.jurnal_id,h.tanggal,h.pengguna_id))
 THEN RAISE EXCEPTION 'Saldo awal, item, snapshot dan akar tidak lengkap';END IF;
 SELECT jsonb_agg(jsonb_build_array(kode,nilai,0) ORDER BY kode) INTO expected FROM(
  SELECT akun_persediaan kode,sum(nilai::numeric)nilai FROM lajur.item_saldo_awal_stok WHERE(perusahaan_id,dokumen_id)=(h.perusahaan_id,h.id) GROUP BY akun_persediaan)x;
 expected:=expected||jsonb_build_array(jsonb_build_array(h.akun_ekuitas,0,h.total));
 SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit) ORDER BY urutan) INTO actual FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(h.perusahaan_id,h.jurnal_id);
 IF actual IS DISTINCT FROM expected THEN RAISE EXCEPTION 'Jurnal saldo awal tidak cocok dengan nilai stok';END IF;
 IF h.versi=1 THEN
  IF(SELECT count(*) FROM lajur.reservasi_saldo_awal_stok WHERE(perusahaan_id,dokumen_id)=(h.perusahaan_id,h.id))<>1
  OR NOT EXISTS(SELECT FROM lajur.reservasi_saldo_awal_stok WHERE(perusahaan_id,dokumen_id,jenis,permintaan_id)=(h.perusahaan_id,h.id,'posting',h.permintaan_id))
  OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id,permintaan_id)=(h.perusahaan_id,h.jurnal_id,h.permintaan_id))
  OR h.nomor!~('^SA-'||lpad(extract(year FROM h.tanggal)::text,4,'0')||'-[1-9][0-9]*$') THEN
   RAISE EXCEPTION 'Receipt pembukaan tidak lengkap';END IF;
 ELSE
  SELECT * INTO STRICT s FROM lajur.saldo_awal_stok WHERE(perusahaan_id,id)=(h.perusahaan_id,h.asal_id);
  IF(h.akar_id,h.versi,h.gudang_id,h.tanggal,h.nomor,h.snapshot->'gudang') IS DISTINCT FROM(s.akar_id,s.versi+1,s.gudang_id,s.tanggal,s.nomor,s.snapshot->'gudang')
  OR(SELECT count(*) FROM lajur.item_saldo_awal_stok WHERE(perusahaan_id,dokumen_id)=(h.perusahaan_id,s.id))<>cnt
  OR EXISTS(SELECT FROM lajur.item_saldo_awal_stok i JOIN lajur.item_saldo_awal_stok j
   ON(j.perusahaan_id,j.dokumen_id,j.urutan)=(i.perusahaan_id,s.id,i.urutan)
   WHERE(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id) AND
    ROW(i.produk_id,i.satuan_input,i.rasio_satuan,i.rasio_dasar,i.akun_persediaan,i.akun_hpp) IS DISTINCT FROM
    ROW(j.produk_id,j.satuan_input,j.rasio_satuan,j.rasio_dasar,j.akun_persediaan,j.akun_hpp))
  OR(SELECT count(*) FROM lajur.reservasi_saldo_awal_stok WHERE(perusahaan_id,dokumen_id)=(h.perusahaan_id,h.id))<>3
  OR NOT EXISTS(SELECT FROM lajur.reservasi_saldo_awal_stok WHERE(perusahaan_id,dokumen_id,jenis,permintaan_id)=(h.perusahaan_id,h.id,'induk',h.permintaan_id))
  OR NOT EXISTS(SELECT FROM lajur.reservasi_saldo_awal_stok WHERE(perusahaan_id,dokumen_id,jenis,permintaan_id)=(h.perusahaan_id,h.id,'balik',lajur.kunci_anak_saldo_awal(h.permintaan_id,'balik')))
  OR NOT EXISTS(SELECT FROM lajur.reservasi_saldo_awal_stok WHERE(perusahaan_id,dokumen_id,jenis,permintaan_id)=(h.perusahaan_id,h.id,'ganti',lajur.kunci_anak_saldo_awal(h.permintaan_id,'ganti')))
  OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id,permintaan_id)=(h.perusahaan_id,h.jurnal_id,lajur.kunci_anak_saldo_awal(h.permintaan_id,'ganti')))
  OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id,permintaan_id,tanggal,diposting_oleh)=(h.perusahaan_id,h.pembalik_id,lajur.kunci_anak_saldo_awal(h.permintaan_id,'balik'),h.tanggal,h.pengguna_id)) THEN
   RAISE EXCEPTION 'Lineage atau receipt koreksi saldo awal tidak lengkap';END IF;
  SELECT jsonb_agg(jsonb_build_array(akun,kredit,debit) ORDER BY urutan) INTO mirror FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(s.perusahaan_id,s.jurnal_id);
  SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit) ORDER BY urutan) INTO actual FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(h.perusahaan_id,h.pembalik_id);
  IF mirror IS DISTINCT FROM actual THEN RAISE EXCEPTION 'Pembalik saldo awal tidak eksak';END IF;
 END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_saldo_awal() FROM PUBLIC;
CREATE CONSTRAINT TRIGGER saldo_awal_lengkap AFTER INSERT ON lajur.saldo_awal_stok
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_saldo_awal();
CREATE CONSTRAINT TRIGGER saldo_awal_lengkap AFTER INSERT ON lajur.item_saldo_awal_stok
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_saldo_awal();
CREATE CONSTRAINT TRIGGER saldo_awal_lengkap AFTER INSERT ON lajur.akar_saldo_awal_stok
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_saldo_awal();
CREATE CONSTRAINT TRIGGER saldo_awal_lengkap AFTER INSERT ON lajur.reservasi_saldo_awal_stok
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_saldo_awal();

CREATE FUNCTION lajur.jaga_pemetaan_stok() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
 IF(NEW.akun_persediaan,NEW.akun_hpp) IS DISTINCT FROM(OLD.akun_persediaan,OLD.akun_hpp) THEN
  IF current_setting('transaction_isolation')<>'read committed' THEN
   RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Perubahan pemetaan memerlukan READ COMMITTED baru';END IF;
  IF EXISTS(SELECT FROM lajur.akar_saldo_awal_stok WHERE(perusahaan_id,produk_id)=(OLD.perusahaan_id,OLD.produk_id)) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun persediaan dan HPP terkunci karena barang sudah memiliki histori stok';END IF;
 END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_pemetaan_stok() FROM PUBLIC;
CREATE TRIGGER pemetaan_stok_tetap BEFORE UPDATE OF akun_persediaan,akun_hpp ON lajur.profil_persediaan
 FOR EACH ROW EXECUTE FUNCTION lajur.jaga_pemetaan_stok();
SET LOCAL ROLE postgres;
ALTER FUNCTION lajur.jaga_jenis_persediaan() SET lajur.saldo_awal_reader_required='1';
SET LOCAL ROLE lajur_pilot_owner;
GRANT SELECT ON lajur.saldo_awal_stok,lajur.item_saldo_awal_stok,lajur.akar_saldo_awal_stok,lajur.reservasi_saldo_awal_stok,lajur.peristiwa_stok TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.snapshot_saldo_awal(uuid,uuid,uuid,date,text,text,jsonb),lajur.simpan_saldo_awal(uuid,uuid,uuid,text,uuid,date,text,text,jsonb) TO lajur_pilot_a,lajur_pilot_b;

-- Extend exactly the frozen global namespace guard; retain all earlier checks/ACL/config.
DO $namespace$
DECLARE src text;definition text;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,definition FROM pg_proc WHERE oid=to_regprocedure('lajur.kunci_request_biaya(uuid,uuid[])');
 IF md5(src)<>'1f3cf5d6e490d1f82849e9514bf51b91' OR strpos(src,$old$ PERFORM lajur.cek_kunci_hapus_faktur(p_tenant,p_keys);$old$)=0 THEN
  RAISE EXCEPTION 'Baseline request guard tidak cocok; hentikan migrasi23';END IF;
 EXECUTE replace(definition,$old$ PERFORM lajur.cek_kunci_hapus_faktur(p_tenant,p_keys);$old$,$new$ PERFORM lajur.cek_kunci_hapus_faktur(p_tenant,p_keys);
 PERFORM lajur.cek_kunci_saldo_awal(p_tenant,p_keys);$new$);
END $namespace$;
