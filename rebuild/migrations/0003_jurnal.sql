-- Journal posting for the synthetic pilot. Apply only as the separate
-- non-login schema owner through a reviewed migration; no web DDL grants.
CREATE TABLE lajur.periode (
    id uuid PRIMARY KEY,
    perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),
    awal date NOT NULL,
    akhir date NOT NULL,
    terbuka boolean NOT NULL DEFAULT true,
    CHECK (awal <= akhir)
);
CREATE TRIGGER kunci_otoritas BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON lajur.periode
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.kunci_perubahan_otoritas();
CREATE TRIGGER kunci_otoritas BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON lajur.rekening
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.kunci_perubahan_otoritas();

CREATE TABLE lajur.jurnal (
    id uuid PRIMARY KEY,
    perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),
    draf_id uuid NOT NULL REFERENCES lajur.draf(id),
    revisi_draf integer NOT NULL,
    permintaan_id uuid NOT NULL,
    tanggal date NOT NULL,
    keterangan text NOT NULL,
    diposting_oleh uuid NOT NULL REFERENCES lajur.pengguna(id),
    diposting_pada timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, perusahaan_id),
    UNIQUE (perusahaan_id, draf_id),
    UNIQUE (perusahaan_id, permintaan_id)
);
CREATE TABLE lajur.baris_jurnal (
    jurnal_id uuid NOT NULL REFERENCES lajur.jurnal(id),
    perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),
    urutan integer NOT NULL,
    akun text NOT NULL,
    debit bigint NOT NULL CHECK (debit >= 0),
    kredit bigint NOT NULL CHECK (kredit >= 0),
    PRIMARY KEY (jurnal_id, urutan),
    FOREIGN KEY (jurnal_id, perusahaan_id) REFERENCES lajur.jurnal(id, perusahaan_id),
    FOREIGN KEY (perusahaan_id, akun) REFERENCES lajur.rekening(perusahaan_id, kode),
    CHECK ((debit > 0) <> (kredit > 0))
);
CREATE TABLE lajur.audit_posting (
    jurnal_id uuid PRIMARY KEY REFERENCES lajur.jurnal(id),
    perusahaan_id uuid NOT NULL,
    pengguna_id uuid NOT NULL,
    pada timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (jurnal_id, perusahaan_id) REFERENCES lajur.jurnal(id, perusahaan_id)
);
REVOKE ALL ON lajur.periode,lajur.jurnal,lajur.baris_jurnal,lajur.audit_posting FROM PUBLIC;
ALTER TABLE lajur.periode ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.periode FORCE ROW LEVEL SECURITY;
ALTER TABLE lajur.jurnal ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.jurnal FORCE ROW LEVEL SECURITY;
ALTER TABLE lajur.baris_jurnal ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.baris_jurnal FORCE ROW LEVEL SECURITY;
ALTER TABLE lajur.audit_posting ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.audit_posting FORCE ROW LEVEL SECURITY;

