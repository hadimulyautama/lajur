-- Activation is one human action. The immutable review records that action;
-- it is not a recurring Finance approval or a monthly prerequisite.
CREATE OR REPLACE FUNCTION lajur.simpan_rencana_susut62(p_asset uuid,p_event uuid,p_key uuid,p_action text,p_data jsonb)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;review_key uuid;review_event uuid;job uuid;first_day date;snap jsonb;answer uuid;BEGIN
 PERFORM lajur._kontrak_aset62();
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 IF p_asset IS NULL OR p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_action IS NULL OR p_action NOT IN('mulai','hentikan')THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas aktivasi tidak sah';END IF;
 review_key:=md5('aset63/activation/request/'||t::text||'/'||p_asset::text)::uuid;
 review_event:=md5('aset63/activation/review/'||t::text||'/'||p_asset::text)::uuid;
 job:=md5('aset63/activation/job/'||t::text||'/'||p_asset::text)::uuid;
 IF p_key IN(review_key,review_event,job)OR p_event IN(review_key,review_event,job)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas aktivasi bertabrakan';END IF;
 PERFORM lajur._kunci_request_aset62(t,CASE WHEN p_action='mulai'THEN ARRAY[p_key,review_key]ELSE ARRAY[p_key]END);
 -- Known replay is validated by the original writer before inspecting today's clock.
 IF p_action='mulai'AND NOT EXISTS(SELECT FROM lajur.request_aset_kandidat r WHERE(r.perusahaan_id,r.permintaan_id)=(t,p_key))THEN
  first_day:=lajur.tanggal_susut63((p_data->>'mulai')::date,1);
  IF first_day<(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aktivasi mencakup tanggal20 sebelum hari aktivasi. Periode lampau ditahan; kebijakan pembukuan susulan belum ditetapkan';END IF;
 END IF;
 answer:=lajur.simpan_rencana_susut_kandidat(p_asset,p_event,p_key,p_action,p_data);
 IF p_action='mulai'AND NOT EXISTS(SELECT FROM lajur.jadwal_susut63 j WHERE(j.perusahaan_id,j.aset_id)=(t,p_asset))THEN
  first_day:=lajur.tanggal_susut63((p_data->>'mulai')::date,1);
  snap:=lajur.snapshot_review_susut_kandidat(p_asset);
  PERFORM lajur.review_susut_fixture(p_asset,review_event,review_key,jsonb_build_object(
   'alasan',p_data->>'alasan','referensi','Aktivasi penyusutan oleh pengguna',
   'fingerprint',snap->>'fingerprint','revisi',snap->>'revisi',
   'kebijakan','garis_lurus_bulan_penuh','konfirmasi_tanggal','ditinjau','konfirmasi_aktivasi','ditinjau'));
  INSERT INTO lajur.jadwal_susut63(perusahaan_id,aset_id,id,versi,rencana_id,review_id,diaktifkan_oleh,aturan,hari,pertama,jumlah_bulan)
  VALUES(t,p_asset,job,1,p_event,review_event,a,'tanggal20_bulan_berjalan_v1',20,first_day,(p_data->>'umur_bulan')::integer);
 END IF;
 RETURN answer;
END $$;

-- Human UI can view status/forecast and make audited corrections, but cannot
-- perform the normal monthly writer or create a separate approval chain.
REVOKE ALL ON FUNCTION lajur.review_susut62(uuid,uuid,uuid,jsonb),lajur.posting_susut62(uuid,date,uuid,uuid,text)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._hasil_susut63(t uuid,p_event uuid)RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('jenis',CASE WHEN e.jenis='ulang'THEN'sudah'ELSE e.jenis END,'id',e.id,'jurnal',e.jurnal_id,
  'ordinal',e.ordinal,'tanggal',e.tanggal,'alasan',e.alasan,'jumlah',e.jumlah)
 FROM lajur.pelaksanaan_susut63 e WHERE(e.perusahaan_id,e.id)=(t,p_event)
$$;
REVOKE ALL ON FUNCTION lajur._hasil_susut63(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.jalankan_susut_aset62(p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;j lajur.jadwal_susut63%ROWTYPE;p lajur.rencana_susut_aset_kandidat%ROWTYPE;
 e lajur.pelaksanaan_susut63%ROWTYPE;posted lajur.entry_susut_kandidat%ROWTYPE;
 attempt uuid:=gen_random_uuid();event_id uuid;post_key uuid;period_day date;bookday date;cutoff date;n integer;
 payload jsonb;snap jsonb;binding jsonb;fp text;state text:='berhasil';reason text:='';amount bigint:=0;
 journal uuid;depreciable numeric;prior_amount bigint;activation lajur.review_susut_posting_kandidat%ROWTYPE;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 PERFORM lajur._kontrak_aset62();
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_susut63('sistem')k;
 IF p_akar IS NULL OR p_key IS NULL OR p_versi IS DISTINCT FROM 1 OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 1200 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pelaksanaan penyusutan tidak sah';END IF;
 SELECT * INTO j FROM lajur.jadwal_susut63 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar);
 IF j.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Jadwal penyusutan perusahaan tidak tersedia';END IF;
 SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar);
 bookday:=lajur.tanggal_susut63(p.tanggal_mulai,p_ordinal);period_day:=date_trunc('month',bookday)::date;
 event_id:=lajur._identitas_susut63(t,p_akar,period_day,'jurnal');post_key:=lajur._identitas_susut63(t,p_akar,period_day,'posting');
 IF p_key IN(event_id,post_key,p_akar,j.id)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci percobaan harus terpisah dari kejadian buku';END IF;
 PERFORM lajur._kunci_request_aset62(t,ARRAY[p_key,post_key]);
 SELECT * INTO e FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.permintaan_id)=(t,p_key);
 IF e.id IS NOT NULL THEN
  IF(e.aset_id,e.versi,e.ordinal,e.pengguna_id,e.prinsipal,e.prinsipal_oid)IS DISTINCT FROM(p_akar,p_versi,p_ordinal,a,session_user::name,role_id)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci pelaksanaan sudah digunakan dengan data berbeda';END IF;
  RETURN lajur._hasil_susut63(t,e.id);
 END IF;
 -- Attempts occupy the existing global namespace as nonfinancial schedule
 -- receipts. Only the later canonical posting receipt requires journal evidence.
 PERFORM lajur.kunci_request_biaya(t,ARRAY[p_key]);PERFORM lajur.cek_request_baru_biaya(t,p_key);
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p.perolehan_id::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.id)=(t,p.perolehan_id)FOR UPDATE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 SELECT * INTO e FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id,x.ordinal)=(t,p_akar,p_ordinal)AND x.jenis IN('berhasil','nol');
 IF e.id IS NOT NULL THEN
  state:='ulang';journal:=e.jurnal_id;amount:=e.jumlah;
 ELSE
  SELECT coalesce(max(x.ordinal),0)+1 INTO n FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar)AND x.jenis IN('berhasil','nol');
  IF(j.versi,n)IS DISTINCT FROM(p_versi,p_ordinal)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Urutan penyusutan berubah; pilih ulang tanpa melewati periode';END IF;
  IF p_ordinal>j.jumlah_bulan THEN RETURN jsonb_build_object('jenis','selesai','jurnal',NULL);END IF;
  IF bookday>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN RETURN jsonb_build_object('jenis','belum_jatuh_tempo','jurnal',NULL,'tanggal',bookday);END IF;
  SELECT(x.payload->'data'->>'efektif')::date INTO cutoff FROM lajur.audit_rencana_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id,x.aksi)=(t,p_akar,'hentikan');
  IF cutoff IS NOT NULL AND bookday>=cutoff THEN RETURN jsonb_build_object('jenis','dihentikan','jurnal',NULL,'tanggal',bookday);END IF;
  IF EXISTS(SELECT FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id,x.ordinal,x.jenis)=(t,p_akar,p_ordinal,'gagal')AND x.waktu>clock_timestamp()-interval'5 minutes')THEN
  RETURN jsonb_build_object('jenis','menunggu_ulang','jurnal',NULL,'tanggal',bookday);END IF;
  BEGIN
   IF EXISTS(SELECT FROM lajur.koreksi_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar))THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada pembalik penyusutan; otomatisasi tertahan untuk koreksi rencana';END IF;
   -- Lock shared account/period configuration before final validation and posting.
   PERFORM 1 FROM lajur.aset_register x WHERE(x.perusahaan_id,x.id)=(t,p_akar)FOR SHARE;
   PERFORM 1 FROM lajur.rekening x WHERE x.perusahaan_id=t ORDER BY x.kode FOR SHARE;
   PERFORM 1 FROM lajur.periode x WHERE x.perusahaan_id=t ORDER BY x.id FOR SHARE;
   binding:=lajur.binding_susut_posting_kandidat(p_akar);
   SELECT * INTO STRICT activation FROM lajur.review_susut_posting_kandidat x WHERE(x.perusahaan_id,x.aset_id,x.id)=(t,p_akar,j.review_id);
   IF activation.binding IS DISTINCT FROM binding OR(j.rencana_id,j.pertama,j.jumlah_bulan)IS DISTINCT FROM(p.id,lajur.tanggal_susut63(p.tanggal_mulai,1),(p.konfigurasi->>'umur_bulan')::integer)THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aktivasi atau sumber berubah; otomatisasi tertahan';END IF;
   IF(SELECT count(*)=1 AND bool_and(x.terbuka)FROM lajur.periode x WHERE x.perusahaan_id=t AND x.awal<=bookday AND x.akhir>=bookday)IS NOT TRUE THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode tanggal20 tertutup atau tidak tersedia; urutan tetap, tanggal tidak digeser';END IF;
   depreciable:=p.basis-(p.konfigurasi->>'residu')::bigint;
   prior_amount:=round(depreciable*(p_ordinal-1)/j.jumlah_bulan)::bigint;
   amount:=round(depreciable*p_ordinal/j.jumlah_bulan)::bigint-prior_amount;
   IF(SELECT coalesce(sum(x.jumlah),0)FROM lajur.entry_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar))IS DISTINCT FROM prior_amount THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akumulasi penyusutan dan urutan tidak cocok';END IF;
   IF amount=0 THEN
    state:='nol';
   ELSE
    snap:=lajur.snapshot_susut_posting_kandidat(p_akar,period_day);
    fp:=encode(sha256(convert_to(snap::text,'UTF8')),'hex');
    journal:=lajur.posting_susut_fixture(p_akar,period_day,event_id,post_key,fp);
    IF journal IS DISTINCT FROM event_id THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas jurnal otomatis berbeda';END IF;
   END IF;
  EXCEPTION WHEN SQLSTATE'P0003'THEN
   GET STACKED DIAGNOSTICS reason=MESSAGE_TEXT;state:='gagal';reason:=left(reason,240);journal:=NULL;amount:=0;snap:=NULL;
  END;
 END IF;
 payload:=jsonb_build_object('aset',p_akar,'jadwal',j.id,'versi',p_versi,'ordinal',p_ordinal,'asal','sistem','aturan',j.aturan,'tanggal',bookday);
 INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id)VALUES(t,p_key,a,'penyusutan',payload,attempt);
 INSERT INTO lajur.pelaksanaan_susut63(perusahaan_id,id,aset_id,jadwal_id,versi,ordinal,tanggal,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,jenis,alasan,jurnal_id,jumlah,snapshot)
 VALUES(t,attempt,p_akar,j.id,p_versi,p_ordinal,bookday,p_key,a,session_user,role_id,state,reason,journal,amount,
  payload||jsonb_build_object('pelaksana','Sistem perusahaan','prinsipal',session_user,'prinsipal_oid',role_id,'aktivasi',to_jsonb(j),'perhitungan',snap));
 RETURN lajur._hasil_susut63(t,attempt);
