-- Explicit source-pool partial allocation and atomic traced correction.
-- Historical0024 SQL/rows/payloads are never rewritten.
ALTER TABLE lajur.transfer_stok DROP CONSTRAINT transfer_stok_nilai_check;
ALTER TABLE lajur.transfer_stok ADD CONSTRAINT transfer_stok_nilai_check CHECK(nilai>=0 AND nilai NOT IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) AND scale(nilai)=0);
CREATE TABLE lajur.koreksi_transfer_stok(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,
 asal_id uuid NOT NULL,pembalik_id uuid NOT NULL,pengganti_id uuid NOT NULL,permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,asal_id),UNIQUE(perusahaan_id,pembalik_id),UNIQUE(perusahaan_id,pengganti_id),
 FOREIGN KEY(perusahaan_id,asal_id) REFERENCES lajur.transfer_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pembalik_id) REFERENCES lajur.transfer_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pengganti_id) REFERENCES lajur.transfer_stok(perusahaan_id,id),
 CHECK(id<>permintaan_id AND asal_id<>pembalik_id AND asal_id<>pengganti_id AND pembalik_id<>pengganti_id)
);
ALTER TABLE lajur.koreksi_transfer_stok ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.koreksi_transfer_stok FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.koreksi_transfer_stok USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.koreksi_transfer_stok FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.koreksi_transfer_stok FROM PUBLIC;

CREATE FUNCTION lajur._validasi_jumlah_transfer25(p_mode text,p_jumlah numeric,p_balik boolean)
RETURNS void LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
BEGIN
 IF p_balik IS NULL OR p_mode IS NULL OR(p_balik AND p_mode<>'balik') OR(NOT p_balik AND p_mode NOT IN('seluruh','sebagian')) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih mode transfer yang sesuai';END IF;
 IF p_mode IN('seluruh','balik') THEN
  IF p_jumlah IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kosongkan jumlah untuk Seluruh saldo atau pilih Sebagian';END IF;
 ELSIF p_jumlah IS NULL OR p_jumlah IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR p_jumlah<=0 OR scale(p_jumlah)>6 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah harus positif dan maksimal enam desimal';END IF;
END $$;

CREATE FUNCTION lajur._saldo_transfer25(p_tenant uuid,p_gudang uuid,p_produk uuid,p_abaikan uuid,p_sebelum bigint)
RETURNS jsonb LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('jumlah',coalesce(sum(perubahan_jumlah),0)::text,'nilai',coalesce(sum(perubahan_nilai),0)::text,
 'terakhir',max(tanggal),'kejadian',count(*),'ordinal',coalesce(max(ordinal_fisik),0))
 FROM lajur.peristiwa_stok WHERE(perusahaan_id,gudang_id,produk_id)=(p_tenant,p_gudang,p_produk)
 AND dokumen_id IS DISTINCT FROM p_abaikan AND(p_sebelum IS NULL OR kelas_urutan=0 OR ordinal_fisik<p_sebelum)
$$;

