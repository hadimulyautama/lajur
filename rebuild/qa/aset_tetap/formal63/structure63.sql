-- Never reinterpret or rewrite any already-posted month-end depreciation.
SET LOCAL ROLE postgres;
DO $$DECLARE c text;BEGIN
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0062_aset_tetap')IS DISTINCT FROM'0b518db1cb23dbb0c3914c212b1d2cacf7f7c9854b388d44d408863140f767a0'
 OR EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat)OR EXISTS(SELECT FROM lajur.entry_susut_kandidat)
 OR EXISTS(SELECT FROM lajur.review_susut_posting_kandidat)OR EXISTS(SELECT FROM lajur.koreksi_susut_kandidat)THEN
 RAISE EXCEPTION 'Successor63 requires exact62 with no legacy depreciation plan or entry; no historical rewriting';END IF;
 SELECT conname INTO STRICT c FROM pg_constraint WHERE conrelid='lajur.entry_susut_kandidat'::regclass AND contype='c'
 AND pg_get_expr(conbin,conrelid)LIKE'%tanggal%'AND pg_get_expr(conbin,conrelid)LIKE'%periode%'
 AND pg_get_expr(conbin,conrelid)LIKE'%1 mon%'AND pg_get_expr(conbin,conrelid)LIKE'%1 day%';
 EXECUTE format('ALTER TABLE lajur.entry_susut_kandidat DROP CONSTRAINT %I',c);
END $$;
SET LOCAL ROLE lajur_pilot_owner;
ALTER TABLE lajur.entry_susut_kandidat ADD CONSTRAINT tanggal_buku20 CHECK(tanggal=periode+19);

CREATE FUNCTION lajur._konteks_susut63(p_asal text DEFAULT NULL)
RETURNS TABLE(pengguna_id uuid,perusahaan_id uuid,prinsipal_oid oid)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF(p_asal IS NOT NULL AND p_asal NOT IN('manusia','sistem'))OR(p_asal IS NOT NULL AND lajur.asal_aktor41()IS DISTINCT FROM p_asal)THEN
 RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Pelaksana penyusutan tidak sesuai';END IF;
 SELECT k.pengguna_id,k.perusahaan_id,r.oid INTO pengguna_id,perusahaan_id,prinsipal_oid
 FROM lajur.konteks()k JOIN pg_roles r ON(r.rolname,r.oid)=(session_user,lajur.oid_aktor41())
 WHERE r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT r.rolcreatedb AND NOT r.rolcreaterole;
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Pelaksana aset tidak lagi sah';END IF;
 RETURN NEXT;
END $$;
REVOKE ALL ON FUNCTION lajur._konteks_susut63(text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.tanggal_susut63(p_mulai date,p_ordinal integer)RETURNS date
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE first_day date;BEGIN
 IF p_mulai IS NULL OR NOT isfinite(p_mulai)OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 1200 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal mulai dan ordinal penyusutan tidak sah';END IF;
 first_day:=date_trunc('month',p_mulai)::date+19;
 IF first_day<p_mulai THEN first_day:=(first_day+interval'1 month')::date;END IF;
 RETURN(first_day+make_interval(months=>p_ordinal-1))::date;
END $$;
REVOKE ALL ON FUNCTION lajur.tanggal_susut63(date,integer)FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.tanggal_susut63(date,integer)TO lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._identitas_susut63(t uuid,asset uuid,p_period date,p_kaki text)RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur/aset63/'||t::text||'/'||asset::text||'/'||
  lpad(extract(year FROM p_period)::integer::text,4,'0')||'-'||
  lpad(extract(month FROM p_period)::integer::text,2,'0')||'-'||
  lpad(extract(day FROM p_period)::integer::text,2,'0')||'/'||p_kaki)::uuid
$$;
REVOKE ALL ON FUNCTION lajur._identitas_susut63(uuid,uuid,date,text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE TABLE lajur.jadwal_susut63(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,id uuid NOT NULL,versi integer NOT NULL CHECK(versi=1),
 rencana_id uuid NOT NULL,review_id uuid NOT NULL,diaktifkan_oleh uuid NOT NULL REFERENCES lajur.pengguna(id),
 aturan text NOT NULL CHECK(aturan='tanggal20_bulan_berjalan_v1'),hari smallint NOT NULL CHECK(hari=20),
 pertama date NOT NULL CHECK(extract(day FROM pertama)=20),jumlah_bulan integer NOT NULL CHECK(jumlah_bulan BETWEEN 1 AND 1200),
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,aset_id),UNIQUE(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,rencana_id)REFERENCES lajur.rencana_susut_aset_kandidat(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,aset_id,review_id)REFERENCES lajur.review_susut_posting_kandidat(perusahaan_id,aset_id,id)
);
CREATE TABLE lajur.pelaksanaan_susut63(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,aset_id uuid NOT NULL,jadwal_id uuid NOT NULL,
 versi integer NOT NULL CHECK(versi=1),ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 1200),tanggal date NOT NULL,
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('berhasil','nol','gagal','ulang')),alasan text NOT NULL CHECK(length(alasan)<=240),
 jurnal_id uuid,jumlah bigint NOT NULL CHECK(jumlah>=0),snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.jadwal_susut63(perusahaan_id,aset_id),
 FOREIGN KEY(perusahaan_id,jadwal_id)REFERENCES lajur.jadwal_susut63(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK(extract(day FROM tanggal)=20),CHECK((jenis='berhasil'AND jumlah>0 AND jurnal_id IS NOT NULL)OR(jenis='ulang'AND((jumlah>0 AND jurnal_id IS NOT NULL)OR(jumlah=0 AND jurnal_id IS NULL)))OR(jenis IN('nol','gagal')AND jumlah=0 AND jurnal_id IS NULL))
);
CREATE UNIQUE INDEX susut63_satu_kejadian ON lajur.pelaksanaan_susut63(perusahaan_id,aset_id,ordinal)WHERE jenis IN('berhasil','nol');
CREATE INDEX susut63_antrean ON lajur.pelaksanaan_susut63(perusahaan_id,aset_id,ordinal,waktu DESC);
CREATE TABLE lajur.kesehatan_aset63(
 perusahaan_id uuid PRIMARY KEY REFERENCES lajur.perusahaan(id),status text NOT NULL CHECK(status IN('siap','gangguan')),
 alasan text NOT NULL CHECK(alasan IN('','transport','konfigurasi','metadata')),diperiksa_pada timestamptz NOT NULL,
 CHECK((status='siap')=(alasan=''))
);
DO $$DECLARE n text;BEGIN FOREACH n IN ARRAY ARRAY['jadwal_susut63','pelaksanaan_susut63','kesehatan_aset63']LOOP
 EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
 EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
 EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
 EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
 EXECUTE format('GRANT SELECT ON lajur.%I TO lajur_pilot_a,lajur_pilot_b',n);
 IF n<>'kesehatan_aset63'THEN
  EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
 END IF;
END LOOP;END $$;
-- Identity has no business tenant context. Only the narrowly scoped health RPC
-- runs as this NOLOGIN owner with the real identity session_user; direct table
-- DML remains denied. Staff reads continue to use the separate tenant policy.
CREATE POLICY catat_kesehatan_identity63 ON lajur.kesehatan_aset63 TO lajur_pilot_owner
 USING(session_user='lajur_pilot_identity')WITH CHECK(session_user='lajur_pilot_identity');
