-- Formal0062 Aset Tetap; source adoption plus explicit canonical adapters.
-- No historical row/backfill, fiscal policy, scheduling or external integration.
SET LOCAL ROLE postgres;
DO $preflight62$
BEGIN
 IF to_regclass('lajur.request_aset_kandidat')IS NOT NULL OR to_regclass('lajur.profil_akun_aset62')IS NOT NULL
 OR lajur.registri_rekonsiliasi_bank61()IS DISTINCT FROM'bae445211c261105015615ede952592bbf7348a3522bb4080f3aef661fbe3a53' THEN
 RAISE EXCEPTION 'Exact complete0061 and absent62 footprint required';END IF;
 IF EXISTS(SELECT FROM lajur.kas_bank_permintaan b JOIN lajur.jurnal j ON(j.perusahaan_id,j.permintaan_id)=(b.perusahaan_id,b.kunci))THEN
 RAISE EXCEPTION 'Existing bank/canonical request collision requires investigation; no history rewritten';END IF;
END $preflight62$;
SET LOCAL ROLE lajur_pilot_owner;
-- Audited private source aset_request.sql SHA256 56c19fded092a30de13cec69740f60c7cd9f95af557613fcf96983437ed6babb
-- Candidate-only request identity for asset paths; no shared registry mutation.
CREATE TABLE lajur.request_aset_kandidat(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),jalur text NOT NULL CHECK(jalur IN('register','penawaran','perolehan','nonstok','penerimaan','penyusutan','posting_susut','koreksi_susut','profil_akun')),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),hasil_id uuid NOT NULL,
 waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(perusahaan_id,permintaan_id)
);
ALTER TABLE lajur.request_aset_kandidat ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.request_aset_kandidat FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.request_aset_kandidat USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.request_aset_kandidat FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.request_aset_kandidat FROM PUBLIC;

CREATE FUNCTION lajur.klaim_request_aset_kandidat(p_key uuid,p_jalur text,p_payload jsonb,p_hasil uuid)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;r lajur.request_aset_kandidat%ROWTYPE;legacy jsonb:='[]';item jsonb;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur.konteks()k JOIN lajur.pengguna u ON u.id=k.pengguna_id
 WHERE coalesce(to_jsonb(u)->>'jenis_subjek','manusia')='manusia';
 IF p_key IS NULL OR p_hasil IS NULL OR p_jalur IS NULL OR p_jalur NOT IN('register','penawaran','perolehan','nonstok','penerimaan','penyusutan','posting_susut','koreksi_susut','profil_akun')OR p_payload IS NULL OR jsonb_typeof(p_payload)<>'object'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas request aset tidak sah';END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('aset/request/'||t::text||'/'||p_key::text,0));
 SELECT * INTO r FROM lajur.request_aset_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.pengguna_id,r.jalur,r.payload,r.hasil_id)IS DISTINCT FROM(a,p_jalur,p_payload,p_hasil)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request aset sudah dipakai jalur, pelaku atau isian lain';END IF;
  RETURN false;
 END IF;
 -- Existing candidate receipts remain readable. Do not rewrite/backfill historical audit.
 -- Legacy quote conversion used one key for two related receipts: replay each original
 -- exact receipt only; neither key can start a new action under this guard.
 IF to_regclass('lajur.audit_aset_register')IS NOT NULL THEN
  SELECT legacy||coalesce(jsonb_agg(jsonb_build_object('aktor',pengguna_id,'jalur','register','payload',payload,'hasil',aset_id)),'[]')INTO legacy
  FROM lajur.audit_aset_register WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 END IF;
 IF to_regclass('lajur.audit_penawaran_aset_kandidat')IS NOT NULL THEN
  SELECT legacy||coalesce(jsonb_agg(jsonb_build_object('aktor',pengguna_id,'jalur','penawaran','payload',payload,'hasil',id)),'[]')INTO legacy
  FROM lajur.audit_penawaran_aset_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 END IF;
 IF to_regclass('lajur.event_nonstok_kandidat')IS NOT NULL THEN
  SELECT legacy||coalesce(jsonb_agg(jsonb_build_object('aktor',pengguna_id,'jalur',CASE WHEN jenis='buat'THEN'perolehan'ELSE'nonstok'END,'payload',payload,'hasil',id)),'[]')INTO legacy
  FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 END IF;
 IF to_regclass('lajur.audit_penerimaan_aset_kandidat')IS NOT NULL THEN
  SELECT legacy||coalesce(jsonb_agg(jsonb_build_object('aktor',pengguna_id,'jalur','penerimaan','payload',payload,'hasil',id)),'[]')INTO legacy
  FROM lajur.audit_penerimaan_aset_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 END IF;
 IF jsonb_array_length(legacy)>0 THEN
  FOR item IN SELECT value FROM jsonb_array_elements(legacy)LOOP
   IF(item->>'aktor',item->>'jalur',item->'payload',item->>'hasil')IS NOT DISTINCT FROM(a::text,p_jalur,p_payload,p_hasil::text)THEN RETURN false;END IF;
  END LOOP;
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah ada pada receipt kandidat lama';
 END IF;
 IF EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,permintaan_id)=(t,p_key))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah digunakan jurnal';END IF;
 IF current_setting('transaction_isolation')<>'read committed'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Request baru wajib READ COMMITTED';END IF;
 INSERT INTO lajur.request_aset_kandidat VALUES(t,p_key,a,p_jalur,p_payload,p_hasil,CURRENT_TIMESTAMP);
 RETURN true;
END $$;
REVOKE ALL ON FUNCTION lajur.klaim_request_aset_kandidat(uuid,text,jsonb,uuid)FROM PUBLIC;


-- Audited private source aset_register.sql SHA256 817c61b8799f2506e3adb2662f0f91a507c2d62b610dfa9c12033e74cd1f21e6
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
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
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


-- Audited private source aset_nonstok.sql SHA256 b5e4e5f21ac2bbfb6e54c9a1a7b4ee8dea3543e079c80136bbb0f9601dc7df3c
-- ISOLATED SYNTHETIC CANDIDATE ONLY; no production migration/role grants.
-- Settlement contract proposal for Purchasing owner; canonical ledger is reused.
CREATE TABLE lajur.profil_nonstok_kandidat(
 perusahaan_id uuid PRIMARY KEY REFERENCES lajur.perusahaan(id),
 akun_aset text NOT NULL,akun_dp text NOT NULL,akun_utang text NOT NULL,
 scope text NOT NULL CHECK(scope='tanpa_ppn_biaya_bunga'),referensi text NOT NULL CHECK(length(referensi)>0),
 FOREIGN KEY(perusahaan_id,akun_aset)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_dp)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_utang)REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(akun_aset<>akun_dp AND akun_aset<>akun_utang AND akun_dp<>akun_utang)
);
CREATE TABLE lajur.perolehan_nonstok_kandidat(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,aset_id uuid NOT NULL,pemasok_id uuid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('pesanan','langsung')),tanggal_pesanan date,referensi text NOT NULL,
 mata_uang text NOT NULL CHECK(mata_uang='IDR'),nomor_tagihan text,tanggal_tagihan date,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,aset_id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pemasok_id)REFERENCES lajur.kontak(perusahaan_id,id),
 CHECK((jenis='pesanan' AND tanggal_pesanan IS NOT NULL) OR(jenis='langsung' AND tanggal_pesanan IS NULL)),
 CHECK((nomor_tagihan IS NULL)=(tanggal_tagihan IS NULL)),
 CHECK(length(referensi) BETWEEN 1 AND 240)
);
CREATE UNIQUE INDEX nomor_invoice_nonstok_kandidat ON lajur.perolehan_nonstok_kandidat(perusahaan_id,pemasok_id,lower(nomor_tagihan))WHERE nomor_tagihan IS NOT NULL;
CREATE TABLE lajur.event_nonstok_kandidat(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,perolehan_id uuid NOT NULL,permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),jenis text NOT NULL CHECK(jenis IN('buat','dp','akui','alokasi','bayar','balik')),
 asal_id uuid,dp_id uuid,tanggal date,jumlah bigint NOT NULL CHECK(jumlah BETWEEN 0 AND 100000000000000),
 bisnis text NOT NULL CHECK(length(bisnis) BETWEEN 1 AND 240),jurnal_id uuid,payload jsonb NOT NULL,snapshot jsonb NOT NULL,
 waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,asal_id),UNIQUE(perusahaan_id,jenis,bisnis),
 FOREIGN KEY(perusahaan_id,perolehan_id)REFERENCES lajur.perolehan_nonstok_kandidat(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.event_nonstok_kandidat(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,dp_id)REFERENCES lajur.event_nonstok_kandidat(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK((jenis='buat' AND jurnal_id IS NULL AND jumlah=0 AND tanggal IS NULL) OR(jenis<>'buat' AND jurnal_id=id AND jumlah>0 AND tanggal IS NOT NULL)),
 CHECK((jenis='balik')=(asal_id IS NOT NULL)),CHECK((jenis='alokasi')=(dp_id IS NOT NULL)),CHECK(id<>permintaan_id)
);
DO $$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['profil_nonstok_kandidat','perolehan_nonstok_kandidat','event_nonstok_kandidat']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC',n);
 END LOOP;
 FOREACH n IN ARRAY ARRAY['profil_nonstok_kandidat','event_nonstok_kandidat']LOOP
  EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
 END LOOP;
END $$;

CREATE FUNCTION lajur._konteks_nonstok_kandidat()RETURNS TABLE(pengguna_id uuid,perusahaan_id uuid)
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT k.pengguna_id,k.perusahaan_id FROM lajur.konteks()k JOIN lajur.pengguna u ON u.id=k.pengguna_id
 WHERE coalesce(to_jsonb(u)->>'jenis_subjek','manusia')='manusia'
$$;
CREATE FUNCTION lajur.buat_perolehan_nonstok_kandidat(p_id uuid,p_key uuid,p_aset uuid,p_pemasok uuid,p_jenis text,p_hari date,p_ref text,p_currency text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;r lajur.event_nonstok_kandidat%ROWTYPE;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_id IS NULL OR p_key IS NULL OR p_id=p_key OR p_aset IS NULL OR p_pemasok IS NULL
 OR p_jenis IS NULL OR p_jenis NOT IN('pesanan','langsung') OR p_currency IS DISTINCT FROM 'IDR'
 OR p_ref IS NULL OR length(btrim(p_ref)) NOT BETWEEN 1 AND 240 OR p_ref~'[[:cntrl:]]'
 OR(p_jenis='pesanan' AND(p_hari IS NULL OR NOT isfinite(p_hari) OR p_hari>CURRENT_DATE))OR(p_jenis='langsung' AND p_hari IS NOT NULL)
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa lingkup satu aset satu pemasok IDR dan dokumen komersial';END IF;
 payload:=jsonb_build_object('perolehan',p_id,'aset',p_aset,'pemasok',p_pemasok,'jenis',p_jenis,'tanggal',p_hari,'referensi',p_ref,'mata_uang',p_currency);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'perolehan',payload,p_id);
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/request/'||t::text||'/'||p_key::text,0));
 SELECT * INTO r FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.pengguna_id,r.payload) IS DISTINCT FROM(a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request berbeda';END IF;RETURN r.perolehan_id;
 END IF;
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p_id::text,0));
 PERFORM 1 FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_aset)FOR SHARE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,p_pemasok)AND aktif AND 'pemasok'=ANY(tipe)FOR SHARE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 INSERT INTO lajur.perolehan_nonstok_kandidat VALUES(t,p_id,p_aset,p_pemasok,p_jenis,p_hari,p_ref,p_currency,NULL,NULL);
 INSERT INTO lajur.event_nonstok_kandidat(perusahaan_id,id,perolehan_id,permintaan_id,pengguna_id,jenis,jumlah,bisnis,payload,snapshot)
 VALUES(t,p_id,p_id,p_key,a,'buat',0,p_id::text,payload,payload);
 RETURN p_id;
END $$;

CREATE FUNCTION lajur.saldo_nonstok_kandidat(p_id uuid)RETURNS jsonb LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 WITH e AS(SELECT x.* FROM lajur.event_nonstok_kandidat x WHERE x.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND x.perolehan_id=p_id
 AND x.jenis NOT IN('buat','balik')AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat z WHERE(z.perusahaan_id,z.asal_id)=(x.perusahaan_id,x.id)))
 SELECT jsonb_build_object('dp',coalesce(sum(jumlah)FILTER(WHERE jenis='dp'),0)-coalesce(sum(jumlah)FILTER(WHERE jenis='alokasi'),0),
 'utang',coalesce(sum(jumlah)FILTER(WHERE jenis='akui'),0)-coalesce(sum(jumlah)FILTER(WHERE jenis IN('alokasi','bayar')),0),
 'aset',coalesce(sum(jumlah)FILTER(WHERE jenis='akui'),0),
 'kas_keluar',coalesce(sum(jumlah)FILTER(WHERE jenis IN('dp','bayar')),0),
 'akui_aktif',count(*)FILTER(WHERE jenis='akui'),'pemakaian_aktif',count(*)FILTER(WHERE jenis IN('alokasi','bayar')))FROM e
$$;

