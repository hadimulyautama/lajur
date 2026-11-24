-- Supplier expense source documents. Canonical drafts are created and posted only
-- inside the transaction which records the source event and its audit.
CREATE TABLE lajur.biaya_terutang (
    perusahaan_id uuid NOT NULL, id uuid NOT NULL,
    kontak_id uuid NOT NULL, nama_pemasok text NOT NULL,
    akun_beban text NOT NULL, akun_utang text NOT NULL,
    tanggal date NOT NULL, jatuh_tempo date NOT NULL CHECK (jatuh_tempo >= tanggal),
    jumlah bigint NOT NULL CHECK (jumlah BETWEEN 1 AND 100000000000000),
    keterangan text NOT NULL CHECK (length(btrim(keterangan)) BETWEEN 1 AND 420),
    revisi integer NOT NULL CHECK (revisi > 0),
    jurnal_id uuid, dibuat_oleh uuid NOT NULL REFERENCES lajur.pengguna(id),
    dibuat_pada timestamptz NOT NULL DEFAULT transaction_timestamp(),
    PRIMARY KEY (perusahaan_id,id), UNIQUE (perusahaan_id,jurnal_id),
    FOREIGN KEY (perusahaan_id,kontak_id) REFERENCES lajur.kontak(perusahaan_id,id),
    FOREIGN KEY (perusahaan_id,akun_beban) REFERENCES lajur.rekening(perusahaan_id,kode),
    FOREIGN KEY (perusahaan_id,akun_utang) REFERENCES lajur.rekening(perusahaan_id,kode),
    FOREIGN KEY (jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id)
);
CREATE INDEX biaya_terutang_daftar ON lajur.biaya_terutang(perusahaan_id,tanggal DESC,id);
CREATE INDEX biaya_terutang_pemasok ON lajur.biaya_terutang(perusahaan_id,kontak_id,jatuh_tempo,id)
    WHERE jurnal_id IS NOT NULL;

CREATE TABLE lajur.pembayaran_biaya_terutang (
    perusahaan_id uuid NOT NULL, biaya_id uuid NOT NULL, id uuid NOT NULL, jurnal_id uuid NOT NULL,
    tanggal date NOT NULL, jumlah bigint NOT NULL CHECK (jumlah BETWEEN 1 AND 100000000000000),
    akun_kas text NOT NULL, dibayar_oleh uuid NOT NULL REFERENCES lajur.pengguna(id),
    PRIMARY KEY (perusahaan_id,id), CHECK (id=jurnal_id),
    FOREIGN KEY (perusahaan_id,biaya_id) REFERENCES lajur.biaya_terutang(perusahaan_id,id),
    FOREIGN KEY (perusahaan_id,akun_kas) REFERENCES lajur.rekening(perusahaan_id,kode),
    FOREIGN KEY (jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id)
);
CREATE INDEX pembayaran_biaya_terutang_tanggal ON lajur.pembayaran_biaya_terutang(perusahaan_id,biaya_id,tanggal);

CREATE TABLE lajur.pembalikan_biaya_terutang (
    perusahaan_id uuid NOT NULL, biaya_id uuid NOT NULL, jurnal_id uuid NOT NULL,
    tanggal date NOT NULL, alasan text NOT NULL CHECK (length(btrim(alasan)) BETWEEN 1 AND 420),
    dibalik_oleh uuid NOT NULL REFERENCES lajur.pengguna(id),
    PRIMARY KEY (perusahaan_id,biaya_id), UNIQUE (perusahaan_id,jurnal_id),
    FOREIGN KEY (perusahaan_id,biaya_id) REFERENCES lajur.biaya_terutang(perusahaan_id,id),
    FOREIGN KEY (jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id)
);
CREATE TABLE lajur.audit_biaya_terutang (
    perusahaan_id uuid NOT NULL, biaya_id uuid NOT NULL, pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
    permintaan_id uuid NOT NULL, tindakan text NOT NULL CHECK (tindakan IN ('buat','ubah','posting','bayar','balik')),
    payload jsonb NOT NULL, hasil_id uuid NOT NULL, revisi integer NOT NULL CHECK (revisi>0),
    waktu timestamptz NOT NULL DEFAULT transaction_timestamp(),
    PRIMARY KEY (perusahaan_id,permintaan_id), UNIQUE (perusahaan_id,biaya_id,revisi),
    FOREIGN KEY (perusahaan_id,biaya_id) REFERENCES lajur.biaya_terutang(perusahaan_id,id)
);

