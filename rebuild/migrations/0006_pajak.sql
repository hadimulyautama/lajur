-- Master PPN only. No enrolled tax status, rates, transactions or accounts are seeded.
CREATE TABLE lajur.pajak (
    perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),
    id uuid NOT NULL,
    kode text NOT NULL CHECK (kode ~ '^[A-Z0-9][A-Z0-9._-]{0,39}$'),
    nama text NOT NULL CHECK (nama=btrim(nama) AND length(nama) BETWEEN 1 AND 100 AND nama !~ '[[:cntrl:]]'),
    arah text NOT NULL CHECK (arah IN ('jual','beli')),
    aktif boolean NOT NULL DEFAULT true,
    revisi integer NOT NULL CHECK (revisi > 0),
    nomor bigint GENERATED ALWAYS AS IDENTITY,
    PRIMARY KEY (perusahaan_id,id),
    UNIQUE (perusahaan_id,kode,arah),
    UNIQUE (nomor), UNIQUE (perusahaan_id,id,nomor)
);
CREATE INDEX pajak_daftar ON lajur.pajak(perusahaan_id,aktif,kode,arah);

CREATE TABLE lajur.versi_pajak (
    perusahaan_id uuid NOT NULL, pajak_id uuid NOT NULL, id uuid NOT NULL,
    nomor bigint NOT NULL, revisi integer NOT NULL CHECK (revisi>0),
    mulai date NOT NULL CHECK (mulai BETWEEN DATE '0001-01-01' AND DATE '9999-12-31'),
    sampai date CHECK (sampai BETWEEN mulai AND DATE '9999-12-31'),
    gantikan_terbuka boolean NOT NULL,
    perlakuan text NOT NULL CHECK (perlakuan IN ('terutang','nol','dibebaskan','tidak_dipungut','bukan_objek','belum_ditetapkan')),
    tarif numeric,
    metode text NOT NULL CHECK (metode IN ('umum','nilai_lain','khusus','tidak_berlaku','belum_ditetapkan')),
    pembilang bigint, penyebut bigint, akun text, referensi text, pasal text,
    PRIMARY KEY (perusahaan_id,pajak_id,id),
    UNIQUE (perusahaan_id,pajak_id,mulai),
    UNIQUE (perusahaan_id,pajak_id,revisi),
    FOREIGN KEY (perusahaan_id,pajak_id,nomor) REFERENCES lajur.pajak(perusahaan_id,id,nomor),
    FOREIGN KEY (perusahaan_id,akun) REFERENCES lajur.rekening(perusahaan_id,kode),
    -- A closed period reserves every inclusive date. An open version reserves
    -- its start; its effective end is the day before its explicit successor,
    -- or remains open. The writer serializes the append and checks consent.
    CONSTRAINT pajak_periode_tidak_tumpang_tindih EXCLUDE USING gist
      (int8range(nomor,nomor,'[]') WITH &&, daterange(mulai,coalesce(sampai,mulai),'[]') WITH &&),
    CHECK (CASE perlakuan
        WHEN 'terutang' THEN tarif IS NOT NULL AND tarif>0 AND tarif<=100 AND scale(tarif)<=6
        WHEN 'nol' THEN tarif IS NOT NULL AND tarif=0 AND scale(tarif)<=6
        ELSE tarif IS NULL END),
    CHECK (CASE
        WHEN perlakuan IN ('terutang','nol') THEN metode IN ('umum','nilai_lain','khusus')
        WHEN perlakuan='belum_ditetapkan' THEN metode='belum_ditetapkan'
        ELSE metode='tidak_berlaku' END),
    CHECK (CASE metode
        WHEN 'umum' THEN pembilang IS NOT NULL AND penyebut IS NOT NULL AND pembilang=1 AND penyebut=1
        WHEN 'nilai_lain' THEN pembilang IS NOT NULL AND penyebut IS NOT NULL
            AND pembilang BETWEEN 1 AND 1000000000 AND penyebut BETWEEN 1 AND 1000000000
        ELSE pembilang IS NULL AND penyebut IS NULL END),
    CHECK (akun IS NULL OR (perlakuan IN ('terutang','nol') AND metode IN ('umum','nilai_lain'))),
    CHECK ((referensi IS NULL) = (pasal IS NULL)),
    CHECK (perlakuan='belum_ditetapkan' OR referensi IS NOT NULL),
    CHECK (length(referensi)<=512 AND referensi ~ '^https://(www[.])?jdih[.]kemenkeu[.]go[.]id/dok/[a-z0-9][a-z0-9-]*(/(summary|overview|files))?$'),
    CHECK (length(pasal) BETWEEN 1 AND 240 AND pasal=btrim(pasal) AND pasal !~ '[[:cntrl:]]')
);