CREATE FUNCTION lajur.snapshot_nonstok_kandidat(p_id uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h lajur.perolehan_nonstok_kandidat%ROWTYPE;asset lajur.aset_register%ROWTYPE;
 profile lajur.profil_nonstok_kandidat%ROWTYPE;src lajur.event_nonstok_kandidat%ROWTYPE;dp_src lajur.event_nonstok_kandidat%ROWTYPE;used_dp numeric;
 balance jsonb;periods jsonb;history jsonb;hari date;nominal bigint;cash text;business text;debit text;credit text;allowed text[];k text;invoice_day date;proof jsonb;control_day date;blocked boolean;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 SELECT * INTO h FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id);
 IF h.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 SELECT * INTO STRICT asset FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,h.aset_id);
 SELECT perusahaan_id,akun_aset,akun_dp,akun_utang,'tanpa_ppn_biaya_bunga',referensi INTO profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,h.aset_id)ORDER BY revisi DESC LIMIT 1;
 IF profile.perusahaan_id IS NULL OR profile.scope<>'tanpa_ppn_biaya_bunga' THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan dan lingkup pokok sintetis belum tersedia; bukan bebas PPN';END IF;
 IF asset.mode='dengan'AND coalesce((SELECT akun_beban IS NOT NULL AND akun_akumulasi IS NOT NULL FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,h.aset_id)ORDER BY revisi DESC LIMIT 1),false)IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Lengkapi akun penyusutan untuk aset Dengan Penyusutan sebelum transaksi';END IF;
 IF p_event IS NULL OR p_event=p_id OR p_aksi IS NULL OR p_aksi NOT IN('dp','akui','alokasi','bayar','balik')OR p_data IS NULL OR jsonb_typeof(p_data)<>'object'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tindakan nonstok tidak sesuai';END IF;
 allowed:=CASE WHEN p_aksi IN('dp','bayar')THEN ARRAY['tanggal','jumlah','akun_kas','bukti']
 WHEN p_aksi='akui'THEN ARRAY['tanggal','jumlah','nomor_tagihan','tanggal_tagihan','bukti','scope_pajak','bunga','biaya','penerimaan_id']
 WHEN p_aksi='alokasi'THEN ARRAY['tanggal','jumlah','bukti','dp_sumber']ELSE ARRAY['bukti']END;
 IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field tidak sesuai; tidak ada field jadwal buku atau fiskal';END IF;
 FOREACH k IN ARRAY allowed LOOP
 IF jsonb_typeof(p_data->k)<>'string' OR(p_data->>k)~'[[:cntrl:]]' OR length(p_data->>k)>240 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian harus teks terkontrol';END IF;END LOOP;
 business:=btrim(p_data->>'bukti');IF business=''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bukti kejadian wajib';END IF;
 balance:=lajur.saldo_nonstok_kandidat(p_id);
 IF(balance->>'dp')::numeric<0 OR(balance->>'utang')::numeric<0 OR(balance->>'akui_aktif')::int>1 THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rekonsiliasi subledger tidak sesuai';END IF;
 IF p_aksi='balik' THEN
  SELECT * INTO src FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id,perolehan_id)=(t,p_asal,p_id);
  IF src.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF src.jenis IN('buat','balik')OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,asal_id)=(t,src.id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber sudah dibalik atau tidak dapat dibalik';END IF;
  IF src.jenis='akui'AND to_regclass('lajur.entry_susut_kandidat')IS NOT NULL THEN
   EXECUTE 'SELECT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE perusahaan_id=$1 AND aset_id=$2)'INTO blocked USING t,asset.id;
   IF blocked THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan punya entry penyusutan; koreksi berotorisasi diperlukan';END IF;
  END IF;
  IF src.jenis='akui'AND((balance->>'pemakaian_aktif')::int>0 OR asset.tanggal_mulai IS NOT NULL)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Selesaikan dependensi pengakuan melalui pembalik berjejak dahulu';END IF;
  IF src.jenis='dp'AND EXISTS(SELECT FROM lajur.event_nonstok_kandidat e WHERE(e.perusahaan_id,e.dp_id,e.jenis)=(t,src.id,'alokasi')AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat z WHERE(z.perusahaan_id,z.asal_id)=(t,e.id))) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP masih terpakai; balik alokasi dahulu';END IF;
  hari:=src.tanggal;nominal:=src.jumlah;
 ELSE
  IF p_asal IS NOT NULL OR(p_data->>'tanggal')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR(p_data->>'jumlah')!~'^[1-9][0-9]{0,14}$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal dan nilai minor harus eksplisit';END IF;
  hari:=(p_data->>'tanggal')::date;nominal:=(p_data->>'jumlah')::bigint;
  IF nominal>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai melampaui batas jurnal';END IF;
 END IF;
 IF NOT isfinite(hari)OR hari>CURRENT_DATE THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal kejadian tidak sah';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods
 FROM lajur.periode WHERE perusahaan_id=t AND hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal sumber harus dalam tepat satu periode terbuka; tidak dipindahkan';END IF;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,h.pemasok_id)AND aktif AND 'pemasok'=ANY(tipe);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok tidak aktif';END IF;
 IF p_aksi='dp' THEN debit:=profile.akun_dp;cash:=p_data->>'akun_kas';credit:=cash;
 ELSIF p_aksi='akui' THEN
  IF asset.tanggal_tiba IS NULL OR asset.tanggal_mulai IS NOT NULL OR(balance->>'akui_aktif')::int<>0 THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Butuh bukti aset diterima/dikuasai dan belum ada pengakuan aktif';END IF;
  proof:=lajur.bukti_aktif_aset_kandidat(p_id,(p_data->>'penerimaan_id')::uuid);
  IF proof IS NULL OR proof->'audit'->>'status'IS DISTINCT FROM 'diterima'
   OR proof->'audit'->'payload'->'data'->>'penguasaan'IS DISTINCT FROM 'terverifikasi'
   OR(proof->'bukti'->>'aset_id')::uuid IS DISTINCT FROM h.aset_id OR(proof->'bukti'->>'pemasok_id')::uuid IS DISTINCT FROM h.pemasok_id THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Butuh bukti serah terima diterima dan penguasaan terverifikasi; tanggal tiba saja tidak cukup';END IF;
  control_day:=(proof->'audit'->'payload'->'data'->>'tanggal_penguasaan')::date;
  IF control_day IS NULL OR hari<control_day THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal pengakuan harus eksplisit dan tidak mendahului penguasaan pada skenario';END IF;
  IF p_data->>'scope_pajak' IS DISTINCT FROM 'tanpa_ppn_biaya_bunga' OR p_data->>'bunga' IS DISTINCT FROM '0' OR p_data->>'biaya' IS DISTINCT FROM '0' THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pajak/bunga/biaya belum dipetakan. Ditahan, bukan bebas PPN';END IF;
  IF(p_data->>'tanggal_tagihan')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR length(btrim(p_data->>'nomor_tagihan')) NOT BETWEEN 1 AND 120 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bukti tagihan pokok diperlukan';END IF;
  invoice_day:=(p_data->>'tanggal_tagihan')::date;
  IF invoice_day<asset.tanggal_tiba OR hari<greatest(invoice_day,asset.tanggal_tiba) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan sebelum barang atau tanggal pengakuan salah ditahan';END IF;
  IF h.nomor_tagihan IS NOT NULL AND(h.nomor_tagihan,h.tanggal_tagihan)IS DISTINCT FROM(btrim(p_data->>'nomor_tagihan'),invoice_day)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perubahan identitas/tanggal invoice memerlukan kontrak koreksi lain';END IF;
  debit:=profile.akun_aset;credit:=profile.akun_utang;
 ELSIF p_aksi IN('alokasi','bayar')THEN
  IF(balance->>'akui_aktif')::int<>1 OR nominal>(balance->>'utang')::bigint THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi/pembayaran harus ke pengakuan aktif dan tidak melebihi sisa utang';END IF;
  SELECT * INTO STRICT src FROM lajur.event_nonstok_kandidat e WHERE(e.perusahaan_id,e.perolehan_id,e.jenis)=(t,p_id,'akui')
   AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat z WHERE(z.perusahaan_id,z.asal_id)=(t,e.id));
  IF hari<src.tanggal THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Settlement mendahului pengakuan ditahan';END IF;
  debit:=profile.akun_utang;
  IF p_aksi='alokasi'THEN
   IF nominal>(balance->>'dp')::bigint THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP tidak cukup atau telah dialokasikan';END IF;
   SELECT * INTO dp_src FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id,perolehan_id,jenis)=(t,(p_data->>'dp_sumber')::uuid,p_id,'dp');
   IF dp_src.id IS NULL OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,asal_id)=(t,dp_src.id))OR hari<dp_src.tanggal THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber DP aktif/tanggal tidak sesuai';END IF;
   SELECT coalesce(sum(e.jumlah),0)INTO used_dp FROM lajur.event_nonstok_kandidat e WHERE(e.perusahaan_id,e.dp_id,e.jenis)=(t,dp_src.id,'alokasi')AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat z WHERE(z.perusahaan_id,z.asal_id)=(t,e.id));
   IF nominal>dp_src.jumlah-used_dp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber DP sudah terpakai';END IF;
   credit:=profile.akun_dp;
  ELSE cash:=p_data->>'akun_kas';credit:=cash;END IF;
 END IF;
 -- Reuse canonical account validator for cash/AP. Asset/advance must be distinct noncash debit leaves.
 IF NOT lajur.akun_biaya_terutang_sesuai(t,profile.akun_utang,'utang')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun utang tidak sesuai';END IF;
 IF cash IS NOT NULL AND NOT lajur.akun_biaya_terutang_sesuai(t,cash,'kas')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilih kas/bank kanonis aktif';END IF;
 FOREACH k IN ARRAY ARRAY[profile.akun_aset,profile.akun_dp]LOOP
  IF NOT lajur._akun_aset_nonkas62(t,k)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan aset/uang muka tidak sesuai';END IF;
 END LOOP;
 SELECT coalesce(jsonb_agg(jsonb_build_array(id,jenis,asal_id,jumlah,tanggal,payload,snapshot)ORDER BY waktu,id),'[]')INTO history
 FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,perolehan_id)=(t,p_id);
 RETURN jsonb_build_object('perusahaan',t,'aktor',a,'perolehan',to_jsonb(h),'aset',to_jsonb(asset),'profil',to_jsonb(profile),'profil_revisi',(SELECT max(revisi)FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,h.aset_id)),
 'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,'tanggal',hari,'jumlah',nominal,'bisnis',business,'debit',debit,'kredit',credit,
 'penerimaan',proof,'saldo',balance,'sumber_dp',to_jsonb(dp_src),'periode',periods,'histori',encode(sha256(convert_to(history::text,'UTF8')),'hex'));
END $$;

CREATE FUNCTION lajur.simpan_nonstok_kandidat(p_id uuid,p_event uuid,p_key uuid,p_aksi text,p_data jsonb,p_asal uuid,p_fp text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;snap jsonb;r lajur.event_nonstok_kandidat%ROWTYPE;src lajur.event_nonstok_kandidat%ROWTYPE;profile lajur.profil_nonstok_kandidat%ROWTYPE;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_key IS NULL OR p_event IS NULL OR p_event=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Request dan fingerprint wajib';END IF;
 payload:=jsonb_build_object('perolehan',p_id,'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,'fingerprint',p_fp);
 PERFORM lajur._mulai_request_keuangan_aset62(p_key,'nonstok',payload,p_event);
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/request/'||t::text||'/'||p_key::text,0));
 SELECT * INTO r FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.pengguna_id,r.payload)IS DISTINCT FROM(a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN r.id;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed' THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Posting baru memerlukan READ COMMITTED; snapshot lama ditolak';
 END IF;
 PERFORM lajur._kontrak_aset62();
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p_id::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id)FOR UPDATE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 -- Lock the same source/master/account/period objects used in snapshot and canonical posting.
 PERFORM 1 FROM lajur.aset_register a JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.aset_id)=(a.perusahaan_id,a.id)
 WHERE(h.perusahaan_id,h.id)=(t,p_id)FOR SHARE OF a;
 PERFORM 1 FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,(SELECT aset_id FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id)))ORDER BY revisi FOR SHARE;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(SELECT pemasok_id FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id)))FOR SHARE;
 snap:=lajur.snapshot_nonstok_kandidat(p_id,p_event,p_aksi,p_data,p_asal);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo/bukti/akun/periode berubah. Tinjau ulang; isian tetap';END IF;
 IF EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_event))OR EXISTS(SELECT FROM lajur.jurnal WHERE id=p_event)OR EXISTS(SELECT FROM lajur.draf WHERE id=p_event)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas event telah dipakai';END IF;
 -- A new nonce cannot repeat an already-recorded cash/business event.
 IF EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,jenis,bisnis)=(t,p_aksi,snap->>'bisnis'))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti event bisnis sudah dipakai';END IF;
 IF p_aksi='balik'THEN
  SELECT * INTO STRICT src FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_asal);
  PERFORM lajur.balik_jurnal_berjejak(src.jurnal_id,p_event,p_key,src.tanggal,'Pembalik aset nonstok sintetis · '||(snap->>'bisnis'));
 ELSE
  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(p_event,t,a,'Aset nonstok sintetis · '||p_aksi||' · '||(snap->>'bisnis'),
  jsonb_build_array(jsonb_build_object('akun',snap->>'debit','debit',(snap->>'jumlah')::bigint,'kredit',0),jsonb_build_object('akun',snap->>'kredit','debit',0,'kredit',(snap->>'jumlah')::bigint)));
  PERFORM lajur.posting_draf(p_event,1,(snap->>'tanggal')::date,p_key);
 END IF;
 IF p_aksi='akui'THEN
  UPDATE lajur.perolehan_nonstok_kandidat SET nomor_tagihan=btrim(p_data->>'nomor_tagihan'),tanggal_tagihan=(p_data->>'tanggal_tagihan')::date
  WHERE(perusahaan_id,id)=(t,p_id)AND nomor_tagihan IS NULL;
 END IF;
 INSERT INTO lajur.event_nonstok_kandidat(perusahaan_id,id,perolehan_id,permintaan_id,pengguna_id,jenis,asal_id,dp_id,tanggal,jumlah,bisnis,jurnal_id,payload,snapshot,penerimaan_id,penerimaan_audit_id)
 VALUES(t,p_event,p_id,p_key,a,p_aksi,p_asal,CASE WHEN p_aksi='alokasi'THEN(p_data->>'dp_sumber')::uuid END,(snap->>'tanggal')::date,(snap->>'jumlah')::bigint,snap->>'bisnis',p_event,payload,snap,CASE WHEN p_aksi='akui'THEN(p_data->>'penerimaan_id')::uuid END,CASE WHEN p_aksi='akui'THEN(snap->'penerimaan'->'audit'->>'id')::uuid END);
 PERFORM lajur._selesai_request_keuangan_aset62(p_key,'nonstok',payload,p_event);
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur._konteks_nonstok_kandidat(),lajur.buat_perolehan_nonstok_kandidat(uuid,uuid,uuid,uuid,text,date,text,text),
 lajur.saldo_nonstok_kandidat(uuid),lajur.snapshot_nonstok_kandidat(uuid,uuid,text,jsonb,uuid),lajur.simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)FROM PUBLIC;


-- Audited private source aset_penerimaan.sql SHA256 3f57f2f3b4f00a1fa66d84c38726d7ce8749fcf74045539b17d4c77ab01f1d1c
-- Isolated evidence contract; document acceptance is nonposting and not tax policy.
CREATE TABLE lajur.bukti_penerimaan_aset_kandidat(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,perolehan_id uuid NOT NULL,aset_id uuid NOT NULL,pemasok_id uuid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('bast','serah_terima')),nomor text NOT NULL CHECK(length(nomor)BETWEEN 1 AND 120),
 digest text NOT NULL CHECK(digest~'^[0-9a-f]{64}$'),tanggal_serah_terima date NOT NULL,tanggal_diterima date NOT NULL,
 referensi text NOT NULL CHECK(length(referensi)BETWEEN 1 AND 240),mengganti_id uuid,dokumen_akar_id uuid NOT NULL,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,mengganti_id),
 FOREIGN KEY(perusahaan_id,perolehan_id)REFERENCES lajur.perolehan_nonstok_kandidat(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pemasok_id)REFERENCES lajur.kontak(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,mengganti_id)REFERENCES lajur.bukti_penerimaan_aset_kandidat(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,dokumen_akar_id)REFERENCES lajur.bukti_penerimaan_aset_kandidat(perusahaan_id,id),
 CHECK(isfinite(tanggal_serah_terima)AND isfinite(tanggal_diterima)AND tanggal_diterima>=tanggal_serah_terima),CHECK(id IS DISTINCT FROM mengganti_id)
);
CREATE INDEX cari_digest_bukti_aset_kandidat ON lajur.bukti_penerimaan_aset_kandidat(perusahaan_id,perolehan_id,digest);
CREATE TABLE lajur.audit_penerimaan_aset_kandidat(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,bukti_id uuid NOT NULL,perolehan_id uuid NOT NULL,permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),revisi integer NOT NULL CHECK(revisi>0),
 aksi text NOT NULL CHECK(aksi IN('catat','terima','review','tolak','cabut')),status text NOT NULL CHECK(status IN('draf','diterima','ditolak','dicabut')),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,bukti_id,revisi),UNIQUE(perusahaan_id,bukti_id,id),
 FOREIGN KEY(perusahaan_id,bukti_id)REFERENCES lajur.bukti_penerimaan_aset_kandidat(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,perolehan_id)REFERENCES lajur.perolehan_nonstok_kandidat(perusahaan_id,id)
);
DO $$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['bukti_penerimaan_aset_kandidat','audit_penerimaan_aset_kandidat']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC',n);
 END LOOP;
