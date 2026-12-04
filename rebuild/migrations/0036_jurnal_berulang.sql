-- Recurring schedules and execution receipts are metadata, never a second ledger.
CREATE TABLE lajur.jurnal_berulang (
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,akar_id uuid NOT NULL,versi integer NOT NULL CHECK(versi>0),
 asal_id uuid,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,aksi text NOT NULL CHECK(aksi IN('buat','ubah','hapus')),
 basis_revisi integer NOT NULL,mulai date NOT NULL CHECK(mulai>='1900-01-01'::date),
 interval_bulan smallint NOT NULL CHECK(interval_bulan BETWEEN 1 AND 12),selesai date CHECK(selesai>=mulai),
 nomor text NOT NULL CHECK(length(nomor) BETWEEN 1 AND 80),referensi text NOT NULL CHECK(length(referensi)<=500),
 baris jsonb NOT NULL,payload jsonb NOT NULL,tahun integer NOT NULL,urutan bigint,
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,akar_id,versi),UNIQUE(perusahaan_id,permintaan_id),
 UNIQUE(perusahaan_id,tahun,urutan),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.jurnal_berulang(perusahaan_id,id) DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,asal_id) REFERENCES lajur.jurnal_berulang(perusahaan_id,id),
 CHECK((aksi='buat' AND id=akar_id AND versi=1 AND basis_revisi=0 AND asal_id IS NULL AND urutan>0)
 OR(aksi IN('ubah','hapus') AND id<>akar_id AND versi=basis_revisi+1 AND asal_id IS NOT NULL AND urutan IS NULL))
);
CREATE INDEX jurnal_berulang_nomor ON lajur.jurnal_berulang(perusahaan_id,nomor);
CREATE TABLE lajur.pelaksanaan_jurnal_berulang (
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,akar_id uuid NOT NULL,versi_id uuid NOT NULL,
 ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 100000),tanggal date NOT NULL,
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,jenis text NOT NULL CHECK(jenis IN('berhasil','gagal')),
 alasan text NOT NULL CHECK(alasan IN('','periode','akun','identitas')),jurnal_akar_id uuid,snapshot jsonb NOT NULL,
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.jurnal_berulang(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,versi_id) REFERENCES lajur.jurnal_berulang(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,jurnal_akar_id) REFERENCES lajur.jurnal_manual(perusahaan_id,id),
 CHECK((jenis='berhasil' AND alasan='' AND jurnal_akar_id IS NOT NULL)
 OR(jenis='gagal' AND alasan<>'' AND jurnal_akar_id IS NULL))
);
CREATE UNIQUE INDEX jurnal_berulang_satu_kejadian ON lajur.pelaksanaan_jurnal_berulang(perusahaan_id,akar_id,ordinal) WHERE jenis='berhasil';
CREATE UNIQUE INDEX jurnal_berulang_satu_jurnal ON lajur.pelaksanaan_jurnal_berulang(perusahaan_id,jurnal_akar_id) WHERE jenis='berhasil';
CREATE INDEX jurnal_berulang_attempt ON lajur.pelaksanaan_jurnal_berulang(perusahaan_id,akar_id,waktu DESC);
CREATE INDEX jurnal_berulang_backoff ON lajur.pelaksanaan_jurnal_berulang(perusahaan_id,akar_id,versi_id,ordinal,waktu DESC) WHERE jenis='gagal';
DO $scope$
DECLARE n text;
BEGIN
 FOREACH n IN ARRAY ARRAY['jurnal_berulang','pelaksanaan_jurnal_berulang'] LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b',n);
  EXECUTE format('GRANT SELECT ON lajur.%I TO lajur_pilot_a,lajur_pilot_b',n);
 END LOOP;
END $scope$;

