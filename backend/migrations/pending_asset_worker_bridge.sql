DO $bridge_before$DECLARE r record;p pg_proc%ROWTYPE;a jsonb;BEGIN
 IF NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND mode='ExclusiveLock'
  AND classid=(714602983771::bigint>>32)::oid AND objid=(714602983771::bigint&4294967295)::oid AND objsubid=1)THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Bridge memerlukan kunci otoritas eksklusif installer';END IF;
 FOR r IN SELECT *FROM(VALUES ('lajur.jalankan_susut_aset62(uuid,integer,integer,uuid)','03583a9968d9235994f843f17c75c95442e8a608602579231c245f2329f53b3f','[["lajur_automation_executor","lajur_pilot_owner","EXECUTE",false],["lajur_pilot_owner","lajur_pilot_owner","EXECUTE",false]]'::jsonb),('lajur.aset_susut_jatuh_tempo62(integer,uuid[])','45690f8091bd2e8716eb8e160cde8ad2d6df7f46b53271de2c951bc7f6bd5719','[["lajur_automation_executor","lajur_pilot_owner","EXECUTE",false],["lajur_pilot_owner","lajur_pilot_owner","EXECUTE",false]]'::jsonb))x(sig,sha,acl)LOOP
  SELECT *INTO STRICT p FROM pg_proc WHERE oid=to_regprocedure(r.sig);
  SELECT coalesce(jsonb_agg(jsonb_build_array(CASE WHEN x.grantee=0 THEN'PUBLIC'ELSE pg_get_userbyid(x.grantee)END,
   pg_get_userbyid(x.grantor),x.privilege_type,x.is_grantable)ORDER BY CASE WHEN x.grantee=0 THEN'PUBLIC'ELSE pg_get_userbyid(x.grantee)END,
   pg_get_userbyid(x.grantor),x.privilege_type,x.is_grantable),'[]')INTO a FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))x;
  IF pg_get_userbyid(p.proowner)<>'lajur_pilot_owner'OR encode(sha256(convert_to(pg_get_functiondef(p.oid),'UTF8')),'hex')<>r.sha OR a<>r.acl THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Definisi atau hak sumber bridge telah berubah';END IF;
 END LOOP;
END $bridge_before$;
DO $private_hooks$DECLARE item record;id oid;BEGIN
 FOR item IN SELECT *FROM(VALUES ('lajur._jalankan_susut_penyesuaian(uuid,uuid,integer,integer,uuid)',true),('lajur._aset_susut_lama_berlaku(uuid,uuid,date)',true),('lajur._aset_susut_penyesuaian_jatuh_tempo(uuid,integer,uuid[])',false),('lajur._sumber_jurnal_penyesuaian(uuid,uuid)',false),('lajur._kewajiban_susut_penyesuaian(uuid,date,date,date)',true))x(sig,security_definer)LOOP
  id:=to_regprocedure(item.sig);
  IF id IS NULL OR NOT EXISTS(SELECT FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner JOIN pg_language l ON l.oid=p.prolang
   WHERE p.oid=id AND r.rolname='lajur_pilot_owner'AND p.prosecdef=item.security_definer AND p.proconfig=ARRAY['search_path=pg_catalog']::text[] AND l.lanname IN('sql','plpgsql')
   AND NOT EXISTS(SELECT FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a WHERE a.privilege_type='EXECUTE'AND a.grantee<>p.proowner))THEN
   RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Hook aset native belum lengkap atau bukan privat';END IF;
 END LOOP;
END $private_hooks$;
CREATE OR REPLACE FUNCTION lajur.jalankan_susut_aset62(p_akar uuid, p_versi integer, p_ordinal integer, p_key uuid)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'pg_catalog'
AS $$
DECLARE bridge_result jsonb;t uuid;a uuid;role_id oid;j lajur.jadwal_susut63%ROWTYPE;p lajur.rencana_susut_aset_kandidat%ROWTYPE;
 e lajur.pelaksanaan_susut63%ROWTYPE;posted lajur.entry_susut_kandidat%ROWTYPE;
 attempt uuid:=gen_random_uuid();event_id uuid;post_key uuid;period_day date;bookday date;cutoff date;n integer;
 payload jsonb;snap jsonb;binding jsonb;fp text;state text:='berhasil';reason text:='';amount bigint:=0;
 journal uuid;depreciable numeric;prior_amount bigint;activation lajur.review_susut_posting_kandidat%ROWTYPE;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 PERFORM lajur._kontrak_aset62();
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_susut63('sistem')k;
 IF p_akar IS NULL OR p_key IS NULL OR p_versi IS NULL OR p_versi NOT BETWEEN 1 AND 1000000 OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 1200 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pelaksanaan efektif tidak sah';END IF;
 -- New callback takes the canonical request/acquisition locks and revalidates
 -- plan/fence. NULL means unmanaged only, never a skipped managed obligation.
 bridge_result:=lajur._jalankan_susut_penyesuaian(t,p_akar,p_versi,p_ordinal,p_key);
 IF bridge_result IS NOT NULL THEN
  IF jsonb_typeof(bridge_result)IS DISTINCT FROM'object'OR jsonb_typeof(bridge_result->'jenis')IS DISTINCT FROM'string'THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hasil penyusutan efektif tidak sah';END IF;
  RETURN bridge_result;
 END IF;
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
 IF lajur._aset_susut_lama_berlaku(t,p_akar,bookday)IS NOT TRUE THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Rencana lama telah digantikan; penulisan lama tertahan';END IF;
 SELECT * INTO e FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id,x.ordinal)=(t,p_akar,p_ordinal)AND x.jenis IN('berhasil','nol');
 IF e.id IS NOT NULL THEN
  state:='ulang';journal:=e.jurnal_id;amount:=e.jumlah;
 ELSE
  IF lajur._aset_diretur74(t,p.perolehan_id)THEN RETURN jsonb_build_object('jenis','dihentikan','jurnal',NULL,'alasan','Unit aset sudah diretur');END IF;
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
CREATE OR REPLACE FUNCTION lajur.aset_susut_jatuh_tempo62(p_batas integer, p_kecuali uuid[])
 RETURNS SETOF jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'pg_catalog'