END $$;
ALTER TABLE lajur.event_nonstok_kandidat ADD COLUMN penerimaan_id uuid,ADD COLUMN penerimaan_audit_id uuid;
ALTER TABLE lajur.event_nonstok_kandidat ADD CONSTRAINT bukti_pengakuan_fk FOREIGN KEY(perusahaan_id,penerimaan_id,penerimaan_audit_id)REFERENCES lajur.audit_penerimaan_aset_kandidat(perusahaan_id,bukti_id,id);
-- Retain old candidate receipts untouched; enforce typed evidence for every new recognition.
ALTER TABLE lajur.event_nonstok_kandidat ADD CONSTRAINT bukti_pengakuan_baru CHECK((jenis='akui'AND penerimaan_id IS NOT NULL AND penerimaan_audit_id IS NOT NULL)OR(jenis<>'akui'AND penerimaan_id IS NULL AND penerimaan_audit_id IS NULL))NOT VALID;
CREATE FUNCTION lajur.bukti_aktif_aset_kandidat(p_perolehan uuid,p_bukti uuid)RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('bukti',to_jsonb(b),'audit',to_jsonb(a))
 FROM lajur.bukti_penerimaan_aset_kandidat b JOIN LATERAL(SELECT e.* FROM lajur.audit_penerimaan_aset_kandidat e
 WHERE(e.perusahaan_id,e.bukti_id)=(b.perusahaan_id,b.id)ORDER BY revisi DESC LIMIT 1)a ON true
 WHERE(b.perusahaan_id,b.perolehan_id,b.id)=((SELECT perusahaan_id FROM lajur.konteks()),p_perolehan,p_bukti)
$$;
CREATE FUNCTION lajur.simpan_penerimaan_aset_kandidat(p_perolehan uuid,p_id uuid,p_event uuid,p_key uuid,p_revisi integer,p_aksi text,p_data jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h lajur.perolehan_nonstok_kandidat%ROWTYPE;b lajur.bukti_penerimaan_aset_kandidat%ROWTYPE;
 prior lajur.audit_penerimaan_aset_kandidat%ROWTYPE;r lajur.audit_penerimaan_aset_kandidat%ROWTYPE;
 payload jsonb;allowed text[];k text;state text;handover date;received date;control_day date;source uuid;root_doc uuid;old_state jsonb;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_perolehan IS NULL OR p_id IS NULL OR p_event IS NULL OR p_key IS NULL OR p_id=p_event OR p_id=p_key OR p_event=p_key
 OR p_revisi IS NULL OR p_revisi<0 OR p_aksi IS NULL OR p_aksi NOT IN('catat','terima','review','tolak','cabut')OR p_data IS NULL OR jsonb_typeof(p_data)<>'object'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas bukti tidak sesuai';END IF;
 allowed:=CASE WHEN p_aksi='catat'THEN ARRAY['jenis','nomor','digest','tanggal_serah_terima','tanggal_diterima','referensi','mengganti']
 WHEN p_aksi IN('terima','review')THEN ARRAY['penguasaan','tanggal_penguasaan','referensi_review']ELSE ARRAY['alasan']END;
 IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field bukti tidak sesuai; tidak menerima tanggal pengakuan atau mulai';END IF;
 FOREACH k IN ARRAY allowed LOOP
  IF jsonb_typeof(p_data->k)IS DISTINCT FROM 'string'OR(p_data->>k)~'[[:cntrl:]]'OR length(p_data->>k)>240 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian bukti tidak sah';END IF;
 END LOOP;
 payload:=jsonb_build_object('perolehan',p_perolehan,'bukti',p_id,'event',p_event,'revisi',p_revisi,'aksi',p_aksi,'data',p_data);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'penerimaan',payload,p_event);
 SELECT * INTO r FROM lajur.audit_penerimaan_aset_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.pengguna_id,r.payload)IS DISTINCT FROM(a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request bukti berbeda';END IF;RETURN r.id;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bukti baru wajib READ COMMITTED';END IF;
 -- Same acquisition lock as recognition/reversal: evidence cannot be revoked concurrently with posting.
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p_perolehan::text,0));
 SELECT * INTO h FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_perolehan)FOR UPDATE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 SELECT * INTO b FROM lajur.bukti_penerimaan_aset_kandidat WHERE(perusahaan_id,id)=(t,p_id);
 IF p_aksi='catat'THEN
  IF b.id IS NOT NULL OR p_revisi<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas bukti sudah ada';END IF;
  IF p_data->>'jenis'NOT IN('bast','serah_terima')OR length(btrim(p_data->>'nomor'))NOT BETWEEN 1 AND 120 OR p_data->>'digest'!~'^[0-9a-f]{64}$'
  OR length(btrim(p_data->>'referensi'))NOT BETWEEN 1 AND 240 OR p_data->>'tanggal_serah_terima'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p_data->>'tanggal_diterima'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
  THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Dokumen, digest dan tanggal fakta eksplisit diperlukan';END IF;
  handover:=(p_data->>'tanggal_serah_terima')::date;received:=(p_data->>'tanggal_diterima')::date;
  IF NOT isfinite(handover)OR NOT isfinite(received)OR handover>CURRENT_DATE OR received>CURRENT_DATE OR received<handover THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal bukti tidak sah';END IF;
  source:=nullif(p_data->>'mengganti','')::uuid;
  IF source IS NOT NULL THEN
   old_state:=lajur.bukti_aktif_aset_kandidat(p_perolehan,source);
   IF old_state IS NULL OR old_state->'audit'->>'status'NOT IN('dicabut','ditolak')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi harus merujuk bukti ditolak/dicabut pada pembelian yang sama';END IF;
  END IF;
  root_doc:=CASE WHEN source IS NULL THEN p_id ELSE(old_state->'bukti'->>'dokumen_akar_id')::uuid END;
  IF EXISTS(SELECT FROM lajur.bukti_penerimaan_aset_kandidat x WHERE(x.perusahaan_id,x.perolehan_id,x.digest)=(t,p_perolehan,p_data->>'digest')AND(source IS NULL OR x.dokumen_akar_id<>root_doc))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Digest sudah ada; koreksi wajib merujuk versi dokumen semula';END IF;
  INSERT INTO lajur.bukti_penerimaan_aset_kandidat VALUES(t,p_id,p_perolehan,h.aset_id,h.pemasok_id,p_data->>'jenis',btrim(p_data->>'nomor'),p_data->>'digest',handover,received,btrim(p_data->>'referensi'),source,root_doc);
  state:='draf';
 ELSE
  IF b.id IS NULL OR b.perolehan_id<>p_perolehan THEN RAISE NO_DATA_FOUND;END IF;
  SELECT * INTO STRICT prior FROM lajur.audit_penerimaan_aset_kandidat WHERE(perusahaan_id,bukti_id)=(t,p_id)ORDER BY revisi DESC LIMIT 1;
  IF prior.revisi<>p_revisi THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Revisi bukti berubah';END IF;
  IF p_aksi IN('terima','review')THEN
   IF(p_aksi='terima'AND prior.status<>'draf')OR(p_aksi='review'AND prior.status<>'diterima')OR p_data->>'penguasaan'NOT IN('belum_jelas','terverifikasi')OR length(btrim(p_data->>'referensi_review'))NOT BETWEEN 1 AND 240
   THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Review dan status bukti tidak sesuai';END IF;
   IF p_aksi='review'AND EXISTS(SELECT FROM lajur.event_nonstok_kandidat e WHERE(e.perusahaan_id,e.perolehan_id,e.jenis)=(t,p_perolehan,'akui')AND e.penerimaan_id=p_id AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat z WHERE(z.perusahaan_id,z.asal_id)=(t,e.id)))THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Review dipakai pengakuan aktif; balik pengakuan/dependensi dulu';END IF;
   IF p_data->>'penguasaan'='belum_jelas'THEN
    IF p_data->>'tanggal_penguasaan'<>''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Penguasaan belum jelas tidak menetapkan tanggal';END IF;
   ELSE
    IF p_data->>'tanggal_penguasaan'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal penguasaan harus eksplisit';END IF;
    control_day:=(p_data->>'tanggal_penguasaan')::date;
    IF NOT isfinite(control_day)OR control_day<b.tanggal_serah_terima OR control_day>CURRENT_DATE THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal penguasaan di luar skenario; perlu review';END IF;
   END IF;
   IF EXISTS(SELECT FROM lajur.bukti_penerimaan_aset_kandidat x WHERE x.perusahaan_id=t AND x.perolehan_id=p_perolehan AND x.id<>p_id AND lajur.bukti_aktif_aset_kandidat(p_perolehan,x.id)->'audit'->>'status'='diterima')THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sudah ada bukti diterima; koreksi harus berjejak';END IF;
   state:='diterima';
  ELSE
   IF length(btrim(p_data->>'alasan'))NOT BETWEEN 1 AND 240 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alasan wajib';END IF;
   IF p_aksi='tolak'THEN
    IF prior.status<>'draf'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Hanya draf dapat ditolak';END IF;state:='ditolak';
   ELSE
    IF prior.status<>'diterima'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Hanya bukti diterima dapat dicabut';END IF;
    IF EXISTS(SELECT FROM lajur.event_nonstok_kandidat e WHERE(e.perusahaan_id,e.perolehan_id,e.jenis)=(t,p_perolehan,'akui')AND e.penerimaan_id=p_id AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat z WHERE(z.perusahaan_id,z.asal_id)=(t,e.id)))THEN
     RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti dipakai pengakuan aktif; koreksi jurnal/dependensi dulu';END IF;state:='dicabut';
   END IF;
  END IF;
 END IF;
 INSERT INTO lajur.audit_penerimaan_aset_kandidat VALUES(t,p_event,p_id,p_perolehan,p_key,a,p_revisi+1,p_aksi,state,payload,CURRENT_TIMESTAMP);
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur.bukti_aktif_aset_kandidat(uuid,uuid),lajur.simpan_penerimaan_aset_kandidat(uuid,uuid,uuid,uuid,integer,text,jsonb)FROM PUBLIC;


-- Audited private source aset_penawaran.sql SHA256 ff41061d883dd672d363f1143c23261c4afc87c11d5cc049375c85ae614ba92f
-- Isolated nonposting extension of cf4fbeb. No GL/purchasing writer replacement.
CREATE TABLE lajur.penawaran_aset_kandidat(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,aset_id uuid NOT NULL,pemasok_id uuid NOT NULL,
 nomor text NOT NULL CHECK(length(nomor) BETWEEN 1 AND 120),tanggal date NOT NULL,berlaku_sampai date,
 uraian text NOT NULL CHECK(length(uraian) BETWEEN 1 AND 1000),nilai bigint NOT NULL CHECK(nilai BETWEEN 1 AND 100000000000000),
 mata_uang text NOT NULL CHECK(mata_uang='IDR'),
 PRIMARY KEY(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pemasok_id)REFERENCES lajur.kontak(perusahaan_id,id),
 CHECK(isfinite(tanggal)AND(berlaku_sampai IS NULL OR(isfinite(berlaku_sampai)AND berlaku_sampai>=tanggal)))
);
CREATE UNIQUE INDEX nomor_penawaran_aset_kandidat ON lajur.penawaran_aset_kandidat(perusahaan_id,pemasok_id,lower(nomor));
CREATE TABLE lajur.audit_penawaran_aset_kandidat(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,penawaran_id uuid NOT NULL,permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),revisi integer NOT NULL CHECK(revisi>0),
 aksi text NOT NULL CHECK(aksi IN('tambah','setujui','pesan','tutup','batal')),
 status text NOT NULL CHECK(status IN('draf','disetujui','dipesan','ditutup','dibatalkan')),
 alasan text NOT NULL CHECK(length(alasan) BETWEEN 1 AND 240),payload jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,penawaran_id,revisi),
 FOREIGN KEY(perusahaan_id,penawaran_id)REFERENCES lajur.penawaran_aset_kandidat(perusahaan_id,id)
);
CREATE TABLE lajur.asal_pesanan_aset_kandidat(
 perusahaan_id uuid NOT NULL,penawaran_id uuid NOT NULL,perolehan_id uuid NOT NULL,revisi_disetujui integer NOT NULL,
 PRIMARY KEY(perusahaan_id,perolehan_id),UNIQUE(perusahaan_id,penawaran_id),
 FOREIGN KEY(perusahaan_id,penawaran_id)REFERENCES lajur.penawaran_aset_kandidat(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,perolehan_id)REFERENCES lajur.perolehan_nonstok_kandidat(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,penawaran_id,revisi_disetujui)REFERENCES lajur.audit_penawaran_aset_kandidat(perusahaan_id,penawaran_id,revisi)
);
DO $$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['penawaran_aset_kandidat','audit_penawaran_aset_kandidat','asal_pesanan_aset_kandidat']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC',n);
  EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
 END LOOP;
END $$;