CREATE FUNCTION lajur.tanggal_jurnal_berulang36(p_mulai date,p_bulan integer,p_selesai date,p_ordinal integer)
RETURNS date LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE offset_bulan integer;tahun integer;bulan integer;hari integer;result date;
BEGIN
 IF p_mulai IS NULL OR p_mulai<'1900-01-01'::date OR p_bulan IS NULL OR p_bulan NOT BETWEEN 1 AND 12
 OR p_ordinal IS NULL OR p_ordinal<1 OR(p_selesai IS NOT NULL AND p_selesai<p_mulai)
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kalender jurnal berulang tidak valid';END IF;
 IF p_ordinal>100000 THEN RETURN NULL;END IF;
 offset_bulan:=extract(year FROM p_mulai)::integer*12+extract(month FROM p_mulai)::integer-1+(p_ordinal-1)*p_bulan;
 tahun:=offset_bulan/12;bulan:=offset_bulan%12+1;
 IF tahun>9999 THEN RETURN NULL;END IF;
 -- December9999 cannot be advanced to year10000 even to calculate month end.
 hari:=CASE WHEN bulan=12 THEN 31 ELSE extract(day FROM(make_date(tahun,bulan+1,1)-1))::integer END;
 result:=make_date(tahun,bulan,least(extract(day FROM p_mulai)::integer,hari));
 RETURN CASE WHEN p_selesai IS NOT NULL AND result>p_selesai THEN NULL ELSE result END;
END $$;
REVOKE ALL ON FUNCTION lajur.tanggal_jurnal_berulang36(date,integer,date,integer) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.normalisasi_jurnal_berulang36(p_raw jsonb) RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE mulai date;selesai date;bulan integer;manual jsonb;
BEGIN
 IF jsonb_typeof(p_raw) IS DISTINCT FROM 'object'
 OR NOT(p_raw?&ARRAY['mulai','interval_bulan','selesai','tanpa_akhir','nomor','referensi','baris'])
 OR p_raw-ARRAY['mulai','interval_bulan','selesai','tanpa_akhir','nomor','referensi','baris']::text[]<>'{}'
 OR jsonb_typeof(p_raw->'mulai') IS DISTINCT FROM 'string' OR(p_raw->>'mulai')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
 OR jsonb_typeof(p_raw->'interval_bulan') IS DISTINCT FROM 'number' OR(p_raw->>'interval_bulan')!~'^([1-9]|1[0-2])$'
 OR jsonb_typeof(p_raw->'tanpa_akhir') IS DISTINCT FROM 'boolean'
 OR NOT(jsonb_typeof(p_raw->'selesai') IN('string','null'))
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jadwal bulanan tidak valid';END IF;
 mulai:=(p_raw->>'mulai')::date;bulan:=(p_raw->>'interval_bulan')::integer;
 IF jsonb_typeof(p_raw->'selesai')='string' THEN
  IF(p_raw->>'selesai')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal selesai tidak valid';END IF;
  selesai:=(p_raw->>'selesai')::date;
 END IF;
 IF(p_raw->>'tanpa_akhir')::boolean IS DISTINCT FROM(selesai IS NULL) THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih tanggal selesai atau tanpa tanggal selesai secara jelas';END IF;
 PERFORM lajur.tanggal_jurnal_berulang36(mulai,bulan,selesai,1);
 manual:=lajur.normalisasi_jurnal_manual35(jsonb_build_object('tanggal',mulai,'nomor',p_raw->'nomor','referensi',p_raw->'referensi','baris',p_raw->'baris'));
 RETURN jsonb_build_object('mulai',mulai,'interval_bulan',bulan,'selesai',selesai,'tanpa_akhir',selesai IS NULL,
  'nomor',manual->'nomor','referensi',manual->'referensi','baris',manual->'baris');