AS $$
DECLARE t uuid;a uuid;bridge_jobs jsonb;BEGIN
 PERFORM lajur._kontrak_aset62();SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('sistem')k;
 IF p_batas IS NULL OR p_batas NOT BETWEEN 1 AND 10 OR p_kecuali IS NULL OR cardinality(p_kecuali)>100 OR array_position(p_kecuali,NULL)IS NOT NULL THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Batas antrean penyusutan tidak sah';END IF;

 SELECT coalesce(jsonb_agg(x),'[]')INTO bridge_jobs FROM lajur._aset_susut_penyesuaian_jatuh_tempo(t,p_batas,p_kecuali)x;
 IF jsonb_array_length(bridge_jobs)>p_batas OR EXISTS(SELECT FROM jsonb_array_elements(bridge_jobs)x
  WHERE jsonb_typeof(x)IS DISTINCT FROM'object'OR NOT(x?&ARRAY['company_id','akar','versi','ordinal','tanggal','last_attempt'])
  OR x-ARRAY['company_id','akar','versi','ordinal','tanggal','last_attempt']::text[]<>'{}'
  OR x->>'company_id'IS DISTINCT FROM t::text OR jsonb_typeof(x->'versi')IS DISTINCT FROM'number'
  OR jsonb_typeof(x->'ordinal')IS DISTINCT FROM'number'OR x->>'versi'!~'^[1-9][0-9]{0,6}$'OR x->>'ordinal'!~'^[1-9][0-9]{0,3}$'
  OR(x->>'ordinal')::integer>1200 OR(x->>'versi')::integer>1000000
  OR lajur._id_penerimaan68(x->>'akar')=ANY(p_kecuali)
  OR lajur._tanggal_penerimaan68(x->>'tanggal')>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Antrean rencana efektif tidak sesuai kontrak';END IF;
 IF(SELECT count(*)<>count(DISTINCT x->>'akar')FROM jsonb_array_elements(bridge_jobs)x)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Antrean komponen berulang';END IF;
 RETURN QUERY WITH legacy_jobs(job)AS(
 WITH pending AS(
  SELECT j.*,(SELECT coalesce(max(e.ordinal),0)+1 FROM lajur.pelaksanaan_susut63 e
   WHERE(e.perusahaan_id,e.aset_id)=(t,j.aset_id)AND e.jenis IN('berhasil','nol'))ke,
   (SELECT max(e.waktu)FROM lajur.pelaksanaan_susut63 e WHERE(e.perusahaan_id,e.aset_id)=(t,j.aset_id))last_attempt,
   (SELECT(a.payload->'data'->>'efektif')::date FROM lajur.audit_rencana_susut_kandidat a WHERE(a.perusahaan_id,a.aset_id,a.aksi)=(t,j.aset_id,'hentikan'))cutoff
  FROM lajur.jadwal_susut63 j WHERE j.perusahaan_id=t AND NOT(j.aset_id=ANY(p_kecuali))
   AND NOT EXISTS(SELECT FROM lajur.koreksi_susut_kandidat c WHERE(c.perusahaan_id,c.aset_id)=(t,j.aset_id))
 ),due AS(SELECT j.*,(j.pertama+make_interval(months=>j.ke-1))::date due_day FROM pending j)
 SELECT jsonb_build_object('akar',j.aset_id,'versi',j.versi,'ordinal',j.ke,'tanggal',j.due_day,'last_attempt',j.last_attempt)
 FROM due j WHERE j.ke<=j.jumlah_bulan AND j.due_day<=(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date
 AND lajur._aset_susut_lama_berlaku(t,j.aset_id,j.due_day)IS TRUE
 AND(j.cutoff IS NULL OR j.due_day<j.cutoff)
 AND NOT EXISTS(SELECT FROM lajur.pelaksanaan_susut63 e WHERE(e.perusahaan_id,e.aset_id,e.ordinal,e.jenis)=(t,j.aset_id,j.ke,'gagal')AND e.waktu>clock_timestamp()-interval'5 minutes')
 ORDER BY j.last_attempt ASC NULLS FIRST,j.due_day,j.aset_id LIMIT p_batas
 ), combined AS(SELECT job FROM legacy_jobs UNION ALL SELECT value FROM jsonb_array_elements(bridge_jobs))
 SELECT job-ARRAY['last_attempt','company_id']::text[] FROM combined
 ORDER BY (job->>'last_attempt')::timestamptz ASC NULLS FIRST,(job->>'tanggal')::date,(job->>'akar')::uuid LIMIT p_batas;
END $$;
