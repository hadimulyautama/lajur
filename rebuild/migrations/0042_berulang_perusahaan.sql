-- Company-owned recurring execution. No table, historical row, actor, or ordinal rewrite.

CREATE FUNCTION lajur._jalankan_berulang42(p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;s lajur.jurnal_berulang%ROWTYPE;e lajur.pelaksanaan_jurnal_berulang%ROWTYPE;
 ke integer;hari date;manual_id uuid;canonical_key uuid;posted uuid;event uuid:=gen_random_uuid();snap jsonb;state text:='berhasil';reason text:='';message text;
BEGIN
 IF p_akar IS NULL OR p_key IS NULL OR p_versi IS NULL OR p_versi<1 OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 100000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pelaksanaan tidak lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/jurnal-manual35/'||t::text,0));
 SELECT lajur.oid_aktor41() INTO STRICT role_id;
 IF lajur.asal_aktor41() IS DISTINCT FROM 'sistem' OR role_id IS NULL THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Pelaksanaan otomatis memerlukan Sistem perusahaan';END IF;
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
  'tanggal',hari,'ordinal',ke,'pelaksana','sistem','asal_pelaksanaan','otomatis','mesin',42,'pengguna',a,'prinsipal',session_user::name,'prinsipal_oid',role_id,
  'pembuat_versi',s.pengguna_id,'prinsipal_versi',s.prinsipal,'prinsipal_oid_versi',s.prinsipal_oid,'referensi',s.referensi,'baris',s.baris);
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