CREATE FUNCTION lajur._snapshot_transfer25(p_id uuid,p_asal uuid,p_dari uuid,p_ke uuid,p_produk uuid,p_hari date,p_ref text,p_mode text,p_jumlah numeric,p_abaikan uuid,p_sebelum bigint,p_lama boolean)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;g lajur.gudang%ROWTYPE;k lajur.gudang%ROWTYPE;p lajur.produk%ROWTYPE;f lajur.profil_persediaan%ROWTYPE;
 r lajur.rekening%ROWTYPE;s lajur.transfer_stok%ROWTYPE;bs jsonb;bt jsonb;gs jsonb;gt jsonb;produk jsonb;periode jsonb;total jsonb;
 q numeric;v numeric;numerator numeric;denominator numeric;sq numeric;sv numeric;tq numeric;tv numeric;sign integer:=1;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 PERFORM lajur._validasi_jumlah_transfer25(p_mode,p_jumlah,p_asal IS NOT NULL);
 IF p_id IS NULL OR p_dari IS NULL OR p_ke IS NULL OR p_produk IS NULL OR p_dari=p_ke OR p_asal=p_id OR p_mode IS NULL OR p_lama IS NULL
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
 bs:=lajur._saldo_transfer25(t,p_dari,p_produk,p_abaikan,p_sebelum);bt:=lajur._saldo_transfer25(t,p_ke,p_produk,p_abaikan,p_sebelum);
 sq:=(bs->>'jumlah')::numeric;sv:=(bs->>'nilai')::numeric;tq:=(bt->>'jumlah')::numeric;tv:=(bt->>'nilai')::numeric;
 IF sq IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR sv IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR tq IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR tv IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR sq<0 OR sv<0 OR tq<0 OR tv<0 OR scale(sq)>6 OR scale(tq)>6 OR sv<>trunc(sv) OR tv<>trunc(tv)
 OR(sq=0 AND sv<>0) OR(tq=0 AND tv<>0) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Saldo jumlah dan nilai perlu diperiksa di Kartu Stok sebelum transfer';END IF;
 IF p_asal IS NULL THEN
  IF NOT g.aktif OR NOT k.aktif OR NOT p.aktif OR NOT f.aktif OR p.jenis<>'barang' OR NOT r.aktif
  OR r.kategori<>'aset' OR r.saldo_normal<>'debit' OR EXISTS(SELECT FROM lajur.rekening WHERE perusahaan_id=t AND induk_kode=r.kode AND aktif) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih gudang, barang milik perusahaan dan akun aset aktif';END IF;
  IF sq=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Belum ada saldo barang yang dapat dipindahkan dari gudang ini';END IF;
  IF(bs->>'terakhir')::date>p_hari OR(bt->>'terakhir')::date>p_hari THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Ada aktivitas stok lebih baru di gudang asal atau tujuan; periksa tanggal di Kartu Stok';END IF;
  IF p_mode='seluruh' THEN
   IF p_jumlah IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kosongkan jumlah untuk Seluruh saldo atau pilih Sebagian';END IF;
   q:=sq;v:=sv;
  ELSIF p_mode='sebagian' AND NOT p_lama THEN
   IF p_jumlah IS NULL OR p_jumlah IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR p_jumlah<=0 OR scale(p_jumlah)>6 OR p_jumlah>sq THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah harus positif, maksimal enam desimal dan tidak melebihi saldo asal';END IF;
   q:=trim_scale(p_jumlah);
   IF q=sq THEN v:=sv;ELSE
    numerator:=sv*(q*1000000);denominator:=sq*1000000;
    v:=div(numerator,denominator)+CASE WHEN 2*mod(numerator,denominator)>=denominator THEN 1 ELSE 0 END;
   END IF;
  ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih Seluruh saldo atau Sebagian';END IF;
  gs:=jsonb_build_object('id',g.id,'revisi',g.revisi,'kode',g.kode,'nama',g.nama,'lokasi_fisik',g.lokasi_fisik);
  gt:=jsonb_build_object('id',k.id,'revisi',k.revisi,'kode',k.kode,'nama',k.nama,'lokasi_fisik',k.lokasi_fisik);
  produk:=jsonb_build_object('produk',p.id,'revisi',p.revisi,'sku',p.sku,'nama',p.nama,'dasar',p.dasar,
   'profil_revisi',f.revisi,'akun_persediaan',f.akun_persediaan,'nama_aset',r.nama);
 ELSE
  IF p_mode<>'balik' OR p_jumlah IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pembalik memakai jumlah dan nilai asli';END IF;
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
 FROM lajur.peristiwa_stok WHERE perusahaan_id=t AND produk_id=p_produk AND tanggal<=p_hari AND dokumen_id IS DISTINCT FROM p_abaikan AND(p_sebelum IS NULL OR kelas_urutan=0 OR ordinal_fisik<p_sebelum);
 RETURN jsonb_build_object('id',p_id,'asal',p_asal,'perusahaan',t,'pengguna',a,'tanggal',p_hari,'referensi',p_ref,
  'jenis',CASE WHEN p_asal IS NULL THEN 'pindah' ELSE 'batal' END,'periode',periode,'gudang_asal',gs,'gudang_tujuan',gt,'produk',produk,
  'jumlah',q::text,'nilai',v::text,'saldo_asal',bs,'saldo_tujuan',bt,'total_perusahaan',total,
  'sesudah_asal_jumlah',(sq-sign*q)::text,'sesudah_asal_nilai',(sv-sign*v)::text,
  'sesudah_tujuan_jumlah',(tq+sign*q)::text,'sesudah_tujuan_nilai',(tv+sign*v)::text)
  ||CASE WHEN p_lama THEN '{}'::jsonb ELSE jsonb_build_object('kontrak',25,'mode',p_mode,
   'jumlah_diminta',CASE WHEN p_mode='sebagian' THEN trim_scale(p_jumlah)::text ELSE NULL END,
   'aturan_alokasi',CASE WHEN p_asal IS NULL THEN 'PROPORSI_SALDO_HALF_UP_SEN_1' ELSE 'INVERSE_NILAI_ASLI' END) END;