CREATE TABLE lajur.audit_pajak (
    perusahaan_id uuid NOT NULL, pajak_id uuid NOT NULL, revisi integer NOT NULL CHECK (revisi>0),
    versi_id uuid, pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
    tindakan text NOT NULL CHECK (tindakan IN ('tambah','versi','arsip','aktifkan')),
    waktu timestamptz NOT NULL DEFAULT transaction_timestamp(),
    PRIMARY KEY (perusahaan_id,pajak_id,revisi),
    FOREIGN KEY (perusahaan_id,pajak_id) REFERENCES lajur.pajak(perusahaan_id,id),
    FOREIGN KEY (perusahaan_id,pajak_id,versi_id) REFERENCES lajur.versi_pajak(perusahaan_id,pajak_id,id),
    CHECK ((tindakan IN ('tambah','versi'))=(versi_id IS NOT NULL))
);

ALTER TABLE lajur.pajak ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.pajak FORCE ROW LEVEL SECURITY;
CREATE POLICY batas_perusahaan ON lajur.pajak
    USING (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
    WITH CHECK (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
ALTER TABLE lajur.versi_pajak ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.versi_pajak FORCE ROW LEVEL SECURITY;
CREATE POLICY batas_perusahaan ON lajur.versi_pajak
    USING (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
    WITH CHECK (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
ALTER TABLE lajur.audit_pajak ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.audit_pajak FORCE ROW LEVEL SECURITY;
CREATE POLICY catat_pajak ON lajur.audit_pajak FOR INSERT WITH CHECK
    ((pengguna_id,perusahaan_id) IN (SELECT * FROM lajur.konteks()));
CREATE POLICY ulang_status ON lajur.audit_pajak FOR SELECT TO lajur_pilot_owner
    USING ((pengguna_id,perusahaan_id) IN (SELECT * FROM lajur.konteks()));
CREATE TRIGGER versi_pajak_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.versi_pajak
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE TRIGGER audit_pajak_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.audit_pajak
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.pajak,lajur.versi_pajak,lajur.audit_pajak FROM PUBLIC;
REVOKE ALL ON SEQUENCE lajur.pajak_nomor_seq FROM PUBLIC;

-- Used only inside the two writers under the same authority lock as account edits.
CREATE FUNCTION lajur.akun_pajak_sesuai(p_tenant uuid,p_arah text,p_akun text) RETURNS boolean
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT EXISTS (SELECT FROM lajur.rekening r WHERE r.perusahaan_id=p_tenant AND r.kode=p_akun AND r.aktif
        AND r.kategori=CASE p_arah WHEN 'jual' THEN 'liabilitas' WHEN 'beli' THEN 'aset' END
        AND NOT EXISTS (SELECT FROM lajur.rekening anak WHERE anak.perusahaan_id=p_tenant
            AND anak.induk_kode=r.kode AND anak.aktif))
$$;
REVOKE ALL ON FUNCTION lajur.akun_pajak_sesuai(uuid,text,text) FROM PUBLIC;

CREATE FUNCTION lajur.tambah_versi_pajak(p_id uuid,p_rev integer,p_kode text,p_nama text,p_arah text,
    p_versi uuid,p_mulai date,p_sampai date,p_perlakuan text,p_tarif numeric,p_metode text,
    p_pembilang bigint,p_penyebut bigint,p_akun text,p_referensi text,p_pasal text,p_gantikan_terbuka boolean)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE tenant uuid; actor uuid; induk lajur.pajak%ROWTYPE; lama lajur.versi_pajak%ROWTYPE;
        baru boolean:=false;
BEGIN
    PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
    SELECT pengguna_id,perusahaan_id INTO STRICT actor,tenant FROM lajur.konteks();
    IF p_id IS NULL OR p_versi IS NULL OR p_rev IS NULL OR p_rev<0 OR p_mulai IS NULL
       OR p_gantikan_terbuka IS NULL THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau periode pajak tidak lengkap';
    END IF;
    IF p_rev=0 THEN
        INSERT INTO lajur.pajak(perusahaan_id,id,kode,nama,arah,revisi)
            VALUES(tenant,p_id,p_kode,p_nama,p_arah,1) ON CONFLICT (perusahaan_id,id) DO NOTHING;
        baru:=FOUND;
    END IF;
    SELECT * INTO STRICT induk FROM lajur.pajak WHERE perusahaan_id=tenant AND id=p_id FOR UPDATE;
    IF ROW(induk.kode,induk.nama,induk.arah) IS DISTINCT FROM ROW(p_kode,p_nama,p_arah) THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas aturan pajak tidak cocok';
    END IF;
    IF NOT baru THEN
        SELECT * INTO STRICT lama FROM lajur.versi_pajak WHERE perusahaan_id=tenant AND pajak_id=p_id
            ORDER BY mulai DESC LIMIT 1;
        IF induk.aktif AND induk.revisi=p_rev+1 AND lama.revisi=induk.revisi
           AND ROW(lama.id,lama.mulai,lama.sampai,lama.perlakuan,lama.tarif,lama.metode,lama.pembilang,
                   lama.penyebut,lama.akun,lama.referensi,lama.pasal,lama.gantikan_terbuka)
               IS NOT DISTINCT FROM ROW(p_versi,p_mulai,p_sampai,p_perlakuan,p_tarif,p_metode,p_pembilang,
                   p_penyebut,p_akun,p_referensi,p_pasal,p_gantikan_terbuka)
           AND EXISTS (SELECT FROM lajur.audit_pajak WHERE perusahaan_id=tenant AND pajak_id=p_id
                AND revisi=lama.revisi AND versi_id=p_versi AND pengguna_id=actor) THEN
            RETURN;
        END IF;
        IF NOT induk.aktif OR induk.revisi<>p_rev THEN
            RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Status atau revisi pajak telah berubah';
        END IF;
        IF p_mulai<=coalesce(lama.sampai,lama.mulai)
           OR (lama.sampai IS NULL AND (NOT p_gantikan_terbuka
               OR p_mulai <= (statement_timestamp() AT TIME ZONE 'Asia/Jakarta')::date)) THEN
            RAISE EXCEPTION USING ERRCODE='23P01',MESSAGE='Periode pajak bertumpang tindih';
        END IF;
    END IF;
    IF p_gantikan_terbuka AND (baru OR lama.sampai IS NOT NULL) THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tidak ada periode terbuka untuk digantikan';
    END IF;
    IF p_akun IS NOT NULL AND NOT lajur.akun_pajak_sesuai(tenant,p_arah,p_akun) THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun pajak tidak sesuai arah atau tidak dapat dipakai';
    END IF;
    IF NOT baru THEN
        UPDATE lajur.pajak SET revisi=revisi+1 WHERE perusahaan_id=tenant AND id=p_id;
    END IF;
    INSERT INTO lajur.versi_pajak(perusahaan_id,pajak_id,id,nomor,revisi,mulai,sampai,gantikan_terbuka,
        perlakuan,tarif,metode,pembilang,penyebut,akun,referensi,pasal)
        VALUES(tenant,p_id,p_versi,induk.nomor,p_rev+1,p_mulai,p_sampai,p_gantikan_terbuka,
            p_perlakuan,p_tarif,p_metode,p_pembilang,p_penyebut,p_akun,p_referensi,p_pasal);
    INSERT INTO lajur.audit_pajak(perusahaan_id,pajak_id,revisi,versi_id,pengguna_id,tindakan)
        VALUES(tenant,p_id,p_rev+1,p_versi,actor,CASE WHEN baru THEN 'tambah' ELSE 'versi' END);
END $$;

CREATE FUNCTION lajur.status_pajak(p_id uuid,p_rev integer,p_aktif boolean)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE tenant uuid; actor uuid; induk lajur.pajak%ROWTYPE; aksi text;
BEGIN
    PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
    SELECT pengguna_id,perusahaan_id INTO STRICT actor,tenant FROM lajur.konteks();
    IF p_id IS NULL OR p_rev IS NULL OR p_rev<1 OR p_aktif IS NULL THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Permintaan status pajak tidak lengkap';
    END IF;
    SELECT * INTO STRICT induk FROM lajur.pajak WHERE perusahaan_id=tenant AND id=p_id FOR UPDATE;
    aksi:=CASE WHEN p_aktif THEN 'aktifkan' ELSE 'arsip' END;
    IF induk.aktif=p_aktif AND induk.revisi=p_rev+1 AND EXISTS (
        SELECT FROM lajur.audit_pajak WHERE perusahaan_id=tenant AND pajak_id=p_id
          AND revisi=induk.revisi AND pengguna_id=actor AND tindakan=aksi) THEN RETURN; END IF;
    IF induk.revisi<>p_rev THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Revisi pajak telah berubah';
    END IF;
    IF induk.aktif=p_aktif THEN RETURN; END IF;
    IF p_aktif AND EXISTS (
        SELECT FROM (SELECT akun,coalesce(sampai,lead(mulai) OVER (ORDER BY mulai)-1) AS akhir
            FROM lajur.versi_pajak WHERE perusahaan_id=tenant AND pajak_id=p_id) v
        WHERE v.akun IS NOT NULL AND (v.akhir IS NULL OR v.akhir >= (statement_timestamp() AT TIME ZONE 'Asia/Jakarta')::date)
          AND NOT lajur.akun_pajak_sesuai(tenant,induk.arah,v.akun)
    ) THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun pajak perlu ditinjau'; END IF;
    UPDATE lajur.pajak SET aktif=p_aktif,revisi=revisi+1 WHERE perusahaan_id=tenant AND id=p_id;
    INSERT INTO lajur.audit_pajak(perusahaan_id,pajak_id,revisi,pengguna_id,tindakan)
        VALUES(tenant,p_id,p_rev+1,actor,aksi);
END $$;
REVOKE ALL ON FUNCTION lajur.tambah_versi_pajak(uuid,integer,text,text,text,uuid,date,date,text,numeric,text,bigint,bigint,text,text,text,boolean),
    lajur.status_pajak(uuid,integer,boolean) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.tambah_versi_pajak(uuid,integer,text,text,text,uuid,date,date,text,numeric,text,bigint,bigint,text,text,text,boolean),
    lajur.status_pajak(uuid,integer,boolean) TO lajur_pilot_a,lajur_pilot_b;
GRANT SELECT ON lajur.pajak,lajur.versi_pajak TO lajur_pilot_a,lajur_pilot_b;
