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
  FOR lock_key IN SELECT x FROM unnest(ARRAY[p_key,order_key])x ORDER BY x LOOP
   PERFORM pg_advisory_xact_lock(hashtextextended('aset/request/'||t::text||'/'||lock_key::text,0));
  END LOOP;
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