CREATE FUNCTION lajur.simpan_penawaran_aset_kandidat(p_id uuid,p_event uuid,p_key uuid,p_revisi integer,p_aksi text,p_data jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;prior lajur.audit_penawaran_aset_kandidat%ROWTYPE;r lajur.audit_penawaran_aset_kandidat%ROWTYPE;
 h lajur.penawaran_aset_kandidat%ROWTYPE;payload jsonb;allowed text[];k text;state text;reason text;day date;expiry date;asset uuid;supplier uuid;order_id uuid;order_key uuid;lock_key uuid;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_id IS NULL OR p_event IS NULL OR p_key IS NULL OR p_id=p_event OR p_event=p_key OR p_id=p_key
 OR p_aksi IS NULL OR p_aksi NOT IN('tambah','setujui','pesan','tutup','batal')OR p_revisi IS NULL OR p_revisi<0
 OR p_data IS NULL OR jsonb_typeof(p_data)<>'object'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas dan tindakan penawaran tidak sesuai';END IF;
 allowed:=CASE WHEN p_aksi='tambah'THEN ARRAY['aset','pemasok','nomor','tanggal','berlaku_sampai','uraian','nilai','mata_uang','alasan']
 WHEN p_aksi='pesan'THEN ARRAY['perolehan','tanggal','referensi','alasan']ELSE ARRAY['alasan']END;
 IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field dokumen nonposting tidak sesuai';END IF;
 FOREACH k IN ARRAY allowed LOOP
  IF jsonb_typeof(p_data->k)IS DISTINCT FROM 'string'OR(p_data->>k)~'[[:cntrl:]]'OR length(p_data->>k)>1000
  THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian dokumen tidak sah';END IF;
 END LOOP;
 reason:=btrim(p_data->>'alasan');IF length(reason)NOT BETWEEN 1 AND 240 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bukti/alasan wajib';END IF;
 payload:=jsonb_build_object('penawaran',p_id,'event',p_event,'revisi',p_revisi,'aksi',p_aksi,'data',p_data);
 -- Reserve every request lock before taking any document lock. In particular a
 -- close request may use the derived child key; it must never wait on quote Q
 -- while this conversion holds Q and waits for that child key.
 IF p_aksi='pesan'THEN
  order_key:=md5('aset-order/'||p_key::text||'/'||p_id::text)::uuid;
  IF order_key=p_key THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas request turunan tidak sah';END IF;
  PERFORM lajur._kunci_request_aset62(t,ARRAY[p_key,order_key]);
 END IF;
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'penawaran',payload,p_event);
 -- Candidate request claim is taken before quote/acquisition locks.
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/request/'||t::text||'/'||p_key::text,0));
 SELECT * INTO r FROM lajur.audit_penawaran_aset_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.pengguna_id,r.payload)IS DISTINCT FROM(a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah terpakai';END IF;
  RETURN r.id;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Perubahan baru wajib READ COMMITTED';END IF;
 IF EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai pembelian';END IF;
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/quote/'||t::text||'/'||p_id::text,0));
 SELECT * INTO h FROM lajur.penawaran_aset_kandidat WHERE(perusahaan_id,id)=(t,p_id);
 IF p_aksi='tambah'THEN
  IF h.id IS NOT NULL OR p_revisi<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sudah ada';END IF;
  asset:=(p_data->>'aset')::uuid;supplier:=(p_data->>'pemasok')::uuid;
  IF p_data->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR(p_data->>'berlaku_sampai'<>''AND p_data->>'berlaku_sampai'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$')
   OR p_data->>'nilai'!~'^[1-9][0-9]{0,14}$'OR(p_data->>'nilai')::bigint>100000000000000
   OR p_data->>'mata_uang'IS DISTINCT FROM 'IDR'OR length(btrim(p_data->>'nomor'))NOT BETWEEN 1 AND 120
   OR length(btrim(p_data->>'uraian'))NOT BETWEEN 1 AND 1000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal, nilai dokumen dan sumber wajib';END IF;
  day:=(p_data->>'tanggal')::date;expiry:=nullif(p_data->>'berlaku_sampai','')::date;
  IF NOT isfinite(day)OR day>CURRENT_DATE OR(expiry IS NOT NULL AND(NOT isfinite(expiry)OR expiry<day))THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal penawaran tidak sah';END IF;
  PERFORM 1 FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,asset)FOR SHARE;
  IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
  PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,supplier)AND aktif AND 'pemasok'=ANY(tipe)FOR SHARE;
  IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
  INSERT INTO lajur.penawaran_aset_kandidat VALUES(t,p_id,asset,supplier,btrim(p_data->>'nomor'),day,expiry,btrim(p_data->>'uraian'),(p_data->>'nilai')::bigint,'IDR');
  state:='draf';
 ELSE
  IF h.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  SELECT * INTO STRICT prior FROM lajur.audit_penawaran_aset_kandidat WHERE(perusahaan_id,penawaran_id)=(t,p_id)ORDER BY revisi DESC LIMIT 1;
  IF p_revisi<>prior.revisi THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Revisi berubah; baca ulang';END IF;
  IF prior.status IN('ditutup','dibatalkan')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen final tidak dapat dilanjutkan';END IF;
  IF p_aksi='setujui'THEN
   IF prior.status<>'draf'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Hanya draf dapat disetujui';END IF;state:='disetujui';
  ELSIF p_aksi='pesan'THEN
   IF prior.status<>'disetujui'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perlu penawaran disetujui tanpa pesanan terdahulu';END IF;
   IF p_data->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal pesanan eksplisit wajib';END IF;
   day:=(p_data->>'tanggal')::date;order_id:=(p_data->>'perolehan')::uuid;
   IF NOT isfinite(day)OR day<h.tanggal OR day>CURRENT_DATE OR(h.berlaku_sampai IS NOT NULL AND day>h.berlaku_sampai)OR order_id=p_id OR order_id=p_event OR order_id=p_key
   THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau identitas pesanan tidak sah';END IF;
   -- Reuse sole acquisition writer. No DP/invoice/journal is created by conversion.
   PERFORM lajur.buat_perolehan_nonstok_kandidat(order_id,order_key,h.aset_id,h.pemasok_id,'pesanan',day,p_data->>'referensi','IDR');
   INSERT INTO lajur.asal_pesanan_aset_kandidat VALUES(t,p_id,order_id,prior.revisi);
   state:='dipesan';
  ELSIF p_aksi='tutup'THEN state:='ditutup';
  ELSIF p_aksi='batal'THEN
   IF prior.status='dipesan'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan sudah ada; pembatalan finansial bukan aksi dokumen';END IF;state:='dibatalkan';
  END IF;
 END IF;
 INSERT INTO lajur.audit_penawaran_aset_kandidat VALUES(t,p_event,p_id,p_key,a,p_revisi+1,p_aksi,state,reason,payload,CURRENT_TIMESTAMP);
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_penawaran_aset_kandidat(uuid,uuid,uuid,integer,text,jsonb)FROM PUBLIC;


-- Audited private source aset_susut.sql SHA256 bbaa280986d24bb317ce5cf394d92eea0a8c8c3dfc4d2c72dfd97db41decb585
-- Fresh disposable candidate only. Metadata plan/audit, NO depreciation entries/GL.
CREATE TABLE lajur.rencana_susut_aset_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,id uuid NOT NULL,pengakuan_id uuid NOT NULL,
 perolehan_id uuid NOT NULL,basis bigint NOT NULL CHECK(basis>0),tanggal_pengakuan date NOT NULL,
 tanggal_siap date NOT NULL,tanggal_mulai date NOT NULL,konfigurasi jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,aset_id),UNIQUE(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pengakuan_id)REFERENCES lajur.event_nonstok_kandidat(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,perolehan_id)REFERENCES lajur.perolehan_nonstok_kandidat(perusahaan_id,id)
);
CREATE TABLE lajur.audit_rencana_susut_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,id uuid NOT NULL,permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),aksi text NOT NULL CHECK(aksi IN('mulai','hentikan')),
 payload jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,aset_id,aksi),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.rencana_susut_aset_kandidat(perusahaan_id,aset_id)
);
DO $$DECLARE n text;BEGIN FOREACH n IN ARRAY ARRAY['rencana_susut_aset_kandidat','audit_rencana_susut_kandidat']LOOP
 EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
 EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
 EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
 EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
 EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC',n);
END LOOP;END $$;

CREATE FUNCTION lajur.simpan_rencana_susut_kandidat(p_asset uuid,p_event uuid,p_key uuid,p_action text,p_data jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;receipt lajur.audit_rencana_susut_kandidat%ROWTYPE;
 asset lajur.aset_register%ROWTYPE;source lajur.event_nonstok_kandidat%ROWTYPE;
 plan lajur.rencana_susut_aset_kandidat%ROWTYPE;allowed text[];k text;start_day date;effective date;life int;residual bigint;blocked boolean;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_asset IS NULL OR p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_action IS NULL OR p_action NOT IN('mulai','hentikan')OR p_data IS NULL OR jsonb_typeof(p_data)<>'object'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas rencana tidak sah';END IF;
 payload:=jsonb_build_object('aset',p_asset,'aksi',p_action,'data',p_data);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'penyusutan',payload,p_event);
 SELECT * INTO receipt FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.id,receipt.pengguna_id,receipt.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request rencana berbeda';END IF;
  RETURN receipt.id;
 END IF;
 allowed:=CASE WHEN p_action='mulai'THEN ARRAY['pengakuan_id','mulai','metode','umur_bulan','residu','prorata','kebijakan','alasan']ELSE ARRAY['efektif','kejadian','referensi','alasan','prorata']END;
 IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field rencana berbeda';END IF;
 FOREACH k IN ARRAY allowed LOOP
  IF jsonb_typeof(p_data->k)<>'string'OR length(p_data->>k)>240 OR(p_data->>k)~'[[:cntrl:]]'OR(p_data->>k)~U&'[\007F-\009F]'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian rencana wajib teks sah';END IF;
 END LOOP;
 IF length(btrim(p_data->>'alasan'))=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alasan wajib';END IF;
 -- Discover source, then take the same acquisition lock as recognition/reversal.
 IF p_action='mulai'THEN
  SELECT * INTO STRICT source FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,(p_data->>'pengakuan_id')::uuid);
 ELSE
  SELECT * INTO STRICT plan FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
  SELECT * INTO STRICT source FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,plan.pengakuan_id);
 END IF;
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||source.perolehan_id::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id,aset_id)=(t,source.perolehan_id,p_asset)FOR UPDATE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 SELECT * INTO STRICT asset FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;
 IF asset.mode<>'dengan'OR asset.tanggal_siap IS NULL OR source.jenis<>'akui'OR source.penerimaan_id IS NULL OR source.penerimaan_audit_id IS NULL
 OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,asal_id)=(t,source.id))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perlu pilihan Dengan, siap faktual dan pengakuan aktif berjejak';END IF;
 IF p_action='mulai'THEN
  IF EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Mulai sudah ditetapkan; koreksi memerlukan jalur audit baru';END IF;
  IF p_data->>'mulai'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p_data->>'umur_bulan'!~'^[0-9]{1,4}$'OR p_data->>'residu'!~'^[0-9]{1,15}$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal, umur dan residu eksplisit wajib';END IF;
  start_day:=(p_data->>'mulai')::date;life:=(p_data->>'umur_bulan')::int;residual:=(p_data->>'residu')::bigint;
  IF p_data->>'metode'<>'garis_lurus'OR p_data->>'prorata'<>'bulan_penuh'OR p_data->>'kebijakan'<>'buku_eksplisit'
  OR life NOT BETWEEN 1 AND 1200 OR residual<0 OR residual>=source.jumlah OR NOT isfinite(start_day)OR extract(day FROM start_day)<>1
  OR start_day<source.tanggal OR start_day<asset.tanggal_siap OR extract(year FROM start_day+make_interval(months=>life))>9999 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kombinasi fixture atau tanggal belum didukung; tanpa default HMU';END IF;
  IF(SELECT count(*)=1 AND bool_and(terbuka)FROM lajur.periode WHERE perusahaan_id=t AND awal<=start_day AND akhir>=start_day)IS NOT TRUE THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode mulai tertutup atau belum dibuat; jangan geser tanggal';END IF;
  INSERT INTO lajur.rencana_susut_aset_kandidat VALUES(t,p_asset,p_event,source.id,source.perolehan_id,source.jumlah,source.tanggal,asset.tanggal_siap,start_day,p_data);
 ELSE
  IF EXISTS(SELECT FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,aset_id,aksi)=(t,p_asset,'hentikan'))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penghentian permanen sudah ada; tidak ada lanjut/jeda';END IF;
  IF p_data->>'efektif'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal efektif eksplisit wajib';END IF;
  effective:=(p_data->>'efektif')::date;life:=(plan.konfigurasi->>'umur_bulan')::int;
  IF NOT isfinite(effective)OR effective>current_date OR effective<=plan.tanggal_mulai OR extract(day FROM effective)<>1 OR p_data->>'prorata'<>'batas_bulan'
  OR p_data->>'kejadian'<>'penghentian_permanen'OR length(btrim(p_data->>'referensi'))=0 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kejadian penghentian fixture tidak sah; perlu review Finance';END IF;
  IF to_regclass('lajur.entry_susut_kandidat')IS NOT NULL THEN
   EXECUTE 'SELECT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE perusahaan_id=$1 AND aset_id=$2 AND periode>=$3)'INTO blocked USING t,p_asset,effective;
   IF blocked THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penghentian melintasi entry; perlu koreksi berotorisasi, jurnal asli tetap';END IF;
  END IF;
  IF(SELECT count(*)=1 AND bool_and(terbuka)FROM lajur.periode WHERE perusahaan_id=t AND awal<=effective AND akhir>=effective)IS NOT TRUE THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode penghentian tertutup; jangan backdate';END IF;
 END IF;
 INSERT INTO lajur.audit_rencana_susut_kandidat VALUES(t,p_asset,p_event,p_key,a,p_action,payload,current_timestamp);
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_rencana_susut_kandidat(uuid,uuid,uuid,text,jsonb)FROM PUBLIC;


-- Audited private source aset_susut_posting.sql SHA256 db339759810820ec5c44e68397fada8e526d2dbbbbcf94f94bbcc6eb2f57dd8e
-- ISOLATED DISPOSABLE FIXTURE ONLY. Reuses existing canonical posting_draf;
-- no changes to shared ledger, numbering, operator, registry or hosted grants.
CREATE TABLE lajur.profil_susut_posting_kandidat(
 perusahaan_id uuid PRIMARY KEY REFERENCES lajur.perusahaan(id),akun_beban text NOT NULL,akun_akumulasi text NOT NULL,
 scope text NOT NULL,referensi text NOT NULL CHECK(length(referensi)>0),CHECK(akun_beban<>akun_akumulasi),
 FOREIGN KEY(perusahaan_id,akun_beban)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_akumulasi)REFERENCES lajur.rekening(perusahaan_id,kode)
);
CREATE TABLE lajur.review_susut_posting_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi>0),
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),payload jsonb NOT NULL,binding jsonb NOT NULL,
 waktu timestamptz NOT NULL DEFAULT current_timestamp,PRIMARY KEY(perusahaan_id,id),
 UNIQUE(perusahaan_id,aset_id,revisi),UNIQUE(perusahaan_id,aset_id,id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.rencana_susut_aset_kandidat(perusahaan_id,aset_id)
);
CREATE TABLE lajur.entry_susut_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,periode date NOT NULL,id uuid NOT NULL,permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),review_id uuid NOT NULL,jurnal_id uuid NOT NULL,
 tanggal date NOT NULL,jumlah bigint NOT NULL CHECK(jumlah>0),payload jsonb NOT NULL,snapshot jsonb NOT NULL,
 waktu timestamptz NOT NULL DEFAULT current_timestamp,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,aset_id,periode),UNIQUE(perusahaan_id,permintaan_id),
 CHECK(jurnal_id=id AND id<>permintaan_id),CHECK(isfinite(periode)AND extract(day FROM periode)=1),CHECK(tanggal=(periode+interval'1 month'-interval'1 day')::date),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.rencana_susut_aset_kandidat(perusahaan_id,aset_id),
 FOREIGN KEY(perusahaan_id,aset_id,review_id)REFERENCES lajur.review_susut_posting_kandidat(perusahaan_id,aset_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id)
);
DO $$DECLARE n text;BEGIN FOREACH n IN ARRAY ARRAY['profil_susut_posting_kandidat','review_susut_posting_kandidat','entry_susut_kandidat']LOOP
 EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
 EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
 EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
 EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC',n);
END LOOP;END $$;

