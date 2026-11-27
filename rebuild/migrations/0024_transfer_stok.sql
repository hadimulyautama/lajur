-- Physical whole-balance movements only. No valuation formula or GL posting.
CREATE TABLE lajur.nomor_transfer_stok (
 perusahaan_id uuid PRIMARY KEY REFERENCES lajur.perusahaan(id), terakhir bigint NOT NULL CHECK(terakhir>0)
);
CREATE TABLE lajur.transfer_stok (
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id), id uuid NOT NULL,
 asal_id uuid, jenis text NOT NULL CHECK(jenis IN('pindah','batal')),
 nomor text NOT NULL CHECK(nomor~'^TG-[0-9]{4}-[1-9][0-9]*$'), ordinal bigint NOT NULL CHECK(ordinal>0),
 gudang_asal_id uuid NOT NULL, gudang_tujuan_id uuid NOT NULL, produk_id uuid NOT NULL,
 tanggal date NOT NULL CHECK(isfinite(tanggal) AND tanggal BETWEEN '0001-01-01'::date AND '9999-12-31'::date),
 referensi text NOT NULL CHECK(referensi=btrim(referensi) AND length(referensi)<=240 AND referensi!~'[[:cntrl:]]'),
 jumlah_dasar numeric NOT NULL CHECK(jumlah_dasar>0 AND jumlah_dasar NOT IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) AND scale(jumlah_dasar)<=6),
 nilai numeric NOT NULL CHECK(nilai>0 AND nilai NOT IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) AND scale(nilai)=0),
 akun_persediaan text NOT NULL, permintaan_id uuid NOT NULL, pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'), snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id), UNIQUE(perusahaan_id,permintaan_id), UNIQUE(perusahaan_id,ordinal),
 UNIQUE(perusahaan_id,asal_id), UNIQUE(perusahaan_id,nomor,jenis),
 FOREIGN KEY(perusahaan_id,asal_id) REFERENCES lajur.transfer_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,gudang_asal_id) REFERENCES lajur.gudang(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,gudang_tujuan_id) REFERENCES lajur.gudang(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,produk_id) REFERENCES lajur.profil_persediaan(perusahaan_id,produk_id),
 FOREIGN KEY(perusahaan_id,akun_persediaan) REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(gudang_asal_id<>gudang_tujuan_id AND id<>permintaan_id AND id IS DISTINCT FROM asal_id),
 CHECK((jenis='pindah' AND asal_id IS NULL) OR(jenis='batal' AND asal_id IS NOT NULL))
);
CREATE INDEX transfer_stok_asal ON lajur.transfer_stok(perusahaan_id,gudang_asal_id,produk_id,tanggal,ordinal);
CREATE INDEX transfer_stok_tujuan ON lajur.transfer_stok(perusahaan_id,gudang_tujuan_id,produk_id,tanggal,ordinal);
DO $rls$
DECLARE n text;
BEGIN
 FOREACH n IN ARRAY ARRAY['nomor_transfer_stok','transfer_stok'] LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
 END LOOP;
END $rls$;
CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.transfer_stok FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.nomor_transfer_stok,lajur.transfer_stok FROM PUBLIC;

CREATE FUNCTION lajur.cek_kunci_transfer(p_tenant uuid,p_keys uuid[]) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF EXISTS(SELECT FROM lajur.transfer_stok WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys)) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah digunakan transfer gudang';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur.cek_kunci_transfer(uuid,uuid[]) FROM PUBLIC;

-- VIEW appended below before functions are installed.

