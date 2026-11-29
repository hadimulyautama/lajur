-- WIP0026: schema/core foundation; no installer or public writer is available yet.
-- Received-and-invoiced goods, Bayar Nanti, without VAT. No sales/HPP/GRNI.
CREATE TABLE lajur.nomor_pembelian_barang(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),tahun smallint NOT NULL CHECK(tahun BETWEEN 1 AND 9999),
 terakhir bigint NOT NULL CHECK(terakhir>0),PRIMARY KEY(perusahaan_id,tahun)
);
CREATE TABLE lajur.pembelian_barang_stok(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,akar_id uuid NOT NULL,asal_id uuid,
 jenis text NOT NULL CHECK(jenis IN('masuk','balik')),versi integer NOT NULL CHECK(versi BETWEEN 1 AND 1000000),
 nomor text NOT NULL CHECK(nomor~'^PB-[0-9]{4}-[1-9][0-9]*$'),ordinal bigint NOT NULL CHECK(ordinal>0),
 gudang_id uuid NOT NULL,pemasok_id uuid NOT NULL,tanggal date NOT NULL CHECK(isfinite(tanggal)),
 tanggal_faktur date NOT NULL CHECK(isfinite(tanggal_faktur)),jatuh_tempo date,
 nomor_faktur text NOT NULL CHECK(length(nomor_faktur) BETWEEN 1 AND 120 AND length(btrim(nomor_faktur))>0 AND nomor_faktur!~'[[:cntrl:]]'),
 akun_utang text NOT NULL,referensi text NOT NULL CHECK(length(referensi)<=240 AND referensi=btrim(referensi) AND referensi!~'[[:cntrl:]]'),
 total bigint NOT NULL CHECK(total BETWEEN 1 AND 100000000000000),jurnal_id uuid NOT NULL,
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,ordinal),UNIQUE(perusahaan_id,jurnal_id),UNIQUE(perusahaan_id,asal_id),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.pembelian_barang_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id) REFERENCES lajur.pembelian_barang_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,gudang_id) REFERENCES lajur.gudang(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pemasok_id) REFERENCES lajur.kontak(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_utang) REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK(jurnal_id=id AND id<>permintaan_id AND tanggal_faktur<=tanggal AND(jatuh_tempo IS NULL OR(isfinite(jatuh_tempo) AND jatuh_tempo>=tanggal_faktur))),
 CHECK((jenis='masuk' AND asal_id IS NULL AND((versi=1 AND akar_id=id) OR(versi>1 AND akar_id<>id)))
 OR(jenis='balik' AND asal_id IS NOT NULL AND asal_id<>id AND akar_id<>id))
);
CREATE UNIQUE INDEX pembelian_barang_versi ON lajur.pembelian_barang_stok(perusahaan_id,akar_id,versi) WHERE jenis='masuk';
CREATE INDEX pembelian_barang_daftar ON lajur.pembelian_barang_stok(perusahaan_id,tanggal DESC,ordinal DESC);
CREATE INDEX pembelian_barang_invoice ON lajur.pembelian_barang_stok(perusahaan_id,pemasok_id,lower(btrim(nomor_faktur)));
CREATE TABLE lajur.item_pembelian_barang_stok(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,urutan smallint NOT NULL CHECK(urutan BETWEEN 1 AND 20),produk_id uuid NOT NULL,
 satuan_input text NOT NULL,jumlah_input numeric NOT NULL CHECK(jumlah_input>0 AND jumlah_input<=1000000000 AND scale(jumlah_input)<=6),
 rasio_satuan numeric NOT NULL CHECK(rasio_satuan>0 AND rasio_satuan<=1000000000 AND scale(rasio_satuan)<=6),
 rasio_dasar numeric NOT NULL CHECK(rasio_dasar>0 AND rasio_dasar<=1000000000 AND scale(rasio_dasar)<=6),
 jumlah_dasar numeric NOT NULL CHECK(jumlah_dasar>0 AND jumlah_dasar<=1000000000 AND scale(jumlah_dasar)<=6),
 nilai bigint NOT NULL CHECK(nilai BETWEEN 1 AND 100000000000000),akun_persediaan text NOT NULL,akun_hpp text NOT NULL,
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),PRIMARY KEY(perusahaan_id,dokumen_id,urutan),UNIQUE(perusahaan_id,dokumen_id,produk_id),
 FOREIGN KEY(perusahaan_id,dokumen_id) REFERENCES lajur.pembelian_barang_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,produk_id) REFERENCES lajur.profil_persediaan(perusahaan_id,produk_id),
 FOREIGN KEY(perusahaan_id,satuan_input) REFERENCES lajur.satuan(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_persediaan) REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_hpp) REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(jumlah_input*rasio_dasar=jumlah_dasar*rasio_satuan)
);
CREATE TABLE lajur.koreksi_pembelian_barang_stok(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,asal_id uuid NOT NULL,pembalik_id uuid NOT NULL,pengganti_id uuid NOT NULL,
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,asal_id),UNIQUE(perusahaan_id,pembalik_id),UNIQUE(perusahaan_id,pengganti_id),
 FOREIGN KEY(perusahaan_id,asal_id) REFERENCES lajur.pembelian_barang_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pembalik_id) REFERENCES lajur.pembelian_barang_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pengganti_id) REFERENCES lajur.pembelian_barang_stok(perusahaan_id,id),
 CHECK(id<>permintaan_id AND asal_id<>pembalik_id AND asal_id<>pengganti_id AND pembalik_id<>pengganti_id)
);
DO $security$
DECLARE n text;
BEGIN
 FOREACH n IN ARRAY ARRAY['nomor_pembelian_barang','pembelian_barang_stok','item_pembelian_barang_stok','koreksi_pembelian_barang_stok'] LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC',n);
  IF n<>'nomor_pembelian_barang' THEN
   EXECUTE format('CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  END IF;
 END LOOP;
END $security$;
CREATE FUNCTION lajur.normalisasi_pembelian_barang(p_item jsonb) RETURNS jsonb LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT lajur.normalisasi_saldo_awal(p_item)
$$;
REVOKE ALL ON FUNCTION lajur.normalisasi_pembelian_barang(jsonb) FROM PUBLIC;

CREATE VIEW lajur.dokumen_fisik_stok WITH(security_barrier=true) AS
 SELECT perusahaan_id,ordinal,'transfer'::text AS modul,id AS dokumen_id,tanggal FROM lajur.transfer_stok
 WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
 UNION ALL
 SELECT perusahaan_id,ordinal,'pembelian'::text,id,tanggal FROM lajur.pembelian_barang_stok
 WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks());
REVOKE ALL ON lajur.dokumen_fisik_stok FROM PUBLIC;

CREATE FUNCTION lajur.jaga_urutan_fisik26(p_t uuid,p_ordinal bigint) RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE n bigint;
BEGIN
 SELECT terakhir INTO n FROM lajur.nomor_transfer_stok WHERE perusahaan_id=p_t;
 IF n IS DISTINCT FROM(SELECT max(ordinal) FROM lajur.dokumen_fisik_stok WHERE perusahaan_id=p_t)
 OR(SELECT count(*) FROM lajur.dokumen_fisik_stok WHERE perusahaan_id=p_t AND ordinal=p_ordinal)<>1
 OR p_ordinal IS DISTINCT FROM(SELECT coalesce(max(ordinal),0)+1 FROM lajur.dokumen_fisik_stok WHERE perusahaan_id=p_t AND ordinal<p_ordinal) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Urutan fisik stok lintas modul tidak sesuai';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_urutan_fisik26(uuid,bigint) FROM PUBLIC;

CREATE FUNCTION lajur.cek_identitas_stok26(p_t uuid,p_ids uuid[],p_baru boolean) RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE d uuid;n bigint;
BEGIN
 FOREACH d IN ARRAY p_ids LOOP
  SELECT count(*) INTO n FROM(
   SELECT id FROM lajur.saldo_awal_stok WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.transfer_stok WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.koreksi_transfer_stok WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.pembelian_barang_stok WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.koreksi_pembelian_barang_stok WHERE perusahaan_id=p_t
  )v WHERE id=d;
  IF d IS NULL OR(p_baru AND n<>0) OR(NOT p_baru AND n<>1) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas dokumen stok sudah digunakan atau tidak unik lintas modul';END IF;
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur.cek_identitas_stok26(uuid,uuid[],boolean) FROM PUBLIC;

