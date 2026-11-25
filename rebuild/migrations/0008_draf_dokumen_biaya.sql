-- Kandidat draf multibaris. Tidak membuat jurnal dan belum memiliki installer Beta.
CREATE TABLE lajur.nomor_dokumen_biaya (
    perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),
    tahun smallint NOT NULL CHECK (tahun BETWEEN 1 AND 9999),
    terakhir bigint NOT NULL CHECK (terakhir > 0),
    PRIMARY KEY (perusahaan_id,tahun)
);
CREATE TABLE lajur.draf_dokumen_biaya (
    perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),
    id uuid NOT NULL, nomor text NOT NULL, tanggal date NOT NULL,
    referensi text NOT NULL, item jsonb NOT NULL,
    revisi integer NOT NULL CHECK (revisi > 0),
    dibuat_oleh uuid NOT NULL REFERENCES lajur.pengguna(id),
    diubah_pada timestamptz NOT NULL DEFAULT transaction_timestamp(),
    PRIMARY KEY (perusahaan_id,id), UNIQUE (perusahaan_id,nomor),
    CHECK (CHAR_LENGTH(nomor) BETWEEN 1 AND 64 AND nomor=upper(nomor COLLATE "C")
        AND nomor ~ '^[A-Z0-9][A-Z0-9/._-]{0,63}$'),
    CHECK (tanggal BETWEEN '0001-01-01'::date AND '9999-12-31'::date),
    CHECK (CHAR_LENGTH(referensi) <= 160 AND referensi !~ '[[:cntrl:]]'),
    CHECK (CASE WHEN jsonb_typeof(item)='array' THEN jsonb_array_length(item) BETWEEN 1 AND 40 ELSE false END),
    CHECK (octet_length(item::text) <= 131072)
);
CREATE INDEX draf_dokumen_biaya_daftar ON lajur.draf_dokumen_biaya(perusahaan_id,tanggal DESC,id);
CREATE TABLE lajur.audit_draf_dokumen_biaya (
    perusahaan_id uuid NOT NULL, id uuid NOT NULL, revisi integer NOT NULL CHECK (revisi>0),
    pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id), permintaan_id uuid NOT NULL,
    payload jsonb NOT NULL, waktu timestamptz NOT NULL DEFAULT transaction_timestamp(),
    PRIMARY KEY (perusahaan_id,permintaan_id), UNIQUE (perusahaan_id,id,revisi),
    FOREIGN KEY (perusahaan_id,id) REFERENCES lajur.draf_dokumen_biaya(perusahaan_id,id)
);
ALTER TABLE lajur.nomor_dokumen_biaya ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.nomor_dokumen_biaya FORCE ROW LEVEL SECURITY;
ALTER TABLE lajur.draf_dokumen_biaya ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.draf_dokumen_biaya FORCE ROW LEVEL SECURITY;
ALTER TABLE lajur.audit_draf_dokumen_biaya ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.audit_draf_dokumen_biaya FORCE ROW LEVEL SECURITY;
CREATE POLICY nomor_dokumen_biaya_scope ON lajur.nomor_dokumen_biaya
    USING (perusahaan_id=(SELECT k.perusahaan_id FROM lajur.konteks() k));
CREATE POLICY draf_dokumen_biaya_scope ON lajur.draf_dokumen_biaya
    USING (perusahaan_id=(SELECT k.perusahaan_id FROM lajur.konteks() k));
CREATE POLICY audit_draf_dokumen_biaya_scope ON lajur.audit_draf_dokumen_biaya
    USING (perusahaan_id=(SELECT k.perusahaan_id FROM lajur.konteks() k))
    WITH CHECK ((pengguna_id,perusahaan_id) IN (SELECT * FROM lajur.konteks()));
CREATE TRIGGER audit_draf_dokumen_biaya_tetap
    BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.audit_draf_dokumen_biaya
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();

CREATE FUNCTION lajur.simpan_draf_dokumen_biaya(p_id uuid, p_revisi integer, p_kunci uuid,
    p_nomor text,p_tanggal date,p_referensi text,p_item jsonb)
RETURNS integer LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE actor uuid; tenant uuid; tahun_dok smallint; nomor_dok text; nomor_urut bigint;
    isi jsonb; baris jsonb; calon uuid;
    d lajur.draf_dokumen_biaya%ROWTYPE; a lajur.audit_draf_dokumen_biaya%ROWTYPE;