CREATE OR REPLACE VIEW lajur.peristiwa_stok WITH(security_barrier=true) AS
 SELECT h.perusahaan_id,h.gudang_id,i.produk_id,h.tanggal,h.versi*2-1 AS urutan_efektif,h.id AS dokumen_id,h.akar_id,h.jurnal_id,h.nomor,h.versi,
  CASE WHEN h.versi=1 THEN 'awal' ELSE 'ganti' END AS jenis,i.jumlah_dasar AS perubahan_jumlah,i.nilai::numeric AS perubahan_nilai,
  i.akun_persediaan,i.snapshot,h.snapshot->'gudang' AS gudang_snapshot,h.waktu,0::smallint AS kelas_urutan,0::bigint AS ordinal_fisik
 FROM lajur.saldo_awal_stok h JOIN lajur.item_saldo_awal_stok i ON(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id)
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
 UNION ALL
 SELECT h.perusahaan_id,s.gudang_id,i.produk_id,h.tanggal,h.versi*2-2,h.id,h.akar_id,h.pembalik_id,h.nomor,h.versi,'balik',
  -i.jumlah_dasar,-i.nilai::numeric,i.akun_persediaan,i.snapshot,s.snapshot->'gudang',h.waktu,0::smallint,0::bigint
 FROM lajur.saldo_awal_stok h JOIN lajur.saldo_awal_stok s ON(s.perusahaan_id,s.id)=(h.perusahaan_id,h.asal_id)
 JOIN lajur.item_saldo_awal_stok i ON(i.perusahaan_id,i.dokumen_id)=(s.perusahaan_id,s.id)
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
 UNION ALL
 SELECT h.perusahaan_id,leg.gudang,h.produk_id,h.tanggal,0,h.id,coalesce(h.asal_id,h.id),NULL::uuid,h.nomor,
  CASE WHEN h.jenis='pindah' THEN 1 ELSE 2 END,
  CASE WHEN h.jenis='pindah' THEN 'transfer_' ELSE 'transfer_balik_' END||CASE WHEN leg.tanda*(CASE WHEN h.jenis='pindah' THEN 1 ELSE -1 END)<0 THEN 'keluar' ELSE 'masuk' END,
  h.jumlah_dasar*leg.tanda*(CASE WHEN h.jenis='pindah' THEN 1 ELSE -1 END),
  h.nilai*leg.tanda*(CASE WHEN h.jenis='pindah' THEN 1 ELSE -1 END),h.akun_persediaan,
  h.snapshot->'produk',leg.gudang_snapshot,h.waktu,1::smallint,h.ordinal
 FROM lajur.transfer_stok h CROSS JOIN LATERAL(VALUES
  (h.gudang_asal_id,-1,h.snapshot->'gudang_asal'),(h.gudang_tujuan_id,1,h.snapshot->'gudang_tujuan'))leg(gudang,tanda,gudang_snapshot)
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks());
REVOKE ALL ON lajur.peristiwa_stok FROM PUBLIC;

CREATE FUNCTION lajur.saldo_pasangan_transfer(p_tenant uuid,p_gudang uuid,p_produk uuid,p_abaikan uuid)
RETURNS jsonb LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('jumlah',coalesce(sum(perubahan_jumlah),0)::text,'nilai',coalesce(sum(perubahan_nilai),0)::text,
  'terakhir',max(tanggal),'kejadian',count(*),'ordinal',coalesce(max(ordinal_fisik),0))
 FROM lajur.peristiwa_stok WHERE(perusahaan_id,gudang_id,produk_id)=(p_tenant,p_gudang,p_produk) AND dokumen_id IS DISTINCT FROM p_abaikan
$$;
REVOKE ALL ON FUNCTION lajur.saldo_pasangan_transfer(uuid,uuid,uuid,uuid) FROM PUBLIC;

