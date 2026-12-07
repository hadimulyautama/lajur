-- Migration for a dedicated empty pilot database. The installer executes this
-- as a non-login owner; web principals never receive ownership or DDL rights.
CREATE SCHEMA lajur;
REVOKE ALL ON SCHEMA lajur FROM PUBLIC;

CREATE TABLE lajur.perusahaan (
    id uuid PRIMARY KEY,
    nama text NOT NULL CHECK (length(nama) BETWEEN 1 AND 200),
    aktif boolean NOT NULL DEFAULT true
);
CREATE TABLE lajur.pengguna (
    id uuid PRIMARY KEY,
    email text NOT NULL UNIQUE,
    sandi_hash text NOT NULL,
    aktif boolean NOT NULL DEFAULT true
);
CREATE TABLE lajur.keanggotaan (
    pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
    perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),
    peran text NOT NULL CHECK (peran IN ('admin','viewer')),
    aktif boolean NOT NULL DEFAULT true,
    PRIMARY KEY (pengguna_id, perusahaan_id)
);

-- A DB login is bound to a user/company by a provisioning authority. An HTTP
-- parameter or user-settable GUC cannot choose another company or actor.
CREATE TABLE lajur.prinsipal (
    role_name name PRIMARY KEY,
    role_oid oid NOT NULL UNIQUE,
    pengguna_id uuid NOT NULL,
    perusahaan_id uuid NOT NULL,
    FOREIGN KEY (pengguna_id, perusahaan_id)
        REFERENCES lajur.keanggotaan(pengguna_id, perusahaan_id)
);
REVOKE ALL ON lajur.prinsipal FROM PUBLIC;
CREATE FUNCTION lajur.konteks()
RETURNS TABLE(pengguna_id uuid, perusahaan_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog AS $$
    SELECT p.pengguna_id, p.perusahaan_id
    FROM lajur.prinsipal p
    JOIN pg_catalog.pg_roles r ON r.oid=p.role_oid AND r.rolname=p.role_name
    JOIN lajur.keanggotaan m ON m.pengguna_id=p.pengguna_id AND m.perusahaan_id=p.perusahaan_id
    JOIN lajur.pengguna u ON u.id=m.pengguna_id
    JOIN lajur.perusahaan c ON c.id=m.perusahaan_id
    WHERE p.role_name=session_user AND m.aktif AND u.aktif AND c.aktif AND m.peran='admin'
$$;
REVOKE ALL ON FUNCTION lajur.konteks() FROM PUBLIC;

-- Revocation and draft writes use the same transaction lock. After acquiring
-- it the volatile trigger re-reads membership before accepting a mutation.
CREATE FUNCTION lajur.kunci_perubahan_otoritas() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
BEGIN
    PERFORM pg_catalog.pg_advisory_xact_lock(714602983771::bigint);
    RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.kunci_perubahan_otoritas() FROM PUBLIC;
CREATE TRIGGER kunci_otoritas BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON lajur.pengguna
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.kunci_perubahan_otoritas();
CREATE TRIGGER kunci_otoritas BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON lajur.perusahaan
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.kunci_perubahan_otoritas();
CREATE TRIGGER kunci_otoritas BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON lajur.keanggotaan
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.kunci_perubahan_otoritas();
CREATE TRIGGER kunci_otoritas BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON lajur.prinsipal
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.kunci_perubahan_otoritas();

CREATE TABLE lajur.draf (
    id uuid PRIMARY KEY,
    perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),
    dibuat_oleh uuid NOT NULL REFERENCES lajur.pengguna(id),
    keterangan text NOT NULL CHECK (length(keterangan) <= 500),
    baris jsonb NOT NULL CHECK (jsonb_typeof(baris)='array'),
    revisi integer NOT NULL DEFAULT 1 CHECK (revisi > 0),
    diarsipkan_pada timestamptz,
    diperbarui_pada timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE lajur.draf ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.draf FORCE ROW LEVEL SECURITY;
CREATE POLICY draf_baca ON lajur.draf FOR SELECT
    USING (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE POLICY draf_tambah ON lajur.draf FOR INSERT
    WITH CHECK (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
                AND dibuat_oleh=(SELECT pengguna_id FROM lajur.konteks()));
CREATE POLICY draf_ubah ON lajur.draf FOR UPDATE
    USING (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
    WITH CHECK (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));

CREATE TABLE lajur.audit_draf (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    perusahaan_id uuid NOT NULL,
    pengguna_id uuid NOT NULL,
    draf_id uuid NOT NULL,
    tindakan text NOT NULL CHECK (tindakan IN ('buat','ubah','arsip','pulihkan')),
    revisi integer NOT NULL,
    pada timestamptz NOT NULL DEFAULT now()
);
REVOKE ALL ON lajur.audit_draf FROM PUBLIC;
CREATE FUNCTION lajur.jaga_draf() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
DECLARE actor uuid; company uuid;
BEGIN
    PERFORM pg_catalog.pg_advisory_xact_lock_shared(714602983771::bigint);
    SELECT pengguna_id, perusahaan_id INTO STRICT actor, company FROM lajur.konteks();
    IF NEW.perusahaan_id IS DISTINCT FROM company THEN RAISE EXCEPTION 'otoritas draf tidak tersedia'; END IF;
    IF TG_OP='INSERT' THEN
        IF NEW.dibuat_oleh IS DISTINCT FROM actor OR NEW.revisi<>1 OR NEW.diarsipkan_pada IS NOT NULL
        THEN RAISE EXCEPTION 'draf tidak valid'; END IF;
    ELSE
        IF NEW.id IS DISTINCT FROM OLD.id OR NEW.perusahaan_id IS DISTINCT FROM OLD.perusahaan_id
           OR NEW.dibuat_oleh IS DISTINCT FROM OLD.dibuat_oleh OR NEW.revisi IS DISTINCT FROM OLD.revisi
        THEN RAISE EXCEPTION 'identitas draf tidak dapat diubah'; END IF;
        NEW.revisi:=OLD.revisi+1;
        NEW.diperbarui_pada:=now();
    END IF;
    RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_draf() FROM PUBLIC;
CREATE TRIGGER jaga_draf BEFORE INSERT OR UPDATE ON lajur.draf
    FOR EACH ROW EXECUTE FUNCTION lajur.jaga_draf();
CREATE FUNCTION lajur.catat_draf() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
DECLARE actor uuid; action text;
BEGIN
    SELECT pengguna_id INTO STRICT actor FROM lajur.konteks();
    IF TG_OP='INSERT' THEN action:='buat';
    ELSIF OLD.diarsipkan_pada IS NULL AND NEW.diarsipkan_pada IS NOT NULL THEN action:='arsip';
    ELSIF OLD.diarsipkan_pada IS NOT NULL AND NEW.diarsipkan_pada IS NULL THEN action:='pulihkan';
    ELSE action:='ubah'; END IF;
    INSERT INTO lajur.audit_draf(perusahaan_id,pengguna_id,draf_id,tindakan,revisi)
    VALUES(NEW.perusahaan_id,actor,NEW.id,action,NEW.revisi);
    RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION lajur.catat_draf() FROM PUBLIC;
CREATE TRIGGER catat_draf AFTER INSERT OR UPDATE ON lajur.draf
    FOR EACH ROW EXECUTE FUNCTION lajur.catat_draf();
