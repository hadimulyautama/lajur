-- Candidate-only request identity for asset paths; no shared registry mutation.
CREATE TABLE lajur.request_aset_kandidat(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),jalur text NOT NULL CHECK(jalur IN('register','penawaran','perolehan','nonstok','penerimaan','penyusutan','posting_susut','koreksi_susut')),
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
 IF p_key IS NULL OR p_hasil IS NULL OR p_jalur IS NULL OR p_jalur NOT IN('register','penawaran','perolehan','nonstok','penerimaan','penyusutan','posting_susut','koreksi_susut')OR p_payload IS NULL OR jsonb_typeof(p_payload)<>'object'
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