CREATE FUNCTION lajur.snapshot_transfer(p_id uuid,p_asal uuid,p_dari uuid,p_ke uuid,p_produk uuid,p_hari date,p_ref text)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;g lajur.gudang%ROWTYPE;k lajur.gudang%ROWTYPE;p lajur.produk%ROWTYPE;f lajur.profil_persediaan%ROWTYPE;
 r lajur.rekening%ROWTYPE;s lajur.transfer_stok%ROWTYPE;bs jsonb;bt jsonb;gs jsonb;gt jsonb;produk jsonb;periode jsonb;total jsonb;
 q numeric;v numeric;sq numeric;sv numeric;tq numeric;tv numeric;sign integer:=1;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF p_id IS NULL OR p_dari IS NULL OR p_ke IS NULL OR p_produk IS NULL OR p_dari=p_ke OR p_asal=p_id
 OR p_hari IS NULL OR NOT isfinite(p_hari) OR p_hari<'0001-01-01'::date OR p_hari>'9999-12-31'::date
 OR p_ref IS NULL OR p_ref<>btrim(p_ref) OR length(p_ref)>240 OR p_ref~'[[:cntrl:]]' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa gudang berbeda, barang, tanggal dan referensi transfer';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka) ORDER BY id) INTO periode
 FROM lajur.periode WHERE perusahaan_id=t AND p_hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periode,'[]'))<>1 OR(periode->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal transfer harus dalam tepat satu periode terbuka';END IF;
 SELECT * INTO g FROM lajur.gudang WHERE(perusahaan_id,id)=(t,p_dari);
 SELECT * INTO k FROM lajur.gudang WHERE(perusahaan_id,id)=(t,p_ke);
 SELECT * INTO p FROM lajur.produk WHERE(perusahaan_id,id)=(t,p_produk);
 SELECT * INTO f FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,p_produk);
 IF g.id IS NULL OR k.id IS NULL OR p.id IS NULL OR f.produk_id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 SELECT * INTO r FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,f.akun_persediaan);
 IF EXISTS(SELECT FROM lajur.peristiwa_stok WHERE perusahaan_id=t AND produk_id=p_produk AND akun_persediaan<>f.akun_persediaan) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pemetaan nilai stok perlu diperiksa sebelum transfer';END IF;
 bs:=lajur.saldo_pasangan_transfer(t,p_dari,p_produk,p_id);bt:=lajur.saldo_pasangan_transfer(t,p_ke,p_produk,p_id);
 sq:=(bs->>'jumlah')::numeric;sv:=(bs->>'nilai')::numeric;tq:=(bt->>'jumlah')::numeric;tv:=(bt->>'nilai')::numeric;
 IF sq IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR sv IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR tq IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR tv IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR sq<0 OR sv<0 OR tq<0 OR tv<0 OR scale(sq)>6 OR scale(tq)>6 OR sv<>trunc(sv) OR tv<>trunc(tv)
 OR(sq=0)<>(sv=0) OR(tq=0)<>(tv=0) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Saldo jumlah dan nilai perlu diperiksa di Kartu Stok sebelum transfer';END IF;
 IF p_asal IS NULL THEN
  IF NOT g.aktif OR NOT k.aktif OR NOT p.aktif OR NOT f.aktif OR p.jenis<>'barang' OR NOT r.aktif
  OR r.kategori<>'aset' OR r.saldo_normal<>'debit' OR EXISTS(SELECT FROM lajur.rekening WHERE perusahaan_id=t AND induk_kode=r.kode AND aktif) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih gudang, barang milik perusahaan dan akun aset aktif';END IF;
  IF sq=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Belum ada saldo barang yang dapat dipindahkan dari gudang ini';END IF;
  IF(bs->>'terakhir')::date>p_hari OR(bt->>'terakhir')::date>p_hari THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Ada aktivitas stok lebih baru di gudang asal atau tujuan; periksa tanggal di Kartu Stok';END IF;
  q:=sq;v:=sv;
  gs:=jsonb_build_object('id',g.id,'revisi',g.revisi,'kode',g.kode,'nama',g.nama,'lokasi_fisik',g.lokasi_fisik);
  gt:=jsonb_build_object('id',k.id,'revisi',k.revisi,'kode',k.kode,'nama',k.nama,'lokasi_fisik',k.lokasi_fisik);
  produk:=jsonb_build_object('produk',p.id,'revisi',p.revisi,'sku',p.sku,'nama',p.nama,'dasar',p.dasar,
   'profil_revisi',f.revisi,'akun_persediaan',f.akun_persediaan,'nama_aset',r.nama);
 ELSE
  SELECT * INTO s FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(t,p_asal);
  IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF s.jenis<>'pindah' OR(s.gudang_asal_id,s.gudang_tujuan_id,s.produk_id,s.tanggal) IS DISTINCT FROM(p_dari,p_ke,p_produk,p_hari)
  OR EXISTS(SELECT FROM lajur.transfer_stok WHERE(perusahaan_id,asal_id)=(t,p_asal) AND id<>p_id) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Transfer sudah dihapus atau sumber penghapusan tidak sesuai';END IF;
  IF(bs->>'ordinal')::bigint<>s.ordinal OR(bt->>'ordinal')::bigint<>s.ordinal THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada aktivitas stok setelah transfer ini; transfer tidak dapat dihapus';END IF;
  IF(sq,sv,tq,tv) IS DISTINCT FROM((s.snapshot->>'sesudah_asal_jumlah')::numeric,(s.snapshot->>'sesudah_asal_nilai')::numeric,
   (s.snapshot->>'sesudah_tujuan_jumlah')::numeric,(s.snapshot->>'sesudah_tujuan_nilai')::numeric) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Saldo setelah transfer tidak sesuai jejak; periksa Kartu Stok';END IF;
  q:=s.jumlah_dasar;v:=s.nilai;sign:=-1;gs:=s.snapshot->'gudang_asal';gt:=s.snapshot->'gudang_tujuan';produk:=s.snapshot->'produk';
  IF f.akun_persediaan<>s.akun_persediaan THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun persediaan sumber berubah';END IF;
 END IF;
 SELECT jsonb_build_object('jumlah',coalesce(sum(perubahan_jumlah),0)::text,'nilai',coalesce(sum(perubahan_nilai),0)::text) INTO total
 FROM lajur.peristiwa_stok WHERE perusahaan_id=t AND produk_id=p_produk AND tanggal<=p_hari AND dokumen_id<>p_id;
 RETURN jsonb_build_object('id',p_id,'asal',p_asal,'perusahaan',t,'pengguna',a,'tanggal',p_hari,'referensi',p_ref,
  'jenis',CASE WHEN p_asal IS NULL THEN 'pindah' ELSE 'batal' END,'periode',periode,'gudang_asal',gs,'gudang_tujuan',gt,'produk',produk,
  'jumlah',q::text,'nilai',v::text,'saldo_asal',bs,'saldo_tujuan',bt,'total_perusahaan',total,
  'sesudah_asal_jumlah',(sq-sign*q)::text,'sesudah_asal_nilai',(sv-sign*v)::text,
  'sesudah_tujuan_jumlah',(tq+sign*q)::text,'sesudah_tujuan_nilai',(tv+sign*v)::text);
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_transfer(uuid,uuid,uuid,uuid,uuid,date,text) FROM PUBLIC;
CREATE FUNCTION lajur.simpan_transfer(p_id uuid,p_asal uuid,p_key uuid,p_fp text,p_dari uuid,p_ke uuid,p_produk uuid,p_hari date,p_ref text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;isi jsonb;snap jsonb;receipt lajur.transfer_stok%ROWTYPE;s lajur.transfer_stok%ROWTYPE;h integer;mk bigint;gid uuid;n bigint;no text;
BEGIN
 IF p_id IS NULL OR p_key IS NULL OR p_id=p_key OR p_asal=p_id OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan atau dampak belum lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 p_ref:=btrim(coalesce(p_ref,''));
 isi:=jsonb_build_object('id',p_id,'asal',p_asal,'gudang_asal',p_dari,'gudang_tujuan',p_ke,'produk',p_produk,'tanggal',p_hari,'referensi',p_ref,'fingerprint',p_fp);
 SELECT * INTO receipt FROM lajur.transfer_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,isi) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off' THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Simpan memerlukan transaksi READ COMMITTED baru';END IF;
 IF EXISTS(SELECT FROM pg_locks l WHERE l.pid=pg_backend_pid() AND l.locktype='advisory' AND l.granted
  AND((l.objsubid=2 AND l.classid IN(7146072,7146081,7146092)) OR(l.objsubid=1 AND l.mode='ExclusiveLock'))) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Simpan memerlukan request baru sebelum kunci dokumen';END IF;
 PERFORM pg_advisory_xact_lock(7146071,hashtext(t::text||'/'||p_key::text));
 SELECT * INTO receipt FROM lajur.transfer_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,isi) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 PERFORM lajur.kunci_request_biaya(t,ARRAY[p_key]);
 PERFORM lajur.cek_request_baru_biaya(t,p_key);
 IF EXISTS(SELECT FROM lajur.audit_faktur_jasa WHERE(perusahaan_id,permintaan_id)=(t,p_key))
 OR EXISTS(SELECT FROM lajur.audit_biaya_terutang WHERE(perusahaan_id,permintaan_id)=(t,p_key)) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah digunakan modul lain';END IF;
 PERFORM pg_advisory_xact_lock(7146072,hashtext(t::text||'/'||p_id::text));
 IF EXISTS(SELECT FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(t,p_id)) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas transfer sudah digunakan; periksa riwayat';END IF;
 FOR mk IN SELECT DISTINCT k FROM(SELECT hashtextextended(t::text||x::text,22)k FROM unnest(ARRAY[p_dari,p_ke])x
  UNION ALL SELECT hashtextextended(t::text||p_produk::text,5))v ORDER BY k LOOP PERFORM pg_advisory_xact_lock(mk);END LOOP;
 FOR gid IN SELECT DISTINCT x FROM unnest(ARRAY[p_dari,p_ke])x ORDER BY x LOOP
  PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,gid) FOR UPDATE;
 END LOOP;
 PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(t,p_produk) FOR UPDATE;
 PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,p_produk) FOR UPDATE;
 FOR h IN SELECT DISTINCT hashtext(t::text||'/'||x::text||'/'||p_produk::text) FROM unnest(ARRAY[p_dari,p_ke])x ORDER BY 1 LOOP
  PERFORM pg_advisory_xact_lock(7146092,h);
 END LOOP;
 snap:=lajur.snapshot_transfer(p_id,p_asal,p_dari,p_ke,p_produk,p_hari,p_ref);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo atau data berubah sejak dampak dihitung. Periksa dampak terbaru sebelum menyimpan';END IF;
 -- Last lock: counters never precede pair/master locks. Rollback restores it.
 INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1) ON CONFLICT(perusahaan_id) DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO n;
 IF p_asal IS NULL THEN no:='TG-'||lpad(extract(year FROM p_hari)::integer::text,4,'0')||'-'||n::text;
 ELSE SELECT * INTO STRICT s FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(t,p_asal);no:=s.nomor;END IF;
 INSERT INTO lajur.transfer_stok(perusahaan_id,id,asal_id,jenis,nomor,ordinal,gudang_asal_id,gudang_tujuan_id,produk_id,tanggal,referensi,
  jumlah_dasar,nilai,akun_persediaan,permintaan_id,pengguna_id,payload,snapshot)
 VALUES(t,p_id,p_asal,CASE WHEN p_asal IS NULL THEN 'pindah' ELSE 'batal' END,no,n,p_dari,p_ke,p_produk,p_hari,p_ref,
  (snap->>'jumlah')::numeric,(snap->>'nilai')::numeric,snap->'produk'->>'akun_persediaan',p_key,a,isi,snap);
 RETURN p_id;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_transfer(uuid,uuid,uuid,text,uuid,uuid,uuid,date,text) FROM PUBLIC;