END $$;
REVOKE ALL ON FUNCTION lajur.normalisasi_jurnal_berulang36(jsonb) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.simpan_jurnal_berulang36(p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;isi jsonb;e lajur.jurnal_berulang%ROWTYPE;s lajur.jurnal_berulang%ROWTYPE;
 event uuid;v_nomor text;mulai date;selesai date;bulan integer;counter bigint;yr integer;item jsonb;
 last_success integer;last_day date;pending_day date;
BEGIN
 IF p_akar IS NULL OR p_key IS NULL OR p_revisi IS NULL OR p_revisi<0 OR p_aksi IS NULL OR p_aksi NOT IN('buat','ubah','hapus') THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas jadwal tidak valid';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/jurnal-manual35/'||t::text,0));
 SELECT role_oid INTO STRICT role_id FROM lajur.prinsipal WHERE role_name=session_user;
 isi:=lajur.normalisasi_jurnal_berulang36(p_raw);
 SELECT * INTO e FROM lajur.jurnal_berulang WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(e.akar_id,e.basis_revisi,e.aksi,e.payload,e.pengguna_id,e.prinsipal,e.prinsipal_oid)
  IS DISTINCT FROM(p_akar,p_revisi,p_aksi,isi,a,session_user::name,role_id) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas permintaan jadwal sudah digunakan untuk isian lain';END IF;
  RETURN e.id;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed' THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Simpan baru memerlukan READ COMMITTED';END IF;
 IF EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang WHERE(perusahaan_id,permintaan_id)=(t,p_key)) THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas permintaan sudah digunakan untuk pelaksanaan';END IF;
 SELECT * INTO s FROM lajur.jurnal_berulang WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY versi DESC LIMIT 1;
 mulai:=(isi->>'mulai')::date;selesai:=(isi->>'selesai')::date;bulan:=(isi->>'interval_bulan')::integer;
 IF p_aksi='buat' THEN
  IF FOUND OR p_revisi<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jadwal sudah dibuat atau revisi berubah';END IF;
  IF mulai<(clock_timestamp() AT TIME ZONE 'Asia/Jakarta')::date THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jadwal baru mulai hari ini atau setelahnya';END IF;
 ELSE
  IF NOT FOUND OR s.versi<>p_revisi OR s.aksi='hapus' THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jadwal telah berubah atau dihentikan. Buka detail terbaru';END IF;
  IF p_aksi='hapus' THEN
   IF isi<>jsonb_build_object('mulai',s.mulai,'interval_bulan',s.interval_bulan,'selesai',s.selesai,'tanpa_akhir',s.selesai IS NULL,'nomor',s.nomor,'referensi',s.referensi,'baris',s.baris) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dampak penghentian berubah. Buka konfirmasi terbaru';END IF;
  ELSE
   IF(mulai,bulan) IS DISTINCT FROM(s.mulai,s.interval_bulan) THEN
    IF EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang WHERE(perusahaan_id,akar_id)=(t,p_akar)) THEN
     RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal mulai dan interval dikunci sejak percobaan pertama; hentikan jadwal dan buat jadwal baru untuk ritme berbeda';END IF;
    IF mulai<(clock_timestamp() AT TIME ZONE 'Asia/Jakarta')::date THEN
     RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal mulai baru tidak boleh lampau';END IF;
   END IF;
   SELECT coalesce(max(ordinal),0),max(tanggal) INTO last_success,last_day FROM lajur.pelaksanaan_jurnal_berulang WHERE(perusahaan_id,akar_id)=(t,p_akar) AND jenis='berhasil';
   IF selesai IS NOT NULL AND last_day IS NOT NULL AND selesai<last_day THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal selesai tidak boleh sebelum pelaksanaan yang sudah dibukukan';END IF;
   pending_day:=lajur.tanggal_jurnal_berulang36(s.mulai,s.interval_bulan,s.selesai,last_success+1);
   IF selesai IS NOT NULL AND pending_day IS NOT NULL AND selesai<pending_day
   AND EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang WHERE(perusahaan_id,akar_id,ordinal,jenis)=(t,p_akar,last_success+1,'gagal')) THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kejadian gagal tidak boleh dilewati lewat tanggal selesai; perbaiki penyebab atau Hapus jadwal secara eksplisit';END IF;
  END IF;
 END IF;
 -- Hapus a blocked schedule must still work when its account is inactive.
 IF p_aksi<>'hapus' THEN
  FOR item IN SELECT value FROM jsonb_array_elements(isi->'baris') LOOP
   IF NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,item->>'akun') AND r.aktif
    AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(t,r.kode) AND c.aktif)) THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun aktif yang dapat diposting untuk setiap baris';END IF;
  END LOOP;
 END IF;
 v_nomor:=isi->>'nomor';yr:=extract(year FROM mulai)::integer;
 IF p_aksi='buat' THEN
  SELECT coalesce(max(urutan),0)+1 INTO counter FROM lajur.jurnal_berulang WHERE perusahaan_id=t AND tahun=yr AND urutan IS NOT NULL;
  IF v_nomor='' THEN
   LOOP
    v_nomor:='JUB-'||yr::text||'-'||lpad(counter::text,greatest(6,length(counter::text)),'0');
    EXIT WHEN NOT EXISTS(SELECT FROM lajur.jurnal_berulang j WHERE j.perusahaan_id=t AND j.nomor=v_nomor);
    counter:=counter+1;
   END LOOP;
  END IF;
 ELSE
  IF v_nomor='' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nomor jadwal tidak boleh kosong';END IF;
 END IF;
 IF EXISTS(SELECT FROM lajur.jurnal_berulang j WHERE j.perusahaan_id=t AND j.nomor=v_nomor AND j.akar_id<>p_akar) THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Nomor sudah digunakan oleh jadwal lain';END IF;
 event:=CASE WHEN p_aksi='buat' THEN p_akar ELSE gen_random_uuid() END;
 INSERT INTO lajur.jurnal_berulang(perusahaan_id,id,akar_id,versi,asal_id,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,aksi,basis_revisi,
 mulai,interval_bulan,selesai,nomor,referensi,baris,payload,tahun,urutan)
 VALUES(t,event,p_akar,p_revisi+1,CASE WHEN p_aksi='buat' THEN NULL ELSE s.id END,p_key,a,session_user,role_id,p_aksi,p_revisi,
 mulai,bulan,selesai,v_nomor,isi->>'referensi',isi->'baris',isi,yr,CASE WHEN p_aksi='buat' THEN counter ELSE NULL END);
 RETURN event;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_jurnal_berulang36(uuid,integer,uuid,text,jsonb) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.simpan_jurnal_berulang36(uuid,integer,uuid,text,jsonb) TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.identitas_kejadian36(p_perusahaan uuid,p_akar uuid,p_ordinal integer,p_jenis text) RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur/jurnal-berulang36/'||p_perusahaan::text||'/'||p_akar::text||'/'||p_ordinal::text||'/'||p_jenis)::uuid