CREATE FUNCTION lajur.binding_susut_posting_kandidat(p_asset uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;p lajur.rencana_susut_aset_kandidat%ROWTYPE;s lajur.event_nonstok_kandidat%ROWTYPE;
 asset lajur.aset_register%ROWTYPE;profile lajur.profil_susut_posting_kandidat%ROWTYPE;activation jsonb;proof jsonb;source_gl jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 SELECT * INTO STRICT asset FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset);
 SELECT * INTO STRICT s FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p.pengakuan_id);
 IF asset.mode<>'dengan'OR asset.tanggal_siap IS DISTINCT FROM p.tanggal_siap OR s.jenis<>'akui'OR s.penerimaan_id IS NULL OR s.penerimaan_audit_id IS NULL
 OR(s.jumlah,s.tanggal,s.perolehan_id)IS DISTINCT FROM(p.basis,p.tanggal_pengakuan,p.perolehan_id)
 OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,asal_id)=(t,s.id))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan, pilihan atau kesiapan berubah; review Finance diperlukan';END IF;
 IF NOT EXISTS(SELECT FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id,aset_id,mata_uang)=(t,s.perolehan_id,p_asset,'IDR'))THEN RAISE NO_DATA_FOUND;END IF;
 proof:=lajur.bukti_aktif_aset_kandidat(s.perolehan_id,s.penerimaan_id);
 IF proof IS NULL OR(proof->'audit'->>'id')::uuid IS DISTINCT FROM s.penerimaan_audit_id OR proof->'audit'->>'status'IS DISTINCT FROM'diterima'THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti pengakuan berubah; posting ditahan';END IF;
 SELECT perusahaan_id,akun_beban,akun_akumulasi,'garis_lurus_bulan_penuh',referensi INTO profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,p_asset)ORDER BY revisi DESC LIMIT 1;
 IF profile.perusahaan_id IS NULL OR profile.scope<>'garis_lurus_bulan_penuh'THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kebijakan/akun belum ditetapkan; bukan default HMU';END IF;
 IF NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode,r.kategori,r.saldo_normal)=(t,profile.akun_beban,'beban','debit')AND r.aktif
 AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(t,r.kode)AND z.aktif))OR NOT EXISTS(
 SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode,r.kategori,r.saldo_normal)=(t,profile.akun_akumulasi,'aset','kredit')AND r.aktif
 AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(t,r.kode)AND z.aktif))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan beban/akumulasi aktif dan leaf diperlukan';END IF;
 SELECT to_jsonb(x)INTO STRICT activation FROM lajur.audit_rencana_susut_kandidat x WHERE(perusahaan_id,aset_id,aksi)=(t,p_asset,'mulai');
 SELECT jsonb_build_object('header',to_jsonb(j),'baris',(SELECT jsonb_agg(to_jsonb(b)ORDER BY urutan)FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,j.id)))INTO STRICT source_gl FROM lajur.jurnal j WHERE(j.perusahaan_id,j.id)=(t,s.jurnal_id);
 RETURN jsonb_build_object('plan',to_jsonb(p),'aset',jsonb_build_object('mode',asset.mode,'tanggal_tiba',asset.tanggal_tiba,'tanggal_siap',asset.tanggal_siap),'sumber',to_jsonb(s),'bukti',proof,'profil',to_jsonb(profile),'profil_revisi',(SELECT max(revisi)FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,p_asset)),'aktivasi_manual',activation,'jurnal_pengakuan',source_gl);
END $$;

CREATE FUNCTION lajur.snapshot_review_susut_kandidat(p_asset uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;b jsonb;rev int;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_nonstok_kandidat();
 b:=lajur.binding_susut_posting_kandidat(p_asset);
 SELECT coalesce(max(revisi),0)INTO rev FROM lajur.review_susut_posting_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 RETURN jsonb_build_object('binding',b,'fingerprint',encode(sha256(convert_to(b::text,'UTF8')),'hex'),'revisi',rev);
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_review_susut_kandidat(uuid)FROM PUBLIC;

CREATE FUNCTION lajur.review_susut_fixture(p_asset uuid,p_event uuid,p_key uuid,p_data jsonb)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;r lajur.review_susut_posting_kandidat%ROWTYPE;p lajur.rencana_susut_aset_kandidat%ROWTYPE;b jsonb;rev integer;k text;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_data IS NULL OR jsonb_typeof(p_data)<>'object'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Request review tidak sah';END IF;
 payload:=jsonb_build_object('aset',p_asset,'aksi','review_susut','data',p_data);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'posting_susut',payload,p_event);
 SELECT * INTO r FROM lajur.review_susut_posting_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.id,r.pengguna_id,r.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request review berbeda';END IF;RETURN r.id;
 END IF;
 IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM ARRAY['alasan','fingerprint','kebijakan','konfirmasi_aktivasi','konfirmasi_tanggal','referensi','revisi']THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field review tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['alasan','fingerprint','kebijakan','konfirmasi_aktivasi','konfirmasi_tanggal','referensi','revisi']LOOP
 IF jsonb_typeof(p_data->k)<>'string'OR length(p_data->>k)NOT BETWEEN 1 AND 240 OR(p_data->>k)~'[[:cntrl:]]'OR(p_data->>k)~U&'[\007F-\009F]'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Review wajib eksplisit';END IF;END LOOP;
 IF p_data->>'kebijakan'<>'garis_lurus_bulan_penuh'OR p_data->>'konfirmasi_tanggal'<>'ditinjau'OR p_data->>'konfirmasi_aktivasi'<>'ditinjau'OR p_data->>'revisi'!~'^[0-9]{1,6}$'OR btrim(p_data->>'alasan')=''OR btrim(p_data->>'referensi')=''THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Butuh review tanggal efektif dan aktivasi, serta kebijakan fixture eksplisit';END IF;
 SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p.perolehan_id::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p.perolehan_id)FOR UPDATE;
 PERFORM 1 FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;
 IF EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Review setelah posting memerlukan koreksi berotorisasi';END IF;
 SELECT coalesce(max(revisi),0)INTO rev FROM lajur.review_susut_posting_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 IF rev<>(p_data->>'revisi')::integer THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi review berubah';END IF;
 b:=lajur.binding_susut_posting_kandidat(p_asset);
 IF p_data->>'fingerprint'!~'^[0-9a-f]{64}$'OR encode(sha256(convert_to(b::text,'UTF8')),'hex')<>p_data->>'fingerprint'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Objek review berubah; tinjau ulang tanggal/kebijakan';END IF;
 INSERT INTO lajur.review_susut_posting_kandidat VALUES(t,p_asset,p_event,rev+1,p_key,a,payload,b,current_timestamp);
 RETURN p_event;
END $$;

CREATE FUNCTION lajur.snapshot_susut_posting_kandidat(p_asset uuid,p_period date)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;b jsonb;p lajur.rencana_susut_aset_kandidat%ROWTYPE;r lajur.review_susut_posting_kandidat%ROWTYPE;
 n int;life int;depreciable numeric;prev bigint;nominal bigint;bookday date;cutoff date;history jsonb;periods jsonb;expected_count int;actual_sum numeric;actual_count int;blocked boolean;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF to_regclass('lajur.koreksi_susut_kandidat')IS NOT NULL THEN
  EXECUTE 'SELECT EXISTS(SELECT FROM lajur.koreksi_susut_kandidat WHERE perusahaan_id=$1 AND aset_id=$2)'INTO blocked USING t,p_asset;
  IF blocked THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada koreksi penyusutan; perlu rencana pengganti berotorisasi, tanpa lanjut otomatis';END IF;
 END IF;
 b:=lajur.binding_susut_posting_kandidat(p_asset);
 SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 SELECT * INTO r FROM lajur.review_susut_posting_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset)ORDER BY revisi DESC LIMIT 1;
 IF r.id IS NULL OR r.binding IS DISTINCT FROM b THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Review Finance simulasi belum lengkap atau sumber berubah; jangan posting/geser tanggal';END IF;
 IF p_period IS NULL OR NOT isfinite(p_period)OR extract(day FROM p_period)<>1 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periode bulan eksplisit wajib';END IF;
 n:=(extract(year FROM p_period)::int-extract(year FROM p.tanggal_mulai)::int)*12+extract(month FROM p_period)::int-extract(month FROM p.tanggal_mulai)::int;
 life:=(p.konfigurasi->>'umur_bulan')::int;depreciable:=p.basis-(p.konfigurasi->>'residu')::bigint;bookday:=(p_period+interval'1 month'-interval'1 day')::date;
 IF n<0 OR n>=life OR p.tanggal_mulai>current_date OR bookday>current_date THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Belum jatuh tempo atau di luar jadwal buku; tanpa entry';END IF;
 SELECT(payload->'data'->>'efektif')::date INTO cutoff FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,aset_id,aksi)=(t,p_asset,'hentikan');
 IF cutoff IS NOT NULL AND p_period>=cutoff THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode setelah penghentian permanen; tanpa entry';END IF;
 IF EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,aset_id,periode)=(t,p_asset,p_period))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode sudah dibukukan; periksa receipt/jurnal asli';END IF;
 prev:=round(depreciable*n/life)::bigint;nominal:=round(depreciable*(n+1)/life)::bigint-prev;
 IF nominal<=0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Estimasi nol; tidak membuat entry atau jurnal nol';END IF;
 SELECT count(*)INTO expected_count FROM generate_series(0,n-1)x WHERE round(depreciable*(x+1)/life)-round(depreciable*x/life)>0;
 SELECT count(*),coalesce(sum(jumlah),0)INTO actual_count,actual_sum FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset)AND periode<p_period;
 IF(actual_count,actual_sum)IS DISTINCT FROM(expected_count,prev::numeric)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode positif sebelumnya belum direkonsiliasi; posting harus urut';END IF;
 IF EXISTS(SELECT FROM lajur.entry_susut_kandidat e WHERE(e.perusahaan_id,e.aset_id)=(t,p_asset)AND(
  NOT EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.audit_posting ap ON(ap.perusahaan_id,ap.jurnal_id)=(j.perusahaan_id,j.id)WHERE(j.perusahaan_id,j.id,j.tanggal,j.permintaan_id,j.diposting_oleh)=(t,e.jurnal_id,e.tanggal,e.permintaan_id,e.pengguna_id)AND j.draf_id=e.id AND j.revisi_draf=1 AND ap.pengguna_id=e.pengguna_id)
  OR(SELECT count(*)FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id)=(t,e.jurnal_id))<>2
  OR NOT EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)=(t,e.jurnal_id,b->'profil'->>'akun_beban',e.jumlah,0))
  OR NOT EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)=(t,e.jurnal_id,b->'profil'->>'akun_akumulasi',0,e.jumlah))
 ))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Rekonsiliasi entry dan jurnal asli tidak sesuai';END IF;
 SELECT coalesce(jsonb_agg(to_jsonb(e)ORDER BY periode),'[]')INTO history FROM lajur.entry_susut_kandidat e WHERE(e.perusahaan_id,e.aset_id)=(t,p_asset);
 SELECT coalesce(jsonb_agg(to_jsonb(x)ORDER BY id),'[]')INTO periods FROM lajur.periode x WHERE perusahaan_id=t AND akhir>=p_period AND awal<=bookday;
 IF jsonb_array_length(periods)<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true OR(periods->0->>'awal')::date>p_period OR(periods->0->>'akhir')::date<bookday THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bulan harus dalam tepat satu periode terbuka; tidak backdate/geser';END IF;
 RETURN jsonb_build_object('aktor',a,'binding',b,'review',to_jsonb(r),'periode',p_period,'tanggal_buku',bookday,'jumlah',nominal,'akumulasi_sebelum',prev,'nilai_buku_setelah',p.basis-prev-nominal,'periode_buku',periods,'penghentian',cutoff,'history',history);
END $$;

CREATE FUNCTION lajur.posting_susut_fixture(p_asset uuid,p_period date,p_event uuid,p_key uuid,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;p lajur.rencana_susut_aset_kandidat%ROWTYPE;e lajur.entry_susut_kandidat%ROWTYPE;payload jsonb;snap jsonb;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas/fingerprint posting tidak sah';END IF;
 payload:=jsonb_build_object('aset',p_asset,'aksi','posting_susut','periode',p_period,'event',p_event,'fingerprint',p_fp);
 PERFORM lajur._mulai_request_keuangan_aset62(p_key,'posting_susut',payload,p_event);
 SELECT * INTO e FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(e.id,e.pengguna_id,e.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request posting berbeda';END IF;RETURN e.id;
 END IF;
 PERFORM lajur._kontrak_aset62();
 SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p.perolehan_id::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p.perolehan_id)FOR UPDATE;
 PERFORM 1 FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 snap:=lajur.snapshot_susut_posting_kandidat(p_asset,p_period);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber/review/jadwal/jurnal berubah; tinjau ulang';END IF;
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(p_event,t,a,'Penyusutan buku fixture · '||p_asset::text||' · '||p_period::text,
 jsonb_build_array(jsonb_build_object('akun',snap->'binding'->'profil'->>'akun_beban','debit',(snap->>'jumlah')::bigint,'kredit',0),jsonb_build_object('akun',snap->'binding'->'profil'->>'akun_akumulasi','debit',0,'kredit',(snap->>'jumlah')::bigint)));
 PERFORM lajur.posting_draf(p_event,1,(snap->>'tanggal_buku')::date,p_key);
 INSERT INTO lajur.entry_susut_kandidat VALUES(t,p_asset,p_period,p_event,p_key,a,(snap->'review'->>'id')::uuid,p_event,(snap->>'tanggal_buku')::date,(snap->>'jumlah')::bigint,payload,snap,current_timestamp);
 PERFORM lajur._selesai_request_keuangan_aset62(p_key,'posting_susut',payload,p_event);
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur.binding_susut_posting_kandidat(uuid),lajur.review_susut_fixture(uuid,uuid,uuid,jsonb),lajur.snapshot_susut_posting_kandidat(uuid,date),lajur.posting_susut_fixture(uuid,date,uuid,uuid,text)FROM PUBLIC;


-- Audited private source aset_susut_koreksi.sql SHA256 68c570817cf33c3708dd632b531a64ef2bc0da755279f660a22d958e4ff3d14f
-- Fresh isolated synthetic candidate. Exact terminal reversal, no replacement/auto-resume.
CREATE TABLE lajur.koreksi_susut_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,asal_id uuid NOT NULL,id uuid NOT NULL,permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),jurnal_id uuid NOT NULL,tanggal date NOT NULL,jumlah bigint NOT NULL CHECK(jumlah>0),
 payload jsonb NOT NULL,snapshot jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT current_timestamp,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,asal_id),UNIQUE(perusahaan_id,permintaan_id),
 CHECK(jurnal_id=id AND id<>permintaan_id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.rencana_susut_aset_kandidat(perusahaan_id,aset_id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.entry_susut_kandidat(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id)
);
ALTER TABLE lajur.koreksi_susut_kandidat ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.koreksi_susut_kandidat FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.koreksi_susut_kandidat USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.koreksi_susut_kandidat FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.koreksi_susut_kandidat FROM PUBLIC;

CREATE FUNCTION lajur.snapshot_koreksi_susut_kandidat(p_asset uuid,p_source uuid,p_data jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;e lajur.entry_susut_kandidat%ROWTYPE;header jsonb;lines jsonb;history jsonb;periods jsonb;k text;profile jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_data IS NULL OR jsonb_typeof(p_data)<>'object'OR(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM ARRAY['alasan','konfirmasi','referensi','scope']THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field koreksi tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['alasan','konfirmasi','referensi','scope']LOOP
  IF jsonb_typeof(p_data->k)<>'string'OR length(btrim(p_data->>k))NOT BETWEEN 1 AND 240 OR(p_data->>k)~'[[:cntrl:]]'OR(p_data->>k)~U&'[\007F-\009F]'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alasan/referensi koreksi wajib eksplisit';END IF;
 END LOOP;
 IF p_data->>'scope'<>'balik_penuh'OR p_data->>'konfirmasi'<>'ditinjau'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi belum disahkan; bukan default kebijakan HMU';END IF;
 SELECT * INTO STRICT e FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,aset_id,id)=(t,p_asset,p_source);
 IF EXISTS(SELECT FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,asal_id)=(t,e.id))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Entry sudah dibalik; gunakan receipt asli';END IF;
 IF EXISTS(SELECT FROM lajur.entry_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset)AND x.periode>e.periode AND NOT EXISTS(SELECT FROM lajur.koreksi_susut_kandidat r WHERE(r.perusahaan_id,r.asal_id)=(t,x.id)))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Balik periode aktif paling akhir dahulu; tanpa mengubah histori';END IF;
 profile:=e.snapshot->'binding'->'profil';
 SELECT to_jsonb(j)INTO STRICT header FROM lajur.jurnal j WHERE(j.perusahaan_id,j.id,j.tanggal,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf)=(t,e.id,e.tanggal,e.permintaan_id,e.pengguna_id,e.id,1)
 AND EXISTS(SELECT FROM lajur.audit_posting ap WHERE(ap.perusahaan_id,ap.jurnal_id,ap.pengguna_id)=(t,j.id,e.pengguna_id));
 SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit)ORDER BY urutan)INTO lines FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,e.jurnal_id);
 IF jsonb_array_length(lines)IS DISTINCT FROM 2 OR NOT EXISTS(SELECT FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id,akun,debit,kredit)=(t,e.id,profile->>'akun_beban',e.jumlah,0))
 OR NOT EXISTS(SELECT FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id,akun,debit,kredit)=(t,e.id,profile->>'akun_akumulasi',0,e.jumlah))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal sumber tidak sesuai entry; rekonsiliasi dahulu';END IF;
 SELECT coalesce(jsonb_agg(to_jsonb(p)ORDER BY id),'[]')INTO periods FROM lajur.periode p WHERE perusahaan_id=t AND akhir>=e.periode AND awal<=e.tanggal;
 IF jsonb_array_length(periods)<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true OR(periods->0->>'awal')::date>e.periode OR(periods->0->>'akhir')::date<e.tanggal THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode asal tertutup/tidak tunggal; jangan geser tanggal pembalik';END IF;
 SELECT coalesce(jsonb_agg(to_jsonb(r)ORDER BY waktu,id),'[]')INTO history FROM lajur.koreksi_susut_kandidat r WHERE(perusahaan_id,aset_id)=(t,p_asset);
 RETURN jsonb_build_object('aktor',a,'entry',to_jsonb(e),'header',header,'baris',lines,'data',p_data,'periode',periods,'history',history);