CREATE FUNCTION lajur.jaga_transfer_stok() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h lajur.transfer_stok%ROWTYPE;s lajur.transfer_stok%ROWTYPE;expected jsonb;fp text;actor uuid;t uuid;n bigint;
BEGIN
 SELECT * INTO STRICT h FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.id);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,actor FROM lajur.konteks();
 expected:=lajur.snapshot_transfer(h.id,h.asal_id,h.gudang_asal_id,h.gudang_tujuan_id,h.produk_id,h.tanggal,h.referensi);
 fp:=encode(sha256(convert_to(expected::text,'UTF8')),'hex');
 IF h.perusahaan_id<>t OR h.pengguna_id<>actor OR h.waktu<>CURRENT_TIMESTAMP OR h.snapshot IS DISTINCT FROM expected
 OR(h.jumlah_dasar,h.nilai,h.akun_persediaan,h.jenis) IS DISTINCT FROM((expected->>'jumlah')::numeric,(expected->>'nilai')::numeric,
  expected->'produk'->>'akun_persediaan',expected->>'jenis')
 OR h.payload IS DISTINCT FROM jsonb_build_object('id',h.id,'asal',h.asal_id,'gudang_asal',h.gudang_asal_id,'gudang_tujuan',h.gudang_tujuan_id,
  'produk',h.produk_id,'tanggal',h.tanggal,'referensi',h.referensi,'fingerprint',fp) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti transfer tidak sesuai snapshot, aktor atau payload';END IF;
 SELECT terakhir INTO n FROM lajur.nomor_transfer_stok WHERE perusahaan_id=t;
 IF n IS DISTINCT FROM(SELECT max(ordinal) FROM lajur.transfer_stok WHERE perusahaan_id=t)
 OR h.ordinal IS DISTINCT FROM(SELECT coalesce(max(ordinal),0)+1 FROM lajur.transfer_stok WHERE perusahaan_id=t AND ordinal<h.ordinal) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Urutan transfer tidak sesuai counter';END IF;
 IF h.asal_id IS NULL THEN
  IF h.nomor IS DISTINCT FROM 'TG-'||lpad(extract(year FROM h.tanggal)::integer::text,4,'0')||'-'||h.ordinal::text THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nomor transfer tidak sesuai urutan';END IF;
 ELSE
  SELECT * INTO STRICT s FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(t,h.asal_id);
  IF h.nomor<>s.nomor THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembatalan harus tertaut nomor transfer asal';END IF;
 END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_transfer_stok() FROM PUBLIC;