$$;
REVOKE ALL ON FUNCTION lajur.identitas_kejadian36(uuid,uuid,integer,text) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.jalankan_jurnal_berulang36(p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;s lajur.jurnal_berulang%ROWTYPE;e lajur.pelaksanaan_jurnal_berulang%ROWTYPE;
 ke integer;hari date;manual_id uuid;canonical_key uuid;posted uuid;event uuid:=gen_random_uuid();snap jsonb;state text:='berhasil';reason text:='';message text;
BEGIN
 IF p_akar IS NULL OR p_key IS NULL OR p_versi IS NULL OR p_versi<1 OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 100000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pelaksanaan tidak lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/jurnal-manual35/'||t::text,0));
 SELECT role_oid INTO STRICT role_id FROM lajur.prinsipal WHERE role_name=session_user;
 SELECT * INTO e FROM lajur.pelaksanaan_jurnal_berulang WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(e.akar_id,(e.snapshot->>'versi')::integer,e.ordinal,e.pengguna_id,e.prinsipal,e.prinsipal_oid) IS DISTINCT FROM(p_akar,p_versi,p_ordinal,a,session_user::name,role_id) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas pelaksanaan sudah digunakan untuk jadwal lain';END IF;
  RETURN jsonb_build_object('jenis',e.jenis,'id',e.id,'jurnal',e.jurnal_akar_id,'tanggal',e.tanggal,'ordinal',e.ordinal,'alasan',e.alasan);
 END IF;
 IF current_setting('transaction_isolation')<>'read committed' THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pelaksanaan baru memerlukan READ COMMITTED';END IF;
 IF EXISTS(SELECT FROM lajur.jurnal_berulang WHERE(perusahaan_id,permintaan_id)=(t,p_key)) THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas permintaan sudah digunakan untuk template';END IF;
 SELECT * INTO s FROM lajur.jurnal_berulang WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY versi DESC LIMIT 1;
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Jadwal tidak tersedia';END IF;
 IF s.aksi='hapus' THEN RETURN jsonb_build_object('jenis','dihentikan','jurnal',NULL);END IF;
 IF(s.pengguna_id,s.prinsipal,s.prinsipal_oid) IS DISTINCT FROM(a,session_user::name,role_id) THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan prinsipal penanggung jawab versi jadwal yang berlaku';END IF;
 SELECT coalesce(max(ordinal),0)+1 INTO ke FROM lajur.pelaksanaan_jurnal_berulang WHERE(perusahaan_id,akar_id)=(t,p_akar) AND jenis='berhasil';
 IF s.versi<>p_versi OR ke<>p_ordinal THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi atau kejadian berubah; pilih ulang jadwal tanpa memajukan kejadian lain';END IF;
 hari:=lajur.tanggal_jurnal_berulang36(s.mulai,s.interval_bulan,s.selesai,ke);
 IF hari IS NULL THEN RETURN jsonb_build_object('jenis','selesai','jurnal',NULL,'ordinal',ke);END IF;
 IF hari>(clock_timestamp() AT TIME ZONE 'Asia/Jakarta')::date THEN
 RETURN jsonb_build_object('jenis','belum_jatuh_tempo','jurnal',NULL,'tanggal',hari,'ordinal',ke);END IF;
 IF EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang r WHERE(r.perusahaan_id,r.akar_id,r.versi_id,r.ordinal,r.jenis)=(t,p_akar,s.id,ke,'gagal')
 AND r.waktu>clock_timestamp()-interval '5 minutes') THEN
 RETURN jsonb_build_object('jenis','menunggu_ulang','jurnal',NULL,'tanggal',hari,'ordinal',ke);END IF;
 manual_id:=lajur.identitas_kejadian36(t,p_akar,ke,'jurnal');canonical_key:=lajur.identitas_kejadian36(t,p_akar,ke,'posting');
 -- Never adopt a manually preempted root/key, even with matching amounts.
 IF EXISTS(SELECT FROM lajur.jurnal_manual m WHERE m.perusahaan_id=t AND(m.akar_id=manual_id OR m.permintaan_id=canonical_key))
 OR EXISTS(SELECT FROM lajur.jurnal j WHERE j.perusahaan_id=t AND(j.id=manual_id OR j.permintaan_id=canonical_key)) THEN
 state:='gagal';reason:='identitas';posted:=NULL;END IF;
 snap:=jsonb_build_object('versi_id',s.id,'versi',s.versi,'nomor_jadwal',s.nomor,'mulai',s.mulai,'interval_bulan',s.interval_bulan,'selesai',s.selesai,
  'tanggal',hari,'ordinal',ke,'penanggung_jawab',s.pengguna_id,'prinsipal',s.prinsipal,'prinsipal_oid',s.prinsipal_oid,'referensi',s.referensi,'baris',s.baris);
 -- A caught accounting failure rolls back the inner posting/draft as a unit;
 -- only its separate failed-attempt receipt is then appended.
 IF state='berhasil' THEN
 BEGIN
  posted:=lajur.simpan_jurnal_manual35(manual_id,0,canonical_key,'buat',
    jsonb_build_object('tanggal',hari,'nomor','','referensi',s.referensi,'baris',s.baris));
 EXCEPTION
 WHEN unique_violation THEN state:='gagal';reason:='identitas';posted:=NULL;
 WHEN raise_exception THEN
  GET STACKED DIAGNOSTICS message=MESSAGE_TEXT;
  IF message='Periode tidak tersedia' THEN state:='gagal';reason:='periode';posted:=NULL;
  ELSIF message='Akun atau nilai jurnal tidak valid' THEN state:='gagal';reason:='akun';posted:=NULL;
  ELSE RAISE;END IF;
 END;
 END IF;
 INSERT INTO lajur.pelaksanaan_jurnal_berulang(perusahaan_id,id,akar_id,versi_id,ordinal,tanggal,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,jenis,alasan,jurnal_akar_id,snapshot)
 VALUES(t,event,p_akar,s.id,ke,hari,p_key,a,session_user,role_id,state,reason,posted,snap);
 RETURN jsonb_build_object('jenis',state,'id',event,'jurnal',posted,'tanggal',hari,'ordinal',ke,'alasan',reason);
