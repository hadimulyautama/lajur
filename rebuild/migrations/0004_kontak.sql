CREATE TABLE lajur.grup_kontak (
    perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id), id uuid NOT NULL,
    nama text NOT NULL CHECK (length(btrim(nama)) BETWEEN 1 AND 100),
    dibuat_oleh uuid NOT NULL REFERENCES lajur.pengguna(id), dibuat_pada timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (perusahaan_id,id)
);
CREATE UNIQUE INDEX nama_grup_kontak ON lajur.grup_kontak(perusahaan_id,lower(nama));
ALTER TABLE lajur.grup_kontak ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.grup_kontak FORCE ROW LEVEL SECURITY;
CREATE POLICY grup_scope ON lajur.grup_kontak USING
    (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
    WITH CHECK (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TABLE lajur.kontak (
    perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),
    id uuid NOT NULL,
    revisi integer NOT NULL CHECK (revisi > 0),
    tipe text[] NOT NULL CHECK (cardinality(tipe) BETWEEN 1 AND 4 AND array_position(tipe,NULL) IS NULL AND tipe <@ ARRAY['pelanggan','pemasok','pegawai','lainnya']),
    nama text NOT NULL CHECK (length(btrim(nama)) BETWEEN 1 AND 160),
    organisasi text NOT NULL CHECK (length(organisasi) <= 160),
    email text NOT NULL CHECK (length(email) <= 254),
    telepon text NOT NULL CHECK (length(telepon) <= 50),
    alamat text NOT NULL CHECK (length(alamat) <= 500),
    detail jsonb NOT NULL CHECK (jsonb_typeof(detail)='object' AND octet_length(detail::text)<=65536),
    grup_id uuid,
    FOREIGN KEY (perusahaan_id,grup_id) REFERENCES lajur.grup_kontak(perusahaan_id,id),
    aktif boolean NOT NULL,
    PRIMARY KEY (perusahaan_id,id)
);
CREATE INDEX kontak_daftar ON lajur.kontak (perusahaan_id,aktif,lower(nama),id);
CREATE TABLE lajur.audit_kontak (
    perusahaan_id uuid NOT NULL,
    kontak_id uuid NOT NULL,
    revisi integer NOT NULL,
    pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
    tindakan text NOT NULL CHECK (tindakan IN ('tambah','ubah','arsip','aktifkan')),
    waktu timestamptz NOT NULL DEFAULT transaction_timestamp(),
    PRIMARY KEY (perusahaan_id,kontak_id,revisi),
    FOREIGN KEY (perusahaan_id,kontak_id) REFERENCES lajur.kontak(perusahaan_id,id)
);
ALTER TABLE lajur.kontak ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.kontak FORCE ROW LEVEL SECURITY;
CREATE POLICY anggota_kontak ON lajur.kontak USING
    (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
    WITH CHECK (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
ALTER TABLE lajur.audit_kontak ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.audit_kontak FORCE ROW LEVEL SECURITY;
CREATE POLICY catat_kontak ON lajur.audit_kontak FOR INSERT WITH CHECK
    ((pengguna_id,perusahaan_id) IN (SELECT * FROM lajur.konteks()));

CREATE FUNCTION lajur.simpan_kontak(p_id uuid,p_revisi integer,p_tipe text[],p_nama text,
    p_organisasi text,p_email text,p_telepon text,p_alamat text,p_detail jsonb,p_grup text,p_aktif boolean)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
    actor uuid;
    tenant uuid;
    lama lajur.kontak%ROWTYPE;
    aksi text;
    grup uuid;
BEGIN
    PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
    SELECT pengguna_id,perusahaan_id INTO STRICT actor,tenant FROM lajur.konteks();
    IF p_revisi IS NULL OR p_revisi<0 OR p_id IS NULL OR p_aktif IS NULL THEN
        RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='Data kontak tidak valid';
    END IF;
    IF p_grup<>'' THEN
        INSERT INTO lajur.grup_kontak(perusahaan_id,id,nama,dibuat_oleh)
            VALUES (tenant,gen_random_uuid(),p_grup,actor) ON CONFLICT DO NOTHING;
        SELECT id INTO STRICT grup FROM lajur.grup_kontak WHERE perusahaan_id=tenant AND lower(nama)=lower(p_grup);
    END IF;
    IF EXISTS (SELECT 1 FROM (VALUES('akun_utang','liabilitas'),('akun_piutang','aset')) AS v(k,kat)
       WHERE coalesce(p_detail->>k,'')<>'' AND NOT EXISTS
       (SELECT 1 FROM lajur.rekening r WHERE r.perusahaan_id=tenant AND r.kode=p_detail->>k
         AND r.kategori=kat AND r.aktif)) THEN
        RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='Pemetaan akun tidak tersedia';
    END IF;
    IF p_revisi=0 THEN
        IF NOT p_aktif THEN RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='Kontak baru harus aktif'; END IF;
        INSERT INTO lajur.kontak VALUES(tenant,p_id,1,p_tipe,p_nama,p_organisasi,p_email,p_telepon,p_alamat,p_detail,grup,true)
            ON CONFLICT (perusahaan_id,id) DO NOTHING;
        IF FOUND THEN aksi := 'tambah'; END IF;
    END IF;
    IF aksi IS NULL THEN
        SELECT * INTO lama FROM lajur.kontak WHERE perusahaan_id=tenant AND id=p_id FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0002', MESSAGE='Kontak tidak tersedia'; END IF;
        IF lama.revisi=p_revisi+1 AND
           (lama.tipe,lama.nama,lama.organisasi,lama.email,lama.telepon,lama.alamat,lama.detail,lama.grup_id,lama.aktif)
           IS NOT DISTINCT FROM (p_tipe,p_nama,p_organisasi,p_email,p_telepon,p_alamat,p_detail,grup,p_aktif) THEN
            RETURN;
        END IF;
        IF lama.revisi<>p_revisi THEN
            RAISE EXCEPTION USING ERRCODE='P0003', MESSAGE='Versi kontak telah berubah';
        END IF;
        aksi := CASE WHEN lama.aktif AND NOT p_aktif THEN 'arsip'
                     WHEN NOT lama.aktif AND p_aktif THEN 'aktifkan' ELSE 'ubah' END;
        UPDATE lajur.kontak SET revisi=revisi+1,tipe=p_tipe,nama=p_nama,organisasi=p_organisasi,
            email=p_email,telepon=p_telepon,alamat=p_alamat,detail=p_detail,grup_id=grup,aktif=p_aktif WHERE perusahaan_id=tenant AND id=p_id;
    END IF;
    INSERT INTO lajur.audit_kontak(perusahaan_id,kontak_id,revisi,pengguna_id,tindakan)
        VALUES(tenant,p_id,p_revisi+1,actor,aksi);
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_kontak(uuid,integer,text[],text,text,text,text,text,jsonb,text,boolean) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.simpan_kontak(uuid,integer,text[],text,text,text,text,text,jsonb,text,boolean) TO lajur_pilot_a,lajur_pilot_b;
GRANT SELECT ON lajur.kontak,lajur.grup_kontak TO lajur_pilot_a,lajur_pilot_b;
CREATE UNIQUE INDEX nomor_kontak ON lajur.kontak(perusahaan_id,lower(detail->>'nomor'))
    WHERE coalesce(detail->>'nomor','')<>'';

CREATE TABLE lajur.audit_grup_kontak (
    perusahaan_id uuid NOT NULL, grup_id uuid NOT NULL, pengguna_id uuid NOT NULL,
    waktu timestamptz NOT NULL DEFAULT clock_timestamp(), tindakan text NOT NULL,
    nama_lama text, nama_baru text
);
ALTER TABLE lajur.audit_grup_kontak ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.audit_grup_kontak FORCE ROW LEVEL SECURITY;
CREATE POLICY catat_grup ON lajur.audit_grup_kontak FOR INSERT WITH CHECK
    ((pengguna_id,perusahaan_id) IN (SELECT * FROM lajur.konteks()));
CREATE FUNCTION lajur.catat_grup_kontak() RETURNS trigger LANGUAGE plpgsql
    SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    INSERT INTO lajur.audit_grup_kontak(perusahaan_id,grup_id,pengguna_id,tindakan,nama_lama,nama_baru)
    SELECT perusahaan_id,coalesce(NEW.id,OLD.id),pengguna_id,TG_OP,OLD.nama,NEW.nama FROM lajur.konteks();
    RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.catat_grup_kontak() FROM PUBLIC;
CREATE TRIGGER audit_grup AFTER INSERT OR UPDATE OR DELETE ON lajur.grup_kontak
    FOR EACH ROW EXECUTE FUNCTION lajur.catat_grup_kontak();

CREATE FUNCTION lajur.kelola_grup_kontak(p_id uuid,p_aksi text,p_lama text,p_baru text)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE actor uuid; tenant uuid; nama_sekarang text;
BEGIN
    PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
    SELECT pengguna_id,perusahaan_id INTO STRICT actor,tenant FROM lajur.konteks();
    IF p_aksi='tambah' THEN
        INSERT INTO lajur.grup_kontak(perusahaan_id,id,nama,dibuat_oleh) VALUES(tenant,p_id,btrim(p_baru),actor)
            ON CONFLICT(perusahaan_id,id) DO NOTHING;
        IF FOUND THEN RETURN; END IF;
    END IF;
    SELECT nama INTO STRICT nama_sekarang FROM lajur.grup_kontak WHERE perusahaan_id=tenant AND id=p_id FOR UPDATE;
    IF p_aksi IN ('tambah','ubah') AND nama_sekarang=btrim(p_baru) THEN RETURN; END IF;
    IF nama_sekarang IS DISTINCT FROM p_lama THEN
        RAISE EXCEPTION USING ERRCODE='P0003', MESSAGE='Grup telah berubah';
    END IF;
    IF p_aksi='ubah' THEN
        UPDATE lajur.grup_kontak SET nama=btrim(p_baru) WHERE perusahaan_id=tenant AND id=p_id;
    ELSIF p_aksi='hapus' THEN
        DELETE FROM lajur.grup_kontak WHERE perusahaan_id=tenant AND id=p_id;
    ELSE RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='Aksi grup tidak valid';
    END IF;
END $$;
REVOKE ALL ON FUNCTION lajur.kelola_grup_kontak(uuid,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.kelola_grup_kontak(uuid,text,text,text) TO lajur_pilot_a,lajur_pilot_b;