-- Preserve every existing view column; append a discriminator rather than guessing by class.
CREATE OR REPLACE VIEW lajur.peristiwa_stok WITH(security_barrier=true) AS
 SELECT e.*,CASE WHEN e.jenis LIKE 'transfer_%' THEN 'transfer' ELSE 'saldo_awal' END::text AS modul_fisik
 FROM(
 SELECT h.perusahaan_id,h.gudang_id,i.produk_id,h.tanggal,h.versi*2-1 AS urutan_efektif,h.id AS dokumen_id,h.akar_id,h.jurnal_id,h.nomor,h.versi,
  CASE WHEN h.versi=1 THEN 'awal' ELSE 'ganti' END AS jenis,i.jumlah_dasar AS perubahan_jumlah,i.nilai::numeric AS perubahan_nilai,
  i.akun_persediaan,i.snapshot,h.snapshot->'gudang' AS gudang_snapshot,h.waktu,0::smallint AS kelas_urutan,0::bigint AS ordinal_fisik
 FROM lajur.saldo_awal_stok h JOIN lajur.item_saldo_awal_stok i ON(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id)
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
 UNION ALL
 SELECT h.perusahaan_id,s.gudang_id,i.produk_id,h.tanggal,h.versi*2-2,h.id,h.akar_id,h.pembalik_id,h.nomor,h.versi,'balik'::text AS jenis,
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
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
 )e
 UNION ALL
 SELECT h.perusahaan_id,h.gudang_id,i.produk_id,h.tanggal,0,h.id,h.akar_id,h.jurnal_id,h.nomor,h.versi,
 CASE WHEN h.jenis='masuk' THEN 'pembelian_masuk' ELSE 'pembelian_balik' END,
 i.jumlah_dasar*(CASE WHEN h.jenis='masuk' THEN 1 ELSE -1 END),
 i.nilai::numeric*(CASE WHEN h.jenis='masuk' THEN 1 ELSE -1 END),i.akun_persediaan,i.snapshot,h.snapshot->'gudang',h.waktu,1::smallint,h.ordinal,'pembelian'::text
 FROM lajur.pembelian_barang_stok h JOIN lajur.item_pembelian_barang_stok i ON(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id)
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks());
REVOKE ALL ON lajur.peristiwa_stok FROM PUBLIC;

-- WIP: snapshot/private-core/public-writer/deferred financial proofs and pinned legacy bridges follow.
-- No EXECUTE grants or schema installer26 are provided by this foundation alone.

-- Exact shared conversion; integer micro-units, never rounded unit prices.
CREATE FUNCTION lajur.konversi_jumlah_stok26(p_jumlah numeric,p_rasio_satuan numeric,p_rasio_dasar numeric)
RETURNS numeric LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE numerator numeric;denominator numeric;micro numeric;
BEGIN
 IF p_jumlah IS NULL OR p_rasio_satuan IS NULL OR p_rasio_dasar IS NULL
 OR NOT(p_jumlah>0 AND p_jumlah<=1000000000 AND scale(p_jumlah)<=6)
 OR NOT(p_rasio_satuan>0 AND p_rasio_satuan<=1000000000 AND scale(p_rasio_satuan)<=6)
 OR NOT(p_rasio_dasar>0 AND p_rasio_dasar<=1000000000 AND scale(p_rasio_dasar)<=6) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa jumlah positif dan rasio satuan maksimal enam desimal';END IF;
 numerator:=(p_jumlah*1000000)*(p_rasio_dasar*1000000);denominator:=p_rasio_satuan*1000000;
 IF mod(numerator,denominator)<>0 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah tidak dapat dikonversi tepat ke satuan dasar enam desimal';END IF;
 micro:=div(numerator,denominator);
 IF micro<1 OR micro>1000000000000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah dasar harus positif dan dalam batas satu baris persediaan';END IF;
 RETURN trim_scale(micro/1000000);
END $$;
REVOKE ALL ON FUNCTION lajur.konversi_jumlah_stok26(numeric,numeric,numeric) FROM PUBLIC;

CREATE FUNCTION lajur.snapshot_barang_stok26(p_t uuid,p_id uuid,p_unit text) RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE p lajur.produk%ROWTYPE;f lajur.profil_persediaan%ROWTYPE;u lajur.satuan%ROWTYPE;rs numeric;rd numeric;
BEGIN
 SELECT * INTO p FROM lajur.produk WHERE(perusahaan_id,id)=(p_t,p_id) AND aktif AND jenis='barang';
 SELECT * INTO f FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(p_t,p_id) AND aktif;
 IF p.id IS NULL OR f.produk_id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih Barang aktif berprofil persediaan milik perusahaan';END IF;
 IF EXISTS(SELECT FROM(VALUES(f.akun_persediaan,'aset'),(f.akun_hpp,'beban'))v(kode,kat) WHERE NOT EXISTS(
  SELECT FROM lajur.rekening r WHERE r.perusahaan_id=p_t AND r.kode=v.kode AND r.kategori=v.kat AND r.saldo_normal='debit' AND r.aktif
  AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE c.perusahaan_id=p_t AND c.induk_kode=r.kode AND c.aktif))) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa akun aset persediaan dan HPP pada profil';END IF;
 IF EXISTS(SELECT FROM lajur.peristiwa_stok WHERE perusahaan_id=p_t AND produk_id=p_id AND akun_persediaan<>f.akun_persediaan) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pemetaan nilai stok perlu diperiksa sebelum penerimaan';END IF;
 SELECT * INTO u FROM lajur.satuan WHERE(perusahaan_id,kode)=(p_t,p_unit);
 IF u.kode IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Satuan tidak tersedia';END IF;
 IF u.kode=p.dasar THEN rs:=1;rd:=1;
 ELSE
  SELECT qty_satuan,qty_dasar INTO rs,rd FROM lajur.konversi_satuan WHERE(perusahaan_id,produk_id,satuan)=(p_t,p_id,p_unit);
  IF rs IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Satuan bukan satuan barang ini';END IF;
 END IF;
 RETURN jsonb_build_object('produk',p.id,'sku',p.sku,'nama',p.nama,'produk_revisi',p.revisi,'profil_revisi',f.revisi,
  'dasar',p.dasar,'satuan',u.kode,'nama_satuan',u.nama,'rasio_satuan',trim_scale(rs)::text,'rasio_dasar',trim_scale(rd)::text,
  'akun_persediaan',f.akun_persediaan,'akun_hpp',f.akun_hpp,
  'nama_aset',(SELECT nama FROM lajur.rekening WHERE(perusahaan_id,kode)=(p_t,f.akun_persediaan)),
  'nama_hpp',(SELECT nama FROM lajur.rekening WHERE(perusahaan_id,kode)=(p_t,f.akun_hpp)));
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_barang_stok26(uuid,uuid,text) FROM PUBLIC;

