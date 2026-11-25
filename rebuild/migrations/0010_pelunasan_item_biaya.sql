-- Pelunasan per item. Mengubah pembukuan, bukan perpindahan uang di bank.
CREATE TABLE lajur.pembayaran_item_biaya (
    perusahaan_id uuid NOT NULL, dokumen_id uuid NOT NULL, urutan smallint NOT NULL,
    jurnal_id uuid NOT NULL, pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
    permintaan_id uuid NOT NULL, tanggal date NOT NULL, akun_kas text NOT NULL,
    jumlah bigint NOT NULL CHECK (jumlah BETWEEN 1 AND 100000000000000),
    PRIMARY KEY(perusahaan_id,jurnal_id), UNIQUE(perusahaan_id,permintaan_id),
    FOREIGN KEY(perusahaan_id,dokumen_id,urutan) REFERENCES lajur.item_dokumen_biaya(perusahaan_id,dokumen_id,urutan),
    FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),
    FOREIGN KEY(perusahaan_id,akun_kas) REFERENCES lajur.rekening(perusahaan_id,kode)
);
CREATE INDEX pembayaran_item_biaya_tanggal ON lajur.pembayaran_item_biaya(perusahaan_id,dokumen_id,urutan,tanggal);
ALTER TABLE lajur.pembayaran_item_biaya ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.pembayaran_item_biaya FORCE ROW LEVEL SECURITY;
CREATE POLICY pembayaran_item_biaya_scope ON lajur.pembayaran_item_biaya
    USING(perusahaan_id=(SELECT k.perusahaan_id FROM lajur.konteks() k))
    WITH CHECK((pengguna_id,perusahaan_id) IN (SELECT * FROM lajur.konteks()));
CREATE TRIGGER pembayaran_item_biaya_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.pembayaran_item_biaya
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();

CREATE FUNCTION lajur.bayar_item_biaya(p_id uuid,p_urutan smallint,p_kunci uuid,
    p_tanggal date,p_kas text,p_jumlah bigint)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE aktor uuid; tenant uuid; jurnal uuid; dibayar numeric;
        i lajur.item_dokumen_biaya%ROWTYPE; p lajur.pembayaran_item_biaya%ROWTYPE;
        tanggal_asal date; nomor_asal text;
BEGIN
    SELECT k.pengguna_id,k.perusahaan_id INTO STRICT aktor,tenant
      FROM lajur.kunci_biaya_terutang(p_id,p_kunci) k;
    IF p_urutan IS NULL OR p_urutan NOT BETWEEN 1 AND 40 OR p_jumlah IS NULL
          OR p_jumlah NOT BETWEEN 1 AND 100000000000000 OR p_tanggal IS NULL OR NOT isfinite(p_tanggal) THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Item, tanggal atau jumlah pembayaran tidak valid';
    END IF;
    SELECT * INTO p FROM lajur.pembayaran_item_biaya WHERE perusahaan_id=tenant AND permintaan_id=p_kunci;
    IF FOUND THEN
        IF (p.dokumen_id,p.urutan,p.pengguna_id,p.tanggal,p.akun_kas,p.jumlah)
          IS DISTINCT FROM (p_id,p_urutan,aktor,p_tanggal,p_kas,p_jumlah) THEN
            RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci pembayaran sudah digunakan untuk tindakan lain';
        END IF;
        RETURN p.jurnal_id;
    END IF;
    IF EXISTS (SELECT FROM lajur.audit_draf_dokumen_biaya WHERE perusahaan_id=tenant AND permintaan_id=p_kunci)
       OR EXISTS (SELECT FROM lajur.posting_dokumen_biaya WHERE perusahaan_id=tenant AND permintaan_id=p_kunci) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan untuk tindakan lain';
    END IF;
    SELECT x.* INTO i FROM lajur.item_dokumen_biaya x
      WHERE (x.perusahaan_id,x.dokumen_id,x.urutan)=(tenant,p_id,p_urutan) AND x.mode_bayar='terutang';
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Item terutang tidak tersedia';
    END IF;
    SELECT d.tanggal,d.nomor INTO STRICT tanggal_asal,nomor_asal FROM lajur.draf_dokumen_biaya d
      WHERE (d.perusahaan_id,d.id)=(tenant,p_id);
    IF p_tanggal<tanggal_asal OR NOT lajur.akun_biaya_terutang_sesuai(tenant,p_kas,'kas')
       OR NOT lajur.akun_biaya_terutang_sesuai(tenant,i.akun_lawan,'utang') THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau rekening pembayaran tidak valid';
    END IF;
    SELECT coalesce(sum(x.jumlah),0) INTO dibayar FROM lajur.pembayaran_item_biaya x
      WHERE (x.perusahaan_id,x.dokumen_id,x.urutan)=(tenant,p_id,p_urutan);
    IF dibayar+p_jumlah>i.jumlah THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran melebihi sisa utang item';
    END IF;
    jurnal:=lajur.jurnal_biaya_terutang(tenant,aktor,p_kunci,p_tanggal,
       'Pembayaran biaya · '||nomor_asal||' · item '||p_urutan::text,i.akun_lawan,p_kas,p_jumlah);
    INSERT INTO lajur.pembayaran_item_biaya(perusahaan_id,dokumen_id,urutan,jurnal_id,pengguna_id,
        permintaan_id,tanggal,akun_kas,jumlah)
      VALUES(tenant,p_id,p_urutan,jurnal,aktor,p_kunci,p_tanggal,p_kas,p_jumlah);
    RETURN jurnal;
END $$;

CREATE FUNCTION lajur.jaga_kunci_pembayaran_item_biaya() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF EXISTS (SELECT FROM lajur.pembayaran_item_biaya p
        WHERE (p.perusahaan_id,p.permintaan_id)=(NEW.perusahaan_id,NEW.permintaan_id)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan untuk pembayaran';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER audit_draf_dokumen_biaya_jaga_pembayaran BEFORE INSERT ON lajur.audit_draf_dokumen_biaya
    FOR EACH ROW EXECUTE FUNCTION lajur.jaga_kunci_pembayaran_item_biaya();
CREATE TRIGGER posting_dokumen_biaya_jaga_pembayaran BEFORE INSERT ON lajur.posting_dokumen_biaya
    FOR EACH ROW EXECUTE FUNCTION lajur.jaga_kunci_pembayaran_item_biaya();
REVOKE ALL ON FUNCTION lajur.jaga_kunci_pembayaran_item_biaya() FROM PUBLIC;

REVOKE ALL ON lajur.pembayaran_item_biaya FROM PUBLIC;
REVOKE ALL ON FUNCTION lajur.bayar_item_biaya(uuid,smallint,uuid,date,text,bigint) FROM PUBLIC;
GRANT SELECT ON lajur.pembayaran_item_biaya TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.bayar_item_biaya(uuid,smallint,uuid,date,text,bigint) TO lajur_pilot_a,lajur_pilot_b;
