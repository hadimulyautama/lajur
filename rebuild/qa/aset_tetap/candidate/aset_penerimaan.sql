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
   IF(p_aksi='terima'AND prior.status<>'draf')OR(p_aksi='review'AND prior.status<>'diterima')OR p_data->>'penguasaan'NOT IN('belum_jelas','terverifikasi_skenario')OR length(btrim(p_data->>'referensi_review'))NOT BETWEEN 1 AND 240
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