END $$;

CREATE OR REPLACE FUNCTION lajur.snapshot_transfer(p_id uuid,p_asal uuid,p_dari uuid,p_ke uuid,p_produk uuid,p_hari date,p_ref text)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT lajur._snapshot_transfer25(p_id,p_asal,p_dari,p_ke,p_produk,p_hari,p_ref,CASE WHEN p_asal IS NULL THEN 'seluruh' ELSE 'balik' END,NULL,p_id,NULL,true)
$$;
CREATE FUNCTION lajur.snapshot_transfer_sebagian(p_id uuid,p_dari uuid,p_ke uuid,p_produk uuid,p_hari date,p_ref text,p_mode text,p_jumlah numeric)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT lajur._snapshot_transfer25(p_id,NULL,p_dari,p_ke,p_produk,p_hari,p_ref,p_mode,p_jumlah,p_id,NULL,false)
$$;

CREATE FUNCTION lajur._payload_transfer25(p_id uuid,p_asal uuid,p_fp text,p_dari uuid,p_ke uuid,p_produk uuid,p_hari date,p_ref text,p_mode text,p_jumlah numeric,p_lama boolean)
RETURNS jsonb LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('id',p_id,'asal',p_asal,'gudang_asal',p_dari,'gudang_tujuan',p_ke,'produk',p_produk,'tanggal',p_hari,'referensi',p_ref,'fingerprint',p_fp)
 ||CASE WHEN p_lama THEN '{}'::jsonb ELSE jsonb_build_object('kontrak',25,'mode',p_mode,'jumlah_diminta',CASE WHEN p_mode='sebagian' THEN trim_scale(p_jumlah)::text ELSE NULL END) END
$$;
CREATE FUNCTION lajur._kunci_request_transfer25(p_t uuid,p_keys uuid[])
RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h integer;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off' THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Simpan memerlukan transaksi READ COMMITTED baru';END IF;
 IF EXISTS(SELECT FROM pg_locks l WHERE l.pid=pg_backend_pid() AND l.locktype='advisory' AND l.granted
  AND((l.objsubid=2 AND l.classid IN(7146072,7146081,7146092)) OR(l.objsubid=1 AND l.mode='ExclusiveLock'))) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Simpan memerlukan request baru sebelum kunci dokumen';END IF;
 FOR h IN SELECT DISTINCT hashtext(p_t::text||'/'||x::text) k FROM unnest(p_keys)x ORDER BY k LOOP
  PERFORM pg_advisory_xact_lock(7146071,h);
 END LOOP;