CREATE CONSTRAINT TRIGGER transfer_lengkap AFTER INSERT ON lajur.transfer_stok DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_transfer_stok();

-- Extend shared guards with pinned baseline bodies; never rewrite old history.
DO $extend$
DECLARE src text;definition text;needle text;replacement text;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,definition FROM pg_proc WHERE oid=to_regprocedure('lajur.kunci_request_biaya(uuid,uuid[])');
 needle:=' PERFORM lajur.cek_kunci_saldo_awal(p_tenant,p_keys);';
 IF md5(src)<>'854421c2ac128e0e672e777d142f8268' OR strpos(src,needle)=0 THEN RAISE EXCEPTION 'Baseline request guard tidak cocok; hentikan migrasi24';END IF;
 EXECUTE replace(definition,needle,needle||E'\n PERFORM lajur.cek_kunci_transfer(p_tenant,p_keys);');
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,definition FROM pg_proc WHERE oid=to_regprocedure('lajur.snapshot_saldo_awal(uuid,uuid,uuid,date,text,text,jsonb)');
 needle:=' canon:=lajur.normalisasi_saldo_awal(p_item);';
 IF md5(src)<>'7b50ad78358c487e9de8273406ecf59a' OR strpos(src,needle)=0 THEN RAISE EXCEPTION 'Baseline snapshot saldo awal tidak cocok; hentikan migrasi24';END IF;
 replacement:=$patch$
 IF EXISTS(SELECT FROM lajur.transfer_stok z JOIN jsonb_array_elements(canon)v ON z.produk_id=(v->>'produk')::uuid
 WHERE z.perusahaan_id=t AND p_gudang IN(z.gudang_asal_id,z.gudang_tujuan_id)) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sudah ada transfer stok pada barang/gudang ini; saldo awal tidak dapat ditambah atau dikoreksi';END IF;
