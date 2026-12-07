-- TEST FIXTURE ONLY. Exact prior candidate bodies for receipt compatibility.
-- Never apply to hosted or use as an application installer.
-- Source commit a398c6d165d10ec998a1b17ac75674d7da6f8aca.

-- Original aset_nonstok.sql SHA256 0de1952eb3270098623fc8ae31228ed42b946ee6716aaf24d628bd3a1390d79b
CREATE OR REPLACE FUNCTION lajur.buat_perolehan_nonstok_kandidat(p_id uuid,p_key uuid,p_aset uuid,p_pemasok uuid,p_jenis text,p_hari date,p_ref text,p_currency text)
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
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/request/'||t::text||'/'||p_key::text,0));
 SELECT * INTO r FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.pengguna_id,r.payload) IS DISTINCT FROM(a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request berbeda';END IF;RETURN r.perolehan_id;
 END IF;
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

-- Original aset_penawaran.sql SHA256 90aa4412d24f698a458c33661d119195044f85c576970a9c1b666e0a33e777b4
CREATE OR REPLACE FUNCTION lajur.simpan_penawaran_aset_kandidat(p_id uuid,p_event uuid,p_key uuid,p_revisi integer,p_aksi text,p_data jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;prior lajur.audit_penawaran_aset_kandidat%ROWTYPE;r lajur.audit_penawaran_aset_kandidat%ROWTYPE;
 h lajur.penawaran_aset_kandidat%ROWTYPE;payload jsonb;allowed text[];k text;state text;reason text;day date;expiry date;asset uuid;supplier uuid;order_id uuid;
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
 -- Same request namespace as existing acquisition; create function can safely re-enter this lock.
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
   PERFORM lajur.buat_perolehan_nonstok_kandidat(order_id,p_key,h.aset_id,h.pemasok_id,'pesanan',day,p_data->>'referensi','IDR');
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