CREATE FUNCTION lajur._snapshot_pembelian26(p_id uuid,p_gudang uuid,p_pemasok uuid,p_hari date,p_faktur date,p_jatuh date,p_no text,p_ap text,p_ref text,p_item jsonb,p_abaikan uuid,p_sebelum bigint)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;g lajur.gudang%ROWTYPE;c lajur.kontak%ROWTYPE;r lajur.rekening%ROWTYPE;periode jsonb;canon jsonb;
 item jsonb;meta jsonb;bs jsonb;items jsonb:='[]';idx integer:=0;qb numeric;q numeric;v bigint;total numeric:=0;sq numeric;sv numeric;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 canon:=lajur.normalisasi_pembelian_barang(p_item);
 IF p_id IS NULL OR p_gudang IS NULL OR p_pemasok IS NULL OR p_hari IS NULL OR NOT isfinite(p_hari) OR p_hari<'0001-01-01'::date OR p_hari>'9999-12-31'::date
 OR p_faktur IS NULL OR NOT isfinite(p_faktur) OR p_faktur<'0001-01-01'::date OR p_faktur>p_hari
 OR(p_jatuh IS NOT NULL AND(NOT isfinite(p_jatuh) OR p_jatuh<p_faktur OR p_jatuh>'9999-12-31'::date))
 OR p_no IS NULL OR length(p_no)>120 OR length(btrim(p_no))=0 OR p_no~'[[:cntrl:]]' OR p_no~U&'[\007F-\009F]'
 OR p_ap IS NULL OR p_ref IS NULL OR length(p_ref)>240 OR p_ref<>btrim(p_ref) OR p_ref~'[[:cntrl:]]' OR p_ref~U&'[\007F-\009F]' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tanggal transaksi/faktur/jatuh tempo, nomor faktur pemasok, akun dan referensi pembelian';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka) ORDER BY id) INTO periode
 FROM lajur.periode WHERE perusahaan_id=t AND p_hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periode,'[]'))<>1 OR(periode->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal transaksi harus dalam tepat satu periode terbuka';END IF;
 SELECT * INTO g FROM lajur.gudang WHERE(perusahaan_id,id)=(t,p_gudang);
 SELECT * INTO c FROM lajur.kontak WHERE(perusahaan_id,id)=(t,p_pemasok);
 SELECT * INTO r FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,p_ap) AND aktif AND kategori='liabilitas' AND saldo_normal='kredit'
 AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE ch.perusahaan_id=t AND ch.induk_kode=p_ap AND ch.aktif);
 IF g.id IS NULL OR c.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF NOT g.aktif OR NOT c.aktif OR NOT('pemasok'=ANY(c.tipe)) OR r.kode IS NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih gudang/pemasok aktif dan akun utang kredit yang dapat diposting';END IF;
 IF EXISTS(SELECT FROM lajur.pembelian_barang_stok h WHERE h.perusahaan_id=t AND h.pemasok_id=p_pemasok AND lower(btrim(h.nomor_faktur))=lower(btrim(p_no))
 AND h.jenis='masuk' AND h.id IS DISTINCT FROM p_abaikan AND(p_sebelum IS NULL OR h.ordinal<p_sebelum)
 AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok z WHERE(z.perusahaan_id,z.asal_id)=(h.perusahaan_id,h.id) AND(p_sebelum IS NULL OR z.ordinal<p_sebelum))) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Nomor faktur pemasok sudah dipakai dokumen aktif (tidak membedakan huruf besar/kecil)';END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(canon) LOOP
  idx:=idx+1;q:=(item->>'jumlah')::numeric;v:=(item->>'nilai')::bigint;
  meta:=lajur.snapshot_barang_stok26(t,(item->>'produk')::uuid,item->>'satuan');
  qb:=lajur.konversi_jumlah_stok26(q,(meta->>'rasio_satuan')::numeric,(meta->>'rasio_dasar')::numeric);
  bs:=lajur._saldo_transfer25(t,p_gudang,(item->>'produk')::uuid,p_abaikan,p_sebelum);
  sq:=(bs->>'jumlah')::numeric;sv:=(bs->>'nilai')::numeric;
  IF sq IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR sv IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
  OR sq<0 OR sv<0 OR(sq=0 AND sv<>0) OR scale(sq)>6 OR sv<>trunc(sv) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Saldo stok tidak sesuai jejak; periksa Kartu Stok';END IF;
  IF(bs->>'terakhir')::date>p_hari THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada aktivitas stok setelah tanggal transaksi; penerimaan tidak menghitung ulang biaya historis';END IF;
  total:=total+v;
  items:=items||jsonb_build_array(meta||jsonb_build_object('urutan',idx,'jumlah',trim_scale(q)::text,'jumlah_dasar',qb::text,'nilai',v,
   'saldo',bs,'sesudah_jumlah',(sq+qb)::text,'sesudah_nilai',(sv+v)::text));
 END LOOP;
 IF total<1 OR total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total dokumen melebihi batas jurnal';END IF;
 RETURN jsonb_build_object('id',p_id,'perusahaan',t,'pengguna',a,'tanggal',p_hari,'tanggal_faktur',p_faktur,'jatuh_tempo',p_jatuh,
  'nomor_faktur',p_no,'referensi',p_ref,'periode',periode,'tanpa_ppn',true,
  'gudang',jsonb_build_object('id',g.id,'revisi',g.revisi,'kode',g.kode,'nama',g.nama,'lokasi_fisik',g.lokasi_fisik),
  'pemasok',jsonb_build_object('id',c.id,'revisi',c.revisi,'nama',c.nama),
  'akun_utang',jsonb_build_object('kode',r.kode,'nama',r.nama),'input',canon,'item',items,'total',total::bigint);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_pembelian26(uuid,uuid,uuid,date,date,date,text,text,text,jsonb,uuid,bigint) FROM PUBLIC;

CREATE FUNCTION lajur._ids_pembelian26(p_id uuid,p_key uuid) RETURNS uuid[]
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT ARRAY[md5('lajur26/inverse/'||p_id::text)::uuid,md5('lajur26/replacement/'||p_id::text)::uuid,
 md5('lajur26/inverse-request/'||p_key::text)::uuid,md5('lajur26/replacement-request/'||p_key::text)::uuid]
$$;
REVOKE ALL ON FUNCTION lajur._ids_pembelian26(uuid,uuid) FROM PUBLIC;

CREATE FUNCTION lajur.kunci_request_stok26(p_t uuid,p_keys uuid[]) RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted AND objsubid=2 AND classid=7146093) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Simpan memerlukan request baru sebelum kunci faktur pemasok';END IF;
 -- Existing shared stock request engine performs fresh-RC, hash-order locks and global nonce checks.
 PERFORM lajur._kunci_request_transfer25(p_t,p_keys);
END $$;
REVOKE ALL ON FUNCTION lajur.kunci_request_stok26(uuid,uuid[]) FROM PUBLIC;

CREATE FUNCTION lajur.kunci_dokumen_stok26(p_t uuid,p_baru uuid[],p_lama uuid[]) RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h integer;
BEGIN
 FOR h IN SELECT DISTINCT hashtext(p_t::text||'/'||x::text)n FROM unnest(p_baru||p_lama)x WHERE x IS NOT NULL ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146072,h);
 END LOOP;
 PERFORM lajur.cek_identitas_stok26(p_t,p_baru,true);
END $$;
REVOKE ALL ON FUNCTION lajur.kunci_dokumen_stok26(uuid,uuid[],uuid[]) FROM PUBLIC;

CREATE FUNCTION lajur._kunci_pembelian26(p_t uuid,p_docs_baru uuid[],p_docs_lama uuid[],p_gudang uuid,p_pemasok uuid,p_no text,p_produk uuid[])
RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h integer;mk bigint;pid uuid;
BEGIN
 IF p_no IS NULL OR length(p_no)>120 OR length(btrim(p_no))=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa nomor faktur pemasok';END IF;
 -- One invoice identity per transaction; before DOC/master/pair/counter.
 PERFORM pg_advisory_xact_lock(7146093,hashtext(p_t::text||'/'||p_pemasok::text||'/'||lower(btrim(p_no))));
 PERFORM lajur.kunci_dokumen_stok26(p_t,p_docs_baru,p_docs_lama);
 FOR mk IN SELECT DISTINCT k FROM(
  SELECT hashtextextended(p_t::text||p_gudang::text,22)k
  UNION ALL SELECT hashtextextended(p_t::text||x::text,5) FROM unnest(p_produk)x
 )v ORDER BY k LOOP PERFORM pg_advisory_xact_lock(mk);END LOOP;
 PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(p_t,p_gudang) FOR UPDATE;
 FOR pid IN SELECT DISTINCT x FROM unnest(p_produk)x ORDER BY x LOOP
  PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(p_t,pid) FOR UPDATE;
  PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(p_t,pid) FOR UPDATE;
 END LOOP;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(p_t,p_pemasok) FOR UPDATE;
 FOR h IN SELECT DISTINCT hashtext(p_t::text||'/'||p_gudang::text||'/'||x::text)n FROM unnest(p_produk)x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146092,h);
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_pembelian26(uuid,uuid[],uuid[],uuid,uuid,text,uuid[]) FROM PUBLIC;

CREATE FUNCTION lajur._payload_pembelian26(p_id uuid,p_fp text,p_gudang uuid,p_pemasok uuid,p_hari date,p_faktur date,p_jatuh date,p_no text,p_ap text,p_ref text,p_item jsonb)
RETURNS jsonb LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('id',p_id,'fingerprint',p_fp,'gudang',p_gudang,'pemasok',p_pemasok,'tanggal',p_hari,
 'tanggal_faktur',p_faktur,'jatuh_tempo',p_jatuh,'nomor_faktur',p_no,'akun_utang',p_ap,'referensi',p_ref,'item',p_item,'tanpa_ppn',true)
$$;
REVOKE ALL ON FUNCTION lajur._payload_pembelian26(uuid,text,uuid,uuid,date,date,date,text,text,text,jsonb) FROM PUBLIC;