CREATE FUNCTION lajur.jadwal_jatuh_tempo42(p_batas integer,p_kecuali uuid[]) RETURNS SETOF jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;
BEGIN
 IF p_batas IS NULL OR p_batas NOT BETWEEN 1 AND 10 OR p_kecuali IS NULL OR cardinality(p_kecuali)>100
 OR array_position(p_kecuali,NULL) IS NOT NULL THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Batas pembacaan jadwal tidak valid';END IF;
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF lajur.asal_aktor41() IS DISTINCT FROM 'sistem' THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Antrean otomatis memerlukan Sistem perusahaan';END IF;
 RETURN QUERY
 WITH current_versions AS(
  SELECT DISTINCT ON(j.akar_id) j.* FROM lajur.jurnal_berulang j WHERE j.perusahaan_id=t ORDER BY j.akar_id,j.versi DESC
 ), pending AS(
  SELECT j.*,(SELECT coalesce(max(r.ordinal),0)+1 FROM lajur.pelaksanaan_jurnal_berulang r
   WHERE(r.perusahaan_id,r.akar_id,r.jenis)=(t,j.akar_id,'berhasil')) AS ke,
   (SELECT max(r.waktu) FROM lajur.pelaksanaan_jurnal_berulang r WHERE(r.perusahaan_id,r.akar_id)=(t,j.akar_id)) AS last_attempt
  FROM current_versions j WHERE j.aksi<>'hapus'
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

CREATE OR REPLACE FUNCTION lajur.status_jurnal_berulang36(p_akar uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;s lajur.jurnal_berulang%ROWTYPE;ke integer;hari date;otorisasi boolean;last_day date;tried boolean;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 SELECT * INTO s FROM lajur.jurnal_berulang WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY versi DESC LIMIT 1;
 IF NOT FOUND THEN RETURN NULL;END IF;
 SELECT coalesce(max(ordinal),0),max(tanggal) INTO ke,last_day FROM lajur.pelaksanaan_jurnal_berulang WHERE(perusahaan_id,akar_id,jenis)=(t,p_akar,'berhasil');
 SELECT EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang WHERE(perusahaan_id,akar_id)=(t,p_akar)) INTO tried;
 hari:=CASE WHEN s.aksi='hapus' THEN NULL ELSE lajur.tanggal_jurnal_berulang36(s.mulai,s.interval_bulan,s.selesai,ke+1) END;
 otorisasi:=lajur.sistem_perusahaan41(t);
 RETURN jsonb_build_object('akar',s.akar_id,'versi',s.versi,'status',CASE WHEN s.aksi='hapus' THEN 'dihapus' WHEN hari IS NULL THEN 'selesai' WHEN NOT otorisasi THEN 'sistem_belum_siap' WHEN NOT EXISTS(SELECT FROM lajur.kesehatan_otomasi41 h WHERE(h.perusahaan_id,h.mesin)=(t,'recurring41')AND h.diperiksa_pada>=clock_timestamp()-interval '3 minutes')THEN 'worker_belum_dikonfirmasi' WHEN EXISTS(SELECT FROM lajur.kesehatan_otomasi41 h WHERE(h.perusahaan_id,h.mesin,h.status)=(t,'recurring41','gangguan'))THEN 'sistem_belum_siap' WHEN EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang r WHERE(r.perusahaan_id,r.akar_id,r.versi_id,r.ordinal,r.jenis)=(t,p_akar,s.id,ke+1,'gagal'))THEN 'tertahan' ELSE 'aktif' END,
  'berikutnya',hari,'ordinal_berikutnya',ke+1,'jumlah_berhasil',ke,'terakhir',last_day,'pernah_dicoba',tried,'otorisasi_aktif',otorisasi,
  'pelaksana','sistem','perusahaan',t,'pembuat_versi',s.pengguna_id,
  'kesehatan_otomasi',(SELECT jsonb_build_object('status',h.status,'alasan',h.alasan,'diperiksa_pada',h.diperiksa_pada)FROM lajur.kesehatan_otomasi41 h WHERE(h.perusahaan_id,h.mesin)=(t,'recurring41')),
  'selesai_karena',CASE WHEN s.aksi='hapus' THEN 'dihentikan' WHEN hari IS NULL AND s.selesai IS NULL THEN 'batas_kalender' WHEN hari IS NULL THEN 'tanggal_selesai' ELSE NULL END,
  'coba_lagi_setelah',(SELECT max(r.waktu)+interval '5 minutes' FROM lajur.pelaksanaan_jurnal_berulang r WHERE(r.perusahaan_id,r.akar_id,r.versi_id,r.ordinal,r.jenis)=(t,p_akar,s.id,ke+1,'gagal')),
  'terakhir_gagal',(SELECT jsonb_build_object('alasan',r.alasan,'waktu',r.waktu,'tanggal',r.tanggal,'versi_id',r.versi_id) FROM lajur.pelaksanaan_jurnal_berulang r
   WHERE(r.perusahaan_id,r.akar_id,r.ordinal,r.jenis)=(t,p_akar,ke+1,'gagal') ORDER BY r.waktu DESC LIMIT 1));
END $$;

CREATE OR REPLACE FUNCTION lajur.jaga_jurnal_berulang36() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE s lajur.jurnal_berulang%ROWTYPE;manual lajur.jurnal_manual%ROWTYPE;hari date;t uuid;a uuid;role_id oid;expected jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 role_id:=lajur.oid_aktor41();
 IF NEW.perusahaan_id IS DISTINCT FROM t OR NEW.pengguna_id IS DISTINCT FROM a THEN RAISE EXCEPTION 'Pelaku atau perusahaan audit tidak sesuai konteks';END IF;
 IF TG_TABLE_NAME='jurnal_berulang' THEN
  IF NEW.aksi<>'buat' THEN
   SELECT * INTO STRICT s FROM lajur.jurnal_berulang WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.asal_id);
   IF(s.akar_id,s.versi,s.aksi='hapus') IS DISTINCT FROM(NEW.akar_id,NEW.basis_revisi,false) THEN
   RAISE EXCEPTION 'Rantai versi jadwal tidak sesuai';END IF;
  END IF;
 ELSE
  IF lajur.asal_aktor41() IS DISTINCT FROM 'sistem' OR(NEW.prinsipal,NEW.prinsipal_oid) IS DISTINCT FROM(session_user::name,role_id)THEN RAISE EXCEPTION 'Pelaksanaan harus berasal dari Sistem perusahaan';END IF;
  SELECT * INTO STRICT s FROM lajur.jurnal_berulang WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.versi_id);
  hari:=lajur.tanggal_jurnal_berulang36(s.mulai,s.interval_bulan,s.selesai,NEW.ordinal);
  IF(s.akar_id,s.aksi='hapus',hari)
   IS DISTINCT FROM(NEW.akar_id,false,NEW.tanggal) THEN
  RAISE EXCEPTION 'Snapshot pelaksanaan tidak sesuai versi jadwal';END IF;
  expected:=jsonb_build_object('versi_id',s.id,'versi',s.versi,'nomor_jadwal',s.nomor,'mulai',s.mulai,'interval_bulan',s.interval_bulan,'selesai',s.selesai,
  'tanggal',hari,'ordinal',NEW.ordinal,'pelaksana','sistem','asal_pelaksanaan','otomatis','mesin',42,'pengguna',a,'prinsipal',session_user::name,'prinsipal_oid',role_id,
  'pembuat_versi',s.pengguna_id,'prinsipal_versi',s.prinsipal,'prinsipal_oid_versi',s.prinsipal_oid,'referensi',s.referensi,'baris',s.baris);
  IF NEW.snapshot IS DISTINCT FROM expected THEN RAISE EXCEPTION 'Snapshot Sistem tidak sesuai template dan pelaksanaan';END IF;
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