END $$;
CREATE FUNCTION lajur._kunci_data_transfer25(p_t uuid,p_keys uuid[],p_docs_baru uuid[],p_docs_lama uuid[],p_dari uuid,p_ke uuid,p_produk uuid)
RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE key uuid;doc uuid;mk bigint;gid uuid;h integer;
BEGIN
 PERFORM lajur.kunci_request_biaya(p_t,p_keys);
 FOREACH key IN ARRAY p_keys LOOP
  PERFORM lajur.cek_request_baru_biaya(p_t,key);
  IF EXISTS(SELECT FROM lajur.audit_faktur_jasa WHERE(perusahaan_id,permintaan_id)=(p_t,key))
  OR EXISTS(SELECT FROM lajur.audit_biaya_terutang WHERE(perusahaan_id,permintaan_id)=(p_t,key)) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah digunakan modul lain';END IF;
 END LOOP;
 FOR h IN SELECT DISTINCT hashtext(p_t::text||'/'||x::text) k FROM unnest(p_docs_baru||p_docs_lama)x WHERE x IS NOT NULL ORDER BY k LOOP
  PERFORM pg_advisory_xact_lock(7146072,h);
 END LOOP;
 IF EXISTS(SELECT FROM lajur.transfer_stok WHERE perusahaan_id=p_t AND id=ANY(p_docs_baru))
 OR EXISTS(SELECT FROM lajur.koreksi_transfer_stok WHERE perusahaan_id=p_t AND id=ANY(p_docs_baru)) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas transfer sudah digunakan; periksa riwayat';END IF;
 FOR mk IN SELECT DISTINCT k FROM(SELECT hashtextextended(p_t::text||x::text,22)k FROM unnest(ARRAY[p_dari,p_ke])x
 UNION ALL SELECT hashtextextended(p_t::text||p_produk::text,5))v ORDER BY k LOOP PERFORM pg_advisory_xact_lock(mk);END LOOP;
 FOR gid IN SELECT DISTINCT x FROM unnest(ARRAY[p_dari,p_ke])x ORDER BY x LOOP
  PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(p_t,gid) FOR UPDATE;
 END LOOP;
 PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(p_t,p_produk) FOR UPDATE;
 PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(p_t,p_produk) FOR UPDATE;
 FOR h IN SELECT DISTINCT hashtext(p_t::text||'/'||x::text||'/'||p_produk::text) FROM unnest(ARRAY[p_dari,p_ke])x ORDER BY 1 LOOP
  PERFORM pg_advisory_xact_lock(7146092,h);
 END LOOP;
END $$;
CREATE FUNCTION lajur._catat_transfer25(p_id uuid,p_asal uuid,p_key uuid,p_dari uuid,p_ke uuid,p_produk uuid,p_hari date,p_ref text,p_mode text,p_jumlah numeric,p_lama boolean)
RETURNS uuid LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;snap jsonb;fp text;n bigint;no text;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 snap:=lajur._snapshot_transfer25(p_id,p_asal,p_dari,p_ke,p_produk,p_hari,p_ref,p_mode,p_jumlah,p_id,NULL,p_lama);
 -- Caller already holds authority, all requests/documents/master/pairs. Counter is last.
 INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1) ON CONFLICT(perusahaan_id) DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO n;
 IF snap IS DISTINCT FROM lajur._snapshot_transfer25(p_id,p_asal,p_dari,p_ke,p_produk,p_hari,p_ref,p_mode,p_jumlah,p_id,n,p_lama) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Urutan atau saldo berubah sebelum pencatatan';END IF;
 fp:=encode(sha256(convert_to(snap::text,'UTF8')),'hex');
 IF p_asal IS NULL THEN no:='TG-'||lpad(extract(year FROM p_hari)::integer::text,4,'0')||'-'||n::text;
 ELSE SELECT nomor INTO STRICT no FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(t,p_asal);END IF;
 INSERT INTO lajur.transfer_stok(perusahaan_id,id,asal_id,jenis,nomor,ordinal,gudang_asal_id,gudang_tujuan_id,produk_id,tanggal,referensi,jumlah_dasar,nilai,akun_persediaan,permintaan_id,pengguna_id,payload,snapshot)
 VALUES(t,p_id,p_asal,CASE WHEN p_asal IS NULL THEN 'pindah' ELSE 'batal' END,no,n,p_dari,p_ke,p_produk,p_hari,p_ref,
 (snap->>'jumlah')::numeric,(snap->>'nilai')::numeric,snap->'produk'->>'akun_persediaan',p_key,a,
 lajur._payload_transfer25(p_id,p_asal,fp,p_dari,p_ke,p_produk,p_hari,p_ref,p_mode,p_jumlah,p_lama),snap);
 RETURN p_id;