CREATE FUNCTION lajur._snapshot_balik_pembelian26(p_id uuid,p_asal uuid,p_ref text,p_sebelum bigint)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;s lajur.pembelian_barang_stok%ROWTYPE;periode jsonb;i lajur.item_pembelian_barang_stok%ROWTYPE;bs jsonb;items jsonb:='[]';q numeric;v numeric;meta jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT * INTO s FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,p_asal);
 IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF p_id IS NULL OR p_id=p_asal OR p_ref IS NULL OR length(p_ref)>240 OR p_ref<>btrim(p_ref) OR p_ref~'[[:cntrl:]]' OR p_ref~U&'[\007F-\009F]'
 OR s.jenis<>'masuk' OR EXISTS(SELECT FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,asal_id)=(t,p_asal) AND id<>p_id) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembelian sudah dikoreksi/dihapus atau sumber pembalik tidak sesuai';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka) ORDER BY id) INTO periode
 FROM lajur.periode WHERE perusahaan_id=t AND s.tanggal BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periode,'[]'))<>1 OR(periode->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal asal harus dalam tepat satu periode terbuka';END IF;
 IF EXISTS(SELECT FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,s.jurnal_id) AND NOT EXISTS(
  SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,b.akun) AND r.aktif AND NOT EXISTS(
   SELECT FROM lajur.rekening ch WHERE ch.perusahaan_id=t AND ch.induk_kode=r.kode AND ch.aktif))) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun jurnal asal tidak aktif/dapat diposting; akun lama tidak diganti diam-diam';END IF;
 FOR i IN SELECT * FROM lajur.item_pembelian_barang_stok WHERE(perusahaan_id,dokumen_id)=(t,p_asal) ORDER BY urutan LOOP
  bs:=lajur._saldo_transfer25(t,s.gudang_id,i.produk_id,p_id,p_sebelum);
  meta:=i.snapshot;
  IF(bs->>'ordinal')::bigint IS DISTINCT FROM s.ordinal THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada aktivitas stok setelah pembelian ini; koreksi/penghapusan belum dapat dilakukan';END IF;
  IF((bs->>'jumlah')::numeric,(bs->>'nilai')::numeric) IS DISTINCT FROM((meta->>'sesudah_jumlah')::numeric,(meta->>'sesudah_nilai')::numeric) THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo stok tidak sesuai snapshot pembelian asal';END IF;
  q:=(bs->>'jumlah')::numeric-i.jumlah_dasar;v:=(bs->>'nilai')::numeric-i.nilai;
  IF q<0 OR v<0 OR(q=0 AND v<>0) THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik tidak boleh meninggalkan saldo stok tidak sah';END IF;
  items:=items||jsonb_build_array(meta||jsonb_build_object('saldo',bs,'sesudah_jumlah',q::text,'sesudah_nilai',v::text));
 END LOOP;
 RETURN(s.snapshot-ARRAY['id','pengguna','referensi','periode','item']::text[])||jsonb_build_object('id',p_id,'asal',p_asal,'akar',s.akar_id,'jenis','balik',
 'perusahaan',t,'pengguna',a,'referensi',p_ref,'periode',periode,'item',items);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_balik_pembelian26(uuid,uuid,text,bigint) FROM PUBLIC;

CREATE FUNCTION lajur._catat_pembelian26(p_id uuid,p_source uuid,p_key uuid,p_gudang uuid,p_pemasok uuid,p_hari date,p_faktur date,p_jatuh date,p_no text,p_ap text,p_ref text,p_item jsonb)
RETURNS uuid LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;s lajur.pembelian_barang_stok%ROWTYPE;snap jsonb;n bigint;number text;year_seq smallint;no_seq bigint;lines jsonb;line_item jsonb;fp text;canon jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 canon:=lajur.normalisasi_pembelian_barang(p_item);
 IF p_source IS NOT NULL THEN
  SELECT * INTO STRICT s FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,p_source);
  IF s.versi>=1000000 OR(s.gudang_id,s.pemasok_id,s.tanggal,s.tanggal_faktur,s.jatuh_tempo,s.nomor_faktur,s.akun_utang)
  IS DISTINCT FROM(p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas dan tanggal sumber pembelian tetap pada koreksi';END IF;
 END IF;
 snap:=lajur._snapshot_pembelian26(p_id,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,canon,p_id,NULL);
 SELECT jsonb_agg(jsonb_build_object('akun',kode,'debit',nilai,'kredit',0) ORDER BY kode) INTO lines FROM(
  SELECT v->>'akun_persediaan' kode,sum((v->>'nilai')::numeric)::bigint nilai FROM jsonb_array_elements(snap->'item')v GROUP BY v->>'akun_persediaan')x;
 lines:=lines||jsonb_build_array(jsonb_build_object('akun',p_ap,'debit',0,'kredit',(snap->>'total')::bigint));
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(p_id,t,a,'Pembelian barang · Faktur pemasok '||p_no,lines);
 PERFORM lajur.posting_draf(p_id,1,p_hari,p_key);
 -- Counters are acquired after all requests/documents/masters/pairs and journal posting.
 INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1) ON CONFLICT(perusahaan_id) DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO n;
 IF snap IS DISTINCT FROM lajur._snapshot_pembelian26(p_id,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,canon,p_id,n) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo atau urutan berubah sebelum pembelian dicatat';END IF;
 IF p_source IS NULL THEN
  year_seq:=extract(year FROM p_hari)::smallint;
  INSERT INTO lajur.nomor_pembelian_barang AS c VALUES(t,year_seq,1) ON CONFLICT(perusahaan_id,tahun) DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO no_seq;
  number:='PB-'||lpad(year_seq::text,4,'0')||'-'||no_seq::text;
 ELSE number:=s.nomor;
 END IF;
 fp:=encode(sha256(convert_to(snap::text,'UTF8')),'hex');
 INSERT INTO lajur.pembelian_barang_stok(perusahaan_id,id,akar_id,asal_id,jenis,versi,nomor,ordinal,gudang_id,pemasok_id,tanggal,tanggal_faktur,jatuh_tempo,nomor_faktur,akun_utang,referensi,total,jurnal_id,permintaan_id,pengguna_id,payload,snapshot)
 VALUES(t,p_id,coalesce(s.akar_id,p_id),NULL,'masuk',coalesce(s.versi,0)+1,number,n,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,(snap->>'total')::bigint,p_id,p_key,a,
 lajur._payload_pembelian26(p_id,fp,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,canon),snap);
 FOR line_item IN SELECT value FROM jsonb_array_elements(snap->'item') LOOP
  INSERT INTO lajur.item_pembelian_barang_stok VALUES(t,p_id,(line_item->>'urutan')::smallint,(line_item->>'produk')::uuid,line_item->>'satuan',
   (line_item->>'jumlah')::numeric,(line_item->>'rasio_satuan')::numeric,(line_item->>'rasio_dasar')::numeric,(line_item->>'jumlah_dasar')::numeric,
   (line_item->>'nilai')::bigint,line_item->>'akun_persediaan',line_item->>'akun_hpp',line_item);
 END LOOP;
 RETURN p_id;
END $$;
REVOKE ALL ON FUNCTION lajur._catat_pembelian26(uuid,uuid,uuid,uuid,uuid,date,date,date,text,text,text,jsonb) FROM PUBLIC;

CREATE FUNCTION lajur._catat_balik_pembelian26(p_id uuid,p_asal uuid,p_key uuid,p_ref text) RETURNS uuid
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;s lajur.pembelian_barang_stok%ROWTYPE;snap jsonb;n bigint;fp text;line_item jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT * INTO STRICT s FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,p_asal);
 snap:=lajur._snapshot_balik_pembelian26(p_id,p_asal,p_ref,NULL);
 PERFORM lajur.balik_jurnal_berjejak(s.jurnal_id,p_id,p_key,s.tanggal,'Pembalik pembelian · '||s.nomor||CASE WHEN p_ref='' THEN '' ELSE ' · '||p_ref END);
 INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1) ON CONFLICT(perusahaan_id) DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO n;
 IF snap IS DISTINCT FROM lajur._snapshot_balik_pembelian26(p_id,p_asal,p_ref,n) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo atau urutan berubah sebelum pembalik dicatat';END IF;
 fp:=encode(sha256(convert_to(snap::text,'UTF8')),'hex');
 INSERT INTO lajur.pembelian_barang_stok(perusahaan_id,id,akar_id,asal_id,jenis,versi,nomor,ordinal,gudang_id,pemasok_id,tanggal,tanggal_faktur,jatuh_tempo,nomor_faktur,akun_utang,referensi,total,jurnal_id,permintaan_id,pengguna_id,payload,snapshot)
 VALUES(t,p_id,s.akar_id,s.id,'balik',s.versi,s.nomor,n,s.gudang_id,s.pemasok_id,s.tanggal,s.tanggal_faktur,s.jatuh_tempo,s.nomor_faktur,s.akun_utang,p_ref,s.total,p_id,p_key,a,
 jsonb_build_object('id',p_id,'asal',p_asal,'referensi',p_ref,'fingerprint',fp),snap);
 FOR line_item IN SELECT value FROM jsonb_array_elements(snap->'item') LOOP
  INSERT INTO lajur.item_pembelian_barang_stok VALUES(t,p_id,(line_item->>'urutan')::smallint,(line_item->>'produk')::uuid,line_item->>'satuan',
   (line_item->>'jumlah')::numeric,(line_item->>'rasio_satuan')::numeric,(line_item->>'rasio_dasar')::numeric,(line_item->>'jumlah_dasar')::numeric,
   (line_item->>'nilai')::bigint,line_item->>'akun_persediaan',line_item->>'akun_hpp',line_item);
 END LOOP;
 RETURN p_id;
END $$;
REVOKE ALL ON FUNCTION lajur._catat_balik_pembelian26(uuid,uuid,uuid,text) FROM PUBLIC;

