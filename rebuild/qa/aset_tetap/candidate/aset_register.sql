-- CANDIDATE ONLY: apply solely to disposable fixture until owner integration.
-- Operational register/facts. No ledger/payment/stock/scheduler dependency.
CREATE TABLE lajur.aset_register(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,
 revisi integer NOT NULL CHECK(revisi>0),nomor text NOT NULL CHECK(length(nomor) BETWEEN 1 AND 80),
 nama text NOT NULL CHECK(length(nama) BETWEEN 1 AND 160),kategori text NOT NULL CHECK(length(kategori)<=80),
 catatan text NOT NULL CHECK(length(catatan)<=1000),
 mode text NOT NULL CHECK(mode IN('dengan','tanpa')),
 tanggal_tiba date CHECK(isfinite(tanggal_tiba)),tanggal_siap date CHECK(isfinite(tanggal_siap)),
 tanggal_mulai date CHECK(tanggal_mulai IS NULL),
 CHECK(tanggal_siap IS NULL OR(tanggal_tiba IS NOT NULL AND tanggal_siap>=tanggal_tiba)),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,nomor)
);
CREATE TABLE lajur.audit_aset_register(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,aset_id uuid NOT NULL,revisi integer NOT NULL,
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),aksi text NOT NULL,
 payload jsonb NOT NULL,sebelum jsonb,sesudah jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,aset_id,revisi),
 FOREIGN KEY(perusahaan_id,aset_id) REFERENCES lajur.aset_register(perusahaan_id,id),
 CHECK(aksi IN('tambah','ubah_info','catat_tiba','catat_siap'))
);
ALTER TABLE lajur.aset_register ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.aset_register FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.aset_register USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
 WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
ALTER TABLE lajur.audit_aset_register ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.audit_aset_register FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.audit_aset_register USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
 WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.audit_aset_register
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.aset_register,lajur.audit_aset_register FROM PUBLIC;