END $$;

CREATE FUNCTION lajur.balik_susut_fixture(p_asset uuid,p_source uuid,p_event uuid,p_key uuid,p_data jsonb,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;e lajur.entry_susut_kandidat%ROWTYPE;r lajur.koreksi_susut_kandidat%ROWTYPE;p lajur.rencana_susut_aset_kandidat%ROWTYPE;payload jsonb;snap jsonb;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_event=p_source OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas/fingerprint koreksi tidak sah';END IF;
 payload:=jsonb_build_object('aset',p_asset,'asal',p_source,'event',p_event,'data',p_data,'fingerprint',p_fp);
 PERFORM lajur._mulai_request_keuangan_aset62(p_key,'koreksi_susut',payload,p_event);
 SELECT * INTO r FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.id,r.pengguna_id,r.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request koreksi berbeda';END IF;RETURN r.id;
 END IF;
 PERFORM lajur._kontrak_aset62();
 SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p.perolehan_id::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p.perolehan_id)FOR UPDATE;
 PERFORM 1 FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 snap:=lajur.snapshot_koreksi_susut_kandidat(p_asset,p_source,p_data);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi/sumber berubah; tinjau ulang';END IF;
 SELECT * INTO STRICT e FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,id)=(t,p_source);
 PERFORM lajur.balik_jurnal_berjejak(e.id,p_event,p_key,e.tanggal,'Pembalik penyusutan fixture · '||(p_data->>'referensi'));
 INSERT INTO lajur.koreksi_susut_kandidat VALUES(t,p_asset,p_source,p_event,p_key,a,p_event,e.tanggal,e.jumlah,payload,snap,current_timestamp);
 PERFORM lajur._selesai_request_keuangan_aset62(p_key,'koreksi_susut',payload,p_event);
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_koreksi_susut_kandidat(uuid,uuid,jsonb),lajur.balik_susut_fixture(uuid,uuid,uuid,uuid,jsonb,text)FROM PUBLIC;

-- Explicit account mapping belongs to one asset, never a seeded company policy.
CREATE TABLE lajur.profil_akun_aset62(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi>0),
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 akun_aset text NOT NULL,akun_dp text NOT NULL,akun_utang text NOT NULL,akun_beban text,akun_akumulasi text,
 referensi text NOT NULL CHECK(length(btrim(referensi))BETWEEN 1 AND 240),waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,aset_id,revisi),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_aset)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_dp)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_utang)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_beban)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_akumulasi)REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(akun_aset<>akun_dp AND akun_aset<>akun_utang AND akun_dp<>akun_utang),CHECK((akun_beban IS NULL)=(akun_akumulasi IS NULL))
);
ALTER TABLE lajur.profil_akun_aset62 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.profil_akun_aset62 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.profil_akun_aset62 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.profil_akun_aset62 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.profil_akun_aset62 FROM PUBLIC;

CREATE FUNCTION lajur._akun_aset_nonkas62(p_t uuid,p_akun text)RETURNS boolean
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode,r.kategori,r.saldo_normal,r.aktif)=(p_t,p_akun,'aset','debit',true)
 AND NOT lajur.akun_biaya_terutang_sesuai(p_t,p_akun,'kas')
 AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(p_t,p_akun)AND z.aktif))
 AND NOT EXISTS(SELECT FROM lajur.profil_persediaan WHERE(perusahaan_id,akun_persediaan)=(p_t,p_akun))
 AND NOT EXISTS(SELECT FROM lajur.peristiwa_stok WHERE(perusahaan_id,akun_persediaan)=(p_t,p_akun))
$$;

CREATE FUNCTION lajur.simpan_profil_akun_aset62(p_asset uuid,p_key uuid,p_rev integer,p_data jsonb)RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;receipt_profile lajur.profil_akun_aset62%ROWTYPE;h uuid;rev integer;k text;expense text;accum text;prior_profile lajur.profil_akun_aset62%ROWTYPE;asset_mode text;finance boolean;lock_id integer;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_asset IS NULL OR p_key IS NULL OR p_rev IS NULL OR p_rev<0 OR jsonb_typeof(p_data)IS DISTINCT FROM'object'
 OR(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM ARRAY['akun_akumulasi','akun_aset','akun_beban','akun_dp','akun_utang','referensi']THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pemetaan akun aset tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['akun_aset','akun_dp','akun_utang','akun_beban','akun_akumulasi','referensi']LOOP
  IF(jsonb_typeof(p_data->k)IS DISTINCT FROM'string'AND NOT(k IN('akun_beban','akun_akumulasi')AND jsonb_typeof(p_data->k)='null'))OR length(p_data->>k)>240 OR(p_data->>k)~'[[:cntrl:]]'OR(p_data->>k)~U&'[\007F-\009F]'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa isian akun dan referensi';END IF;
 END LOOP;
 payload:=jsonb_build_object('aset',p_asset,'revisi',p_rev,'data',p_data);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'profil_akun',payload,p_asset);
 SELECT * INTO receipt_profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN RETURN receipt_profile.revisi;END IF;
 SELECT id INTO h FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text||'/'||p_asset::text));
 IF h IS NOT NULL THEN
  PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||h::text,0));
  PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,h)FOR UPDATE;
 END IF;
 SELECT mode INTO asset_mode FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR UPDATE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 SELECT EXISTS(SELECT FROM lajur.event_nonstok_kandidat e JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.id)=(e.perusahaan_id,e.perolehan_id)
 WHERE(h.perusahaan_id,h.aset_id)=(t,p_asset)AND e.jenis<>'buat')INTO finance;
 SELECT * INTO prior_profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,p_asset)ORDER BY revisi DESC LIMIT 1;
 expense:=nullif(p_data->>'akun_beban','');accum:=nullif(p_data->>'akun_akumulasi','');
 IF finance AND NOT(prior_profile.perusahaan_id IS NOT NULL AND prior_profile.akun_beban IS NULL AND prior_profile.akun_akumulasi IS NULL
 AND expense IS NOT NULL AND accum IS NOT NULL
 AND(prior_profile.akun_aset,prior_profile.akun_dp,prior_profile.akun_utang)IS NOT DISTINCT FROM(p_data->>'akun_aset',p_data->>'akun_dp',p_data->>'akun_utang')
 AND NOT EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset))
 AND NOT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset)))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun perolehan telah digunakan. Hanya melengkapi akun penyusutan yang kosong sebelum rencana diperbolehkan; saldo tidak dipindah';END IF;
 IF asset_mode='dengan'AND(expense IS NULL OR accum IS NULL)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Lengkapi akun beban dan akumulasi untuk aset Dengan Penyusutan sebelum transaksi';END IF;
 SELECT coalesce(max(revisi),0)INTO rev FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,p_asset);
 IF rev<>p_rev THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi pemetaan akun berubah. Tinjau ulang';END IF;
 FOR lock_id IN SELECT DISTINCT hashtext(t::text||'/'||account)n FROM unnest(ARRAY[p_data->>'akun_aset',p_data->>'akun_dp'])account ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146099,lock_id);
 END LOOP;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 IF NOT lajur._akun_aset_nonkas62(t,p_data->>'akun_aset')OR NOT lajur._akun_aset_nonkas62(t,p_data->>'akun_dp')
 OR NOT lajur.akun_biaya_terutang_sesuai(t,p_data->>'akun_utang','utang')THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilih aset tetap/uang muka nonkas bukan kontrol persediaan, serta utang aktif yang sah';END IF;
 expense:=nullif(p_data->>'akun_beban','');accum:=nullif(p_data->>'akun_akumulasi','');
 IF(expense IS NULL)<>(accum IS NULL)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun beban dan akumulasi diisi berpasangan';END IF;
 IF expense IS NOT NULL AND(NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode,r.kategori,r.saldo_normal,r.aktif)=(t,expense,'beban','debit',true)
 AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(t,expense)AND z.aktif))
 OR NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode,r.kategori,r.saldo_normal,r.aktif)=(t,accum,'aset','kredit',true)
 AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(t,accum)AND z.aktif)))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilih beban penyusutan/debit dan akumulasi/aset kredit aktif yang dapat diposting';END IF;
 INSERT INTO lajur.profil_akun_aset62 VALUES(t,p_asset,rev+1,p_key,a,p_data->>'akun_aset',p_data->>'akun_dp',p_data->>'akun_utang',expense,accum,btrim(p_data->>'referensi'),clock_timestamp());
 RETURN rev+1;
END $$;
REVOKE ALL ON FUNCTION lajur._akun_aset_nonkas62(uuid,text),lajur.simpan_profil_akun_aset62(uuid,uuid,integer,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.simpan_profil_akun_aset62(uuid,uuid,integer,jsonb)TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur._jaga_kontrol_persediaan_aset62()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM pg_advisory_xact_lock(7146099,hashtext(NEW.perusahaan_id::text||'/'||NEW.akun_persediaan));
 IF EXISTS(SELECT FROM lajur.profil_akun_aset62 p WHERE p.perusahaan_id=NEW.perusahaan_id AND NEW.akun_persediaan IN(p.akun_aset,p.akun_dp)
 AND NOT EXISTS(SELECT FROM lajur.profil_akun_aset62 newer WHERE(newer.perusahaan_id,newer.aset_id)=(p.perusahaan_id,p.aset_id)AND newer.revisi>p.revisi))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun aset tetap/uang muka tidak boleh menjadi kontrol persediaan';END IF;RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_kontrol_persediaan_aset62()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;
CREATE TRIGGER jaga_kontrol_aset62 BEFORE INSERT OR UPDATE OF akun_persediaan ON lajur.profil_persediaan FOR EACH ROW EXECUTE FUNCTION lajur._jaga_kontrol_persediaan_aset62();

CREATE TABLE lajur.urut_aset62(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),
 terakhir bigint NOT NULL CHECK(terakhir BETWEEN 1 AND 999999999999),PRIMARY KEY(perusahaan_id,tahun)
);
ALTER TABLE lajur.urut_aset62 ENABLE ROW LEVEL SECURITY;ALTER TABLE lajur.urut_aset62 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.urut_aset62 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
REVOKE ALL ON lajur.urut_aset62 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;
CREATE FUNCTION lajur._nomor_aset62(p_t uuid)RETURNS text LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE n bigint;yr integer:=extract(year FROM current_timestamp AT TIME ZONE'Asia/Jakarta')::integer;
BEGIN
 INSERT INTO lajur.urut_aset62 AS c VALUES(p_t,yr,1)ON CONFLICT(perusahaan_id,tahun)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO n;
 RETURN 'AST-'||yr::text||'-'||lpad(n::text,greatest(6,length(n::text)),'0');
END $$;
REVOKE ALL ON FUNCTION lajur._nomor_aset62(uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;

-- Private request bridge. Root key stays the canonical journal request key.
-- All financial receipts are delayed until canonical journal + domain entry exist.
CREATE FUNCTION lajur._kunci_request_aset62(p_t uuid,p_keys uuid[])RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h integer;
BEGIN
 IF p_t IS NULL OR p_keys IS NULL OR coalesce(array_length(p_keys,1),0)=0 OR array_position(p_keys,NULL)IS NOT NULL THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan aset tidak sah';END IF;
 FOR h IN SELECT DISTINCT hashtext(p_t::text||'/'||x::text)n FROM unnest(p_keys)x ORDER BY n LOOP
  IF EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND objsubid=2 AND classid IN(7146072,7146081,7146095,7146097))AND NOT EXISTS(
   SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND objsubid=2 AND classid=7146071 AND objid=((h::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci seluruh permintaan harus mendahului dokumen aset';END IF;
 END LOOP;
 FOR h IN SELECT DISTINCT hashtext(p_t::text||'/'||x::text)n FROM unnest(p_keys)x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146071,h);
 END LOOP;
END $$;

CREATE FUNCTION lajur._mulai_request_keuangan_aset62(p_key uuid,p_jalur text,p_payload jsonb,p_hasil uuid)RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;r lajur.request_aset_kandidat%ROWTYPE;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_key IS NULL OR p_hasil IS NULL OR p_jalur IS NULL OR p_jalur NOT IN('register','penawaran','perolehan','nonstok','penerimaan','penyusutan','posting_susut','koreksi_susut','profil_akun')OR jsonb_typeof(p_payload)IS DISTINCT FROM'object'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan aset tidak sah';END IF;
 PERFORM lajur._kunci_request_aset62(t,ARRAY[p_key]);
 SELECT * INTO r FROM lajur.request_aset_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.pengguna_id,r.jalur,r.payload,r.hasil_id)IS DISTINCT FROM(a,p_jalur,p_payload,p_hasil)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan dengan tindakan, pengguna atau isi berbeda';END IF;
  RETURN false;
 END IF;
 PERFORM lajur.kunci_request_biaya(t,ARRAY[p_key]);
 PERFORM lajur.cek_request_baru_biaya(t,p_key);
 RETURN true;
END $$;

CREATE OR REPLACE FUNCTION lajur.klaim_request_aset_kandidat(p_key uuid,p_jalur text,p_payload jsonb,p_hasil uuid)RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;
BEGIN
 IF NOT lajur._mulai_request_keuangan_aset62(p_key,p_jalur,p_payload,p_hasil)THEN RETURN false;END IF;
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id)
 VALUES(t,p_key,a,p_jalur,p_payload,p_hasil);
 RETURN true;