CREATE FUNCTION lajur.validasi_request_stok26(p_t uuid,p_keys uuid[]) RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE k uuid;
BEGIN
 PERFORM lajur.kunci_request_biaya(p_t,p_keys);
 FOREACH k IN ARRAY p_keys LOOP
  PERFORM lajur.cek_request_baru_biaya(p_t,k);
  IF EXISTS(SELECT FROM lajur.audit_faktur_jasa WHERE(perusahaan_id,permintaan_id)=(p_t,k))
  OR EXISTS(SELECT FROM lajur.audit_biaya_terutang WHERE(perusahaan_id,permintaan_id)=(p_t,k)) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah digunakan modul lain';END IF;
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur.validasi_request_stok26(uuid,uuid[]) FROM PUBLIC;

CREATE FUNCTION lajur.snapshot_pembelian_barang(p_id uuid,p_gudang uuid,p_pemasok uuid,p_hari date,p_faktur date,p_jatuh date,p_no text,p_ap text,p_ref text,p_item jsonb)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 PERFORM lajur.cek_identitas_stok26(t,ARRAY[p_id],true);
 RETURN lajur._snapshot_pembelian26(p_id,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,p_item,p_id,NULL);
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_pembelian_barang(uuid,uuid,uuid,date,date,date,text,text,text,jsonb) FROM PUBLIC;

CREATE FUNCTION lajur.simpan_pembelian_barang(p_id uuid,p_key uuid,p_fp text,p_gudang uuid,p_pemasok uuid,p_hari date,p_faktur date,p_jatuh date,p_no text,p_ap text,p_ref text,p_item jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;canon jsonb;payload jsonb;receipt lajur.pembelian_barang_stok%ROWTYPE;snap jsonb;products uuid[];
BEGIN
 IF p_id IS NULL OR p_key IS NULL OR p_id=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan atau dampak belum lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 canon:=lajur.normalisasi_pembelian_barang(p_item);
 payload:=lajur._payload_pembelian26(p_id,p_fp,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,canon);
 SELECT * INTO receipt FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,payload) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 PERFORM lajur.kunci_request_stok26(t,ARRAY[p_key]);
 SELECT * INTO receipt FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,payload) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 PERFORM lajur.validasi_request_stok26(t,ARRAY[p_key]);
 SELECT array_agg((v->>'produk')::uuid ORDER BY(v->>'produk')::uuid) INTO products FROM jsonb_array_elements(canon)v;
 PERFORM lajur._kunci_pembelian26(t,ARRAY[p_id],ARRAY[]::uuid[],p_gudang,p_pemasok,p_no,products);
 snap:=lajur._snapshot_pembelian26(p_id,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,canon,p_id,NULL);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Master, saldo atau dampak berubah. Isian tetap; hitung dampak terbaru sebelum Simpan';END IF;
 RETURN lajur._catat_pembelian26(p_id,NULL,p_key,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,canon);
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_pembelian_barang(uuid,uuid,text,uuid,uuid,date,date,date,text,text,text,jsonb) FROM PUBLIC;

CREATE FUNCTION lajur._snapshot_koreksi_pembelian26(p_id uuid,p_asal uuid,p_ref text,p_item jsonb,p_sebelum bigint)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;s lajur.pembelian_barang_stok%ROWTYPE;ids uuid[];inv jsonb;replacement jsonb;canon jsonb;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 SELECT * INTO s FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,p_asal);
 IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF p_id IS NULL OR p_id=p_asal OR s.versi>=1000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau batas versi koreksi tidak sesuai';END IF;
 ids:=lajur._ids_pembelian26(p_id,NULL);canon:=lajur.normalisasi_pembelian_barang(p_item);
 inv:=lajur._snapshot_balik_pembelian26(ids[1],p_asal,p_ref,p_sebelum);
 replacement:=lajur._snapshot_pembelian26(ids[2],s.gudang_id,s.pemasok_id,s.tanggal,s.tanggal_faktur,s.jatuh_tempo,s.nomor_faktur,s.akun_utang,p_ref,canon,s.id,p_sebelum);
 IF(s.referensi,s.snapshot->'input') IS NOT DISTINCT FROM(p_ref,canon) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah, nilai, barang, satuan dan referensi belum berubah';END IF;
 RETURN jsonb_build_object('id',p_id,'asal',p_asal,'inverse',inv,'pengganti',replacement,'input',canon,'referensi',p_ref);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_koreksi_pembelian26(uuid,uuid,text,jsonb,bigint) FROM PUBLIC;

CREATE FUNCTION lajur.snapshot_koreksi_pembelian_barang(p_id uuid,p_asal uuid,p_ref text,p_item jsonb)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;ids uuid[];
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();ids:=lajur._ids_pembelian26(p_id,NULL);
 PERFORM lajur.cek_identitas_stok26(t,ARRAY[p_id,ids[1],ids[2]],true);
 RETURN lajur._snapshot_koreksi_pembelian26(p_id,p_asal,p_ref,p_item,NULL);
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_koreksi_pembelian_barang(uuid,uuid,text,jsonb) FROM PUBLIC;

CREATE FUNCTION lajur.simpan_koreksi_pembelian_barang(p_id uuid,p_asal uuid,p_key uuid,p_fp text,p_ref text,p_item jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;ids uuid[];keys uuid[];canon jsonb;payload jsonb;receipt lajur.koreksi_pembelian_barang_stok%ROWTYPE;
 s lajur.pembelian_barang_stok%ROWTYPE;snap jsonb;products uuid[];
BEGIN
 IF p_id IS NULL OR p_asal IS NULL OR p_key IS NULL OR p_id=p_asal OR p_id=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan atau dampak belum lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 canon:=lajur.normalisasi_pembelian_barang(p_item);ids:=lajur._ids_pembelian26(p_id,p_key);keys:=ARRAY[p_key,ids[3],ids[4]];
 IF(SELECT count(DISTINCT x) FROM unnest(keys)x)<>3 OR(SELECT count(DISTINCT x) FROM unnest(ARRAY[p_id,p_asal,ids[1],ids[2]])x)<>4 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas koreksi harus terpisah';END IF;
 payload:=jsonb_build_object('id',p_id,'asal',p_asal,'fingerprint',p_fp,'referensi',p_ref,'item',canon);
 SELECT * INTO receipt FROM lajur.koreksi_pembelian_barang_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,payload) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN receipt.pengganti_id;
 END IF;
 PERFORM lajur.kunci_request_stok26(t,keys);
 SELECT * INTO receipt FROM lajur.koreksi_pembelian_barang_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,payload) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN receipt.pengganti_id;
 END IF;
 PERFORM lajur.validasi_request_stok26(t,keys);
 SELECT * INTO s FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,p_asal);
 IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 SELECT array_agg(id ORDER BY id) INTO products FROM(
  SELECT produk_id id FROM lajur.item_pembelian_barang_stok WHERE(perusahaan_id,dokumen_id)=(t,p_asal)
  UNION SELECT(v->>'produk')::uuid FROM jsonb_array_elements(canon)v)x;
 PERFORM lajur._kunci_pembelian26(t,ARRAY[p_id,ids[1],ids[2]],ARRAY[p_asal],s.gudang_id,s.pemasok_id,s.nomor_faktur,products);
 snap:=lajur._snapshot_koreksi_pembelian26(p_id,p_asal,p_ref,canon,NULL);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo, master atau dampak berubah. Periksa dampak terbaru; isian tetap';END IF;
 PERFORM lajur._catat_balik_pembelian26(ids[1],s.id,ids[3],p_ref);
 PERFORM lajur._catat_pembelian26(ids[2],s.id,ids[4],s.gudang_id,s.pemasok_id,s.tanggal,s.tanggal_faktur,s.jatuh_tempo,s.nomor_faktur,s.akun_utang,p_ref,canon);
 INSERT INTO lajur.koreksi_pembelian_barang_stok VALUES(t,p_id,s.id,ids[1],ids[2],p_key,a,payload,snap,CURRENT_TIMESTAMP);
 RETURN ids[2];
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_koreksi_pembelian_barang(uuid,uuid,uuid,text,text,jsonb) FROM PUBLIC;

CREATE FUNCTION lajur.snapshot_hapus_pembelian_barang(p_id uuid,p_asal uuid,p_ref text)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();PERFORM lajur.cek_identitas_stok26(t,ARRAY[p_id],true);
 RETURN lajur._snapshot_balik_pembelian26(p_id,p_asal,p_ref,NULL);
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_hapus_pembelian_barang(uuid,uuid,text) FROM PUBLIC;