END $$;
CREATE FUNCTION lajur._simpan_transfer25(p_id uuid,p_asal uuid,p_key uuid,p_fp text,p_dari uuid,p_ke uuid,p_produk uuid,p_hari date,p_ref text,p_mode text,p_jumlah numeric,p_lama boolean)
RETURNS uuid LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;isi jsonb;snap jsonb;receipt lajur.transfer_stok%ROWTYPE;
BEGIN
 IF p_id IS NULL OR p_key IS NULL OR p_id=p_key OR p_asal=p_id OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan atau dampak belum lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();p_ref:=btrim(coalesce(p_ref,''));
 PERFORM lajur._validasi_jumlah_transfer25(p_mode,p_jumlah,p_asal IS NOT NULL);
 isi:=lajur._payload_transfer25(p_id,p_asal,p_fp,p_dari,p_ke,p_produk,p_hari,p_ref,p_mode,p_jumlah,p_lama);
 SELECT * INTO receipt FROM lajur.transfer_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,isi) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;RETURN receipt.id;
 END IF;
 PERFORM lajur._kunci_request_transfer25(t,ARRAY[p_key]);
 SELECT * INTO receipt FROM lajur.transfer_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,isi) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;RETURN receipt.id;
 END IF;
 PERFORM lajur._kunci_data_transfer25(t,ARRAY[p_key],ARRAY[p_id],ARRAY[p_asal],p_dari,p_ke,p_produk);
 snap:=lajur._snapshot_transfer25(p_id,p_asal,p_dari,p_ke,p_produk,p_hari,p_ref,p_mode,p_jumlah,p_id,NULL,p_lama);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo atau data berubah sejak dampak dihitung. Periksa dampak terbaru sebelum menyimpan';END IF;
 RETURN lajur._catat_transfer25(p_id,p_asal,p_key,p_dari,p_ke,p_produk,p_hari,p_ref,p_mode,p_jumlah,p_lama);
END $$;
CREATE OR REPLACE FUNCTION lajur.simpan_transfer(p_id uuid,p_asal uuid,p_key uuid,p_fp text,p_dari uuid,p_ke uuid,p_produk uuid,p_hari date,p_ref text)
RETURNS uuid LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT lajur._simpan_transfer25(p_id,p_asal,p_key,p_fp,p_dari,p_ke,p_produk,p_hari,p_ref,CASE WHEN p_asal IS NULL THEN 'seluruh' ELSE 'balik' END,NULL,true)
$$;
CREATE FUNCTION lajur.simpan_transfer_sebagian(p_id uuid,p_key uuid,p_fp text,p_dari uuid,p_ke uuid,p_produk uuid,p_hari date,p_ref text,p_mode text,p_jumlah numeric)
RETURNS uuid LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT lajur._simpan_transfer25(p_id,NULL,p_key,p_fp,p_dari,p_ke,p_produk,p_hari,p_ref,p_mode,p_jumlah,false)
$$;

CREATE FUNCTION lajur._ids_koreksi_transfer25(p_id uuid,p_key uuid) RETURNS uuid[] LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT ARRAY[md5('lajur25/inverse/'||p_id::text)::uuid,md5('lajur25/replacement/'||p_id::text)::uuid,
 md5('lajur25/inverse-request/'||p_key::text)::uuid,md5('lajur25/replacement-request/'||p_key::text)::uuid]
$$;
CREATE FUNCTION lajur._snapshot_koreksi_transfer25(p_id uuid,p_asal uuid,p_mode text,p_jumlah numeric,p_ref text,p_sebelum bigint)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;s lajur.transfer_stok%ROWTYPE;ids uuid[];inv jsonb;rep jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF p_id IS NULL OR p_asal IS NULL OR p_id=p_asal THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas koreksi tidak lengkap';END IF;
 SELECT * INTO s FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(t,p_asal);IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 ids:=lajur._ids_koreksi_transfer25(p_id,NULL);
 inv:=lajur._snapshot_transfer25(ids[1],p_asal,s.gudang_asal_id,s.gudang_tujuan_id,s.produk_id,s.tanggal,'Koreksi '||s.nomor,'balik',NULL,ids[1],p_sebelum,false);
 -- Ignore only the active leaf to preview its virtual inverse, not the root/history.
 rep:=lajur._snapshot_transfer25(ids[2],NULL,s.gudang_asal_id,s.gudang_tujuan_id,s.produk_id,s.tanggal,p_ref,p_mode,p_jumlah,p_asal,p_sebelum,false);
 RETURN jsonb_build_object('kontrak',25,'tindakan','koreksi','id',p_id,'asal',p_asal,'pengguna',a,'perusahaan',t,
 'tanggal',s.tanggal,'mode',p_mode,'jumlah_diminta',CASE WHEN p_mode='sebagian' THEN trim_scale(p_jumlah)::text ELSE NULL END,
 'referensi',p_ref,'pembalik_id',ids[1],'pengganti_id',ids[2],'inverse',inv,'pengganti',rep);
