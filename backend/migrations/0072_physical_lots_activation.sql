-- Private foundation initialization. Invoke only from a BEFORE canonical header
-- adapter while its existing stock/request locks are held. No GET, preview,
-- master save, journal entry or manual per-lot price establishes history.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._basis_aktivasi_lot72(t uuid)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE k lajur.kebijakan_biaya_stok%ROWTYPE;pairs jsonb;frontier bigint;body jsonb;fp text;
BEGIN
 IF t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Aktivasi lot harus pada perusahaan aktif';END IF;
 SELECT *INTO k FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;
 IF NOT FOUND THEN RETURN NULL;END IF;
 SELECT coalesce(max(ordinal),0)INTO frontier FROM lajur.dokumen_fisik_stok WHERE perusahaan_id=t;
 SELECT coalesce(jsonb_agg(jsonb_build_object('warehouse_id',gudang_id,'product_id',produk_id,'quantity_base',trim_scale(q)::text,'book_value_minor',v::text,'last_stock_date',stock_day)ORDER BY gudang_id,produk_id),'[]')INTO pairs
 FROM(SELECT gudang_id,produk_id,sum(perubahan_jumlah)q,sum(perubahan_nilai)v,max(tanggal) AS stock_day FROM lajur.peristiwa_stok WHERE perusahaan_id=t GROUP BY gudang_id,produk_id HAVING sum(perubahan_jumlah)<>0 OR sum(perubahan_nilai)<>0)x;
 IF EXISTS(SELECT FROM jsonb_array_elements(pairs)x WHERE(x->>'quantity_base')::numeric<0 OR(x->>'book_value_minor')::numeric<0
  OR((x->>'quantity_base')::numeric=0 AND(x->>'book_value_minor')::numeric<>0))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo stok belum dapat direkonsiliasi untuk pencatatan lot';END IF;
 body:=jsonb_build_object('contract','physical-lots72-v1','scope','company','company_id',t,'book_method',k.metode,'book_policy_id',k.id,
  'default_outgoing','physical_fifo_origin','frontier',frontier,'pairs',pairs,
  'opening_source_ids',(SELECT coalesce(jsonb_agg(id ORDER BY id),'[]')FROM lajur.saldo_awal_stok WHERE perusahaan_id=t),
  'initialized_business_date',(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date,'historical_origin','unidentified_no_assumed_purchase_batch_or_cost');
 fp:=lajur._hash_sumber_lot72(body);
 RETURN body||jsonb_build_object('baseline_hash',fp,'policy_id',md5('lajur/physical-policy72/'||t::text||'/'||fp)::uuid);
END $$;

CREATE FUNCTION lajur._mulai_catatan_lot72(t uuid)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE k lajur.kebijakan_lot72%ROWTYPE;body jsonb;pair jsonb;source jsonb;actor uuid;pid uuid;eid uuid;rid uuid;lot uuid;roleid oid;
 q numeric;part numeric;idx integer;day date;g uuid;p uuid;
BEGIN
 IF t IS NULL OR t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Pencatatan lot harus pada perusahaan aktif';END IF;
 -- All canonical-source BEFORE adapters must take this lock after their normal
 -- canonical request/document/master/pair locks, never in the opposite order.
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/lot72/company/'||t::text,72));
 SELECT *INTO k FROM lajur.kebijakan_lot72 WHERE perusahaan_id=t ORDER BY versi DESC LIMIT 1;
 IF FOUND THEN RETURN k.id;END IF;
 body:=lajur._basis_aktivasi_lot72(t);IF body IS NULL THEN RETURN NULL;END IF;
 SELECT pengguna_id INTO STRICT actor FROM lajur.konteks();SELECT oid INTO STRICT roleid FROM pg_roles WHERE rolname=session_user;
 pid:=(body->>'policy_id')::uuid;
 INSERT INTO lajur.kebijakan_lot72(perusahaan_id,id,versi,tanggal,frontier,dibuat_oleh,alasan,manifest)
 VALUES(t,pid,1,(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date,(body->>'frontier')::bigint,actor,
  'Pencatatan lot dimulai otomatis; saldo sebelumnya belum memiliki identitas batch yang terbukti',body);
 FOR pair IN SELECT value FROM jsonb_array_elements(body->'pairs')LOOP
  q:=(pair->>'quantity_base')::numeric;IF q=0 THEN CONTINUE;END IF;
  g:=(pair->>'warehouse_id')::uuid;p:=(pair->>'product_id')::uuid;day:=(pair->>'last_stock_date')::date;idx:=0;
  WHILE q>0 LOOP
   idx:=idx+1;part:=least(q,1000000000);
   eid:=md5('lajur/physical-genesis72/'||pid::text||'/'||g::text||'/'||p::text||'/'||idx)::uuid;
   rid:=md5('lajur/physical-genesis-request72/'||eid::text)::uuid;lot:=md5('lajur/physical-genesis-lot72/'||eid::text)::uuid;
   source:=jsonb_build_array(jsonb_build_object('source_item_key','opening-unidentified:'||idx,'product_id',p,'warehouse_id',g,'direction','in','quantity_base',trim_scale(part)::text));
   INSERT INTO lajur.peristiwa_lot72(perusahaan_id,id,kebijakan_id,permintaan_id,dokumen_id,modul_kanonis,event_kanonis,jenis_kaki,ordinal_stok,jenis,tanggal,asal_id,pengguna_id,prinsipal,prinsipal_oid,fingerprint,payload,sumber)
   VALUES(t,eid,pid,rid,NULL,'activation',eid,'unidentified-baseline',0,'activation',day,NULL,actor,session_user,roleid,
    lajur._hash_sumber_lot72(jsonb_build_object('baseline_hash',body->'baseline_hash','pair',pair,'part',idx,'quantity_base',trim_scale(part)::text)),
    jsonb_build_object('contract','unidentified-baseline72-v1','baseline_hash',body->'baseline_hash','pair',pair,'part',idx),source);
   INSERT INTO lajur.lot_fisik72(perusahaan_id,id,produk_id,sumber_event,jenis,label,batch_pemasok,jumlah_asal,nilai_buku_asal,biaya_batch_asal)
   VALUES(t,lot,p,eid,'unidentified','Saldo sebelum pencatatan lot',NULL,part,NULL,NULL);
   INSERT INTO lajur.baris_lot72(perusahaan_id,event_id,ordinal,lot_id,produk_id,gudang_id,sumber_ordinal,perubahan_jumlah,perubahan_biaya_batch)
   VALUES(t,eid,1,lot,p,g,1,part,NULL);
   q:=q-part;
  END LOOP;
 END LOOP;
 RETURN pid;
END $$;

CREATE FUNCTION lajur._bukti_aktivasi_lot72()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_lot72%ROWTYPE;k lajur.kebijakan_lot72%ROWTYPE;pair jsonb;actual numeric;parts integer;expected numeric;
BEGIN
 IF TG_TABLE_NAME='kebijakan_lot72'THEN k:=NEW;
 ELSIF TG_TABLE_NAME='peristiwa_lot72'THEN
  e:=NEW;IF e.jenis<>'activation'THEN RETURN NULL;END IF;
  SELECT *INTO STRICT k FROM lajur.kebijakan_lot72 WHERE(perusahaan_id,id)=(e.perusahaan_id,e.kebijakan_id);
 ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Proof aktivasi lot tidak sesuai';END IF;
 IF k.versi<>1 OR k.manifest->>'contract'IS DISTINCT FROM'physical-lots72-v1'OR k.id::text IS DISTINCT FROM k.manifest->>'policy_id'
 OR k.frontier IS DISTINCT FROM(k.manifest->>'frontier')::bigint
 OR k.manifest->>'baseline_hash'IS DISTINCT FROM lajur._hash_sumber_lot72(k.manifest-ARRAY['baseline_hash','policy_id'])
 OR k.id IS DISTINCT FROM md5('lajur/physical-policy72/'||k.perusahaan_id::text||'/'||(k.manifest->>'baseline_hash'))::uuid THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Dasar aktivasi lot tidak cocok dengan manifest';END IF;
 IF e.id IS NOT NULL AND(e.payload->>'contract'IS DISTINCT FROM'unidentified-baseline72-v1'OR e.payload->>'baseline_hash'IS DISTINCT FROM k.manifest->>'baseline_hash')THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo awal lot tidak cocok dengan manifest';END IF;
 FOR pair IN SELECT value FROM jsonb_array_elements(k.manifest->'pairs')LOOP
  SELECT coalesce(sum(b.perubahan_jumlah),0),count(DISTINCT b.event_id)INTO actual,parts
  FROM lajur.baris_lot72 b JOIN lajur.peristiwa_lot72 s ON(s.perusahaan_id,s.id)=(b.perusahaan_id,b.event_id)
  WHERE(s.perusahaan_id,s.kebijakan_id,s.jenis,b.produk_id,b.gudang_id)=(k.perusahaan_id,k.id,'activation',(pair->>'product_id')::uuid,(pair->>'warehouse_id')::uuid);
  expected:=(pair->>'quantity_base')::numeric;
  IF actual<>expected OR parts<>ceil(expected/1000000000)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah saldo sebelum pencatatan lot tidak cocok';END IF;
 END LOOP;
 IF EXISTS(SELECT FROM lajur.peristiwa_lot72 s WHERE(s.perusahaan_id,s.kebijakan_id,s.jenis)=(k.perusahaan_id,k.id,'activation')AND NOT EXISTS(
  SELECT FROM jsonb_array_elements(k.manifest->'pairs')x WHERE x=s.payload->'pair'))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo awal lot tidak termasuk manifest';END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER bukti_aktivasi_lot72 AFTER INSERT ON lajur.kebijakan_lot72 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._bukti_aktivasi_lot72();
CREATE CONSTRAINT TRIGGER bukti_aktivasi_event_lot72 AFTER INSERT ON lajur.peristiwa_lot72 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._bukti_aktivasi_lot72();
REVOKE ALL ON FUNCTION lajur._basis_aktivasi_lot72(uuid),lajur._mulai_catatan_lot72(uuid),lajur._bukti_aktivasi_lot72()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
-- No BEFORE adapter is attached until the mirror and all final proofs are ready.