CREATE FUNCTION lajur.simpan_hapus_pembelian_barang(p_id uuid,p_asal uuid,p_key uuid,p_fp text,p_ref text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;s lajur.pembelian_barang_stok%ROWTYPE;receipt lajur.pembelian_barang_stok%ROWTYPE;snap jsonb;payload jsonb;products uuid[];
BEGIN
 IF p_id IS NULL OR p_asal IS NULL OR p_key IS NULL OR p_id=p_asal OR p_id=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan atau dampak belum lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 payload:=jsonb_build_object('id',p_id,'asal',p_asal,'referensi',p_ref,'fingerprint',p_fp);
 SELECT * INTO receipt FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload,receipt.jenis) IS DISTINCT FROM(a,payload,'balik') THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 PERFORM lajur.kunci_request_stok26(t,ARRAY[p_key]);
 SELECT * INTO receipt FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload,receipt.jenis) IS DISTINCT FROM(a,payload,'balik') THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 PERFORM lajur.validasi_request_stok26(t,ARRAY[p_key]);
 SELECT * INTO s FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,p_asal);
 IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 SELECT array_agg(produk_id ORDER BY produk_id) INTO products FROM lajur.item_pembelian_barang_stok WHERE(perusahaan_id,dokumen_id)=(t,p_asal);
 PERFORM lajur._kunci_pembelian26(t,ARRAY[p_id],ARRAY[p_asal],s.gudang_id,s.pemasok_id,s.nomor_faktur,products);
 snap:=lajur._snapshot_balik_pembelian26(p_id,p_asal,p_ref,NULL);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo atau dampak berubah. Periksa dampak terbaru sebelum Hapus';END IF;
 RETURN lajur._catat_balik_pembelian26(p_id,p_asal,p_key,p_ref);
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_hapus_pembelian_barang(uuid,uuid,uuid,text,text) FROM PUBLIC;

CREATE UNIQUE INDEX pembelian_barang_nomor_akar ON lajur.pembelian_barang_stok(perusahaan_id,nomor) WHERE jenis='masuk' AND versi=1;
CREATE FUNCTION lajur.jaga_pembelian_barang26() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;doc uuid;h lajur.pembelian_barang_stok%ROWTYPE;s lajur.pembelian_barang_stok%ROWTYPE;
 audit lajur.koreksi_pembelian_barang_stok%ROWTYPE;expected jsonb;actual jsonb;lines jsonb;fp text;cnt integer;seq bigint;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF TG_TABLE_NAME='item_pembelian_barang_stok' THEN doc:=NEW.dokumen_id;ELSE doc:=NEW.id;END IF;
 SELECT * INTO STRICT h FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(NEW.perusahaan_id,doc);
 PERFORM lajur.cek_identitas_stok26(t,ARRAY[h.id],false);PERFORM lajur.jaga_urutan_fisik26(t,h.ordinal);
 IF h.jenis='masuk' THEN
  expected:=lajur._snapshot_pembelian26(h.id,h.gudang_id,h.pemasok_id,h.tanggal,h.tanggal_faktur,h.jatuh_tempo,h.nomor_faktur,h.akun_utang,h.referensi,h.snapshot->'input',h.id,h.ordinal);
  fp:=encode(sha256(convert_to(expected::text,'UTF8')),'hex');
  IF h.payload IS DISTINCT FROM lajur._payload_pembelian26(h.id,fp,h.gudang_id,h.pemasok_id,h.tanggal,h.tanggal_faktur,h.jatuh_tempo,h.nomor_faktur,h.akun_utang,h.referensi,h.snapshot->'input') THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Payload pembelian tidak sesuai bukti';END IF;
  IF h.versi=1 THEN
   IF h.akar_id<>h.id OR h.nomor!~('^PB-'||lpad(extract(year FROM h.tanggal)::integer::text,4,'0')||'-[1-9][0-9]*$') THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nomor akar pembelian tidak sesuai';END IF;
  ELSE
   SELECT * INTO STRICT audit FROM lajur.koreksi_pembelian_barang_stok WHERE(perusahaan_id,pengganti_id)=(t,h.id);
   SELECT * INTO STRICT s FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,audit.asal_id);
   IF(h.akar_id,h.versi,h.nomor,h.gudang_id,h.pemasok_id,h.tanggal,h.tanggal_faktur,h.jatuh_tempo,h.nomor_faktur,h.akun_utang)
   IS DISTINCT FROM(s.akar_id,s.versi+1,s.nomor,s.gudang_id,s.pemasok_id,s.tanggal,s.tanggal_faktur,s.jatuh_tempo,s.nomor_faktur,s.akun_utang) THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas pengganti pembelian berubah';END IF;
  END IF;
 ELSE
  SELECT * INTO STRICT s FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,h.asal_id);
  expected:=lajur._snapshot_balik_pembelian26(h.id,s.id,h.referensi,h.ordinal);
  fp:=encode(sha256(convert_to(expected::text,'UTF8')),'hex');
  IF h.payload IS DISTINCT FROM jsonb_build_object('id',h.id,'asal',s.id,'referensi',h.referensi,'fingerprint',fp)
  OR(h.akar_id,h.versi,h.nomor,h.gudang_id,h.pemasok_id,h.tanggal,h.tanggal_faktur,h.jatuh_tempo,h.nomor_faktur,h.akun_utang,h.total)
  IS DISTINCT FROM(s.akar_id,s.versi,s.nomor,s.gudang_id,s.pemasok_id,s.tanggal,s.tanggal_faktur,s.jatuh_tempo,s.nomor_faktur,s.akun_utang,s.total) THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik harus mempertahankan identitas dan nilai pembelian asal';END IF;
 END IF;
 SELECT count(*),jsonb_agg(i.snapshot ORDER BY i.urutan) INTO cnt,actual FROM lajur.item_pembelian_barang_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(t,h.id);
 IF h.perusahaan_id<>t OR h.pengguna_id<>a OR h.waktu<>CURRENT_TIMESTAMP OR h.snapshot IS DISTINCT FROM expected
 OR cnt NOT BETWEEN 1 AND 20 OR actual IS DISTINCT FROM expected->'item'
 OR(SELECT array_agg(urutan::integer ORDER BY urutan) FROM lajur.item_pembelian_barang_stok WHERE(perusahaan_id,dokumen_id)=(t,h.id)) IS DISTINCT FROM ARRAY(SELECT generate_series(1,cnt))
 OR(SELECT sum(nilai::numeric) FROM lajur.item_pembelian_barang_stok WHERE(perusahaan_id,dokumen_id)=(t,h.id)) IS DISTINCT FROM h.total::numeric
 OR EXISTS(SELECT FROM lajur.item_pembelian_barang_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(t,h.id) AND
 ROW(i.produk_id,i.satuan_input,i.jumlah_input,i.rasio_satuan,i.rasio_dasar,i.jumlah_dasar,i.nilai,i.akun_persediaan,i.akun_hpp,i.urutan) IS DISTINCT FROM
 ROW((i.snapshot->>'produk')::uuid,i.snapshot->>'satuan',(i.snapshot->>'jumlah')::numeric,(i.snapshot->>'rasio_satuan')::numeric,
 (i.snapshot->>'rasio_dasar')::numeric,(i.snapshot->>'jumlah_dasar')::numeric,(i.snapshot->>'nilai')::bigint,i.snapshot->>'akun_persediaan',i.snapshot->>'akun_hpp',(i.snapshot->>'urutan')::smallint))
 OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id,tanggal,diposting_oleh,permintaan_id)=(t,h.jurnal_id,h.tanggal,a,h.permintaan_id)) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Header, item, jurnal atau bukti pembelian tidak lengkap';END IF;
 IF h.jenis='masuk' THEN
  SELECT jsonb_agg(jsonb_build_array(kode,nilai,0) ORDER BY kode) INTO lines FROM(
   SELECT akun_persediaan kode,sum(nilai::numeric)nilai FROM lajur.item_pembelian_barang_stok WHERE(perusahaan_id,dokumen_id)=(t,h.id) GROUP BY akun_persediaan)x;
  lines:=lines||jsonb_build_array(jsonb_build_array(h.akun_utang,0,h.total));
 ELSE
  SELECT jsonb_agg(jsonb_build_array(akun,kredit,debit) ORDER BY urutan) INTO lines FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,s.jurnal_id);
 END IF;
 SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit) ORDER BY urutan) INTO actual FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,h.jurnal_id);
 IF actual IS DISTINCT FROM lines THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal pembelian tidak cocok dengan nilai persediaan/utang';END IF;
 SELECT terakhir INTO seq FROM lajur.nomor_pembelian_barang WHERE perusahaan_id=t AND tahun=extract(year FROM h.tanggal)::smallint;
 IF seq IS DISTINCT FROM(SELECT max(split_part(nomor,'-',3)::bigint) FROM lajur.pembelian_barang_stok WHERE perusahaan_id=t AND jenis='masuk' AND versi=1 AND extract(year FROM tanggal)=extract(year FROM h.tanggal)) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Counter nomor pembelian tidak sesuai';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_pembelian_barang26() FROM PUBLIC;
CREATE CONSTRAINT TRIGGER bukti_pembelian AFTER INSERT ON lajur.pembelian_barang_stok DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_pembelian_barang26();
CREATE CONSTRAINT TRIGGER bukti_item_pembelian AFTER INSERT ON lajur.item_pembelian_barang_stok DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_pembelian_barang26();

