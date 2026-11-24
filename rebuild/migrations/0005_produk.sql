CREATE TABLE lajur.satuan (
    perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),
    kode text NOT NULL CHECK(kode ~ '^[a-z0-9][a-z0-9_-]{0,23}$'),
    nama text NOT NULL CHECK(length(btrim(nama)) BETWEEN 1 AND 80 AND nama !~ '[[:cntrl:]]'),
    dimensi text NOT NULL CHECK(dimensi IN ('jumlah','massa','volume','panjang','waktu','luas')),
    skala numeric CHECK(skala > 0 AND skala <= 1000000000 AND scale(skala)<=6),
    PRIMARY KEY(perusahaan_id,kode)
);
-- skala is in the smallest reference unit for this dimension. NULL means a
-- package whose size must be explicitly specified per product.
INSERT INTO lajur.satuan(perusahaan_id,kode,nama,dimensi,skala)
SELECT perusahaan.id,unit.* FROM lajur.perusahaan CROSS JOIN (VALUES
    ('pcs','Buah','jumlah',1),('lusin','Lusin','jumlah',12),('dus','Dus','jumlah',NULL),
    ('g','Gram','massa',1),('kg','Kilogram','massa',1000),('ton','Ton','massa',1000000),
    ('ml','Mililiter','volume',1),('l','Liter','volume',1000),('cm','Sentimeter','panjang',1),
    ('m','Meter','panjang',100),('menit','Menit','waktu',1),('jam','Jam','waktu',60),
    ('m2','Meter persegi','luas',1)
) unit(kode,nama,dimensi,skala);
CREATE TABLE lajur.produk (
    perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id), id uuid NOT NULL,
    revisi integer NOT NULL CHECK(revisi>0), sku text NOT NULL CHECK(length(sku) BETWEEN 1 AND 60 AND sku=btrim(sku) AND sku !~ '[[:cntrl:]]'),
    nama text NOT NULL CHECK(length(btrim(nama)) BETWEEN 1 AND 160 AND nama !~ '[[:cntrl:]]'), jenis text NOT NULL CHECK(jenis IN ('barang','jasa')),
    kategori text NOT NULL CHECK(length(btrim(kategori)) BETWEEN 1 AND 100),
    deskripsi text NOT NULL CHECK(length(deskripsi)<=1000),
    dasar text NOT NULL, dijual boolean NOT NULL, dibeli boolean NOT NULL,
    jual numeric, beli numeric, akun_jual text, akun_beli text, aktif boolean NOT NULL,
    PRIMARY KEY(perusahaan_id,id), FOREIGN KEY(perusahaan_id,dasar) REFERENCES lajur.satuan(perusahaan_id,kode),
    FOREIGN KEY(perusahaan_id,akun_jual) REFERENCES lajur.rekening(perusahaan_id,kode),
    FOREIGN KEY(perusahaan_id,akun_beli) REFERENCES lajur.rekening(perusahaan_id,kode),
    CHECK(dijual OR dibeli),
    CHECK(dijual OR (jual IS NULL AND akun_jual IS NULL)),
    CHECK(dibeli OR (beli IS NULL AND akun_beli IS NULL)),
    CHECK(jual IS NULL OR (jual BETWEEN 0 AND 9999999999999999.99 AND scale(jual)<=2)),
    CHECK(beli IS NULL OR (beli BETWEEN 0 AND 9999999999999999.99 AND scale(beli)<=2))
);
CREATE UNIQUE INDEX produk_sku_perusahaan ON lajur.produk(perusahaan_id,lower(sku));
CREATE INDEX produk_daftar ON lajur.produk(perusahaan_id,aktif,lower(nama),id);
CREATE TABLE lajur.konversi_satuan (
    perusahaan_id uuid NOT NULL, produk_id uuid NOT NULL, satuan text NOT NULL,
    qty_satuan numeric NOT NULL CHECK(qty_satuan>0 AND qty_satuan<=1000000000 AND scale(qty_satuan)<=6),
    qty_dasar numeric NOT NULL CHECK(qty_dasar>0 AND qty_dasar<=1000000000 AND scale(qty_dasar)<=6),
    PRIMARY KEY(perusahaan_id,produk_id,satuan),
    FOREIGN KEY(perusahaan_id,produk_id) REFERENCES lajur.produk(perusahaan_id,id),
    FOREIGN KEY(perusahaan_id,satuan) REFERENCES lajur.satuan(perusahaan_id,kode)
);
CREATE TABLE lajur.audit_produk (
    perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id), objek text NOT NULL CHECK(objek IN ('produk','satuan')), kunci text NOT NULL,
    revisi integer NOT NULL, pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
    tindakan text NOT NULL CHECK(tindakan IN ('tambah','ubah','arsip','aktifkan')), waktu timestamptz NOT NULL DEFAULT transaction_timestamp(),
    PRIMARY KEY(perusahaan_id,objek,kunci,revisi)
);
DO $rls$
DECLARE tabel text;
BEGIN
    FOREACH tabel IN ARRAY ARRAY['satuan','produk','konversi_satuan'] LOOP
        EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',tabel);
        EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',tabel);
        EXECUTE format('CREATE POLICY batas_perusahaan ON lajur.%I USING
          (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK
          (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',tabel);
    END LOOP;
END $rls$;
ALTER TABLE lajur.audit_produk ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.audit_produk FORCE ROW LEVEL SECURITY;
CREATE POLICY catat_produk ON lajur.audit_produk FOR INSERT WITH CHECK
    ((pengguna_id,perusahaan_id) IN (SELECT * FROM lajur.konteks()));
CREATE TRIGGER audit_produk_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.audit_produk
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.satuan,lajur.produk,lajur.konversi_satuan,lajur.audit_produk FROM PUBLIC;

CREATE FUNCTION lajur.tambah_satuan(p_kode text,p_nama text,p_dimensi text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE tenant uuid; actor uuid;
BEGIN
    PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
    SELECT pengguna_id,perusahaan_id INTO STRICT actor,tenant FROM lajur.konteks();
    -- A company enrolled after this migration must receive the standard units
    -- during enrollment; a custom unit cannot take the place of a metric unit.
    IF NOT EXISTS (SELECT FROM lajur.satuan WHERE perusahaan_id=tenant AND kode='kg'
                   AND dimensi='massa' AND skala=1000) THEN
        RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Satuan standar perusahaan belum terpasang';
    END IF;
    INSERT INTO lajur.satuan VALUES(tenant,p_kode,p_nama,p_dimensi,NULL) ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN
        IF EXISTS(SELECT FROM lajur.satuan WHERE perusahaan_id=tenant AND kode=p_kode AND nama=p_nama AND dimensi=p_dimensi AND skala IS NULL)
        THEN RETURN; END IF;
        RAISE EXCEPTION USING ERRCODE='23505', MESSAGE='Kode satuan sudah digunakan';
    END IF;
    INSERT INTO lajur.audit_produk(perusahaan_id,objek,kunci,revisi,pengguna_id,tindakan)
        VALUES(tenant,'satuan',p_kode,1,actor,'tambah');
END $$;
REVOKE ALL ON FUNCTION lajur.tambah_satuan(text,text,text) FROM PUBLIC;

CREATE FUNCTION lajur.simpan_produk(p_id uuid,p_rev integer,p_sku text,p_nama text,p_jenis text,p_kategori text,
    p_deskripsi text,p_dasar text,p_dijual boolean,p_dibeli boolean,p_jual numeric,p_beli numeric,p_akun_j text,p_akun_b text,p_aktif boolean,p_rasio jsonb)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE tenant uuid; actor uuid; lama lajur.produk%ROWTYPE; unit lajur.satuan%ROWTYPE; rasio jsonb; lama_rasio jsonb; aksi text;
BEGIN
    PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
    SELECT pengguna_id,perusahaan_id INTO STRICT actor,tenant FROM lajur.konteks();
    IF p_rev IS NULL OR p_rev<0 OR p_id IS NULL OR p_aktif IS NULL OR p_dijual IS NULL OR p_dibeli IS NULL OR p_rasio IS NULL
       OR jsonb_typeof(p_rasio)<>'array' OR jsonb_array_length(p_rasio)>20 THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian produk tidak valid'; END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended(tenant::text||p_id::text,5));
    SELECT * INTO lama FROM lajur.produk WHERE perusahaan_id=tenant AND id=p_id FOR UPDATE;
    IF lama.id IS NULL AND p_rev<>0 THEN RAISE NO_DATA_FOUND; END IF;
    SELECT * INTO unit FROM lajur.satuan WHERE perusahaan_id=tenant AND kode=p_dasar;
    IF unit.kode IS NULL OR (lama.id IS NOT NULL AND lama.dasar<>p_dasar) THEN
        RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='Satuan dasar tidak valid'; END IF;
    IF EXISTS (SELECT FROM jsonb_array_elements(p_rasio) r
        WHERE jsonb_typeof(r)<>'object' OR NOT (r ?& ARRAY['satuan','qty_satuan','qty_dasar'])
           OR r - ARRAY['satuan','qty_satuan','qty_dasar']::text[] <> '{}'::jsonb) THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Baris konversi tidak valid'; END IF;
    IF EXISTS (SELECT FROM jsonb_to_recordset(p_rasio) x(satuan text,qty_satuan numeric,qty_dasar numeric)
        LEFT JOIN lajur.satuan u ON u.perusahaan_id=tenant AND u.kode=x.satuan
        WHERE u.kode IS NULL OR u.dimensi<>unit.dimensi OR u.kode=p_dasar
           OR qty_satuan IS NULL OR qty_dasar IS NULL OR qty_satuan<=0 OR qty_dasar<=0
           OR qty_satuan>1000000000 OR qty_dasar>1000000000 OR scale(qty_satuan)>6 OR scale(qty_dasar)>6
           OR (u.skala IS NOT NULL AND unit.skala IS NOT NULL AND qty_satuan*u.skala<>qty_dasar*unit.skala))
       OR EXISTS (SELECT FROM jsonb_to_recordset(p_rasio) x(satuan text) GROUP BY satuan HAVING count(*)>1) THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Konversi satuan tidak sesuai'; END IF;
    -- If the base is a custom package, fixed metric alternates must still agree
    -- on its size. Compare products, so no rounded division is involved.
    IF unit.skala IS NULL AND EXISTS (
        WITH ukuran AS (
            SELECT u.kode, x.qty_satuan*u.skala AS acuan, x.qty_dasar AS dasar
            FROM jsonb_to_recordset(p_rasio) x(satuan text,qty_satuan numeric,qty_dasar numeric)
            JOIN lajur.satuan u ON u.perusahaan_id=tenant AND u.kode=x.satuan
            WHERE u.skala IS NOT NULL
        )
        SELECT FROM ukuran a JOIN ukuran b ON a.kode<b.kode
        WHERE a.acuan*b.dasar<>b.acuan*a.dasar
    ) THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Konversi satuan tidak konsisten'; END IF;
    SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY satuan),'[]') INTO rasio
        FROM jsonb_to_recordset(p_rasio) x(satuan text,qty_satuan numeric,qty_dasar numeric);
    SELECT coalesce(jsonb_agg(jsonb_build_object('satuan',satuan,'qty_satuan',qty_satuan,'qty_dasar',qty_dasar)
        ORDER BY satuan),'[]') INTO lama_rasio FROM lajur.konversi_satuan WHERE perusahaan_id=tenant AND produk_id=p_id;
    IF lama.id IS NOT NULL AND lama.revisi=p_rev+1 AND lama_rasio=rasio AND
       ROW(lama.sku,lama.nama,lama.jenis,lama.kategori,lama.deskripsi,lama.dasar,lama.dijual,lama.dibeli,lama.jual,lama.beli,lama.akun_jual,lama.akun_beli,lama.aktif)
       IS NOT DISTINCT FROM ROW(p_sku,p_nama,p_jenis,p_kategori,p_deskripsi,p_dasar,p_dijual,p_dibeli,p_jual,p_beli,p_akun_j,p_akun_b,p_aktif)
       THEN RETURN; END IF;
    IF lama.id IS NOT NULL AND lama.revisi<>p_rev THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Revisi produk sudah berubah'; END IF;
    -- The shared authority lock also serializes account reclassification,
    -- deactivation and insertion of a child with the mapping check.
    IF EXISTS (
        SELECT FROM (VALUES
            (p_akun_j,'pendapatan',lama.akun_jual),
            (p_akun_b,'beban',lama.akun_beli)
        ) AS v(kode,kategori,sebelumnya)
        WHERE v.kode IS NOT NULL
          AND (p_aktif OR v.kode IS DISTINCT FROM v.sebelumnya)
          AND NOT EXISTS (
              SELECT FROM lajur.rekening r
              WHERE r.perusahaan_id=tenant AND r.kode=v.kode AND r.kategori=v.kategori AND r.aktif
                AND NOT EXISTS (SELECT FROM lajur.rekening anak WHERE anak.perusahaan_id=tenant
                                AND anak.induk_kode=r.kode AND anak.aktif)
          )
    ) THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pemetaan akun tidak valid'; END IF;
    IF lama.id IS NULL THEN
        IF NOT p_aktif THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Produk baru harus aktif'; END IF;
        INSERT INTO lajur.produk VALUES(tenant,p_id,1,p_sku,p_nama,p_jenis,p_kategori,p_deskripsi,p_dasar,p_dijual,p_dibeli,p_jual,p_beli,p_akun_j,p_akun_b,true);
        aksi:='tambah';
    ELSE
        UPDATE lajur.produk SET revisi=revisi+1,sku=p_sku,nama=p_nama,jenis=p_jenis,kategori=p_kategori,
            deskripsi=p_deskripsi,dijual=p_dijual,dibeli=p_dibeli,jual=p_jual,beli=p_beli,akun_jual=p_akun_j,akun_beli=p_akun_b,aktif=p_aktif
            WHERE perusahaan_id=tenant AND id=p_id;
        DELETE FROM lajur.konversi_satuan WHERE perusahaan_id=tenant AND produk_id=p_id;
        aksi:=CASE WHEN lama.aktif AND NOT p_aktif THEN 'arsip' WHEN NOT lama.aktif AND p_aktif THEN 'aktifkan' ELSE 'ubah' END;
    END IF;
    INSERT INTO lajur.konversi_satuan SELECT tenant,p_id,x.* FROM jsonb_to_recordset(rasio)
        x(satuan text,qty_satuan numeric,qty_dasar numeric);
    INSERT INTO lajur.audit_produk(perusahaan_id,objek,kunci,revisi,pengguna_id,tindakan)
        VALUES(tenant,'produk',p_id::text,p_rev+1,actor,aksi);
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_produk(uuid,integer,text,text,text,text,text,text,boolean,boolean,numeric,numeric,text,text,boolean,jsonb) FROM PUBLIC;
GRANT SELECT ON lajur.produk,lajur.satuan,lajur.konversi_satuan TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.simpan_produk(uuid,integer,text,text,text,text,text,text,boolean,boolean,numeric,numeric,text,text,boolean,jsonb),
    lajur.tambah_satuan(text,text,text) TO lajur_pilot_a,lajur_pilot_b;
