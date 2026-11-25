-- Pembalikan pembukuan saja; pembayaran asli serta jurnal aslinya tetap utuh.
CREATE TABLE lajur.koreksi_pembayaran_item (
    perusahaan_id uuid NOT NULL,
    pembayaran_id uuid NOT NULL,
    jurnal_id uuid NOT NULL,
    pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
    permintaan_id uuid NOT NULL,
    tanggal date NOT NULL,
    alasan text NOT NULL CHECK(char_length(alasan) BETWEEN 1 AND 420 AND alasan=btrim(alasan) AND alasan !~ '[[:cntrl:]]'),
    PRIMARY KEY(perusahaan_id,pembayaran_id),
    UNIQUE(perusahaan_id,jurnal_id), UNIQUE(perusahaan_id,permintaan_id),
    FOREIGN KEY(perusahaan_id,pembayaran_id) REFERENCES lajur.pembayaran_item_biaya(perusahaan_id,jurnal_id),
    FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id)
);
ALTER TABLE lajur.koreksi_pembayaran_item ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.koreksi_pembayaran_item FORCE ROW LEVEL SECURITY;
CREATE POLICY koreksi_pembayaran_item_scope ON lajur.koreksi_pembayaran_item
    USING(perusahaan_id=(SELECT k.perusahaan_id FROM lajur.konteks() k))
    WITH CHECK((pengguna_id,perusahaan_id) IN (SELECT * FROM lajur.konteks()));
CREATE TRIGGER koreksi_pembayaran_item_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.koreksi_pembayaran_item
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();