CREATE FUNCTION lajur.jaga_koreksi_pembelian26() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h lajur.koreksi_pembelian_barang_stok%ROWTYPE;s lajur.pembelian_barang_stok%ROWTYPE;
 inv lajur.pembelian_barang_stok%ROWTYPE;rep lajur.pembelian_barang_stok%ROWTYPE;expected jsonb;ids uuid[];fp text;actual jsonb;proposal jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT * INTO STRICT h FROM lajur.koreksi_pembelian_barang_stok WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.id);
 PERFORM lajur.cek_identitas_stok26(t,ARRAY[h.id],false);
 SELECT * INTO STRICT s FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,h.asal_id);
 SELECT * INTO STRICT inv FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,h.pembalik_id);
 SELECT * INTO STRICT rep FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,h.pengganti_id);
 ids:=lajur._ids_pembelian26(h.id,h.permintaan_id);
 expected:=lajur._snapshot_koreksi_pembelian26(h.id,h.asal_id,h.payload->>'referensi',h.payload->'item',inv.ordinal);
 fp:=encode(sha256(convert_to(expected::text,'UTF8')),'hex');
 SELECT jsonb_agg(v-ARRAY['saldo','sesudah_jumlah','sesudah_nilai']::text[] ORDER BY ord) INTO actual FROM jsonb_array_elements(rep.snapshot->'item') WITH ORDINALITY x(v,ord);
 SELECT jsonb_agg(v-ARRAY['saldo','sesudah_jumlah','sesudah_nilai']::text[] ORDER BY ord) INTO proposal FROM jsonb_array_elements(expected->'pengganti'->'item') WITH ORDINALITY x(v,ord);
 IF h.perusahaan_id<>t OR h.pengguna_id<>a OR h.waktu<>CURRENT_TIMESTAMP OR h.snapshot IS DISTINCT FROM expected
 OR h.payload IS DISTINCT FROM jsonb_build_object('id',h.id,'asal',h.asal_id,'fingerprint',fp,'referensi',h.payload->>'referensi','item',h.payload->'item')
 OR(h.pembalik_id,h.pengganti_id,inv.permintaan_id,rep.permintaan_id) IS DISTINCT FROM(ids[1],ids[2],ids[3],ids[4])
 OR(inv.jenis,inv.asal_id,rep.jenis,rep.asal_id,rep.ordinal) IS DISTINCT FROM('balik',s.id,'masuk',NULL::uuid,inv.ordinal+1)
 OR(rep.akar_id,rep.versi,rep.referensi,inv.referensi) IS DISTINCT FROM(s.akar_id,s.versi+1,h.payload->>'referensi',h.payload->>'referensi')
 OR(actual IS DISTINCT FROM proposal) OR(inv.pengguna_id,rep.pengguna_id,inv.waktu,rep.waktu) IS DISTINCT FROM(a,a,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Koreksi memerlukan pembalik dan pengganti atomik sesuai sumber dan dampak';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_koreksi_pembelian26() FROM PUBLIC;
CREATE CONSTRAINT TRIGGER bukti_koreksi_pembelian AFTER INSERT ON lajur.koreksi_pembelian_barang_stok DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_koreksi_pembelian26();

-- Pinned0025 compatibility bridges: retain signatures/owner/config/ACL and valuation behavior.
DO $bridges$
DECLARE old text;new text;sig text;decl text;
BEGIN
 IF EXISTS(SELECT FROM(
 SELECT perusahaan_id,id FROM lajur.saldo_awal_stok UNION ALL SELECT perusahaan_id,id FROM lajur.transfer_stok
 UNION ALL SELECT perusahaan_id,id FROM lajur.koreksi_transfer_stok
 )v GROUP BY perusahaan_id,id HAVING count(*)>1) THEN
 RAISE EXCEPTION 'Identitas stok lama bertabrakan lintas modul; migrasi dihentikan tanpa perbaikan otomatis';END IF;
 sig:='lajur.snapshot_saldo_awal(uuid,uuid,uuid,date,text,text,jsonb)';SELECT prosrc,pg_get_functiondef(oid) INTO STRICT old,decl FROM pg_proc WHERE oid=to_regprocedure(sig);
 IF md5(old)<>'f99e4eab743acb38262cef15e9086593' THEN RAISE EXCEPTION 'Sumber0025 tidak sesuai untuk %',sig;END IF;
 new:=$new26$
DECLARE t uuid;a uuid;g lajur.gudang%ROWTYPE;s lajur.saldo_awal_stok%ROWTYPE;e lajur.rekening%ROWTYPE;
 p lajur.produk%ROWTYPE;f lajur.profil_persediaan%ROWTYPE;u lajur.satuan%ROWTYPE;item jsonb;old_item jsonb;items jsonb:='[]';canon jsonb;
 rs numeric;rd numeric;q numeric;micro numeric;qb numeric;meta jsonb;warehouse jsonb;periode jsonb;idx integer:=0;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 PERFORM lajur.cek_identitas_stok26(t,ARRAY[p_id],true);
 IF p_id IS NULL OR p_gudang IS NULL OR p_hari IS NULL OR NOT isfinite(p_hari) OR p_ekuitas IS NULL OR p_ref IS NULL
 OR p_hari<'0001-01-01'::date OR p_hari>'9999-12-31'::date
 OR p_ref<>btrim(p_ref) OR length(p_ref)>240 OR p_ref~'[[:cntrl:]]' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa identitas, gudang, tanggal, referensi dan ekuitas';END IF;
 canon:=lajur.normalisasi_saldo_awal(p_item);
 IF EXISTS(SELECT FROM lajur.peristiwa_stok z JOIN jsonb_array_elements(canon)v ON z.produk_id=(v->>'produk')::uuid
 WHERE z.perusahaan_id=t AND z.gudang_id=p_gudang AND z.kelas_urutan=1) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sudah ada aktivitas fisik stok pada barang/gudang ini; saldo awal tidak dapat ditambah atau dikoreksi';END IF;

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
END $new26$;
 IF strpos(decl,old)=0 OR length(decl)-length(replace(decl,old,''))<>length(old) THEN RAISE EXCEPTION 'Body bridge tidak tunggal: %',sig;END IF;
 EXECUTE replace(decl,old,new);
 sig:='lajur.simpan_saldo_awal(uuid,uuid,uuid,text,uuid,date,text,text,jsonb)';SELECT prosrc,pg_get_functiondef(oid) INTO STRICT old,decl FROM pg_proc WHERE oid=to_regprocedure(sig);
 IF md5(old)<>'e7d8330dc45e46ff0db743981e43a86b' THEN RAISE EXCEPTION 'Sumber0025 tidak sesuai untuk %',sig;END IF;
 new:=$new26$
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
 OR EXISTS(SELECT FROM pg_locks l WHERE l.pid=pg_backend_pid() AND l.locktype='advisory' AND l.granted AND l.objsubid=2 AND l.classid IN(7146072,7146081,7146092,7146093))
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
 PERFORM lajur.cek_identitas_stok26(t,ARRAY[p_id],true);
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
END $new26$;
 IF strpos(decl,old)=0 OR length(decl)-length(replace(decl,old,''))<>length(old) THEN RAISE EXCEPTION 'Body bridge tidak tunggal: %',sig;END IF;
 EXECUTE replace(decl,old,new);
 sig:='lajur.jaga_saldo_awal()';SELECT prosrc,pg_get_functiondef(oid) INTO STRICT old,decl FROM pg_proc WHERE oid=to_regprocedure(sig);
 IF md5(old)<>'4fcfaa0efb544719a4a328d1dab8f348' THEN RAISE EXCEPTION 'Sumber0025 tidak sesuai untuk %',sig;END IF;
 new:=$new26$
DECLARE h lajur.saldo_awal_stok%ROWTYPE;s lajur.saldo_awal_stok%ROWTYPE;doc uuid;expected jsonb;actual jsonb;mirror jsonb;cnt integer;
BEGIN
 IF TG_TABLE_NAME='saldo_awal_stok' THEN doc:=NEW.id;
 ELSIF TG_TABLE_NAME='akar_saldo_awal_stok' THEN doc:=NEW.akar_id;
 ELSE doc:=NEW.dokumen_id;END IF;
 SELECT * INTO STRICT h FROM lajur.saldo_awal_stok WHERE(perusahaan_id,id)=(NEW.perusahaan_id,doc);
 IF EXISTS(SELECT FROM lajur.item_saldo_awal_stok i JOIN lajur.peristiwa_stok z ON(z.perusahaan_id,z.produk_id)=(i.perusahaan_id,i.produk_id)
 WHERE(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id) AND h.gudang_id=z.gudang_id AND z.kelas_urutan=1) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Histori fisik stok mengunci pembukaan barang/gudang ini';END IF;

 PERFORM lajur.cek_identitas_stok26(h.perusahaan_id,ARRAY[h.id],false);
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
END $new26$;
 IF strpos(decl,old)=0 OR length(decl)-length(replace(decl,old,''))<>length(old) THEN RAISE EXCEPTION 'Body bridge tidak tunggal: %',sig;END IF;
 EXECUTE replace(decl,old,new);
 sig:='lajur.jaga_pemetaan_stok()';SELECT prosrc,pg_get_functiondef(oid) INTO STRICT old,decl FROM pg_proc WHERE oid=to_regprocedure(sig);
 IF md5(old)<>'6381b6835be97e8dfbf8c2b1ec9428da' THEN RAISE EXCEPTION 'Sumber0025 tidak sesuai untuk %',sig;END IF;
 new:=$new26$
BEGIN
 IF(NEW.akun_persediaan,NEW.akun_hpp) IS DISTINCT FROM(OLD.akun_persediaan,OLD.akun_hpp) THEN
  IF current_setting('transaction_isolation')<>'read committed' THEN
   RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Perubahan pemetaan memerlukan READ COMMITTED baru';END IF;
  IF EXISTS(SELECT FROM lajur.akar_saldo_awal_stok WHERE(perusahaan_id,produk_id)=(OLD.perusahaan_id,OLD.produk_id))
  OR EXISTS(SELECT FROM lajur.peristiwa_stok WHERE(perusahaan_id,produk_id)=(OLD.perusahaan_id,OLD.produk_id) AND kelas_urutan=1) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun persediaan dan HPP terkunci karena barang sudah memiliki histori stok';END IF;
 END IF;
 RETURN NEW;
END $new26$;
 IF strpos(decl,old)=0 OR length(decl)-length(replace(decl,old,''))<>length(old) THEN RAISE EXCEPTION 'Body bridge tidak tunggal: %',sig;END IF;
 EXECUTE replace(decl,old,new);
 sig:='lajur.jaga_transfer_stok()';SELECT prosrc,pg_get_functiondef(oid) INTO STRICT old,decl FROM pg_proc WHERE oid=to_regprocedure(sig);
 IF md5(old)<>'eebc02420be5993c1972b9a2c070a633' THEN RAISE EXCEPTION 'Sumber0025 tidak sesuai untuk %',sig;END IF;
 new:=$new26$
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
 PERFORM lajur.jaga_urutan_fisik26(t,h.ordinal);
 PERFORM lajur.cek_identitas_stok26(t,ARRAY[h.id],false);
 IF h.asal_id IS NULL THEN
  IF h.nomor IS DISTINCT FROM 'TG-'||lpad(extract(year FROM h.tanggal)::integer::text,4,'0')||'-'||h.ordinal::text THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nomor transfer tidak sesuai urutan';END IF;
 ELSE SELECT * INTO STRICT s FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(t,h.asal_id);IF h.nomor<>s.nomor THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik harus tertaut nomor asal';END IF;END IF;
 RETURN NULL;
END $new26$;
 IF strpos(decl,old)=0 OR length(decl)-length(replace(decl,old,''))<>length(old) THEN RAISE EXCEPTION 'Body bridge tidak tunggal: %',sig;END IF;
 EXECUTE replace(decl,old,new);
 sig:='lajur.jaga_koreksi_transfer()';SELECT prosrc,pg_get_functiondef(oid) INTO STRICT old,decl FROM pg_proc WHERE oid=to_regprocedure(sig);
 IF md5(old)<>'3fc42882d90bd4ddf7ce994e15221fad' THEN RAISE EXCEPTION 'Sumber0025 tidak sesuai untuk %',sig;END IF;
 new:=$new26$
DECLARE h lajur.koreksi_transfer_stok%ROWTYPE;s lajur.transfer_stok%ROWTYPE;i lajur.transfer_stok%ROWTYPE;r lajur.transfer_stok%ROWTYPE;
 t uuid;a uuid;expected jsonb;fp text;ids uuid[];qty numeric;
BEGIN
 SELECT * INTO STRICT h FROM lajur.koreksi_transfer_stok WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.id);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT * INTO STRICT s FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(t,h.asal_id);
 SELECT * INTO STRICT i FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(t,h.pembalik_id);
 SELECT * INTO STRICT r FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(t,h.pengganti_id);
 PERFORM lajur.cek_identitas_stok26(t,ARRAY[h.id],false);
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
END $new26$;
 IF strpos(decl,old)=0 OR length(decl)-length(replace(decl,old,''))<>length(old) THEN RAISE EXCEPTION 'Body bridge tidak tunggal: %',sig;END IF;
 EXECUTE replace(decl,old,new);
 sig:='lajur._kunci_request_transfer25(uuid,uuid[])';SELECT prosrc,pg_get_functiondef(oid) INTO STRICT old,decl FROM pg_proc WHERE oid=to_regprocedure(sig);
 IF md5(old)<>'ca74a9ae383856924a5585cb719fba82' THEN RAISE EXCEPTION 'Sumber0025 tidak sesuai untuk %',sig;END IF;
 new:=$new26$