END $$;

CREATE FUNCTION lajur._selesai_request_keuangan_aset62(p_key uuid,p_jalur text,p_payload jsonb,p_hasil uuid)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h integer;valid boolean;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();h:=hashtext(t::text||'/'||p_key::text);
 IF NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND objsubid=2 AND classid=7146071
  AND objid=((h::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci permintaan finansial tidak dimiliki';END IF;
 SELECT EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.audit_posting ap ON(ap.perusahaan_id,ap.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE(j.perusahaan_id,j.id,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf,ap.pengguna_id)=(t,p_hasil,p_key,a,p_hasil,1,a))INTO valid;
 IF valid IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal kanonis dan audit hasil aset tidak sesuai';END IF;
 IF p_jalur='nonstok'THEN
  SELECT EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload))INTO valid;
 ELSIF p_jalur='posting_susut'THEN
  SELECT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload))INTO valid;
 ELSIF p_jalur='koreksi_susut'THEN
  SELECT EXISTS(SELECT FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload))INTO valid;
 ELSE valid:=false;END IF;
 IF valid IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber bertipe finansial aset tidak sesuai';END IF;
 INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id)VALUES(t,p_key,a,p_jalur,p_payload,p_hasil);
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_request_aset62(uuid,uuid[]),lajur._mulai_request_keuangan_aset62(uuid,text,jsonb,uuid),lajur._selesai_request_keuangan_aset62(uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;

DO $surgical62$
DECLARE src text;definition text;attrs jsonb;after_attrs jsonb;after_src text;
 expected text:=$newbody62$
DECLARE h integer;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Perubahan memerlukan READ COMMITTED yang dapat menulis';END IF;
 IF p_tenant IS NULL OR p_keys IS NULL OR array_length(p_keys,1) IS NULL OR array_position(p_keys,NULL) IS NOT NULL
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan tidak tersedia';END IF;
 FOR h IN SELECT DISTINCT hashtext(p_tenant::text||'/'||x::text) n FROM unnest(p_keys) x ORDER BY n LOOP
  IF EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted AND objsubid=2 AND classid IN(7146072,7146081,7146095,7146097))
  AND NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted AND objsubid=2 AND classid=7146071
   AND objid=((h::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')
  THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci seluruh permintaan harus diambil sebelum dokumen';END IF;
 END LOOP;
 FOR h IN SELECT DISTINCT hashtext(p_tenant::text||'/'||x::text) n FROM unnest(p_keys) x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146071,h);
 END LOOP;
 PERFORM lajur.cek_kunci_hapus_biaya(p_tenant,p_keys);
 PERFORM lajur.cek_kunci_koreksi_penerimaan(p_tenant,p_keys);
 PERFORM lajur.cek_kunci_koreksi_faktur(p_tenant,p_keys);
 PERFORM lajur.cek_kunci_hapus_faktur(p_tenant,p_keys);
 PERFORM lajur.cek_kunci_saldo_awal(p_tenant,p_keys);
 PERFORM lajur.cek_kunci_transfer(p_tenant,p_keys);
 IF lajur._parent_biaya_berulang58(p_tenant,p_keys)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh Biaya Berulang';END IF;
 IF EXISTS(SELECT FROM lajur.reservasi_dp_pemesanan45 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh DP Pemesanan';END IF;
 IF EXISTS(SELECT FROM lajur.reservasi_pengiriman46 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh Pengiriman';END IF;
 IF EXISTS(SELECT FROM lajur.reservasi_penjualan47 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.peristiwa_penjualan47 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.kaki_jurnal_penjualan47 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh Penjualan';END IF;
 IF EXISTS(SELECT FROM lajur.request_aset_kandidat WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh Aset Tetap';END IF;
 IF EXISTS(SELECT FROM lajur.kas_bank_permintaan WHERE perusahaan_id=p_tenant AND kunci=ANY(p_keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh Rekonsiliasi Bank';END IF;
END $newbody62$;
BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs
 FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.kunci_request_biaya(uuid,uuid[])')AND p.proowner='lajur_pilot_owner'::regrole
 AND p.proconfig=ARRAY['search_path=pg_catalog']AND p.provolatile='v';
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'e5bb9af7454fc11570bec3f0c1f2495c1dc66d3fdf0779865f34a9547e51b261'OR(length(definition)-length(replace(definition,src,'')))/length(src)<>1 THEN
 RAISE EXCEPTION 'Baseline shared62 differs: lajur.kunci_request_biaya(uuid,uuid[])';END IF;
 EXECUTE replace(definition,src,expected);
 SELECT p.prosrc,to_jsonb(p)-'prosrc'INTO STRICT after_src,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.kunci_request_biaya(uuid,uuid[])');
 IF after_src IS DISTINCT FROM expected OR after_attrs IS DISTINCT FROM attrs OR encode(sha256(convert_to(after_src,'UTF8')),'hex')<>'7eaec7d710f44aeb852e1a6e50ea5e662cad2d633fe7b6b23f3107311e349a58'THEN
 RAISE EXCEPTION 'Shared62 changed unrelated function attributes: lajur.kunci_request_biaya(uuid,uuid[])';END IF;
END $surgical62$;
DO $surgical62$
DECLARE src text;definition text;attrs jsonb;after_attrs jsonb;after_src text;
 expected text:=$newbody62$
DECLARE t uuid;a uuid;o oid;receipt lajur.kas_bank_permintaan%ROWTYPE;v integer;eligible boolean;BEGIN
 IF p_key IS NULL OR p_akun IS NULL OR p_data IS NULL OR p_revisi IS NULL OR p_revisi<0 OR p_revisi>=2147483647 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan/revisi tidak lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();o:=lajur.oid_aktor41();
 IF lajur.asal_aktor41()IS DISTINCT FROM'manusia'OR o IS DISTINCT FROM(SELECT oid FROM pg_roles WHERE rolname=session_user)THEN
 RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Rekonsiliasi memerlukan pengguna manusia aktif';END IF;
 PERFORM lajur._kunci_request_aset62(t,ARRAY[p_key]);
 PERFORM pg_advisory_xact_lock(hashtextextended('kasbank7/request/'||t::text||'/'||p_key::text,0));
 SELECT * INTO receipt FROM lajur.kas_bank_permintaan WHERE(perusahaan_id,kunci)=(t,p_key);
 IF FOUND THEN
  IF(receipt.akun,receipt.aksi,receipt.pengguna_id,receipt.prinsipal,receipt.prinsipal_oid,receipt.sha256)IS DISTINCT FROM(p_akun,p_aksi,a,session_user::name,o,encode(sha256(convert_to(p_data::text,'UTF8')),'hex'))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci permintaan telah digunakan dengan isi/pengguna berbeda';END IF;
  RETURN receipt.hasil;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed'OR current_setting('transaction_read_only')<>'off'THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan baru memerlukan transaksi READ COMMITTED yang dapat ditulis';END IF;
 PERFORM lajur.kunci_request_biaya(t,ARRAY[p_key]);
 PERFORM lajur.cek_request_baru_biaya(t,p_key);
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text||'/'||p_akun));
 PERFORM pg_advisory_xact_lock(hashtextextended('kasbank7/account/'||t::text||'/'||p_akun,0));
 WITH RECURSIVE kas(kode)AS(SELECT kode FROM lajur.rekening WHERE perusahaan_id=t AND kode='1100'AND kategori='aset'
 UNION SELECT r.kode FROM lajur.rekening r JOIN kas k ON r.induk_kode=k.kode WHERE r.perusahaan_id=t AND r.kategori='aset')
 SELECT EXISTS(SELECT FROM lajur.rekening r WHERE r.perusahaan_id=t AND r.kode=p_akun AND r.kode<>'1100'AND r.aktif
 AND r.kode IN(SELECT kode FROM kas)AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE c.perusahaan_id=t AND c.induk_kode=r.kode AND c.aktif))INTO eligible;
 IF NOT eligible AND NOT(p_aksi IN('batal','bukti_batal')AND EXISTS(SELECT FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,p_akun)))THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun Kas & Bank aktif milik perusahaan ini';END IF;
 INSERT INTO lajur.kas_bank_revisi(perusahaan_id,akun)VALUES(t,p_akun)ON CONFLICT DO NOTHING;
 SELECT revisi INTO STRICT v FROM lajur.kas_bank_revisi WHERE(perusahaan_id,akun)=(t,p_akun)FOR UPDATE;
 IF v<>p_revisi THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti akun berubah. Muat ulang dan periksa pilihan';END IF;
 RETURN NULL;
END $newbody62$;
BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs
 FROM pg_proc p WHERE p.oid=to_regprocedure('lajur._kas_bank_mulai7(uuid,text,text,jsonb,integer)')AND p.proowner='lajur_pilot_owner'::regrole
 AND p.proconfig=ARRAY['search_path=pg_catalog']AND p.provolatile='v';
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'aeab2ce310bd142cc82b4da89747c7df22d56ecfddfb863ca83fab0be6a99150'OR(length(definition)-length(replace(definition,src,'')))/length(src)<>1 THEN
 RAISE EXCEPTION 'Baseline shared62 differs: lajur._kas_bank_mulai7(uuid,text,text,jsonb,integer)';END IF;
 EXECUTE replace(definition,src,expected);
 SELECT p.prosrc,to_jsonb(p)-'prosrc'INTO STRICT after_src,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure('lajur._kas_bank_mulai7(uuid,text,text,jsonb,integer)');
 IF after_src IS DISTINCT FROM expected OR after_attrs IS DISTINCT FROM attrs OR encode(sha256(convert_to(after_src,'UTF8')),'hex')<>'fc54c9e33b4d3f44452732dd1b3f1f854f9267c6059193cc93dfaf7b2a80f78f'THEN
 RAISE EXCEPTION 'Shared62 changed unrelated function attributes: lajur._kas_bank_mulai7(uuid,text,text,jsonb,integer)';END IF;
END $surgical62$;

DO $clone_source62$
DECLARE src text;definition text;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,definition FROM pg_proc WHERE oid=to_regprocedure('lajur._sumber_nomor_jurnal37(uuid,uuid)')AND proowner='lajur_pilot_owner'::regrole;
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'34bd40df6f0910b6232c42730622b29da8e475d1e3136831a70983f1be60f57b'
 OR strpos(definition,'CREATE OR REPLACE FUNCTION lajur._sumber_nomor_jurnal37(')<>1 THEN RAISE EXCEPTION 'Prior source37 differs';END IF;
 EXECUTE replace(definition,'CREATE OR REPLACE FUNCTION lajur._sumber_nomor_jurnal37(','CREATE FUNCTION lajur._sumber_jurnal61_aset62(');
END $clone_source62$;
REVOKE ALL ON FUNCTION lajur._sumber_jurnal61_aset62(uuid,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
CREATE OR REPLACE FUNCTION lajur._sumber_nomor_jurnal37(p_perusahaan uuid,p_jurnal uuid)
RETURNS TABLE(mesin text,peristiwa_id uuid,kaki text,asal_jurnal uuid)
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE old_source record;new_count integer;
BEGIN
 SELECT * INTO STRICT old_source FROM lajur._sumber_jurnal61_aset62(p_perusahaan,p_jurnal);
 SELECT count(*)INTO new_count FROM(
  SELECT id FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal)AND jenis<>'buat'
  UNION ALL SELECT id FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal)
  UNION ALL SELECT id FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal)
 )s;
 IF new_count>1 OR(new_count>0 AND old_source.mesin<>'LAMA')THEN RAISE EXCEPTION 'Satu jurnal memiliki beberapa sumber aset/kanonis';END IF;
 IF new_count=0 THEN RETURN QUERY SELECT old_source.mesin,old_source.peristiwa_id,old_source.kaki,old_source.asal_jurnal;RETURN;END IF;
 RETURN QUERY
 SELECT CASE coalesce(b.jenis,e.jenis)WHEN'dp'THEN'DPA'WHEN'akui'THEN'AT'WHEN'alokasi'THEN'AAP'WHEN'bayar'THEN'BAT'END,
 e.id,CASE WHEN e.jenis='balik'THEN'balik'ELSE'catat'END,b.jurnal_id
 FROM lajur.event_nonstok_kandidat e LEFT JOIN lajur.event_nonstok_kandidat b ON(b.perusahaan_id,b.id)=(e.perusahaan_id,e.asal_id)
 WHERE(e.perusahaan_id,e.jurnal_id)=(p_perusahaan,p_jurnal)AND e.jenis<>'buat'
 UNION ALL SELECT 'SUSUT',e.id,'catat',NULL::uuid FROM lajur.entry_susut_kandidat e WHERE(e.perusahaan_id,e.jurnal_id)=(p_perusahaan,p_jurnal)
 UNION ALL SELECT 'SUSUT',e.id,'balik',s.jurnal_id FROM lajur.koreksi_susut_kandidat e JOIN lajur.entry_susut_kandidat s ON(s.perusahaan_id,s.id)=(e.perusahaan_id,e.asal_id)
 WHERE(e.perusahaan_id,e.jurnal_id)=(p_perusahaan,p_jurnal);
END $$;

DO $private_acl62$ DECLARE f record;BEGIN
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='klaim_request_aset_kandidat'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='simpan_aset_register'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='_konteks_nonstok_kandidat'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='buat_perolehan_nonstok_kandidat'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='saldo_nonstok_kandidat'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='snapshot_nonstok_kandidat'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='simpan_nonstok_kandidat'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='bukti_aktif_aset_kandidat'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='simpan_penerimaan_aset_kandidat'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='simpan_penawaran_aset_kandidat'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='simpan_rencana_susut_kandidat'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='binding_susut_posting_kandidat'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='snapshot_review_susut_kandidat'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='review_susut_fixture'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='snapshot_susut_posting_kandidat'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='posting_susut_fixture'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='snapshot_koreksi_susut_kandidat'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='balik_susut_fixture'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;
END $private_acl62$;
GRANT SELECT ON lajur.aset_register,lajur.audit_aset_register,lajur.perolehan_nonstok_kandidat,lajur.event_nonstok_kandidat,lajur.bukti_penerimaan_aset_kandidat,lajur.audit_penerimaan_aset_kandidat,lajur.penawaran_aset_kandidat,lajur.audit_penawaran_aset_kandidat,lajur.asal_pesanan_aset_kandidat,lajur.rencana_susut_aset_kandidat,lajur.audit_rencana_susut_kandidat,lajur.review_susut_posting_kandidat,lajur.entry_susut_kandidat,lajur.koreksi_susut_kandidat,lajur.profil_akun_aset62 TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.registri_aset_tetap62()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0062_aset_tetap'
 AND(SELECT count(*)FROM lajur.migrasi_modul)=59
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES ('0004_kontak','615b95504c9a629af69b2881ea84756686838a58037bc33745c37c6dd7d872d4'),('0005_produk','b8b2dec1afcf7e064dfd929aef3dbde0956c1a4c641ddb2826ba1e7d61092448'),('0006_pajak','42f9ad176542865b3cd1f3afc2adb9a8c8e79ced7d6bb1a268528aba5395a4b4'),('0007_biaya_terutang','501d9168382eddd31ba1c37ab73b3417c733252d7f6a848095baa4d4686452ed'),('0008_draf_dokumen_biaya','9c28d05181536fd05f88702153e6397705211367a144bf30d3494ff79dc6fd65'),('0009_posting_dokumen_biaya','5a477fbc72bbac3e5a1822e49720b926c6c60fdb410828445bdd96601fa983fb'),('0010_pelunasan_item_biaya','e2b901d31bd51f8d98855b1fb71ec2f353301c4f580d13e77eeace95c98228b5'),('0011_koreksi_pembayaran_item','74367f96d224104867abbfdd36f1036424db0be14492a179e569a923b9865aaa'),('0012_faktur_jasa','b240860c1ce5016142cff62d05fd7cad15468d26a41f293b4c03cbe4774e5f59'),('0013_ppn_faktur_jasa','e6518ce7d97cddfe91987eee3cd6604db3309cd7589704034350e4d54702c74f'),('0014_koreksi_dokumen_biaya','14626396dc5c847e8a52e8c5e0ef9eeb804220ca629802ef83446ed41070e797'),('0015_koreksi_biaya_campuran','83e39e9c7c9dca37942429215740dcde98d9c04d38a05f46a5ba54fae741885e'),('0016_koreksi_biaya_parsial','627f9d3f1f08b1166cc142de689b832a63acbe4fd757208585af0bff475791c8'),('0017_koreksi_biaya_langsung','b698ff14e7d3aed183894637ee6e40d3b5d69efd3c53c3c1ef358711189da319'),('0018_hapus_biaya','0ea44d0a67ac99ac16095aad9a13e7ce0749dc2564ab9042b33e77fa3ce3e69f'),('0019_koreksi_penerimaan_jasa','eb04f2c85a21970f38e31c1c88feda3efd14082e8ffbf5c72c293708b31f6b40'),('0020_koreksi_faktur_jasa','5b05ba89c8d4e07073c625ee2dab0989748e42087e647399fe3a7d5af4b9f4cb'),('0021_hapus_faktur_jasa','f6e968123c09e6b4fc119a5041c0c1e746c90f64c50d8ef929c9ae4885f22229'),('0022_gudang_profil_persediaan','6c178d6499bc50892b8af60d29aefa910b419109206fcf024f1aab86734686e1'),('0023_saldo_awal_stok','5354fc67feb81ef76d58fb59a7581944d15cf307e21c39bb6ddbefb3fa6e31e6'),('0024_transfer_stok','ac77a90563e7596f267d6edefb185a24b9fa5a737b0da2499f8d4da4885a9ad7'),('0025_transfer_sebagian','c8277d922fb9a6e5bb27253e8c5282fbae516ffd16333aeb7194129b78e6b5fd'),('0026_pembelian_barang','9514af351354e8976effd9a8e2acc8960605ed81f4f8c07a62b6fd39f7bd6ed9'),('0027_pembayaran_pembelian','7532e091a8d9d538182e9a7dec02134aa461b39b62885a465d10bc8403cc2988'),('0028_produk_manufaktur','d0a480e95c81e7d1ee626c985dcfdff5f231b4f0344ff891b0e105a9ae978b29'),('0029_konversi_produk','7c6315cc52932230a8108d9493815c2814be37104cb7bae31bf84fb3474f0abb'),('0030_konversi_hasil_samping','d4af212b038bcd945fb0d585c8bf6b6e6631ecd88be0b24670df3cf66dd24751'),('0031_faktur_barang','ea565b209c12e652eb56c111bd6dd596c24d10acc1d26580d71f2ef1e01fdb08'),('0032_indeks_buku_besar','5ac80c472aa45c2f45f82c892e464bf174401a1893efac629216f56a030be9da'),('0033_koreksi_konversi','622d659b732a6e038ef306c7f593a989034defc5153a5d029bdb6cb1df13484e'),('0034_formula_opsional','6b145f166530ec1fb8b9877d5ef2d17afd7fc38edbe4f5974e5f4f635f5c9f76'),('0035_jurnal_manual','710f251e1fccace5c86eb57ec94f16fb2d32ba7ec8f5b241e0a48daf668b386c'),('0036_jurnal_berulang','c61e2f590da8e3887770a3d71cccf36ca855a89356840f41be21c87b3e5a2bc1'),('0037_nomor_jurnal','dda5ef5faee46859273f2087de08f9586a282149c09be9ed59f55f38b6d3e648'),('0038_biaya_dimuka','8aaa0e5b6f2724f175bb134cc37732f7cbbdd8a79fb9373fdbb6d927991a3593'),('0039_koreksi_biaya_dimuka','92ff72d000f73de60dfa0a592943c6daf217222ad62727b1c06552b4e643965f'),('0040_penanggung_biaya_dimuka','937934d4a6e8df49960cd79b5346e1d3c94d46d5df54ce8e616a52cd65ba7406'),('0041_otomasi_perusahaan','640a701b541a590b2a621027879dec1648b6515c28e4cdaffad56ef233ee7a91'),('0042_berulang_perusahaan','fbfb04cdfc055da3702ecb5172d1fd16a0ce7f18dceeaa5513ccd251924e5b08'),('0043_penawaran','f811ca26743cc793922675a5f8c9dd0ca3ddaa4f1a1d6c6c28a8fb88a08157a0'),('0044_pemesanan','985bd23bed1010a6c264f6312ee111d464a4c982dd0b0d9ae96db9226e1fd70f'),('0045_dp_pemesanan','ea7d72053c3628f9bbac3efa5f6005543747c7c2aab3cc6b65a0422213e8a7da'),('0046_pengiriman','153dd4c07dbb75e576adab07df1e797c527170b8e41cafea9bfdd30162ed74d7'),('0047_penjualan_fondasi','7d03dc005715b0ced60d312ae65c332262db173ff907d864667e85b5c25a0b64'),('0048_tagihan_barang','f1b05082c32dfa52b72a48a5b9529ec2839b1e5ba97e1c9e80a9049217198e48'),('0049_penyelesaian_penjualan','c9dc7eca03a8b6fdb09ab58d75c2e6e260280647d68dcf42eda2b3f466f5754a'),('0050_koreksi_retur_penjualan','679275e2861510fccb99455195c13803a5c8d96a195bc15f86d09b91a9e363e5'),('0051_penjualan_kontrak','f223ff17963a3d807e3cd4bb785de04f0ebf3e8985e34c493409b50ab544be9c'),('0052_penjualan_proof','ba0bc8630d5341a211b01de26253c4831b7e4697c1e45ce9dfdee26ef2da287e'),('0053_penjualan_baca','6e2485334adde95908174dcd0f5f1fceffd1dca4f19137ee87b6837f55b43a8b'),('0054_pengiriman_pajak','f7e9cb975e350b398794038f8c859d3f06a069184b4039b153ab8d9b346394e7'),('0055_penjualan_keuangan_proof','71dd82b70f8537f3abcf7811d00e5605f26ddbdd726a13e0b17aa957484fe8d6'),('0056_penjualan_entrypoint','2c9fcf03e6772fd5eacbc789a7a12889af7931f3e245d84ad0b3435f10edc179'),('0057_biaya_lunas','99262d201def69e4ea532a8e239f344685720f5736520cc9ebe8b5dd31856916'),('0058_biaya_berulang','f278695defeda4bc1709715d104321b901d3baad37381e7090dd340f0ca927fc'),('0059_biaya_berulang_ppn','b79f82daf246f90f5a7c981d2947f3632b0c323781da0861f57e8526a487d9af'),('0060_ppn_pembelian','1420b1c54064729cd54fc8878f8e57020ecf833d87664816db60f84704a3e1fb'),('0061_rekonsiliasi_bank_manual','bae445211c261105015615ede952592bbf7348a3522bb4080f3aef661fbe3a53')),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0062_aset_tetap')
 SELECT FROM expected e FULL JOIN observed o USING(versi)WHERE e.sha256 IS DISTINCT FROM o.sha256)
