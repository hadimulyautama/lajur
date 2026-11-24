CREATE TABLE lajur.sesi (
    id_hash text PRIMARY KEY,
    pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
    perusahaan_id uuid,
    csrf_hash text NOT NULL,
    berakhir_pada timestamptz NOT NULL,
    FOREIGN KEY (pengguna_id, perusahaan_id)
        REFERENCES lajur.keanggotaan(pengguna_id, perusahaan_id)
);
CREATE TABLE lajur.percobaan_login (
    email_hash text PRIMARY KEY,
    jumlah integer NOT NULL CHECK (jumlah > 0),
    sejak timestamptz NOT NULL
);
CREATE TABLE lajur.rekening (
    perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),
    kode text NOT NULL,
    nama text NOT NULL,
    kategori text NOT NULL CHECK (kategori IN ('aset','liabilitas','ekuitas','pendapatan','beban')),
    saldo_normal text NOT NULL CHECK (saldo_normal IN ('debit','kredit')),
    induk_kode text,
    aktif boolean NOT NULL DEFAULT true,
    PRIMARY KEY (perusahaan_id,kode),
    FOREIGN KEY (perusahaan_id,induk_kode) REFERENCES lajur.rekening(perusahaan_id,kode),
    CHECK (induk_kode IS DISTINCT FROM kode)
);
ALTER TABLE lajur.rekening ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.rekening FORCE ROW LEVEL SECURITY;
CREATE POLICY rekening_baca ON lajur.rekening FOR SELECT
    USING (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