DECLARE h integer;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off' THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Simpan memerlukan transaksi READ COMMITTED baru';END IF;
 IF EXISTS(SELECT FROM pg_locks l WHERE l.pid=pg_backend_pid() AND l.locktype='advisory' AND l.granted
  AND((l.objsubid=2 AND l.classid IN(7146072,7146081,7146092,7146093)) OR(l.objsubid=1 AND l.mode='ExclusiveLock'))) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Simpan memerlukan request baru sebelum kunci dokumen';END IF;
 FOR h IN SELECT DISTINCT hashtext(p_t::text||'/'||x::text) k FROM unnest(p_keys)x ORDER BY k LOOP
  PERFORM pg_advisory_xact_lock(7146071,h);
 END LOOP;
END $new26$;
 IF strpos(decl,old)=0 OR length(decl)-length(replace(decl,old,''))<>length(old) THEN RAISE EXCEPTION 'Body bridge tidak tunggal: %',sig;END IF;
 EXECUTE replace(decl,old,new);
 sig:='lajur._kunci_data_transfer25(uuid,uuid[],uuid[],uuid[],uuid,uuid,uuid)';SELECT prosrc,pg_get_functiondef(oid) INTO STRICT old,decl FROM pg_proc WHERE oid=to_regprocedure(sig);
 IF md5(old)<>'dca637cb963e21f3dc56b7e39f8ae1ec' THEN RAISE EXCEPTION 'Sumber0025 tidak sesuai untuk %',sig;END IF;
 new:=$new26$
DECLARE key uuid;doc uuid;mk bigint;gid uuid;h integer;
BEGIN
 PERFORM lajur.validasi_request_stok26(p_t,p_keys);
 PERFORM lajur.kunci_dokumen_stok26(p_t,p_docs_baru,p_docs_lama);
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
END $new26$;
 IF strpos(decl,old)=0 OR length(decl)-length(replace(decl,old,''))<>length(old) THEN RAISE EXCEPTION 'Body bridge tidak tunggal: %',sig;END IF;
 EXECUTE replace(decl,old,new);
 sig:='lajur.cek_kunci_transfer(uuid,uuid[])';SELECT prosrc,pg_get_functiondef(oid) INTO STRICT old,decl FROM pg_proc WHERE oid=to_regprocedure(sig);
 IF md5(old)<>'70dc9b7456fa1bbef593718e200571e0' THEN RAISE EXCEPTION 'Sumber0025 tidak sesuai untuk %',sig;END IF;
 new:=$new26$
BEGIN
 IF EXISTS(SELECT FROM lajur.transfer_stok WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.koreksi_transfer_stok WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.pembelian_barang_stok WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.koreksi_pembelian_barang_stok WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys)) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah digunakan transfer atau koreksi gudang';END IF;
END $new26$;
 IF strpos(decl,old)=0 OR length(decl)-length(replace(decl,old,''))<>length(old) THEN RAISE EXCEPTION 'Body bridge tidak tunggal: %',sig;END IF;
 EXECUTE replace(decl,old,new);
END $bridges$;

GRANT SELECT ON lajur.nomor_pembelian_barang,lajur.pembelian_barang_stok,lajur.item_pembelian_barang_stok,lajur.koreksi_pembelian_barang_stok,lajur.dokumen_fisik_stok TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.snapshot_pembelian_barang(uuid,uuid,uuid,date,date,date,text,text,text,jsonb),
 lajur.simpan_pembelian_barang(uuid,uuid,text,uuid,uuid,date,date,date,text,text,text,jsonb),
 lajur.snapshot_koreksi_pembelian_barang(uuid,uuid,text,jsonb),lajur.simpan_koreksi_pembelian_barang(uuid,uuid,uuid,text,text,jsonb),
 lajur.snapshot_hapus_pembelian_barang(uuid,uuid,text),lajur.simpan_hapus_pembelian_barang(uuid,uuid,uuid,text,text) TO lajur_pilot_a,lajur_pilot_b;