CREATE FUNCTION lajur.simpan_aset_register(p_id uuid,p_rev integer,p_key uuid,p_aksi text,p_data jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;old lajur.aset_register%ROWTYPE;item lajur.aset_register%ROWTYPE;
 rec lajur.audit_aset_register%ROWTYPE;payload jsonb;before_value jsonb;day_value date;k text;allowed text[];blocked boolean;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur.konteks() k
 JOIN lajur.pengguna u ON u.id=k.pengguna_id WHERE coalesce(to_jsonb(u)->>'jenis_subjek','manusia')='manusia';
 IF p_id IS NULL OR p_key IS NULL OR p_id=p_key OR p_rev IS NULL OR p_rev<0
 OR p_aksi NOT IN('tambah','ubah_info','catat_tiba','catat_siap') OR p_aksi IS NULL
 OR p_data IS NULL OR jsonb_typeof(p_data)<>'object' THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau tindakan register tidak sah';END IF;
 payload:=jsonb_build_object('aset',p_id,'revisi',p_rev,'aksi',p_aksi,'data',p_data);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'register',payload,p_id);
 -- Per-document receipt lock follows the shared candidate request lock.
 PERFORM pg_advisory_xact_lock(hashtextextended('aset-register/request/'||t::text||'/'||p_key::text,0));
 SELECT * INTO rec FROM lajur.audit_aset_register WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF (rec.pengguna_id,rec.payload) IS DISTINCT FROM(a,payload) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah digunakan untuk isian lain';END IF;
  RETURN rec.aset_id;
 END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('aset-register/asset/'||t::text||'/'||p_id::text,0));
 SELECT * INTO old FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_id) FOR UPDATE;
 IF p_aksi='tambah' THEN
  IF old.id IS NOT NULL OR p_rev<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas aset sudah digunakan';END IF;
 ELSE
  IF old.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF p_rev<>old.revisi THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Data berubah. Muat ulang sebelum melanjutkan';END IF;
  before_value:=to_jsonb(old);
 END IF;
 allowed:=CASE WHEN p_aksi IN('tambah','ubah_info') THEN ARRAY['nomor','nama','kategori','catatan','mode'] ELSE ARRAY['tanggal'] END;
 IF (SELECT array_agg(x ORDER BY x) FROM jsonb_object_keys(p_data)x) IS DISTINCT FROM
    (SELECT array_agg(x ORDER BY x) FROM unnest(allowed)x) THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field register tidak sesuai. Tanggal penyusutan tidak diterima';END IF;
 FOREACH k IN ARRAY allowed LOOP
  IF jsonb_typeof(p_data->k)<>'string' OR(p_data->>k)~'[[:cntrl:]]' OR(p_data->>k)~U&'[\007F-\009F]' THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi register harus teks yang sah';END IF;
 END LOOP;
 IF p_aksi IN('tambah','ubah_info') THEN
  IF length(btrim(p_data->>'nomor')) NOT BETWEEN 1 AND 80 OR length(btrim(p_data->>'nama')) NOT BETWEEN 1 AND 160
  OR length(p_data->>'kategori')>80 OR length(p_data->>'catatan')>1000 OR p_data->>'mode' NOT IN('dengan','tanpa') THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa informasi dan pilihan penyusutan';END IF;
  IF p_aksi='ubah_info'AND old.mode IS DISTINCT FROM p_data->>'mode'AND to_regclass('lajur.entry_susut_kandidat')IS NOT NULL THEN
   EXECUTE 'SELECT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE perusahaan_id=$1 AND aset_id=$2)'INTO blocked USING t,p_id;
   IF blocked THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilihan buku punya entry; perlu koreksi berotorisasi';END IF;
  END IF;
  IF p_aksi='tambah' THEN
   INSERT INTO lajur.aset_register(perusahaan_id,id,revisi,nomor,nama,kategori,catatan,mode)
   VALUES(t,p_id,1,btrim(p_data->>'nomor'),btrim(p_data->>'nama'),p_data->>'kategori',p_data->>'catatan',p_data->>'mode');
  ELSE
   UPDATE lajur.aset_register SET revisi=revisi+1,nomor=btrim(p_data->>'nomor'),nama=btrim(p_data->>'nama'),
    kategori=p_data->>'kategori',catatan=p_data->>'catatan',mode=p_data->>'mode' WHERE(perusahaan_id,id)=(t,p_id);
  END IF;
 ELSE
  IF(p_data->>'tanggal')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal nyata harus diisi eksplisit';END IF;
  day_value:=(p_data->>'tanggal')::date;
  IF NOT isfinite(day_value) OR day_value>CURRENT_DATE THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal fakta belum boleh di masa depan';END IF;
  IF p_aksi='catat_tiba' THEN
   IF old.tanggal_tiba IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal tiba sudah ada; perubahan memerlukan jalur koreksi berjejak';END IF;
   UPDATE lajur.aset_register SET tanggal_tiba=day_value,revisi=revisi+1 WHERE(perusahaan_id,id)=(t,p_id);
  ELSE
   IF old.tanggal_tiba IS NULL OR day_value<old.tanggal_tiba OR old.tanggal_siap IS NOT NULL THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kesiapan harus setelah kedatangan; koreksi memakai jalur berjejak';END IF;
   UPDATE lajur.aset_register SET tanggal_siap=day_value,revisi=revisi+1 WHERE(perusahaan_id,id)=(t,p_id);
  END IF;
 END IF;
 SELECT * INTO STRICT item FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_id);
 INSERT INTO lajur.audit_aset_register(perusahaan_id,id,aset_id,revisi,permintaan_id,pengguna_id,aksi,payload,sebelum,sesudah)
 VALUES(t,p_key,p_id,item.revisi,p_key,a,p_aksi,payload,before_value,to_jsonb(item));
 RETURN p_id;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_aset_register(uuid,integer,uuid,text,jsonb) FROM PUBLIC;
-- No GRANT to production roles here. Installer/owner must review ACL/catalog/nonce contract.
