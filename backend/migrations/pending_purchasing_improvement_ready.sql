-- PRIVATE manual readiness fact: no capital/AP/cash/tax journal, start date,
-- monthly human dependency, rewritten source snapshot or second payment.
CREATE FUNCTION lajur._siap_perbaikan_pembelian65(p_asset uuid,p_key uuid,p_data jsonb)RETURNS uuid
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;allocation uuid;ready_day date;ref text;payload jsonb;id uuid;s jsonb;known lajur.kesiapan_perbaikan_pembelian%ROWTYPE;nonce lajur.request_aset_kandidat%ROWTYPE;fresh boolean;
BEGIN
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 IF p_asset IS NULL OR p_key IS NULL OR p_asset=p_key OR jsonb_typeof(p_data)IS DISTINCT FROM'object'
 OR NOT(p_data?&ARRAY['allocation_id','ready_on','reference'])OR p_data-ARRAY['allocation_id','ready_on','reference']::text[]<>'{}'::jsonb
 OR EXISTS(SELECT FROM jsonb_each(p_data)x WHERE jsonb_typeof(x.value)<>'string')THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Lengkapi sumber, tanggal siap digunakan dan referensi';END IF;
 allocation:=lajur._uuid_penyesuaian_aset(p_data->>'allocation_id');ready_day:=lajur._tanggal_penyesuaian_aset(p_data->>'ready_on');ref:=btrim(p_data->>'reference');
 IF length(ref)NOT BETWEEN 1 AND 240 OR ref~'[[:cntrl:]]'OR ready_day>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau referensi siap pakai tidak sah';END IF;
 id:=md5('purchasing65/improvement-ready/'||t::text||'/'||allocation::text)::uuid;
 IF p_key=ANY(ARRAY[allocation,id])THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Request harus berbeda dari sumber dan hasil kesiapan';END IF;
 payload:=jsonb_build_object('module','purchasing65/improvement-ready','asset',p_asset,'data',p_data);
 PERFORM lajur._kunci_request_aset62(t,ARRAY[p_key]);
 SELECT *INTO nonce FROM lajur.request_aset_kandidat x WHERE(x.perusahaan_id,x.permintaan_id)=(t,p_key);
 IF nonce.permintaan_id IS NOT NULL THEN
  IF(nonce.pengguna_id,nonce.jalur,nonce.payload)IS DISTINCT FROM(a,'penerimaan',payload)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request siap pakai sudah dipakai untuk tindakan lain';END IF;
  IF NOT EXISTS(SELECT FROM lajur.kesiapan_perbaikan_pembelian x JOIN lajur.alokasi_perbaikan_pembelian src ON(src.perusahaan_id,src.id)=(x.perusahaan_id,x.alokasi_id)
    WHERE(x.perusahaan_id,x.id,x.alokasi_id,x.siap_pada,x.referensi,src.aset_id)=(t,nonce.hasil_id,allocation,ready_day,ref,p_asset))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Receipt siap pakai tidak cocok dengan sumber';END IF;
  RETURN nonce.hasil_id;
 END IF;
 PERFORM lajur._kunci_shared_penyesuaian_aset(p_asset,p_key,jsonb_build_object('aksi','source_ready','aset',p_asset,'data',payload),'manusia');
 SELECT f INTO STRICT s FROM lajur._fakta_perbaikan_pembelian(t,p_asset,NULL,NULL,NULL,ARRAY[allocation])f;
 IF s->'financial_valid'IS DISTINCT FROM'true'::jsonb OR s->'active'IS DISTINCT FROM'true'::jsonb
 OR(s->>'date')::date>ready_day OR(s->>'used_minor')::numeric>(s->>'ceiling_minor')::numeric THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber siap pakai tidak aktif, belum diakui atau tanggal mendahului sumber';END IF;
 IF(SELECT count(*)=1 AND bool_and(p.terbuka)FROM lajur.periode p WHERE p.perusahaan_id=t AND ready_day BETWEEN p.awal AND p.akhir)IS NOT TRUE THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal siap pakai harus pada periode terbuka; tanggal tidak digeser';END IF;
 SELECT *INTO known FROM lajur.kesiapan_perbaikan_pembelian x WHERE(x.perusahaan_id,x.alokasi_id)=(t,allocation);
 IF known.id IS NOT NULL AND(known.siap_pada,known.referensi)IS DISTINCT FROM(ready_day,ref)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kesiapan sudah tercatat; histori tidak ditimpa atau dijeda';END IF;
 id:=coalesce(known.id,md5('purchasing65/improvement-ready/'||t::text||'/'||allocation::text)::uuid);
 fresh:=lajur.klaim_request_aset_kandidat(p_key,'penerimaan',payload,id);
 IF NOT fresh THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request siap pakai berubah saat menunggu';END IF;
 IF known.id IS NULL THEN
  INSERT INTO lajur.kesiapan_perbaikan_pembelian(perusahaan_id,alokasi_id,id,siap_pada,permintaan_id,pengguna_id,referensi)
  VALUES(t,allocation,id,ready_day,p_key,a,ref);
 END IF;
 RETURN id;
END $$;
REVOKE ALL ON FUNCTION lajur._siap_perbaikan_pembelian65(uuid,uuid,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