END $$;
REVOKE ALL ON FUNCTION lajur.jalankan_jurnal_berulang36(uuid,integer,integer,uuid) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.jalankan_jurnal_berulang36(uuid,integer,integer,uuid) TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.jadwal_jatuh_tempo36(p_batas integer,p_kecuali uuid[]) RETURNS SETOF jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;
BEGIN
 IF p_batas IS NULL OR p_batas NOT BETWEEN 1 AND 10 OR p_kecuali IS NULL OR cardinality(p_kecuali)>100
 OR array_position(p_kecuali,NULL) IS NOT NULL THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Batas pembacaan jadwal tidak valid';END IF;
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT role_oid INTO STRICT role_id FROM lajur.prinsipal WHERE role_name=session_user;
 RETURN QUERY
 WITH current_versions AS(
  SELECT DISTINCT ON(j.akar_id) j.* FROM lajur.jurnal_berulang j WHERE j.perusahaan_id=t ORDER BY j.akar_id,j.versi DESC
 ), pending AS(
  SELECT j.*,(SELECT coalesce(max(r.ordinal),0)+1 FROM lajur.pelaksanaan_jurnal_berulang r
   WHERE(r.perusahaan_id,r.akar_id,r.jenis)=(t,j.akar_id,'berhasil')) AS ke,
   (SELECT max(r.waktu) FROM lajur.pelaksanaan_jurnal_berulang r WHERE(r.perusahaan_id,r.akar_id)=(t,j.akar_id)) AS last_attempt
  FROM current_versions j WHERE j.aksi<>'hapus' AND(j.pengguna_id,j.prinsipal,j.prinsipal_oid)=(a,session_user::name,role_id)
   AND NOT(j.akar_id=ANY(p_kecuali))
 ), due AS(
  SELECT j.*,lajur.tanggal_jurnal_berulang36(j.mulai,j.interval_bulan,j.selesai,j.ke) AS hari FROM pending j
 )
 SELECT jsonb_build_object('akar',j.akar_id,'versi',j.versi,'tanggal',j.hari,'ordinal',j.ke)
 FROM due j WHERE j.hari IS NOT NULL AND j.hari<=(clock_timestamp() AT TIME ZONE 'Asia/Jakarta')::date
 AND NOT EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang r WHERE(r.perusahaan_id,r.akar_id,r.versi_id,r.ordinal,r.jenis)=(t,j.akar_id,j.id,j.ke,'gagal')
  AND r.waktu>clock_timestamp()-interval '5 minutes')
 -- Oldest pending within each schedule, round-robin by last attempt across
 -- schedules. Old blocked schedules cannot starve untouched valid schedules.
 ORDER BY j.last_attempt ASC NULLS FIRST,j.hari,j.akar_id LIMIT p_batas;