END $$;

CREATE FUNCTION lajur.aset_susut_jatuh_tempo62(p_batas integer,p_kecuali uuid[])RETURNS SETOF jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;BEGIN
 PERFORM lajur._kontrak_aset62();SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('sistem')k;
 IF p_batas IS NULL OR p_batas NOT BETWEEN 1 AND 10 OR p_kecuali IS NULL OR cardinality(p_kecuali)>100 OR array_position(p_kecuali,NULL)IS NOT NULL THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Batas antrean penyusutan tidak sah';END IF;
 RETURN QUERY WITH pending AS(
  SELECT j.*,(SELECT coalesce(max(e.ordinal),0)+1 FROM lajur.pelaksanaan_susut63 e
   WHERE(e.perusahaan_id,e.aset_id)=(t,j.aset_id)AND e.jenis IN('berhasil','nol'))ke,
   (SELECT max(e.waktu)FROM lajur.pelaksanaan_susut63 e WHERE(e.perusahaan_id,e.aset_id)=(t,j.aset_id))last_attempt,
   (SELECT(a.payload->'data'->>'efektif')::date FROM lajur.audit_rencana_susut_kandidat a WHERE(a.perusahaan_id,a.aset_id,a.aksi)=(t,j.aset_id,'hentikan'))cutoff
  FROM lajur.jadwal_susut63 j WHERE j.perusahaan_id=t AND NOT(j.aset_id=ANY(p_kecuali))
   AND NOT EXISTS(SELECT FROM lajur.koreksi_susut_kandidat c WHERE(c.perusahaan_id,c.aset_id)=(t,j.aset_id))
 ),due AS(SELECT j.*,(j.pertama+make_interval(months=>j.ke-1))::date due_day FROM pending j)
 SELECT jsonb_build_object('akar',j.aset_id,'versi',j.versi,'ordinal',j.ke,'tanggal',j.due_day)
 FROM due j WHERE j.ke<=j.jumlah_bulan AND j.due_day<=(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date
 AND(j.cutoff IS NULL OR j.due_day<j.cutoff)
 AND NOT EXISTS(SELECT FROM lajur.pelaksanaan_susut63 e WHERE(e.perusahaan_id,e.aset_id,e.ordinal,e.jenis)=(t,j.aset_id,j.ke,'gagal')AND e.waktu>clock_timestamp()-interval'5 minutes')
 ORDER BY j.last_attempt ASC NULLS FIRST,j.due_day,j.aset_id LIMIT p_batas;
END $$;

CREATE FUNCTION lajur.status_susut_aset63(p_asset uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;j lajur.jadwal_susut63%ROWTYPE;ke integer;hari date;cutoff date;last_attempt jsonb;state text;BEGIN
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 IF NOT EXISTS(SELECT FROM lajur.aset_register x WHERE(x.perusahaan_id,x.id)=(t,p_asset))THEN RAISE NO_DATA_FOUND;END IF;
 SELECT * INTO j FROM lajur.jadwal_susut63 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset);
 IF j.id IS NULL THEN RETURN jsonb_build_object('status','belum_aktif','pelaksana','Sistem perusahaan','hari',20,'aturan','tanggal20_bulan_berjalan_v1');END IF;
 SELECT coalesce(max(x.ordinal),0)+1 INTO ke FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset)AND x.jenis IN('berhasil','nol');
 hari:=(j.pertama+make_interval(months=>ke-1))::date;
 SELECT(x.payload->'data'->>'efektif')::date INTO cutoff FROM lajur.audit_rencana_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id,x.aksi)=(t,p_asset,'hentikan');
 SELECT to_jsonb(x)INTO last_attempt FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset)ORDER BY x.waktu DESC,x.id DESC LIMIT 1;
 state:=CASE WHEN EXISTS(SELECT FROM lajur.koreksi_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset))THEN'perlu_koreksi'
 WHEN ke>j.jumlah_bulan THEN'selesai'WHEN cutoff IS NOT NULL AND hari>=cutoff THEN'dihentikan'
 WHEN last_attempt->>'jenis'='gagal'AND(last_attempt->>'ordinal')::integer=ke THEN'tertahan'ELSE'aktif'END;
 RETURN jsonb_build_object('status',state,'jadwal',to_jsonb(j),'ordinal_berikutnya',ke,'tanggal_berikutnya',CASE WHEN state IN('selesai','dihentikan')THEN NULL ELSE hari END,
  'pelaksanaan_terakhir',last_attempt,'penghentian',cutoff,'pelaksana','Sistem perusahaan',
  'worker',(SELECT to_jsonb(x)FROM lajur.kesehatan_aset63 x WHERE x.perusahaan_id=t));