ALTER TABLE lajur.biaya_terutang ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.biaya_terutang FORCE ROW LEVEL SECURITY;
ALTER TABLE lajur.pembayaran_biaya_terutang ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.pembayaran_biaya_terutang FORCE ROW LEVEL SECURITY;
ALTER TABLE lajur.pembalikan_biaya_terutang ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.pembalikan_biaya_terutang FORCE ROW LEVEL SECURITY;
ALTER TABLE lajur.audit_biaya_terutang ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.audit_biaya_terutang FORCE ROW LEVEL SECURITY;
CREATE POLICY biaya_scope ON lajur.biaya_terutang USING (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
    WITH CHECK (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE POLICY bayar_scope ON lajur.pembayaran_biaya_terutang USING (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
    WITH CHECK ((dibayar_oleh,perusahaan_id) IN (SELECT * FROM lajur.konteks()));
CREATE POLICY balik_scope ON lajur.pembalikan_biaya_terutang USING (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
    WITH CHECK ((dibalik_oleh,perusahaan_id) IN (SELECT * FROM lajur.konteks()));
CREATE POLICY audit_biaya_scope ON lajur.audit_biaya_terutang USING (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
    WITH CHECK ((pengguna_id,perusahaan_id) IN (SELECT * FROM lajur.konteks()));
CREATE TRIGGER pembayaran_biaya_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.pembayaran_biaya_terutang
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE TRIGGER pembalikan_biaya_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.pembalikan_biaya_terutang
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE TRIGGER audit_biaya_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.audit_biaya_terutang
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();

CREATE FUNCTION lajur.kunci_biaya_terutang(p_id uuid,p_kunci uuid)
RETURNS TABLE(pengguna_id uuid, perusahaan_id uuid)
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF p_id IS NULL OR p_kunci IS NULL THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas dokumen atau permintaan tidak tersedia';
    END IF;
    PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
    SELECT k.pengguna_id,k.perusahaan_id INTO STRICT pengguna_id,perusahaan_id FROM lajur.konteks() k;
    -- Serialize even the first insert and same-key races across different documents.
    -- These namespaces are separate from the chart/authority lock above.
    PERFORM pg_advisory_xact_lock(7146071,hashtext(perusahaan_id::text || '/' || p_kunci::text));
    PERFORM pg_advisory_xact_lock(7146072,hashtext(perusahaan_id::text || '/' || p_id::text));
    RETURN NEXT;
END $$;

CREATE FUNCTION lajur.hasil_biaya_terutang(p_tenant uuid,p_actor uuid,p_id uuid,p_kunci uuid,p_aksi text,p_payload jsonb)
RETURNS uuid LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE a lajur.audit_biaya_terutang%ROWTYPE;
BEGIN
    SELECT * INTO a FROM lajur.audit_biaya_terutang WHERE perusahaan_id=p_tenant AND permintaan_id=p_kunci;
    IF NOT FOUND THEN RETURN NULL; END IF;
    IF (a.biaya_id,a.pengguna_id,a.tindakan,a.payload) IS DISTINCT FROM (p_id,p_actor,p_aksi,p_payload) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci permintaan sudah digunakan untuk tindakan lain';
    END IF;
    RETURN a.hasil_id;
END $$;

CREATE FUNCTION lajur.akun_biaya_terutang_sesuai(p_tenant uuid,p_kode text,p_jenis text)
RETURNS boolean LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    WITH RECURSIVE kas(kode) AS (
        SELECT kode FROM lajur.rekening WHERE perusahaan_id=p_tenant AND kode='1100' AND kategori='aset'
        UNION
        SELECT r.kode FROM lajur.rekening r JOIN kas ON kas.kode=r.induk_kode
        WHERE r.perusahaan_id=p_tenant AND r.kategori='aset'
    )
    SELECT EXISTS (SELECT FROM lajur.rekening r WHERE r.perusahaan_id=p_tenant AND r.kode=p_kode AND r.aktif
        AND NOT EXISTS (SELECT FROM lajur.rekening anak WHERE anak.perusahaan_id=p_tenant
                        AND anak.induk_kode=r.kode AND anak.aktif)
        AND CASE p_jenis
            WHEN 'beban' THEN r.kategori='beban' AND r.saldo_normal='debit'
            WHEN 'utang' THEN r.kategori='liabilitas' AND r.saldo_normal='kredit'
            WHEN 'kas' THEN r.kategori='aset' AND r.saldo_normal='debit' AND r.kode<>'1100'
                        AND r.kode IN (SELECT kode FROM kas)
            ELSE false END)
$$;

CREATE FUNCTION lajur.jurnal_biaya_terutang(p_tenant uuid,p_actor uuid,p_kunci uuid,p_tanggal date,
    p_keterangan text,p_debit text,p_kredit text,p_jumlah bigint)
RETURNS uuid LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE d uuid:=gen_random_uuid();
BEGIN
    INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES (d,p_tenant,p_actor,p_keterangan,
        jsonb_build_array(jsonb_build_object('akun',p_debit,'debit',p_jumlah,'kredit',0),
                          jsonb_build_object('akun',p_kredit,'debit',0,'kredit',p_jumlah)));
    RETURN lajur.posting_draf(d,1,p_tanggal,p_kunci);
END $$;

CREATE FUNCTION lajur.simpan_biaya_terutang(p_id uuid,p_revisi integer,p_kunci uuid,p_kontak uuid,p_tanggal date,
    p_jatuh_tempo date,p_akun_beban text,p_jumlah bigint,p_keterangan text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE actor uuid; tenant uuid; a text; data jsonb; hasil uuid; nama text; utang text; d lajur.biaya_terutang%ROWTYPE;
BEGIN
    SELECT k.pengguna_id,k.perusahaan_id INTO STRICT actor,tenant FROM lajur.kunci_biaya_terutang(p_id,p_kunci) k;
    a:=CASE WHEN p_revisi=0 THEN 'buat' ELSE 'ubah' END;
    p_keterangan:=btrim(p_keterangan);
    IF p_revisi IS NULL OR p_revisi<0 OR p_kontak IS NULL OR p_tanggal IS NULL OR NOT isfinite(p_tanggal)
       OR p_jatuh_tempo IS NULL OR NOT isfinite(p_jatuh_tempo) OR p_jatuh_tempo<p_tanggal OR p_jumlah IS NULL
       OR p_jumlah NOT BETWEEN 1 AND 100000000000000 OR p_keterangan IS NULL OR length(p_keterangan) NOT BETWEEN 1 AND 420
       OR p_keterangan ~ '[[:cntrl:]]' THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal, nilai atau keterangan biaya tidak valid';
    END IF;
    data:=jsonb_build_array(p_revisi,p_kontak,p_tanggal,p_jatuh_tempo,p_akun_beban,p_jumlah,p_keterangan);
    hasil:=lajur.hasil_biaya_terutang(tenant,actor,p_id,p_kunci,a,data);
    IF hasil IS NOT NULL THEN RETURN hasil; END IF;
    SELECT * INTO d FROM lajur.biaya_terutang WHERE perusahaan_id=tenant AND id=p_id FOR UPDATE;
    IF FOUND AND (d.revisi<>p_revisi OR d.jurnal_id IS NOT NULL) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen telah berubah atau sudah diposting';
    ELSIF NOT FOUND AND p_revisi<>0 THEN
        RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Dokumen tidak tersedia';
    END IF;
    SELECT c.nama,coalesce(nullif(c.detail->>'akun_utang',''),'2100') INTO nama,utang FROM lajur.kontak c
        WHERE c.perusahaan_id=tenant AND c.id=p_kontak AND c.aktif AND 'pemasok'=ANY(c.tipe) FOR SHARE;
    IF NOT FOUND OR NOT lajur.akun_biaya_terutang_sesuai(tenant,utang,'utang')
       OR NOT lajur.akun_biaya_terutang_sesuai(tenant,p_akun_beban,'beban') THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pemasok, akun utang atau akun beban tidak tersedia';
    END IF;
    IF p_revisi=0 THEN
        INSERT INTO lajur.biaya_terutang(perusahaan_id,id,kontak_id,nama_pemasok,akun_beban,akun_utang,
            tanggal,jatuh_tempo,jumlah,keterangan,revisi,dibuat_oleh)
            VALUES(tenant,p_id,p_kontak,nama,p_akun_beban,utang,p_tanggal,p_jatuh_tempo,p_jumlah,p_keterangan,1,actor);
    ELSE
        UPDATE lajur.biaya_terutang SET kontak_id=p_kontak,nama_pemasok=nama,akun_beban=p_akun_beban,akun_utang=utang,
            tanggal=p_tanggal,jatuh_tempo=p_jatuh_tempo,jumlah=p_jumlah,keterangan=p_keterangan,revisi=p_revisi+1
            WHERE perusahaan_id=tenant AND id=p_id;
    END IF;
    INSERT INTO lajur.audit_biaya_terutang(perusahaan_id,biaya_id,pengguna_id,permintaan_id,tindakan,payload,hasil_id,revisi)
        VALUES(tenant,p_id,actor,p_kunci,a,data,p_id,p_revisi+1);
    RETURN p_id;
END $$;

CREATE FUNCTION lajur.posting_biaya_terutang(p_id uuid,p_revisi integer,p_kunci uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE actor uuid; tenant uuid; d lajur.biaya_terutang%ROWTYPE; j uuid; data jsonb:=jsonb_build_array(p_revisi);
BEGIN
    SELECT k.pengguna_id,k.perusahaan_id INTO STRICT actor,tenant FROM lajur.kunci_biaya_terutang(p_id,p_kunci) k;
    j:=lajur.hasil_biaya_terutang(tenant,actor,p_id,p_kunci,'posting',data);
    IF j IS NOT NULL THEN RETURN j; END IF;
    SELECT * INTO STRICT d FROM lajur.biaya_terutang WHERE perusahaan_id=tenant AND id=p_id FOR UPDATE;
    IF d.jurnal_id IS NOT NULL OR d.revisi IS DISTINCT FROM p_revisi THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen telah berubah atau sudah diposting';
    END IF;
    PERFORM FROM lajur.kontak c WHERE c.perusahaan_id=tenant AND c.id=d.kontak_id AND c.aktif
        AND 'pemasok'=ANY(c.tipe) AND c.nama=d.nama_pemasok
        AND coalesce(nullif(c.detail->>'akun_utang',''),'2100')=d.akun_utang
        FOR SHARE;
    IF NOT FOUND OR NOT lajur.akun_biaya_terutang_sesuai(tenant,d.akun_beban,'beban')
       OR NOT lajur.akun_biaya_terutang_sesuai(tenant,d.akun_utang,'utang') THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa kembali pemasok dan akun pada draf';
    END IF;
    j:=lajur.jurnal_biaya_terutang(tenant,actor,p_kunci,d.tanggal,'Biaya terutang · '||d.keterangan,
                                   d.akun_beban,d.akun_utang,d.jumlah);
    UPDATE lajur.biaya_terutang SET revisi=d.revisi+1,jurnal_id=j WHERE perusahaan_id=tenant AND id=p_id;
    INSERT INTO lajur.audit_biaya_terutang(perusahaan_id,biaya_id,pengguna_id,permintaan_id,tindakan,payload,hasil_id,revisi)
        VALUES(tenant,p_id,actor,p_kunci,'posting',data,j,d.revisi+1);
    RETURN j;
END $$;

CREATE FUNCTION lajur.bayar_biaya_terutang(p_id uuid,p_kunci uuid,p_tanggal date,p_akun_kas text,p_jumlah bigint)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE actor uuid; tenant uuid; d lajur.biaya_terutang%ROWTYPE; j uuid; dibayar numeric; data jsonb;
BEGIN
    SELECT k.pengguna_id,k.perusahaan_id INTO STRICT actor,tenant FROM lajur.kunci_biaya_terutang(p_id,p_kunci) k;
    data:=jsonb_build_array(p_tanggal,p_akun_kas,p_jumlah);
    j:=lajur.hasil_biaya_terutang(tenant,actor,p_id,p_kunci,'bayar',data);
    IF j IS NOT NULL THEN RETURN j; END IF;
    SELECT * INTO STRICT d FROM lajur.biaya_terutang WHERE perusahaan_id=tenant AND id=p_id FOR UPDATE;
    IF d.jurnal_id IS NULL OR EXISTS (SELECT FROM lajur.pembalikan_biaya_terutang WHERE perusahaan_id=tenant AND biaya_id=p_id) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen belum diposting atau telah dibalik';
    END IF;
    IF p_tanggal IS NULL OR NOT isfinite(p_tanggal) OR p_tanggal<d.tanggal OR p_jumlah IS NULL
       OR p_jumlah NOT BETWEEN 1 AND 100000000000000 THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau nilai pembayaran tidak valid';
    END IF;
    SELECT coalesce(sum(jumlah),0) INTO dibayar FROM lajur.pembayaran_biaya_terutang WHERE perusahaan_id=tenant AND biaya_id=p_id;
    IF p_jumlah>d.jumlah-dibayar THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran melebihi sisa utang';
    END IF;
    IF NOT lajur.akun_biaya_terutang_sesuai(tenant,p_akun_kas,'kas')
       OR NOT lajur.akun_biaya_terutang_sesuai(tenant,d.akun_utang,'utang') THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun kas atau akun utang asal tidak tersedia';
    END IF;
    j:=lajur.jurnal_biaya_terutang(tenant,actor,p_kunci,p_tanggal,'Pembayaran biaya · '||d.keterangan,
                                   d.akun_utang,p_akun_kas,p_jumlah);
    INSERT INTO lajur.pembayaran_biaya_terutang(perusahaan_id,biaya_id,id,jurnal_id,tanggal,jumlah,akun_kas,dibayar_oleh)
        VALUES(tenant,p_id,j,j,p_tanggal,p_jumlah,p_akun_kas,actor);
    UPDATE lajur.biaya_terutang SET revisi=d.revisi+1 WHERE perusahaan_id=tenant AND id=p_id;
    INSERT INTO lajur.audit_biaya_terutang(perusahaan_id,biaya_id,pengguna_id,permintaan_id,tindakan,payload,hasil_id,revisi)
        VALUES(tenant,p_id,actor,p_kunci,'bayar',data,j,d.revisi+1);
    RETURN j;
END $$;

CREATE FUNCTION lajur.balik_biaya_terutang(p_id uuid,p_kunci uuid,p_tanggal date,p_alasan text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE actor uuid; tenant uuid; d lajur.biaya_terutang%ROWTYPE; j uuid; data jsonb;
BEGIN
    SELECT k.pengguna_id,k.perusahaan_id INTO STRICT actor,tenant FROM lajur.kunci_biaya_terutang(p_id,p_kunci) k;
    p_alasan:=btrim(p_alasan);
    IF p_alasan IS NULL OR length(p_alasan) NOT BETWEEN 1 AND 420 OR p_alasan ~ '[[:cntrl:]]' THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi alasan pembalikan dokumen';
    END IF;
    data:=jsonb_build_array(p_tanggal,p_alasan);
    j:=lajur.hasil_biaya_terutang(tenant,actor,p_id,p_kunci,'balik',data);
    IF j IS NOT NULL THEN RETURN j; END IF;
    SELECT * INTO STRICT d FROM lajur.biaya_terutang WHERE perusahaan_id=tenant AND id=p_id FOR UPDATE;
    IF p_tanggal IS NULL OR NOT isfinite(p_tanggal) OR p_tanggal<d.tanggal THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal pembalikan biaya tidak valid';
    END IF;
    IF d.jurnal_id IS NULL OR EXISTS (SELECT FROM lajur.pembayaran_biaya_terutang WHERE perusahaan_id=tenant AND biaya_id=p_id)
       OR EXISTS (SELECT FROM lajur.pembalikan_biaya_terutang WHERE perusahaan_id=tenant AND biaya_id=p_id) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembalikan hanya untuk dokumen terposting yang belum pernah dibayar atau dibalik';
    END IF;
    -- The amounts and account codes must exactly reverse this document's posting.
    j:=lajur.jurnal_biaya_terutang(tenant,actor,p_kunci,p_tanggal,'Pembalikan biaya · '||p_alasan,
                                   d.akun_utang,d.akun_beban,d.jumlah);
    INSERT INTO lajur.pembalikan_biaya_terutang(perusahaan_id,biaya_id,jurnal_id,tanggal,alasan,dibalik_oleh)
        VALUES(tenant,p_id,j,p_tanggal,p_alasan,actor);
    UPDATE lajur.biaya_terutang SET revisi=d.revisi+1 WHERE perusahaan_id=tenant AND id=p_id;
    INSERT INTO lajur.audit_biaya_terutang(perusahaan_id,biaya_id,pengguna_id,permintaan_id,tindakan,payload,hasil_id,revisi)
        VALUES(tenant,p_id,actor,p_kunci,'balik',data,j,d.revisi+1);
    RETURN j;
END $$;

REVOKE ALL ON lajur.biaya_terutang,lajur.pembayaran_biaya_terutang,lajur.pembalikan_biaya_terutang,lajur.audit_biaya_terutang FROM PUBLIC;
REVOKE ALL ON FUNCTION lajur.kunci_biaya_terutang(uuid,uuid),
    lajur.hasil_biaya_terutang(uuid,uuid,uuid,uuid,text,jsonb),lajur.akun_biaya_terutang_sesuai(uuid,text,text),
    lajur.jurnal_biaya_terutang(uuid,uuid,uuid,date,text,text,text,bigint),
    lajur.simpan_biaya_terutang(uuid,integer,uuid,uuid,date,date,text,bigint,text),lajur.posting_biaya_terutang(uuid,integer,uuid),
    lajur.bayar_biaya_terutang(uuid,uuid,date,text,bigint),lajur.balik_biaya_terutang(uuid,uuid,date,text) FROM PUBLIC;
GRANT SELECT ON lajur.biaya_terutang,lajur.pembayaran_biaya_terutang,lajur.pembalikan_biaya_terutang TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.simpan_biaya_terutang(uuid,integer,uuid,uuid,date,date,text,bigint,text),
    lajur.posting_biaya_terutang(uuid,integer,uuid),lajur.bayar_biaya_terutang(uuid,uuid,date,text,bigint),
    lajur.balik_biaya_terutang(uuid,uuid,date,text) TO lajur_pilot_a,lajur_pilot_b;