END $$;
CREATE FUNCTION lajur.snapshot_koreksi_transfer(p_id uuid,p_asal uuid,p_mode text,p_jumlah numeric,p_ref text)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT lajur._snapshot_koreksi_transfer25(p_id,p_asal,p_mode,p_jumlah,p_ref,NULL)
$$;
CREATE FUNCTION lajur._payload_koreksi_transfer25(p_id uuid,p_asal uuid,p_fp text,p_mode text,p_jumlah numeric,p_ref text)
RETURNS jsonb LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('kontrak',25,'tindakan','koreksi','id',p_id,'asal',p_asal,'fingerprint',p_fp,'mode',p_mode,
 'jumlah_diminta',CASE WHEN p_mode='sebagian' THEN trim_scale(p_jumlah)::text ELSE NULL END,'referensi',p_ref)
$$;
CREATE FUNCTION lajur.simpan_koreksi_transfer(p_id uuid,p_asal uuid,p_key uuid,p_fp text,p_mode text,p_jumlah numeric,p_ref text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;s lajur.transfer_stok%ROWTYPE;receipt lajur.koreksi_transfer_stok%ROWTYPE;ids uuid[];isi jsonb;snap jsonb;inverse_id uuid;replacement_id uuid;
BEGIN
 IF p_id IS NULL OR p_asal IS NULL OR p_key IS NULL OR p_id=p_key OR p_id=p_asal OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan koreksi belum lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();p_ref:=btrim(coalesce(p_ref,''));
 PERFORM lajur._validasi_jumlah_transfer25(p_mode,p_jumlah,false);
 isi:=lajur._payload_koreksi_transfer25(p_id,p_asal,p_fp,p_mode,p_jumlah,p_ref);
 SELECT * INTO receipt FROM lajur.koreksi_transfer_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,isi) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;RETURN receipt.pengganti_id;
 END IF;
 ids:=lajur._ids_koreksi_transfer25(p_id,p_key);
 IF(SELECT count(DISTINCT x) FROM unnest(ARRAY[p_id,p_key,p_asal]||ids)x)<>7 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas koreksi dan anak harus berbeda';END IF;
 PERFORM lajur._kunci_request_transfer25(t,ARRAY[p_key,ids[3],ids[4]]);
 SELECT * INTO receipt FROM lajur.koreksi_transfer_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,isi) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;RETURN receipt.pengganti_id;
 END IF;
 SELECT * INTO s FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(t,p_asal);IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 PERFORM lajur._kunci_data_transfer25(t,ARRAY[p_key,ids[3],ids[4]],ARRAY[p_id,ids[1],ids[2]],ARRAY[p_asal],s.gudang_asal_id,s.gudang_tujuan_id,s.produk_id);
 snap:=lajur._snapshot_koreksi_transfer25(p_id,p_asal,p_mode,p_jumlah,p_ref,NULL);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo atau data berubah sejak dampak dihitung. Periksa dampak terbaru sebelum menyimpan';END IF;
 inverse_id:=lajur._catat_transfer25(ids[1],p_asal,ids[3],s.gudang_asal_id,s.gudang_tujuan_id,s.produk_id,s.tanggal,'Koreksi '||s.nomor,'balik',NULL,false);
 replacement_id:=lajur._catat_transfer25(ids[2],NULL,ids[4],s.gudang_asal_id,s.gudang_tujuan_id,s.produk_id,s.tanggal,p_ref,p_mode,p_jumlah,false);
 INSERT INTO lajur.koreksi_transfer_stok(perusahaan_id,id,asal_id,pembalik_id,pengganti_id,permintaan_id,pengguna_id,payload,snapshot)
 VALUES(t,p_id,p_asal,inverse_id,replacement_id,p_key,a,isi,snap);
 RETURN replacement_id;
END $$;