-- Privileges remain separate from policies. Runtime principals receive SELECT
-- and EXECUTE only; no INSERT/UPDATE/DELETE on any ledger or audit table.
CREATE POLICY periode_scope ON lajur.periode USING
    (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE POLICY jurnal_scope ON lajur.jurnal USING
    (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
    WITH CHECK (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE POLICY baris_scope ON lajur.baris_jurnal USING
    (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
    WITH CHECK (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE POLICY audit_scope ON lajur.audit_posting USING
    (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
    WITH CHECK (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));

CREATE FUNCTION lajur.larang_ubah_buku() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    RAISE EXCEPTION 'Jurnal dan audit tidak dapat diubah';
END $$;
REVOKE ALL ON FUNCTION lajur.larang_ubah_buku() FROM PUBLIC;
CREATE TRIGGER larang_ubah BEFORE UPDATE OR DELETE ON lajur.jurnal
    FOR EACH ROW EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE TRIGGER larang_ubah BEFORE UPDATE OR DELETE ON lajur.baris_jurnal
    FOR EACH ROW EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE TRIGGER larang_ubah BEFORE UPDATE OR DELETE ON lajur.audit_posting
    FOR EACH ROW EXECUTE FUNCTION lajur.larang_ubah_buku();

CREATE FUNCTION lajur.larang_ubah_draf_terposting() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM lajur.jurnal j WHERE j.draf_id=OLD.id
               AND j.perusahaan_id=OLD.perusahaan_id) THEN
        RAISE EXCEPTION 'Draf sudah diposting';
    END IF;
    RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION lajur.larang_ubah_draf_terposting() FROM PUBLIC;
CREATE TRIGGER larang_ubah_draf_terposting BEFORE UPDATE ON lajur.draf
    FOR EACH ROW EXECUTE FUNCTION lajur.larang_ubah_draf_terposting();


-- Account master is tenant-scoped and changed through functions only.
CREATE TABLE lajur.audit_rekening (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    perusahaan_id uuid NOT NULL,
    pengguna_id uuid NOT NULL,
    kode text NOT NULL,
    tindakan text NOT NULL CHECK (tindakan IN ('buat','ubah')),
    pada timestamptz NOT NULL DEFAULT now()
);
REVOKE ALL ON lajur.audit_rekening FROM PUBLIC;
ALTER TABLE lajur.audit_rekening ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.audit_rekening FORCE ROW LEVEL SECURITY;
CREATE POLICY audit_rekening_scope ON lajur.audit_rekening USING
    (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
    WITH CHECK (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE POLICY rekening_tambah ON lajur.rekening FOR INSERT WITH CHECK
    (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE POLICY rekening_ubah ON lajur.rekening FOR UPDATE USING
    (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
    WITH CHECK (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));

CREATE FUNCTION lajur.periksa_induk_rekening(p_kode text,p_kategori text,p_induk text)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE tenant uuid; induk lajur.rekening%ROWTYPE; cyclic boolean; maxdepth integer;
BEGIN
    SELECT perusahaan_id INTO STRICT tenant FROM lajur.konteks();
    IF p_induk IS NULL THEN RETURN; END IF;
    SELECT * INTO induk FROM lajur.rekening WHERE perusahaan_id=tenant AND kode=p_induk;
    IF NOT FOUND OR NOT induk.aktif OR induk.kategori<>p_kategori OR p_induk=p_kode THEN
        RAISE EXCEPTION 'Akun induk tidak tersedia atau kategorinya berbeda';
    END IF;
    IF EXISTS (SELECT 1 FROM lajur.baris_jurnal WHERE perusahaan_id=tenant AND akun=p_induk) THEN
        RAISE EXCEPTION 'Akun yang sudah memiliki jurnal tidak dapat menjadi induk';
    END IF;
    WITH RECURSIVE jalur(kode,induk_kode,tingkat,visited) AS (
        SELECT r.kode,r.induk_kode,1,ARRAY[r.kode] FROM lajur.rekening r
            WHERE r.perusahaan_id=tenant AND r.kode=p_induk
        UNION ALL
        SELECT r.kode,r.induk_kode,j.tingkat+1,j.visited||r.kode
            FROM jalur j JOIN lajur.rekening r ON r.perusahaan_id=tenant AND r.kode=j.induk_kode
            WHERE NOT r.kode=ANY(j.visited) AND j.tingkat<6
    )
    SELECT COALESCE(bool_or(kode=p_kode OR induk_kode=ANY(visited)),false),max(tingkat)
        INTO cyclic,maxdepth FROM jalur;
    IF cyclic OR maxdepth>=5 THEN RAISE EXCEPTION 'Susunan subakun tidak valid'; END IF;
END $$;
REVOKE ALL ON FUNCTION lajur.periksa_induk_rekening(text,text,text) FROM PUBLIC;

CREATE FUNCTION lajur.buat_rekening(p_kode text,p_nama text,p_kategori text,p_normal text,p_induk text)
RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE actor uuid; tenant uuid;
BEGIN
    PERFORM pg_catalog.pg_advisory_xact_lock(714602983771::bigint);
    SELECT pengguna_id,perusahaan_id INTO STRICT actor,tenant FROM lajur.konteks();
    IF p_kode IS NULL OR p_kode !~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$'
       OR p_nama IS NULL OR length(btrim(p_nama)) NOT BETWEEN 1 AND 200
       OR p_nama ~ '[[:cntrl:]]'
       OR p_kategori IS NULL OR p_kategori NOT IN ('aset','liabilitas','ekuitas','pendapatan','beban')
       OR p_normal IS NULL OR p_normal NOT IN ('debit','kredit') THEN
        RAISE EXCEPTION 'Data akun tidak valid';
    END IF;
    PERFORM lajur.periksa_induk_rekening(p_kode,p_kategori,p_induk);
    INSERT INTO lajur.rekening(perusahaan_id,kode,nama,kategori,saldo_normal,induk_kode)
        VALUES (tenant,p_kode,btrim(p_nama),p_kategori,p_normal,p_induk);
    INSERT INTO lajur.audit_rekening(perusahaan_id,pengguna_id,kode,tindakan)
        VALUES (tenant,actor,p_kode,'buat');
    RETURN p_kode;
END $$;
REVOKE ALL ON FUNCTION lajur.buat_rekening(text,text,text,text,text) FROM PUBLIC;

CREATE FUNCTION lajur.ubah_rekening(p_kode text,p_nama text,p_kategori text,p_normal text,p_induk text,p_aktif boolean)
RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE actor uuid; tenant uuid; old_account lajur.rekening%ROWTYPE;
BEGIN
    PERFORM pg_catalog.pg_advisory_xact_lock(714602983771::bigint);
    SELECT pengguna_id,perusahaan_id INTO STRICT actor,tenant FROM lajur.konteks();
    SELECT * INTO old_account FROM lajur.rekening WHERE perusahaan_id=tenant AND kode=p_kode FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Akun tidak tersedia'; END IF;
    IF p_nama IS NULL OR length(btrim(p_nama)) NOT BETWEEN 1 AND 200 OR p_nama ~ '[[:cntrl:]]'
       OR p_kategori IS NULL OR p_kategori NOT IN ('aset','liabilitas','ekuitas','pendapatan','beban')
       OR p_normal IS NULL OR p_normal NOT IN ('debit','kredit')
       OR p_aktif IS NULL THEN RAISE EXCEPTION 'Data akun tidak valid'; END IF;
    IF (p_kategori<>old_account.kategori OR p_normal<>old_account.saldo_normal) AND
       (EXISTS (SELECT 1 FROM lajur.baris_jurnal WHERE perusahaan_id=tenant AND akun=p_kode)
        OR EXISTS (SELECT 1 FROM lajur.rekening WHERE perusahaan_id=tenant AND induk_kode=p_kode)) THEN
        RAISE EXCEPTION 'Kategori akun yang memiliki jurnal atau subakun tidak dapat diubah';
    END IF;
    IF NOT p_aktif AND EXISTS (SELECT 1 FROM lajur.rekening WHERE perusahaan_id=tenant AND induk_kode=p_kode AND aktif) THEN
        RAISE EXCEPTION 'Akun dengan subakun aktif tidak dapat dinonaktifkan';
    END IF;
    PERFORM lajur.periksa_induk_rekening(p_kode,p_kategori,p_induk);
    UPDATE lajur.rekening SET nama=btrim(p_nama),kategori=p_kategori,saldo_normal=p_normal,induk_kode=p_induk,aktif=p_aktif
        WHERE perusahaan_id=tenant AND kode=p_kode;
    INSERT INTO lajur.audit_rekening(perusahaan_id,pengguna_id,kode,tindakan)
        VALUES (tenant,actor,p_kode,'ubah');
    RETURN p_kode;
END $$;
REVOKE ALL ON FUNCTION lajur.ubah_rekening(text,text,text,text,text,boolean) FROM PUBLIC;

CREATE FUNCTION lajur.siapkan_akun_awal()
RETURNS integer LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE item record; total integer := 0; tenant uuid;
BEGIN
    PERFORM pg_catalog.pg_advisory_xact_lock(714602983771::bigint);
    SELECT perusahaan_id INTO STRICT tenant FROM lajur.konteks();
    IF EXISTS (SELECT 1 FROM lajur.rekening WHERE perusahaan_id=tenant) THEN
        RAISE EXCEPTION 'Akun awal hanya dapat dimuat saat daftar akun kosong';
    END IF;
    FOR item IN SELECT * FROM (VALUES
        ('1000','Aset','aset','debit',NULL::text),
        ('1100','Kas dan Bank','aset','debit','1000'),
        ('1110','Kas','aset','debit','1100'),
        ('1120','Kas Kecil','aset','debit','1100'),
        ('1130','Bank','aset','debit','1100'),
        ('1200','Piutang Usaha','aset','debit','1000'),
        ('1300','Persediaan','aset','debit','1000'),
        ('1400','Biaya Dibayar di Muka','aset','debit','1000'),
        ('1500','Aset Tetap','aset','debit','1000'),
        ('1590','Akumulasi Penyusutan','aset','kredit','1000'),
        ('2000','Kewajiban','liabilitas','kredit',NULL::text),
        ('2100','Utang Usaha','liabilitas','kredit','2000'),
        ('2200','Utang Pajak','liabilitas','kredit','2000'),
        ('3000','Ekuitas','ekuitas','kredit',NULL::text),
        ('3100','Modal','ekuitas','kredit','3000'),
        ('3200','Saldo Laba','ekuitas','kredit','3000'),
        ('4000','Pendapatan','pendapatan','kredit',NULL::text),
        ('4100','Pendapatan Usaha','pendapatan','kredit','4000'),
        ('5000','Beban','beban','debit',NULL::text),
        ('5100','Harga Pokok Penjualan','beban','debit','5000'),
        ('5200','Gaji dan Upah','beban','debit','5000'),
        ('5300','Sewa','beban','debit','5000'),
        ('5400','Listrik, Air dan Internet','beban','debit','5000'),
        ('5500','Transportasi','beban','debit','5000'),
        ('5600','Administrasi','beban','debit','5000')
    ) AS a(kode,nama,kategori,normal,induk)
    LOOP
        PERFORM lajur.buat_rekening(item.kode,item.nama,item.kategori,item.normal,item.induk);
        total:=total+1;
    END LOOP;
    RETURN total;
END $$;
REVOKE ALL ON FUNCTION lajur.siapkan_akun_awal() FROM PUBLIC;

CREATE FUNCTION lajur.posting_draf(p_draf uuid, p_revisi integer, p_tanggal date, p_kunci uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
    actor uuid; tenant uuid; d lajur.draf%ROWTYPE; existing lajur.jurnal%ROWTYPE;
    item record; debit_value bigint; kredit_value bigint; debit_total numeric := 0;
    kredit_total numeric := 0; period_count integer; period_open boolean;
BEGIN
    IF p_draf IS NULL OR p_revisi IS NULL OR p_tanggal IS NULL OR p_kunci IS NULL THEN
        RAISE EXCEPTION 'Permintaan posting tidak lengkap';
    END IF;
    PERFORM pg_catalog.pg_advisory_xact_lock_shared(714602983771::bigint);
    SELECT pengguna_id,perusahaan_id INTO STRICT actor,tenant FROM lajur.konteks();
    SELECT * INTO d FROM lajur.draf WHERE id=p_draf AND perusahaan_id=tenant FOR UPDATE;
    IF NOT FOUND OR d.diarsipkan_pada IS NOT NULL THEN
        RAISE EXCEPTION 'Draf tidak tersedia';
    END IF;
    SELECT * INTO existing FROM lajur.jurnal WHERE perusahaan_id=tenant AND permintaan_id=p_kunci;
    IF FOUND THEN
        IF existing.draf_id=p_draf AND existing.revisi_draf=p_revisi AND existing.tanggal=p_tanggal THEN
            RETURN existing.id;
        END IF;
        RAISE EXCEPTION 'Kunci permintaan sudah digunakan';
    END IF;
    IF d.revisi <> p_revisi THEN RAISE EXCEPTION 'Revisi draf berubah'; END IF;
    IF EXISTS (SELECT 1 FROM lajur.jurnal WHERE perusahaan_id=tenant AND draf_id=p_draf) THEN
        RAISE EXCEPTION 'Draf sudah diposting dengan kunci lain';
    END IF;
    SELECT count(*),bool_and(terbuka) INTO period_count,period_open FROM lajur.periode
        WHERE perusahaan_id=tenant AND p_tanggal BETWEEN awal AND akhir;
    IF period_count <> 1 OR period_open IS DISTINCT FROM true THEN
        RAISE EXCEPTION 'Periode tidak tersedia';
    END IF;
    IF jsonb_typeof(d.baris) <> 'array' OR jsonb_array_length(d.baris) NOT BETWEEN 2 AND 50 THEN
        RAISE EXCEPTION 'Baris jurnal tidak valid';
    END IF;
    FOR item IN SELECT value,ordinality FROM jsonb_array_elements(d.baris) WITH ORDINALITY AS x(value,ordinality)
    LOOP
        IF jsonb_typeof(item.value) <> 'object'
           OR (SELECT count(*) FROM jsonb_object_keys(item.value)) <> 3
           OR NOT (item.value ?& ARRAY['akun','debit','kredit'])
           OR jsonb_typeof(item.value->'akun') <> 'string'
           OR jsonb_typeof(item.value->'debit') <> 'number'
           OR jsonb_typeof(item.value->'kredit') <> 'number'
           OR (item.value->>'debit') !~ '^[0-9]{1,15}$'
           OR (item.value->>'kredit') !~ '^[0-9]{1,15}$' THEN
            RAISE EXCEPTION 'Baris jurnal tidak valid';
        END IF;
        debit_value := (item.value->>'debit')::bigint;
        kredit_value := (item.value->>'kredit')::bigint;
        IF debit_value > 100000000000000 OR kredit_value > 100000000000000
           OR (debit_value > 0) = (kredit_value > 0)
           OR NOT EXISTS (SELECT 1 FROM lajur.rekening WHERE perusahaan_id=tenant
                          AND kode=item.value->>'akun' AND aktif
                          AND NOT EXISTS (SELECT 1 FROM lajur.rekening child WHERE child.perusahaan_id=tenant
                                          AND child.induk_kode=lajur.rekening.kode AND child.aktif)) THEN
            RAISE EXCEPTION 'Akun atau nilai jurnal tidak valid';
        END IF;
        debit_total := debit_total + debit_value;
        kredit_total := kredit_total + kredit_value;
    END LOOP;
    IF debit_total < 1 OR debit_total > 100000000000000 OR debit_total <> kredit_total THEN
        RAISE EXCEPTION 'Jurnal tidak seimbang';
    END IF;
    INSERT INTO lajur.jurnal(id,perusahaan_id,draf_id,revisi_draf,permintaan_id,tanggal,keterangan,diposting_oleh)
        VALUES (d.id,tenant,d.id,d.revisi,p_kunci,p_tanggal,d.keterangan,actor);
    INSERT INTO lajur.baris_jurnal(jurnal_id,perusahaan_id,urutan,akun,debit,kredit)
        SELECT d.id,tenant,ordinality::integer,value->>'akun',
               (value->>'debit')::bigint,(value->>'kredit')::bigint
        FROM jsonb_array_elements(d.baris) WITH ORDINALITY AS x(value,ordinality);
    INSERT INTO lajur.audit_posting(jurnal_id,perusahaan_id,pengguna_id) VALUES(d.id,tenant,actor);
    RETURN d.id;
END $$;
REVOKE ALL ON FUNCTION lajur.posting_draf(uuid,integer,date,uuid) FROM PUBLIC;