$$;
REVOKE ALL ON FUNCTION lajur.registri_aset_tetap62()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_aset_tetap62()TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur._kontrak_aset62()RETURNS void LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
BEGIN
 IF lajur.registri_aset_tetap62()IS NULL OR to_regclass('lajur.antrean_nomor_jurnal37')IS NULL THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kontrak Aset Tetap dan penomoran kanonis belum siap';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._kontrak_aset62()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;

CREATE FUNCTION lajur.simpan_aset_register62(uuid,integer,uuid,text,jsonb)RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;data jsonb:=$5;number text;
BEGIN
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 PERFORM lajur._kunci_request_aset62(t,ARRAY[$3]);
 IF $4 IN('tambah','ubah_info')THEN
  SELECT nomor INTO number FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,$1);
  IF $4='tambah'THEN
   IF data->>'nomor'IS DISTINCT FROM''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nomor aset diberikan otomatis saat Simpan';END IF;
   IF number IS NULL THEN number:=lajur._nomor_aset62(t);END IF;
   data:=jsonb_set(data,'{nomor}',to_jsonb(number));
  ELSIF number IS NULL OR data->>'nomor'IS DISTINCT FROM number THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Nomor aset historis tetap; ubah informasi melalui referensi aset yang sama';
  END IF;
 END IF;
 IF $4='ubah_info'AND data->>'mode'='dengan'
 AND EXISTS(SELECT FROM lajur.event_nonstok_kandidat e JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.id)=(e.perusahaan_id,e.perolehan_id)
 WHERE(h.perusahaan_id,h.aset_id)=(t,$1)AND e.jenis<>'buat')
 AND coalesce((SELECT akun_beban IS NOT NULL AND akun_akumulasi IS NOT NULL FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,$1)ORDER BY revisi DESC LIMIT 1),false)IS DISTINCT FROM true THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Lengkapi akun penyusutan yang kosong pada pengaturan aset sebelum memilih Dengan Penyusutan';END IF;
 RETURN lajur.simpan_aset_register($1,$2,$3,$4,data);
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_aset_register62(uuid,integer,uuid,text,jsonb)FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.simpan_aset_register62(uuid,integer,uuid,text,jsonb)TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.buat_perolehan_aset62(uuid,uuid,uuid,uuid,text,date,text,text)RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 RETURN lajur.buat_perolehan_nonstok_kandidat($1,$2,$3,$4,$5,$6,$7,$8);
END $$;
REVOKE ALL ON FUNCTION lajur.buat_perolehan_aset62(uuid,uuid,uuid,uuid,text,date,text,text)FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.buat_perolehan_aset62(uuid,uuid,uuid,uuid,text,date,text,text)TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.saldo_perolehan_aset62(uuid)RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 RETURN lajur.saldo_nonstok_kandidat($1);
END $$;
REVOKE ALL ON FUNCTION lajur.saldo_perolehan_aset62(uuid)FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.saldo_perolehan_aset62(uuid)TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.snapshot_perolehan_aset62(uuid,uuid,text,jsonb,uuid)RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 RETURN lajur.snapshot_nonstok_kandidat($1,$2,$3,$4,$5);
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_perolehan_aset62(uuid,uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.snapshot_perolehan_aset62(uuid,uuid,text,jsonb,uuid)TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.simpan_perolehan_aset62(uuid,uuid,uuid,text,jsonb,uuid,text)RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 RETURN lajur.simpan_nonstok_kandidat($1,$2,$3,$4,$5,$6,$7);
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_perolehan_aset62(uuid,uuid,uuid,text,jsonb,uuid,text)FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.simpan_perolehan_aset62(uuid,uuid,uuid,text,jsonb,uuid,text)TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.simpan_penawaran_aset62(uuid,uuid,uuid,integer,text,jsonb)RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 RETURN lajur.simpan_penawaran_aset_kandidat($1,$2,$3,$4,$5,$6);
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_penawaran_aset62(uuid,uuid,uuid,integer,text,jsonb)FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.simpan_penawaran_aset62(uuid,uuid,uuid,integer,text,jsonb)TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.bukti_aktif_aset62(uuid,uuid)RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 RETURN lajur.bukti_aktif_aset_kandidat($1,$2);
END $$;
REVOKE ALL ON FUNCTION lajur.bukti_aktif_aset62(uuid,uuid)FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.bukti_aktif_aset62(uuid,uuid)TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.simpan_penerimaan_aset62(uuid,uuid,uuid,uuid,integer,text,jsonb)RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 RETURN lajur.simpan_penerimaan_aset_kandidat($1,$2,$3,$4,$5,$6,$7);
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_penerimaan_aset62(uuid,uuid,uuid,uuid,integer,text,jsonb)FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.simpan_penerimaan_aset62(uuid,uuid,uuid,uuid,integer,text,jsonb)TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.simpan_rencana_susut62(uuid,uuid,uuid,text,jsonb)RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 RETURN lajur.simpan_rencana_susut_kandidat($1,$2,$3,$4,$5);
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_rencana_susut62(uuid,uuid,uuid,text,jsonb)FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.simpan_rencana_susut62(uuid,uuid,uuid,text,jsonb)TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.snapshot_review_susut62(uuid)RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 RETURN lajur.snapshot_review_susut_kandidat($1);
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_review_susut62(uuid)FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.snapshot_review_susut62(uuid)TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.review_susut62(uuid,uuid,uuid,jsonb)RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 RETURN lajur.review_susut_fixture($1,$2,$3,$4);
END $$;
REVOKE ALL ON FUNCTION lajur.review_susut62(uuid,uuid,uuid,jsonb)FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.review_susut62(uuid,uuid,uuid,jsonb)TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.snapshot_posting_susut62(uuid,date)RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 RETURN lajur.snapshot_susut_posting_kandidat($1,$2);
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_posting_susut62(uuid,date)FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.snapshot_posting_susut62(uuid,date)TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.posting_susut62(uuid,date,uuid,uuid,text)RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 RETURN lajur.posting_susut_fixture($1,$2,$3,$4,$5);
END $$;
REVOKE ALL ON FUNCTION lajur.posting_susut62(uuid,date,uuid,uuid,text)FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.posting_susut62(uuid,date,uuid,uuid,text)TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.snapshot_koreksi_susut62(uuid,uuid,jsonb)RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 RETURN lajur.snapshot_koreksi_susut_kandidat($1,$2,$3);
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_koreksi_susut62(uuid,uuid,jsonb)FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.snapshot_koreksi_susut62(uuid,uuid,jsonb)TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.balik_susut62(uuid,uuid,uuid,uuid,jsonb,text)RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 RETURN lajur.balik_susut_fixture($1,$2,$3,$4,$5,$6);
END $$;
REVOKE ALL ON FUNCTION lajur.balik_susut62(uuid,uuid,uuid,uuid,jsonb,text)FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.balik_susut62(uuid,uuid,uuid,uuid,jsonb,text)TO lajur_pilot_a,lajur_pilot_b;
ALTER TABLE lajur.event_nonstok_kandidat VALIDATE CONSTRAINT bukti_pengakuan_baru;
