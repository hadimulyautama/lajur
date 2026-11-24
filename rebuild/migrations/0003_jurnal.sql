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
                          AND kode=item.value->>'akun' AND aktif) THEN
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