CREATE FUNCTION lajur.balik_pembayaran_item_biaya(p_dokumen uuid,p_pembayaran uuid,
    p_kunci uuid,p_tanggal date,p_alasan text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE aktor uuid; tenant uuid; hasil uuid; akun_utang text; nomor_asal text;
        asal lajur.pembayaran_item_biaya%ROWTYPE; kembali lajur.koreksi_pembayaran_item%ROWTYPE;
BEGIN
    SELECT k.pengguna_id,k.perusahaan_id INTO STRICT aktor,tenant
      FROM lajur.kunci_biaya_terutang(p_dokumen,p_kunci) k;
    p_alasan:=btrim(p_alasan);
    IF p_pembayaran IS NULL OR p_tanggal IS NULL OR NOT isfinite(p_tanggal)
       OR p_alasan IS NULL OR char_length(p_alasan) NOT BETWEEN 1 AND 420 OR p_alasan~'[[:cntrl:]]' THEN
       RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi pembayaran, tanggal dan alasan koreksi';
    END IF;
    SELECT * INTO asal FROM lajur.pembayaran_item_biaya x
      WHERE (x.perusahaan_id,x.dokumen_id,x.jurnal_id)=(tenant,p_dokumen,p_pembayaran);
    IF NOT FOUND THEN
       RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran tidak tersedia untuk dokumen ini';
    END IF;
    SELECT * INTO kembali FROM lajur.koreksi_pembayaran_item x
      WHERE (x.perusahaan_id,x.permintaan_id)=(tenant,p_kunci);
    IF FOUND THEN
        IF (kembali.pembayaran_id,kembali.pengguna_id,kembali.tanggal,kembali.alasan)
          IS DISTINCT FROM (p_pembayaran,aktor,p_tanggal,p_alasan) THEN
            RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci koreksi sudah digunakan';
        END IF;
        RETURN kembali.jurnal_id;
    END IF;
    IF EXISTS (SELECT FROM lajur.koreksi_pembayaran_item x
                    WHERE (x.perusahaan_id,x.pembayaran_id)=(tenant,p_pembayaran))
       OR EXISTS (SELECT FROM lajur.audit_draf_dokumen_biaya x WHERE (x.perusahaan_id,x.permintaan_id)=(tenant,p_kunci))
       OR EXISTS (SELECT FROM lajur.posting_dokumen_biaya x WHERE (x.perusahaan_id,x.permintaan_id)=(tenant,p_kunci))
       OR EXISTS (SELECT FROM lajur.pembayaran_item_biaya x WHERE (x.perusahaan_id,x.permintaan_id)=(tenant,p_kunci)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran sudah dibalik atau kunci sudah digunakan';
    END IF;
    SELECT x.akun_lawan,d.nomor INTO STRICT akun_utang,nomor_asal
    FROM lajur.item_dokumen_biaya x JOIN lajur.draf_dokumen_biaya d
      ON (d.perusahaan_id,d.id)=(x.perusahaan_id,x.dokumen_id)
    WHERE (x.perusahaan_id,x.dokumen_id,x.urutan)=(tenant,p_dokumen,asal.urutan);
    IF p_tanggal<asal.tanggal
       OR NOT lajur.akun_biaya_terutang_sesuai(tenant,asal.akun_kas,'kas')
       OR NOT lajur.akun_biaya_terutang_sesuai(tenant,akun_utang,'utang') THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal harus pada atau sesudah pembayaran dan akun asal harus aktif';
    END IF;
    hasil:=lajur.jurnal_biaya_terutang(tenant,aktor,p_kunci,p_tanggal,
        'Koreksi pembayaran · '||nomor_asal||' · item '||asal.urutan::text,asal.akun_kas,akun_utang,asal.jumlah);
    INSERT INTO lajur.koreksi_pembayaran_item(perusahaan_id,pembayaran_id,jurnal_id,pengguna_id,
        permintaan_id,tanggal,alasan) VALUES(tenant,p_pembayaran,hasil,aktor,p_kunci,p_tanggal,p_alasan);
    RETURN hasil;
END $$;

CREATE FUNCTION lajur.jaga_kunci_koreksi_item_biaya() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF EXISTS (SELECT FROM lajur.koreksi_pembayaran_item k
        WHERE (k.perusahaan_id,k.permintaan_id)=(NEW.perusahaan_id,NEW.permintaan_id)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan untuk koreksi pembayaran';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER audit_draf_dokumen_biaya_jaga_koreksi BEFORE INSERT ON lajur.audit_draf_dokumen_biaya
    FOR EACH ROW EXECUTE FUNCTION lajur.jaga_kunci_koreksi_item_biaya();
CREATE TRIGGER posting_dokumen_biaya_jaga_koreksi BEFORE INSERT ON lajur.posting_dokumen_biaya
    FOR EACH ROW EXECUTE FUNCTION lajur.jaga_kunci_koreksi_item_biaya();
CREATE TRIGGER pembayaran_item_biaya_jaga_koreksi BEFORE INSERT ON lajur.pembayaran_item_biaya
    FOR EACH ROW EXECUTE FUNCTION lajur.jaga_kunci_koreksi_item_biaya();
REVOKE ALL ON lajur.koreksi_pembayaran_item FROM PUBLIC;
REVOKE ALL ON FUNCTION lajur.jaga_kunci_koreksi_item_biaya(),
    lajur.balik_pembayaran_item_biaya(uuid,uuid,uuid,date,text) FROM PUBLIC;
GRANT SELECT ON lajur.koreksi_pembayaran_item TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.balik_pembayaran_item_biaya(uuid,uuid,uuid,date,text) TO lajur_pilot_a,lajur_pilot_b;

CREATE OR REPLACE FUNCTION lajur.bayar_item_biaya(p_id uuid,p_urutan smallint,p_kunci uuid,
    p_tanggal date,p_kas text,p_jumlah bigint)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE aktor uuid; tenant uuid; jurnal uuid; dibayar numeric; minimum_date date;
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
    -- A backdated replacement could overpay an earlier cutoff if it predates
    -- the reversal. Require subsequent payments to follow the last reversal.
    SELECT coalesce(sum(x.jumlah) FILTER(WHERE k.pembayaran_id IS NULL),0),max(k.tanggal)
      INTO dibayar,minimum_date FROM lajur.pembayaran_item_biaya x
      LEFT JOIN lajur.koreksi_pembayaran_item k
        ON (k.perusahaan_id,k.pembayaran_id)=(x.perusahaan_id,x.jurnal_id)
      WHERE (x.perusahaan_id,x.dokumen_id,x.urutan)=(tenant,p_id,p_urutan);
    IF minimum_date IS NOT NULL AND p_tanggal<minimum_date THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pembayaran baru tidak boleh mendahului koreksi terakhir item';
    END IF;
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