END $$;
REVOKE ALL ON FUNCTION lajur.jadwal_jatuh_tempo36(integer,uuid[]) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.jadwal_jatuh_tempo36(integer,uuid[]) TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.status_jurnal_berulang36(p_akar uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;s lajur.jurnal_berulang%ROWTYPE;ke integer;hari date;otorisasi boolean;last_day date;tried boolean;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 SELECT * INTO s FROM lajur.jurnal_berulang WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY versi DESC LIMIT 1;
 IF NOT FOUND THEN RETURN NULL;END IF;
 SELECT coalesce(max(ordinal),0),max(tanggal) INTO ke,last_day FROM lajur.pelaksanaan_jurnal_berulang WHERE(perusahaan_id,akar_id,jenis)=(t,p_akar,'berhasil');
 SELECT EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang WHERE(perusahaan_id,akar_id)=(t,p_akar)) INTO tried;
 hari:=CASE WHEN s.aksi='hapus' THEN NULL ELSE lajur.tanggal_jurnal_berulang36(s.mulai,s.interval_bulan,s.selesai,ke+1) END;
 SELECT EXISTS(SELECT FROM lajur.prinsipal p JOIN pg_roles r ON(r.rolname,r.oid)=(p.role_name,p.role_oid)
  JOIN lajur.pengguna u ON u.id=p.pengguna_id JOIN lajur.keanggotaan m ON(m.perusahaan_id,m.pengguna_id)=(p.perusahaan_id,p.pengguna_id)
  JOIN lajur.perusahaan c ON c.id=p.perusahaan_id
  WHERE(p.role_name,p.role_oid,p.perusahaan_id,p.pengguna_id)=(s.prinsipal,s.prinsipal_oid,t,s.pengguna_id)
   AND u.aktif AND m.aktif AND m.peran='admin' AND c.aktif AND r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls) INTO otorisasi;
 RETURN jsonb_build_object('akar',s.akar_id,'versi',s.versi,'status',CASE WHEN s.aksi='hapus' THEN 'dihapus' WHEN hari IS NULL THEN 'selesai' WHEN NOT otorisasi THEN 'akses_dijeda' ELSE 'aktif' END,
  'berikutnya',hari,'ordinal_berikutnya',ke+1,'jumlah_berhasil',ke,'terakhir',last_day,'pernah_dicoba',tried,'otorisasi_aktif',otorisasi,
  'penanggung_jawab',jsonb_build_object('pengguna',s.pengguna_id,'email',(SELECT u.email FROM lajur.pengguna u WHERE u.id=s.pengguna_id),'peran','admin'),
  'selesai_karena',CASE WHEN s.aksi='hapus' THEN 'dihentikan' WHEN hari IS NULL AND s.selesai IS NULL THEN 'batas_kalender' WHEN hari IS NULL THEN 'tanggal_selesai' ELSE NULL END,
  'coba_lagi_setelah',(SELECT max(r.waktu)+interval '5 minutes' FROM lajur.pelaksanaan_jurnal_berulang r WHERE(r.perusahaan_id,r.akar_id,r.versi_id,r.ordinal,r.jenis)=(t,p_akar,s.id,ke+1,'gagal')),
  'terakhir_gagal',(SELECT jsonb_build_object('alasan',r.alasan,'waktu',r.waktu,'tanggal',r.tanggal,'versi_id',r.versi_id) FROM lajur.pelaksanaan_jurnal_berulang r
   WHERE(r.perusahaan_id,r.akar_id,r.ordinal,r.jenis)=(t,p_akar,ke+1,'gagal') ORDER BY r.waktu DESC LIMIT 1));
