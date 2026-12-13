-- PRIVATE CANDIDATE. No numbered migration, installer, role grant or shared edit.
-- Apply only in the agreed synthetic native runner after shared contract review.
-- All tenant/business access uses live canonical context; no client tenant GUC.

DO $$BEGIN IF current_user<>'lajur_pilot_owner'THEN RAISE EXCEPTION 'Create private candidate only as canonical NOLOGIN owner in official synthetic fixture';END IF;END $$;

CREATE TABLE lajur.revisi_penyesuaian_aset_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,id uuid NOT NULL,versi integer NOT NULL CHECK(versi BETWEEN 1 AND 1000),
 sebelumnya uuid,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 jenis text NOT NULL CHECK(jenis IN('renovasi','pisah_komponen','ganti_komponen','mulai_komponen','hentikan_permanen')),
 efektif date NOT NULL CHECK(isfinite(efektif)),payload jsonb NOT NULL,sebelum jsonb NOT NULL,sesudah jsonb NOT NULL,
 binding_awal jsonb NOT NULL,fingerprint text NOT NULL CHECK(fingerprint~'^[0-9a-f]{64}$'),
 jurnal_id uuid,baris jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,aset_id,versi),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,aset_id,id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,aset_id,sebelumnya)REFERENCES lajur.revisi_penyesuaian_aset_kandidat(perusahaan_id,aset_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id)DEFERRABLE INITIALLY DEFERRED,
 CHECK((versi=1)=(sebelumnya IS NULL)),CHECK(id<>permintaan_id),
 CHECK(jsonb_typeof(payload)='object'AND pg_column_size(payload)<=65536),
 CHECK(jsonb_typeof(sebelum)='object'AND pg_column_size(sebelum)<=65536),
 CHECK(jsonb_typeof(sesudah)='object'AND pg_column_size(sesudah)<=65536),
 CHECK(jsonb_typeof(binding_awal)='object'AND pg_column_size(binding_awal)<=65536),
 CHECK(jsonb_typeof(baris)='array'AND jsonb_array_length(baris)<=5),
 CHECK((jurnal_id IS NOT NULL)=(jsonb_array_length(baris)>0)),CHECK(jurnal_id IS NULL OR jurnal_id=id)
);
CREATE TABLE lajur.komponen_penyesuaian_aset_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,id uuid NOT NULL,nama text NOT NULL CHECK(length(btrim(nama))BETWEEN 1 AND 160),
 pendahulu uuid,lahir_revisi uuid NOT NULL,
 akar uuid GENERATED ALWAYS AS(md5('asset-adjustment/root/'||perusahaan_id::text||'/'||aset_id::text||'/'||id::text)::uuid)STORED,
 PRIMARY KEY(perusahaan_id,aset_id,id),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,akar),
 CHECK(akar<>aset_id AND akar<>id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,aset_id,pendahulu)REFERENCES lajur.komponen_penyesuaian_aset_kandidat(perusahaan_id,aset_id,id),
 FOREIGN KEY(perusahaan_id,aset_id,lahir_revisi)REFERENCES lajur.revisi_penyesuaian_aset_kandidat(perusahaan_id,aset_id,id),
 CHECK(id IS DISTINCT FROM pendahulu)
);
CREATE TABLE lajur.rencana_komponen_aset_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,komponen_id uuid NOT NULL,id uuid NOT NULL,revisi_id uuid NOT NULL,
 biaya bigint NOT NULL CHECK(biaya BETWEEN 0 AND 100000000000000),
 akumulasi_awal bigint NOT NULL CHECK(akumulasi_awal BETWEEN 0 AND biaya),
 mode text NOT NULL CHECK(mode IN('dengan','tanpa')),
 residu bigint CHECK(residu BETWEEN 0 AND biaya-akumulasi_awal),
 umur integer CHECK(umur BETWEEN 1 AND 1200),
 mulai date CHECK(isfinite(mulai)),metode text CHECK(metode='garis_lurus'),
 prorata text CHECK(prorata='bulan_penuh'),pelaku_aktivasi uuid REFERENCES lajur.pengguna(id),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,aset_id,komponen_id,id),
 UNIQUE(perusahaan_id,aset_id,komponen_id,revisi_id),
 FOREIGN KEY(perusahaan_id,aset_id,komponen_id)REFERENCES lajur.komponen_penyesuaian_aset_kandidat(perusahaan_id,aset_id,id),
 FOREIGN KEY(perusahaan_id,aset_id,revisi_id)REFERENCES lajur.revisi_penyesuaian_aset_kandidat(perusahaan_id,aset_id,id),
 akun_beban text,akun_akumulasi text,
 FOREIGN KEY(perusahaan_id,akun_beban)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_akumulasi)REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK((mulai IS NULL)=(pelaku_aktivasi IS NULL)),
 CHECK((mode='tanpa'AND residu IS NULL AND umur IS NULL AND mulai IS NULL AND metode IS NULL AND prorata IS NULL)OR
 (mode='dengan'AND residu IS NOT NULL AND umur IS NOT NULL AND metode IS NOT NULL AND prorata IS NOT NULL AND akun_beban IS NOT NULL AND akun_akumulasi IS NOT NULL AND akun_beban<>akun_akumulasi))
);
CREATE TABLE lajur.ruang_revisi_aset_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,revisi_id uuid NOT NULL,komponen_id uuid NOT NULL,
 rencana_id uuid NOT NULL,dihentikan date CHECK(isfinite(dihentikan)),
 PRIMARY KEY(perusahaan_id,revisi_id,komponen_id),
 FOREIGN KEY(perusahaan_id,aset_id,revisi_id)REFERENCES lajur.revisi_penyesuaian_aset_kandidat(perusahaan_id,aset_id,id),
 FOREIGN KEY(perusahaan_id,aset_id,komponen_id,rencana_id)REFERENCES lajur.rencana_komponen_aset_kandidat(perusahaan_id,aset_id,komponen_id,id)
);
CREATE INDEX ruang_revisi_aset_induk ON lajur.ruang_revisi_aset_kandidat(perusahaan_id,aset_id,revisi_id);
CREATE TABLE lajur.klaim_sumber_penyesuaian_aset_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,revisi_id uuid NOT NULL,jurnal_sumber uuid NOT NULL,
 baris_sumber integer NOT NULL CHECK(baris_sumber>0),jumlah bigint NOT NULL CHECK(jumlah BETWEEN 1 AND 100000000000000),
 jenis text NOT NULL CHECK(jenis IN('kapitalisasi_sumber','reklas_dari_pengerjaan')),
 bukti jsonb NOT NULL CHECK(jsonb_typeof(bukti)='object'AND pg_column_size(bukti)<=16384),
 PRIMARY KEY(perusahaan_id,revisi_id),
 FOREIGN KEY(perusahaan_id,aset_id,revisi_id)REFERENCES lajur.revisi_penyesuaian_aset_kandidat(perusahaan_id,aset_id,id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id),
 FOREIGN KEY(jurnal_sumber,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 FOREIGN KEY(jurnal_sumber,baris_sumber)REFERENCES lajur.baris_jurnal(jurnal_id,urutan)
);
CREATE INDEX klaim_sumber_penyesuaian_saldo ON lajur.klaim_sumber_penyesuaian_aset_kandidat(perusahaan_id,jurnal_sumber,baris_sumber);
CREATE TABLE lajur.pelaksanaan_komponen_aset_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,komponen_id uuid NOT NULL,rencana_id uuid NOT NULL,
 id uuid NOT NULL,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 1200),tanggal date NOT NULL CHECK(isfinite(tanggal)AND extract(day FROM tanggal)=20),
 jumlah bigint NOT NULL CHECK(jumlah BETWEEN 0 AND 100000000000000),jurnal_id uuid,
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'AND pg_column_size(payload)<=16384),
 baris jsonb NOT NULL CHECK(jsonb_typeof(baris)='array'),
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,aset_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,rencana_id,ordinal),
 FOREIGN KEY(perusahaan_id,aset_id,komponen_id,rencana_id)REFERENCES lajur.rencana_komponen_aset_kandidat(perusahaan_id,aset_id,komponen_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id)DEFERRABLE INITIALLY DEFERRED,
 CHECK((jumlah=0 AND jurnal_id IS NULL AND baris='[]'::jsonb)OR(jumlah>0 AND jurnal_id=id AND jsonb_array_length(baris)=2)),
 CHECK(id<>permintaan_id)
);
CREATE INDEX pelaksanaan_komponen_induk ON lajur.pelaksanaan_komponen_aset_kandidat(perusahaan_id,aset_id,rencana_id,ordinal);
CREATE TABLE lajur.receipt_penyesuaian_aset_kandidat(
 perusahaan_id uuid NOT NULL,permintaan_id uuid NOT NULL,aset_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,asal text NOT NULL CHECK(asal IN('manusia','sistem')),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'AND pg_column_size(payload)<=65536),
 hasil_id uuid NOT NULL,revisi_id uuid,pelaksanaan_id uuid,jenis text NOT NULL CHECK(jenis IN('revisi','penyusutan')),hasil jsonb NOT NULL CHECK(jsonb_typeof(hasil)='object'),
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),PRIMARY KEY(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,aset_id,revisi_id)REFERENCES lajur.revisi_penyesuaian_aset_kandidat(perusahaan_id,aset_id,id),
 FOREIGN KEY(perusahaan_id,aset_id,pelaksanaan_id)REFERENCES lajur.pelaksanaan_komponen_aset_kandidat(perusahaan_id,aset_id,id),
 CHECK((jenis='revisi'AND revisi_id=hasil_id AND revisi_id IS NOT NULL AND pelaksanaan_id IS NULL)OR
 (jenis='penyusutan'AND pelaksanaan_id=hasil_id AND pelaksanaan_id IS NOT NULL AND revisi_id IS NULL))
);
DO $$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['revisi_penyesuaian_aset_kandidat','komponen_penyesuaian_aset_kandidat','rencana_komponen_aset_kandidat',
 'ruang_revisi_aset_kandidat','klaim_sumber_penyesuaian_aset_kandidat','pelaksanaan_komponen_aset_kandidat','receipt_penyesuaian_aset_kandidat']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
 END LOOP;
END $$;