CREATE OR REPLACE FUNCTION lajur.jaga_transfer_stok() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h lajur.transfer_stok%ROWTYPE;s lajur.transfer_stok%ROWTYPE;expected jsonb;fp text;actor uuid;t uuid;n bigint;lama boolean;mode text;qty numeric;
BEGIN
 SELECT * INTO STRICT h FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.id);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,actor FROM lajur.konteks();lama:=NOT(h.payload?'kontrak');
 IF NOT lama AND h.payload->'kontrak'<>'25'::jsonb THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kontrak transfer tidak dikenal';END IF;
 mode:=CASE WHEN lama THEN CASE WHEN h.asal_id IS NULL THEN 'seluruh' ELSE 'balik' END ELSE h.payload->>'mode' END;
 qty:=CASE WHEN lama THEN NULL ELSE(h.payload->>'jumlah_diminta')::numeric END;
 expected:=lajur._snapshot_transfer25(h.id,h.asal_id,h.gudang_asal_id,h.gudang_tujuan_id,h.produk_id,h.tanggal,h.referensi,mode,qty,h.id,h.ordinal,lama);
 fp:=encode(sha256(convert_to(expected::text,'UTF8')),'hex');
 IF h.perusahaan_id<>t OR h.pengguna_id<>actor OR h.waktu<>CURRENT_TIMESTAMP OR h.snapshot IS DISTINCT FROM expected
 OR(h.jumlah_dasar,h.nilai,h.akun_persediaan,h.jenis) IS DISTINCT FROM((expected->>'jumlah')::numeric,(expected->>'nilai')::numeric,expected->'produk'->>'akun_persediaan',expected->>'jenis')
 OR h.payload IS DISTINCT FROM lajur._payload_transfer25(h.id,h.asal_id,fp,h.gudang_asal_id,h.gudang_tujuan_id,h.produk_id,h.tanggal,h.referensi,mode,qty,lama) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti transfer tidak sesuai snapshot prefix, aktor atau payload';END IF;
 SELECT terakhir INTO n FROM lajur.nomor_transfer_stok WHERE perusahaan_id=t;
 IF n IS DISTINCT FROM(SELECT max(ordinal) FROM lajur.transfer_stok WHERE perusahaan_id=t)
 OR h.ordinal IS DISTINCT FROM(SELECT coalesce(max(ordinal),0)+1 FROM lajur.transfer_stok WHERE perusahaan_id=t AND ordinal<h.ordinal) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Urutan transfer tidak sesuai counter';END IF;
 IF h.asal_id IS NULL THEN
  IF h.nomor IS DISTINCT FROM 'TG-'||lpad(extract(year FROM h.tanggal)::integer::text,4,'0')||'-'||h.ordinal::text THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nomor transfer tidak sesuai urutan';END IF;
 ELSE SELECT * INTO STRICT s FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(t,h.asal_id);IF h.nomor<>s.nomor THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik harus tertaut nomor asal';END IF;END IF;
 RETURN NULL;
END $$;
CREATE FUNCTION lajur.jaga_koreksi_transfer() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h lajur.koreksi_transfer_stok%ROWTYPE;s lajur.transfer_stok%ROWTYPE;i lajur.transfer_stok%ROWTYPE;r lajur.transfer_stok%ROWTYPE;
 t uuid;a uuid;expected jsonb;fp text;ids uuid[];qty numeric;