END $$;
REVOKE ALL ON FUNCTION lajur.status_jurnal_berulang36(uuid) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.status_jurnal_berulang36(uuid) TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.jaga_jurnal_berulang36() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE s lajur.jurnal_berulang%ROWTYPE;manual lajur.jurnal_manual%ROWTYPE;hari date;
BEGIN
 IF TG_TABLE_NAME='jurnal_berulang' THEN
  IF NEW.aksi<>'buat' THEN
   SELECT * INTO STRICT s FROM lajur.jurnal_berulang WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.asal_id);
   IF(s.akar_id,s.versi,s.aksi='hapus') IS DISTINCT FROM(NEW.akar_id,NEW.basis_revisi,false) THEN
   RAISE EXCEPTION 'Rantai versi jadwal tidak sesuai';END IF;
  END IF;
 ELSE
  SELECT * INTO STRICT s FROM lajur.jurnal_berulang WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.versi_id);
  hari:=lajur.tanggal_jurnal_berulang36(s.mulai,s.interval_bulan,s.selesai,NEW.ordinal);
  IF(s.akar_id,s.aksi='hapus',s.pengguna_id,s.prinsipal,s.prinsipal_oid,hari)
   IS DISTINCT FROM(NEW.akar_id,false,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid,NEW.tanggal) THEN
  RAISE EXCEPTION 'Snapshot pelaksanaan tidak sesuai versi jadwal';END IF;
  IF NEW.jenis='berhasil' THEN
   SELECT * INTO STRICT manual FROM lajur.jurnal_manual WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.jurnal_akar_id);
   IF(manual.akar_id,manual.versi,manual.aksi,manual.tanggal,manual.pengguna_id,manual.referensi,manual.baris,manual.permintaan_id)
   IS DISTINCT FROM(lajur.identitas_kejadian36(NEW.perusahaan_id,NEW.akar_id,NEW.ordinal,'jurnal'),1,'buat',hari,NEW.pengguna_id,s.referensi,s.baris,lajur.identitas_kejadian36(NEW.perusahaan_id,NEW.akar_id,NEW.ordinal,'posting')) THEN
   RAISE EXCEPTION 'Jurnal canonical hasil pengulangan tidak sesuai';END IF;
   IF NEW.ordinal>1 AND NOT EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang r WHERE(r.perusahaan_id,r.akar_id,r.ordinal,r.jenis)=(NEW.perusahaan_id,NEW.akar_id,NEW.ordinal-1,'berhasil')) THEN
   RAISE EXCEPTION 'Kejadian tidak boleh melompati ordinal';END IF;
  END IF;
 END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_jurnal_berulang36() FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
CREATE CONSTRAINT TRIGGER jadwal_sesuai AFTER INSERT ON lajur.jurnal_berulang
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_jurnal_berulang36();
CREATE CONSTRAINT TRIGGER pelaksanaan_sesuai AFTER INSERT ON lajur.pelaksanaan_jurnal_berulang
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_jurnal_berulang36();
CREATE FUNCTION lajur.registri_jurnal_berulang36() RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0036_jurnal_berulang'
$$;
REVOKE ALL ON FUNCTION lajur.registri_jurnal_berulang36() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_jurnal_berulang36() TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