END $$;

CREATE FUNCTION lajur.catat_kesehatan_aset62(p_perusahaan uuid,p_mesin text,p_status text,p_alasan text)RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 IF session_user<>'lajur_pilot_identity'OR p_mesin IS DISTINCT FROM'aset62'OR p_perusahaan IS NULL
 OR p_status IS NULL OR p_status NOT IN('siap','gangguan')OR p_alasan IS NULL OR p_alasan NOT IN('','transport','konfigurasi','metadata')
 OR(p_status='siap')IS DISTINCT FROM(p_alasan='')OR NOT EXISTS(SELECT FROM lajur.eksekutor_perusahaan41 x WHERE x.perusahaan_id=p_perusahaan)THEN
 RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Status worker aset tidak sah';END IF;
 INSERT INTO lajur.kesehatan_aset63(perusahaan_id,status,alasan,diperiksa_pada)VALUES(p_perusahaan,p_status,p_alasan,clock_timestamp())
 ON CONFLICT(perusahaan_id)DO UPDATE SET status=excluded.status,alasan=excluded.alasan,diperiksa_pada=excluded.diperiksa_pada;
END $$;
REVOKE ALL ON FUNCTION lajur.jalankan_susut_aset62(uuid,integer,integer,uuid),lajur.aset_susut_jatuh_tempo62(integer,uuid[]),lajur.status_susut_aset63(uuid),lajur.catat_kesehatan_aset62(uuid,text,text,text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.jalankan_susut_aset62(uuid,integer,integer,uuid),lajur.aset_susut_jatuh_tempo62(integer,uuid[])TO lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.status_susut_aset63(uuid)TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.catat_kesehatan_aset62(uuid,text,text,text)TO lajur_pilot_identity;