$patch$;
 EXECUTE replace(definition,needle,needle||replacement);
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,definition FROM pg_proc WHERE oid=to_regprocedure('lajur.jaga_saldo_awal()');
 needle:=' SELECT * INTO STRICT h FROM lajur.saldo_awal_stok WHERE(perusahaan_id,id)=(NEW.perusahaan_id,doc);';
 IF md5(src)<>'841360080cb5ceba3c04f7585d495138' OR strpos(src,needle)=0 THEN RAISE EXCEPTION 'Baseline guard saldo awal tidak cocok; hentikan migrasi24';END IF;
 replacement:=$patch$
 IF EXISTS(SELECT FROM lajur.item_saldo_awal_stok i JOIN lajur.transfer_stok z ON(z.perusahaan_id,z.produk_id)=(i.perusahaan_id,i.produk_id)
 WHERE(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id) AND h.gudang_id IN(z.gudang_asal_id,z.gudang_tujuan_id)) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Histori transfer mengunci pembukaan barang/gudang ini';END IF;
$patch$;
 EXECUTE replace(definition,needle,needle||replacement);
END $extend$;
GRANT SELECT ON lajur.transfer_stok TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.snapshot_transfer(uuid,uuid,uuid,uuid,uuid,date,text),lajur.simpan_transfer(uuid,uuid,uuid,text,uuid,uuid,uuid,date,text) TO lajur_pilot_a,lajur_pilot_b;
