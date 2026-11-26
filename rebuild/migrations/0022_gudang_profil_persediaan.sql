-- Master configuration only: no quantities, balances, stock events or postings.
CREATE TABLE lajur.gudang (
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id), id uuid NOT NULL,
 revisi integer NOT NULL CHECK(revisi>0),
 kode text NOT NULL CHECK(kode ~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$'),
 nama text NOT NULL CHECK(nama=btrim(nama) AND length(nama) BETWEEN 1 AND 120 AND nama !~ '[[:cntrl:]]'),
 lokasi_fisik text NOT NULL CHECK(lokasi_fisik=btrim(lokasi_fisik) AND length(lokasi_fisik) BETWEEN 1 AND 240 AND lokasi_fisik !~ '[[:cntrl:]]'),
 catatan text NOT NULL CHECK(catatan=btrim(catatan) AND length(catatan)<=500 AND catatan !~ '[[:cntrl:]]'),
 aktif boolean NOT NULL, PRIMARY KEY(perusahaan_id,id)
);
CREATE UNIQUE INDEX gudang_kode_perusahaan ON lajur.gudang(perusahaan_id,lower(kode));
CREATE INDEX gudang_daftar ON lajur.gudang(perusahaan_id,aktif,lower(nama),id);
CREATE TABLE lajur.profil_persediaan (
 perusahaan_id uuid NOT NULL, produk_id uuid NOT NULL,
 revisi integer NOT NULL CHECK(revisi>0),
 akun_persediaan text NOT NULL, akun_hpp text NOT NULL, aktif boolean NOT NULL,
 PRIMARY KEY(perusahaan_id,produk_id),
 FOREIGN KEY(perusahaan_id,produk_id) REFERENCES lajur.produk(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_persediaan) REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_hpp) REFERENCES lajur.rekening(perusahaan_id,kode)
);
CREATE TABLE lajur.audit_gudang (
 perusahaan_id uuid NOT NULL, id uuid NOT NULL, revisi integer NOT NULL CHECK(revisi>0),
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id), waktu timestamptz NOT NULL DEFAULT transaction_timestamp(),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,id,revisi), FOREIGN KEY(perusahaan_id,id) REFERENCES lajur.gudang(perusahaan_id,id)
);
CREATE TABLE lajur.audit_profil_persediaan (
 perusahaan_id uuid NOT NULL, produk_id uuid NOT NULL, revisi integer NOT NULL CHECK(revisi>0),
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id), waktu timestamptz NOT NULL DEFAULT transaction_timestamp(),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,produk_id,revisi),
 FOREIGN KEY(perusahaan_id,produk_id) REFERENCES lajur.profil_persediaan(perusahaan_id,produk_id)
);
DO $rls$
DECLARE tab text;
BEGIN
 FOREACH tab IN ARRAY ARRAY['gudang','profil_persediaan','audit_gudang','audit_profil_persediaan'] LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',tab);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',tab);
  EXECUTE format('CREATE POLICY batas_perusahaan ON lajur.%I USING (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',tab);
 END LOOP;
END $rls$;
CREATE TRIGGER audit_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.audit_gudang
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE TRIGGER audit_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.audit_profil_persediaan
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.gudang,lajur.profil_persediaan,lajur.audit_gudang,lajur.audit_profil_persediaan FROM PUBLIC;

CREATE FUNCTION lajur.simpan_gudang(p_id uuid,p_rev integer,p_kode text,p_nama text,p_lokasi text,p_catatan text,p_aktif boolean)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE tenant uuid; actor uuid; lama lajur.gudang%ROWTYPE; baru lajur.gudang%ROWTYPE;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off' THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Simpan master memerlukan transaksi READ COMMITTED baru'; END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT pengguna_id,perusahaan_id INTO STRICT actor,tenant FROM lajur.konteks();
 IF p_id IS NULL OR p_rev IS NULL OR p_rev<0 OR p_rev>=2147483647 OR p_aktif IS NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian gudang tidak valid'; END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended(tenant::text||p_id::text,22));
 SELECT * INTO lama FROM lajur.gudang WHERE perusahaan_id=tenant AND id=p_id FOR UPDATE;
 IF lama.id IS NULL AND p_rev<>0 THEN RAISE NO_DATA_FOUND; END IF;
 IF lama.id IS NOT NULL AND lama.revisi=p_rev+1 AND ROW(lama.kode,lama.nama,lama.lokasi_fisik,lama.catatan,lama.aktif)
  IS NOT DISTINCT FROM ROW(p_kode,p_nama,p_lokasi,p_catatan,p_aktif) THEN RETURN; END IF;
 IF lama.id IS NOT NULL AND lama.revisi<>p_rev THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Revisi gudang sudah berubah'; END IF;
 IF lama.id IS NULL THEN
  IF NOT p_aktif THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Gudang baru harus aktif'; END IF;
  INSERT INTO lajur.gudang VALUES(tenant,p_id,1,p_kode,p_nama,p_lokasi,p_catatan,p_aktif) RETURNING * INTO baru;
 ELSE
  UPDATE lajur.gudang SET revisi=revisi+1,kode=p_kode,nama=p_nama,lokasi_fisik=p_lokasi,catatan=p_catatan,aktif=p_aktif
   WHERE perusahaan_id=tenant AND id=p_id RETURNING * INTO baru;
 END IF;
 INSERT INTO lajur.audit_gudang(perusahaan_id,id,revisi,pengguna_id,snapshot)
  VALUES(tenant,p_id,baru.revisi,actor,to_jsonb(baru));
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_gudang(uuid,integer,text,text,text,text,boolean) FROM PUBLIC;