BEGIN
 SELECT * INTO STRICT h FROM lajur.koreksi_transfer_stok WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.id);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT * INTO STRICT s FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(t,h.asal_id);
 SELECT * INTO STRICT i FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(t,h.pembalik_id);
 SELECT * INTO STRICT r FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(t,h.pengganti_id);
 ids:=lajur._ids_koreksi_transfer25(h.id,h.permintaan_id);qty:=(h.payload->>'jumlah_diminta')::numeric;
 expected:=lajur._snapshot_koreksi_transfer25(h.id,h.asal_id,h.payload->>'mode',qty,h.payload->>'referensi',i.ordinal);
 fp:=encode(sha256(convert_to(expected::text,'UTF8')),'hex');
 IF h.perusahaan_id<>t OR h.pengguna_id<>a OR h.waktu<>CURRENT_TIMESTAMP OR h.snapshot IS DISTINCT FROM expected
 OR h.payload IS DISTINCT FROM lajur._payload_koreksi_transfer25(h.id,h.asal_id,fp,h.payload->>'mode',qty,h.payload->>'referensi')
 OR(h.pembalik_id,h.pengganti_id,i.permintaan_id,r.permintaan_id) IS DISTINCT FROM(ids[1],ids[2],ids[3],ids[4])
 OR i.jenis<>'batal' OR i.asal_id<>s.id OR r.jenis<>'pindah' OR r.asal_id IS NOT NULL OR r.ordinal<>i.ordinal+1
 OR(i.jumlah_dasar,i.nilai) IS DISTINCT FROM(s.jumlah_dasar,s.nilai)
 OR(r.jumlah_dasar,r.nilai,r.akun_persediaan) IS DISTINCT FROM((expected->'pengganti'->>'jumlah')::numeric,(expected->'pengganti'->>'nilai')::numeric,s.akun_persediaan)
 OR(r.referensi,i.referensi,r.payload->'kontrak',r.payload->>'mode',r.payload->'jumlah_diminta',i.payload->'kontrak',i.payload->>'mode',i.payload->'jumlah_diminta')
 IS DISTINCT FROM(expected->'pengganti'->>'referensi',expected->'inverse'->>'referensi','25'::jsonb,expected->'pengganti'->>'mode',expected->'pengganti'->'jumlah_diminta','25'::jsonb,'balik','null'::jsonb)
 OR(r.gudang_asal_id,r.gudang_tujuan_id,r.produk_id,r.tanggal) IS DISTINCT FROM(s.gudang_asal_id,s.gudang_tujuan_id,s.produk_id,s.tanggal)
 OR(i.pengguna_id,r.pengguna_id,i.waktu,r.waktu) IS DISTINCT FROM(a,a,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Koreksi harus memuat inverse dan pengganti atomik sesuai sumber/prefix';END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER koreksi_transfer_lengkap AFTER INSERT ON lajur.koreksi_transfer_stok DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_koreksi_transfer();
CREATE OR REPLACE FUNCTION lajur.cek_kunci_transfer(p_tenant uuid,p_keys uuid[]) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF EXISTS(SELECT FROM lajur.transfer_stok WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.koreksi_transfer_stok WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys)) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah digunakan transfer atau koreksi gudang';END IF;
END $$;

-- Private helpers are never callable by pilot/PUBLIC, including wrong direct DML paths.
DO $private$
DECLARE f record;
BEGIN
 FOR f IN SELECT p.oid::regprocedure sig FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
 WHERE n.nspname='lajur' AND(p.proname LIKE '\_%transfer25' ESCAPE '\' OR p.proname IN('jaga_koreksi_transfer','snapshot_transfer_sebagian','simpan_transfer_sebagian','snapshot_koreksi_transfer','simpan_koreksi_transfer')) LOOP
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b',f.sig);
 END LOOP;
END $private$;
GRANT SELECT ON lajur.koreksi_transfer_stok TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.snapshot_transfer_sebagian(uuid,uuid,uuid,uuid,date,text,text,numeric),lajur.simpan_transfer_sebagian(uuid,uuid,text,uuid,uuid,uuid,date,text,text,numeric),
 lajur.snapshot_koreksi_transfer(uuid,uuid,text,numeric,text),lajur.simpan_koreksi_transfer(uuid,uuid,uuid,text,text,numeric,text) TO lajur_pilot_a,lajur_pilot_b;

REVOKE ALL ON FUNCTION lajur._saldo_transfer25(uuid,uuid,uuid,uuid,bigint) FROM PUBLIC;
REVOKE ALL ON FUNCTION lajur._snapshot_transfer25(uuid,uuid,uuid,uuid,uuid,date,text,text,numeric,uuid,bigint,boolean) FROM PUBLIC;
REVOKE ALL ON FUNCTION lajur._payload_transfer25(uuid,uuid,text,uuid,uuid,uuid,date,text,text,numeric,boolean) FROM PUBLIC;
REVOKE ALL ON FUNCTION lajur._kunci_request_transfer25(uuid,uuid[]) FROM PUBLIC;
REVOKE ALL ON FUNCTION lajur._kunci_data_transfer25(uuid,uuid[],uuid[],uuid[],uuid,uuid,uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lajur._catat_transfer25(uuid,uuid,uuid,uuid,uuid,uuid,date,text,text,numeric,boolean) FROM PUBLIC;
REVOKE ALL ON FUNCTION lajur._simpan_transfer25(uuid,uuid,uuid,text,uuid,uuid,uuid,date,text,text,numeric,boolean) FROM PUBLIC;
REVOKE ALL ON FUNCTION lajur._ids_koreksi_transfer25(uuid,uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lajur._snapshot_koreksi_transfer25(uuid,uuid,text,numeric,text,bigint) FROM PUBLIC;
REVOKE ALL ON FUNCTION lajur._payload_koreksi_transfer25(uuid,uuid,text,text,numeric,text) FROM PUBLIC;