CREATE FUNCTION lajur.jalankan_jurnal_berulang42(p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER VOLATILE SET search_path=pg_catalog AS $$
DECLARE result jsonb;root uuid;j record;t uuid;
BEGIN
 result:=lajur._jalankan_berulang42(p_akar,p_versi,p_ordinal,p_key);
 IF result->>'jenis'='berhasil' AND result->>'jurnal' IS NOT NULL THEN
  root:=(result->>'jurnal')::uuid;SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
  FOR j IN SELECT m.jurnal_id id FROM lajur.jurnal_manual m WHERE(m.perusahaan_id,m.akar_id)=(t,root) AND m.jurnal_id IS NOT NULL
   UNION SELECT m.pembalik_id FROM lajur.jurnal_manual m WHERE(m.perusahaan_id,m.akar_id)=(t,root) AND m.pembalik_id IS NOT NULL
   ORDER BY 1 LOOP
   PERFORM lajur._antre_nomor_jurnal37(j.id);
  END LOOP;
 END IF;
 RETURN result;
END $$;

CREATE OR REPLACE FUNCTION lajur.jalankan_jurnal_berulang36(p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER VOLATILE SET search_path=pg_catalog AS $$ BEGIN
 RAISE EXCEPTION USING ERRCODE='0A000',MESSAGE='Gunakan pelaksanaan Sistem perusahaan';
END $$;

CREATE OR REPLACE FUNCTION lajur._jalankan_berulang_inti36_37(p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER VOLATILE SET search_path=pg_catalog AS $$ BEGIN
 RAISE EXCEPTION USING ERRCODE='0A000',MESSAGE='Gunakan pelaksanaan Sistem perusahaan';
END $$;

CREATE OR REPLACE FUNCTION lajur.jadwal_jatuh_tempo36(p_batas integer,p_kecuali uuid[]) RETURNS SETOF jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$ BEGIN
 RAISE EXCEPTION USING ERRCODE='0A000',MESSAGE='Gunakan antrean Sistem perusahaan';
END $$;

CREATE FUNCTION lajur.registri_berulang_perusahaan42() RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0042_berulang_perusahaan' $$;
REVOKE ALL ON FUNCTION lajur._jalankan_berulang42(uuid,integer,integer,uuid),lajur.jalankan_jurnal_berulang42(uuid,integer,integer,uuid),
 lajur.jadwal_jatuh_tempo42(integer,uuid[]),lajur.registri_berulang_perusahaan42()
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.jalankan_jurnal_berulang42(uuid,integer,integer,uuid),lajur.jadwal_jatuh_tempo42(integer,uuid[]),
 lajur.registri_berulang_perusahaan42() TO lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.registri_berulang_perusahaan42() TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;