CREATE FUNCTION lajur.simpan_profil_persediaan(p_produk uuid,p_rev integer,p_aset text,p_hpp text,p_aktif boolean)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE tenant uuid; actor uuid; barang lajur.produk%ROWTYPE; lama lajur.profil_persediaan%ROWTYPE; baru lajur.profil_persediaan%ROWTYPE;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off' THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Simpan master memerlukan transaksi READ COMMITTED baru'; END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT pengguna_id,perusahaan_id INTO STRICT actor,tenant FROM lajur.konteks();
 IF p_produk IS NULL OR p_rev IS NULL OR p_rev<0 OR p_rev>=2147483647 OR p_aktif IS NULL OR p_aset IS NULL OR p_hpp IS NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian profil persediaan tidak valid'; END IF;
 -- Identical lock to writer0005; never take a profile row before the product lock.
 PERFORM pg_advisory_xact_lock(hashtextextended(tenant::text||p_produk::text,5));
 SELECT * INTO barang FROM lajur.produk WHERE perusahaan_id=tenant AND id=p_produk FOR UPDATE;
 IF barang.id IS NULL THEN RAISE NO_DATA_FOUND; END IF;
 SELECT * INTO lama FROM lajur.profil_persediaan WHERE perusahaan_id=tenant AND produk_id=p_produk FOR UPDATE;
 IF lama.produk_id IS NULL AND p_rev<>0 THEN RAISE NO_DATA_FOUND; END IF;
 IF lama.produk_id IS NOT NULL AND lama.revisi=p_rev+1 AND ROW(lama.akun_persediaan,lama.akun_hpp,lama.aktif)
  IS NOT DISTINCT FROM ROW(p_aset,p_hpp,p_aktif) THEN RETURN; END IF;
 IF lama.produk_id IS NOT NULL AND lama.revisi<>p_rev THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Revisi profil sudah berubah'; END IF;
 IF barang.jenis<>'barang' OR (p_aktif AND NOT barang.aktif) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih Barang aktif milik perusahaan'; END IF;
 IF EXISTS(SELECT FROM (VALUES(p_aset,'aset',lama.akun_persediaan),(p_hpp,'beban',lama.akun_hpp))v(kode,kategori,sebelumnya)
  WHERE (p_aktif OR v.kode IS DISTINCT FROM v.sebelumnya) AND NOT EXISTS(
   SELECT FROM lajur.rekening r WHERE r.perusahaan_id=tenant AND r.kode=v.kode AND r.kategori=v.kategori
    AND r.saldo_normal='debit' AND r.aktif AND NOT EXISTS(SELECT FROM lajur.rekening anak
     WHERE anak.perusahaan_id=tenant AND anak.induk_kode=r.kode AND anak.aktif))) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun aset/debit dan HPP beban/debit yang aktif dan dapat diposting'; END IF;
 IF lama.produk_id IS NULL THEN
  IF NOT p_aktif THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Profil baru harus aktif'; END IF;
  INSERT INTO lajur.profil_persediaan VALUES(tenant,p_produk,1,p_aset,p_hpp,true) RETURNING * INTO baru;
 ELSE
  UPDATE lajur.profil_persediaan SET revisi=revisi+1,akun_persediaan=p_aset,akun_hpp=p_hpp,aktif=p_aktif
   WHERE perusahaan_id=tenant AND produk_id=p_produk RETURNING * INTO baru;
 END IF;
 INSERT INTO lajur.audit_profil_persediaan(perusahaan_id,produk_id,revisi,pengguna_id,snapshot)
  VALUES(tenant,p_produk,baru.revisi,actor,to_jsonb(baru));
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_profil_persediaan(uuid,integer,text,text,boolean) FROM PUBLIC;

CREATE FUNCTION lajur.jaga_jenis_persediaan() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
 IF OLD.jenis='barang' AND NEW.jenis<>'barang' AND current_setting('transaction_isolation')<>'read committed' THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Perubahan jenis memerlukan transaksi READ COMMITTED baru'; END IF;
 IF NEW.jenis<>'barang' AND EXISTS(SELECT FROM lajur.profil_persediaan
  WHERE perusahaan_id=OLD.perusahaan_id AND produk_id=OLD.id) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Barang ini sudah memiliki profil persediaan. Jenisnya harus tetap Barang.';
 END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_jenis_persediaan() FROM PUBLIC;
CREATE TRIGGER jenis_persediaan_tetap BEFORE UPDATE OF jenis ON lajur.produk
 FOR EACH ROW EXECUTE FUNCTION lajur.jaga_jenis_persediaan();
GRANT SELECT ON lajur.gudang,lajur.profil_persediaan,lajur.audit_gudang,lajur.audit_profil_persediaan TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.simpan_gudang(uuid,integer,text,text,text,text,boolean),
 lajur.simpan_profil_persediaan(uuid,integer,text,text,boolean) TO lajur_pilot_a,lajur_pilot_b;