BEGIN
    SELECT k.pengguna_id,k.perusahaan_id INTO STRICT actor,tenant
    FROM lajur.kunci_biaya_terutang(p_id,p_kunci) k;
    p_nomor:=upper(btrim(p_nomor) COLLATE "C");
    p_referensi:=btrim(p_referensi);
    IF p_revisi IS NULL OR p_revisi NOT BETWEEN 0 AND 2147483646
       OR p_nomor IS NULL OR (p_nomor<>'' AND p_nomor !~ '^[A-Z0-9][A-Z0-9/._-]{0,63}$')
       OR p_tanggal IS NULL OR p_tanggal NOT BETWEEN '0001-01-01'::date AND '9999-12-31'::date
       OR p_referensi IS NULL OR char_length(p_referensi)>160 OR p_referensi~'[[:cntrl:]]'
       OR jsonb_typeof(p_item) IS DISTINCT FROM 'array'
       OR octet_length(p_item::text)>131072 THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau isi draf biaya tidak valid';
    END IF;
    IF jsonb_array_length(p_item) NOT BETWEEN 1 AND 40 THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi 1 sampai 40 item biaya';
    END IF;
    isi:=jsonb_build_array(p_revisi,p_nomor,p_tanggal,p_referensi,p_item);
    SELECT * INTO a FROM lajur.audit_draf_dokumen_biaya WHERE perusahaan_id=tenant AND permintaan_id=p_kunci;
    IF FOUND THEN
        IF (a.id,a.pengguna_id,a.payload) IS DISTINCT FROM (p_id,actor,isi) THEN
            RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci permintaan sudah digunakan untuk tindakan lain';
        END IF;
        RETURN a.revisi;
    END IF;
    FOR baris IN SELECT value FROM jsonb_array_elements(p_item)
    LOOP
        IF jsonb_typeof(baris) IS DISTINCT FROM 'object' THEN
            RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Format item biaya tidak valid';
        END IF;
        IF (SELECT count(*) FROM jsonb_object_keys(baris))<>(10+CASE WHEN baris?'kredit_ppn' THEN 1 ELSE 0 END)
           OR NOT baris ?& ARRAY[
            'penerima','uraian','akun_beban','mode_bayar','akun_kas','jatuh_tempo','jumlah','tag','mode_pajak','versi_pajak']
           OR EXISTS (SELECT FROM jsonb_each(baris) e WHERE e.key<>'tag'
                      AND (jsonb_typeof(e.value)<>'string' OR char_length(e.value#>>'{}')>420 OR (e.value#>>'{}')~'[[:cntrl:]]'))
           OR jsonb_typeof(baris->'tag') IS DISTINCT FROM 'array' THEN
            RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom item biaya tidak valid';
        END IF;
        IF jsonb_array_length(baris->'tag')>8 OR EXISTS (
            SELECT FROM jsonb_array_elements(baris->'tag') tag
            WHERE jsonb_typeof(tag)<>'string' OR char_length(tag#>>'{}') NOT BETWEEN 1 AND 40 OR (tag#>>'{}')~'[[:cntrl:]]')
        THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tag item tidak valid'; END IF;
        IF baris->>'penerima'<>'' THEN
            calon:=(baris->>'penerima')::uuid;
            IF NOT EXISTS (SELECT FROM lajur.kontak x WHERE (x.perusahaan_id,x.id)=(tenant,calon)) THEN
                RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Penerima tidak tersedia pada perusahaan aktif';
            END IF;
        END IF;
    END LOOP;
    IF p_revisi=0 THEN
        IF EXISTS (SELECT FROM lajur.draf_dokumen_biaya WHERE perusahaan_id=tenant AND id=p_id) THEN
            RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Draf sudah tersedia';
        END IF;
        nomor_dok:=p_nomor;
        IF nomor_dok LIKE 'BY-%' THEN
            RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Awalan BY- digunakan untuk nomor otomatis';
        END IF;
        IF nomor_dok='' THEN
            tahun_dok:=extract(year FROM p_tanggal)::smallint;
            INSERT INTO lajur.nomor_dokumen_biaya AS n(perusahaan_id,tahun,terakhir) VALUES(tenant,tahun_dok,1)
                ON CONFLICT (perusahaan_id,tahun) DO UPDATE SET terakhir=n.terakhir+1 RETURNING terakhir INTO nomor_urut;
            nomor_dok:='BY-'||lpad(tahun_dok::text,4,'0')||'-'||nomor_urut::text;
        END IF;
        INSERT INTO lajur.draf_dokumen_biaya(perusahaan_id,id,nomor,tanggal,referensi,item,revisi,dibuat_oleh)
            VALUES(tenant,p_id,nomor_dok,p_tanggal,p_referensi,p_item,1,actor);
    ELSE
        SELECT * INTO d FROM lajur.draf_dokumen_biaya WHERE perusahaan_id=tenant AND id=p_id FOR UPDATE;
        IF NOT FOUND OR d.revisi<>p_revisi OR (p_nomor<>'' AND p_nomor<>d.nomor) THEN
            RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Draf, nomor, atau revisi tidak cocok';
        END IF;
        IF extract(year FROM d.tanggal)<>extract(year FROM p_tanggal) AND d.nomor LIKE 'BY-%'
        THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tahun nomor otomatis tidak dapat diubah'; END IF;
        UPDATE lajur.draf_dokumen_biaya SET tanggal=p_tanggal,referensi=p_referensi,item=p_item,
            revisi=p_revisi+1,diubah_pada=transaction_timestamp() WHERE perusahaan_id=tenant AND id=p_id;
    END IF;
    INSERT INTO lajur.audit_draf_dokumen_biaya(perusahaan_id,id,revisi,pengguna_id,permintaan_id,payload)
        VALUES(tenant,p_id,p_revisi+1,actor,p_kunci,isi);
    RETURN p_revisi+1;
END $$;

REVOKE ALL ON lajur.nomor_dokumen_biaya,lajur.draf_dokumen_biaya,lajur.audit_draf_dokumen_biaya FROM PUBLIC;
REVOKE ALL ON FUNCTION lajur.simpan_draf_dokumen_biaya(uuid,integer,uuid,text,date,text,jsonb) FROM PUBLIC;
GRANT SELECT ON lajur.draf_dokumen_biaya TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.simpan_draf_dokumen_biaya(uuid,integer,uuid,text,date,text,jsonb)
    TO lajur_pilot_a,lajur_pilot_b;
