-- DRAFT / INACTIVE. One canonical conversion30/correction33 writer only.
-- Root must seal _kontrak_lot72(), trusted _pin_instalasi_lot72(), identity and
-- generic nonce categories, plus the exact private canonical33 locked-tail
-- extraction before granting any public facade. No startup/request guard is
-- weakened: this public adapter enters once, acquires the entire old protocol,
-- then calls the SAME canonical table-writing tails used by legacy callers.
-- REQUIRED ROOT LOCK SEAM: a BEFORE STATEMENT INSERT OR UPDATE trigger on
-- canonical nomor_transfer_stok must acquire this same auxiliary company key
-- before its counter ROW lock. BEFORE ROW/header alone is too late and can
-- deadlock legacy counter->aux against this adapter's pair->aux->counter order.
-- Root must audit every counter caller and test disjoint-SKU races before seal.
-- No installation, runtime flag, GRANT, independent number or financial policy.
SET LOCAL ROLE lajur_pilot_owner;

CREATE FUNCTION lajur._alias_permintaan_konversi_lot72(k uuid)RETURNS uuid[]
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT ARRAY[k,lajur._id_adaptor_lot72(k,'create'),lajur._id_adaptor_lot72(k,'correction'),
  lajur._id_koreksi_konversi33(lajur._id_adaptor_lot72(k,'correction'),'pengganti')]
$$;

-- Only canonical warehouse/product/profile/pair locks, with the same hash
-- domains and sorted order as conversion30 and correction33. Request and DOC
-- locks must already be held. No valuation or journal logic is copied here.
CREATE FUNCTION lajur._kunci_data_perintah_lot72(t uuid,p jsonb,old_canonical uuid)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE old lajur.konversi_produk%ROWTYPE;g uuid;ids uuid[];pid uuid;mk bigint;pair integer;answer jsonb;
BEGIN
 IF t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Lingkup kunci konversi tidak sesuai';END IF;
 IF old_canonical IS NOT NULL THEN SELECT *INTO STRICT old FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(t,old_canonical);END IF;
 g:=CASE WHEN old_canonical IS NOT NULL THEN old.gudang_id ELSE(p->'input'->>'warehouse_id')::uuid END;
 IF p->>'action'='update'AND(p->'input'->>'warehouse_id')::uuid IS DISTINCT FROM g THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi mempertahankan gudang asal';END IF;
 SELECT array_agg(id ORDER BY id)INTO ids FROM(
  SELECT produk_id id FROM lajur.item_konversi_produk WHERE(perusahaan_id,dokumen_id)=(t,old_canonical)
  UNION SELECT(value->>'product_id')::uuid FROM jsonb_array_elements(coalesce(p->'input'->'materials','[]'::jsonb))
  UNION SELECT(value->>'product_id')::uuid FROM jsonb_array_elements(coalesce(p->'input'->'byproducts','[]'::jsonb))
  UNION SELECT(p->'input'->>'manufactured_product_id')::uuid
  UNION SELECT old.produk_id
 )x WHERE id IS NOT NULL;
 IF g IS NULL OR cardinality(ids)IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber kunci konversi belum lengkap';END IF;
 FOR mk IN SELECT DISTINCT k FROM(
  SELECT hashtextextended(t::text||g::text,22)k
  UNION ALL SELECT hashtextextended(t::text||x::text,5)FROM unnest(ids)x
 )v ORDER BY k LOOP PERFORM pg_advisory_xact_lock(mk);END LOOP;
 PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,g)FOR UPDATE;
 FOREACH pid IN ARRAY ids LOOP
  PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(t,pid)FOR UPDATE;
  PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,pid)FOR UPDATE;
 END LOOP;
 FOR pair IN SELECT DISTINCT hashtext(t::text||'/'||g::text||'/'||x::text)FROM unnest(ids)x ORDER BY 1 LOOP
  PERFORM pg_advisory_xact_lock(7146092,pair);
 END LOOP;
 SELECT jsonb_agg(jsonb_build_object('warehouse_id',g,'product_id',x)ORDER BY x)INTO answer FROM unnest(ids)x;
 RETURN answer;
END $$;

CREATE FUNCTION lajur.pratinjau_konversi_lot72(p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;p jsonb;plan jsonb;
BEGIN
 PERFORM lajur._kontrak_lot72();
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 p:=lajur._perintah_konversi_lot72(p_raw);
 IF(p->>'company_id')::uuid IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Konversi bukan milik perusahaan aktif';END IF;
 plan:=lajur._rencana_perintah_lot72(p);
 RETURN plan->'preview';
END $$;

CREATE FUNCTION lajur.simpan_konversi_lot72(p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p jsonb;t uuid;a uuid;role_id oid;key uuid;event uuid;doc uuid;keys uuid[];new_ids uuid[];old_ids uuid[];
 canonical uuid;correction uuid;create_id uuid;correction_id uuid;replacement_id uuid;create_key uuid;correction_key uuid;replacement_key uuid;
 known jsonb;plan jsonb;mapped jsonb;replacement_input jsonb;effective jsonb:='[]';selected jsonb;lot jsonb;lots jsonb;row record;
 prior lajur.versi_konversi_lot72%ROWTYPE;h lajur.dokumen_konversi_lot72%ROWTYPE;actual lajur.konversi_produk%ROWTYPE;
 original_aux uuid;forecast integer;revision integer;day date;pairs jsonb;pins jsonb;stored_plan jsonb;result_id uuid;number text;
BEGIN
 -- Exact one-command startup guard, before any XID or exclusive advisory lock.
 PERFORM lajur.awal_manufaktur28();PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 PERFORM lajur._kontrak_lot72();
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 p:=lajur._perintah_konversi_lot72(p_raw);
 IF(p->>'company_id')::uuid IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Konversi bukan milik perusahaan aktif';END IF;
 IF jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR p->>'fingerprint'!~'^[0-9a-f]{64}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa dampak terbaru sebelum Simpan';END IF;
 key:=(p->>'request_id')::uuid;event:=(p->>'event_id')::uuid;doc:=(p->>'document_id')::uuid;
 create_id:=lajur._id_adaptor_lot72(event,'create');correction_id:=lajur._id_adaptor_lot72(event,'correction');
 replacement_id:=lajur._id_koreksi_konversi33(correction_id,'pengganti');
 create_key:=lajur._id_adaptor_lot72(key,'create');correction_key:=lajur._id_adaptor_lot72(key,'correction');
 replacement_key:=lajur._id_koreksi_konversi33(correction_key,'pengganti');keys:=lajur._alias_permintaan_konversi_lot72(key);
 IF(SELECT count(DISTINCT x)FROM unnest(keys)x)<>4 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alias permintaan konversi bertabrakan';END IF;
 -- All current and potential child aliases are acquired ONCE before any DOC,
 -- warehouse/product/profile/pair, auxiliary-company lock or mutation.
 PERFORM lajur._kunci_request_aset62(t,keys);PERFORM lajur.kunci_request_stok26(t,keys);
 known:=lajur._status_permintaan_lot72(t,a,role_id,key,p);
 IF known IS NOT NULL THEN
  IF known->>'state'='cancelled'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah ditutup tanpa posting';END IF;
  RETURN known;
 END IF;
 PERFORM lajur.validasi_request_stok26(t,keys);
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/conversion-lot72/document/'||t::text||'/'||doc::text,72));
 SELECT *INTO prior FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
 IF p->>'action'='create'THEN
  IF prior.id IS NOT NULL OR EXISTS(SELECT FROM lajur.dokumen_konversi_lot72 WHERE(perusahaan_id,id)=(t,doc))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sudah ada; buka detail atau koreksi versi terakhir';END IF;
  canonical:=create_id;new_ids:=ARRAY[doc,event,canonical];old_ids:=ARRAY[]::uuid[];
 ELSE
  IF prior.id IS NULL OR prior.revisi IS DISTINCT FROM(p->>'revision')::integer OR prior.aksi='delete'OR prior.canonical_id IS NULL THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi konversi berubah atau sudah dihapus';END IF;
  SELECT *INTO STRICT actual FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(t,prior.canonical_id);
  correction:=correction_id;canonical:=CASE WHEN p->>'action'='update'THEN replacement_id END;
  new_ids:=array_remove(ARRAY[event,correction,canonical],NULL);old_ids:=ARRAY[doc,prior.canonical_id];
  original_aux:=lajur._id_event_kanonis_lot72(t,'conversion',prior.canonical_id,'masuk');
 END IF;
 IF(SELECT count(DISTINCT x)FROM unnest(new_ids)x)<>cardinality(new_ids)
 OR EXISTS(SELECT FROM unnest(new_ids)x WHERE x=ANY(keys))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas anak dan permintaan konversi harus berbeda';END IF;
 PERFORM lajur.kunci_dokumen_stok26(t,new_ids,old_ids);
 pairs:=lajur._kunci_data_perintah_lot72(t,p,prior.canonical_id);
 -- Auxiliary company lock is deliberately AFTER the entire canonical lock set.
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/lot72/company/'||t::text,72));
 pins:=lajur._pin_instalasi_lot72();PERFORM lajur._cek_pin_sumber_lot72('conversion',pins);
 plan:=lajur._rencana_perintah_lot72(p);
 IF plan->'preview'->>'fingerprint'IS DISTINCT FROM p->>'fingerprint'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber, saldo, lot atau periode berubah. Periksa dampak terbaru; isian tetap';END IF;
 IF(plan->>'canonical_id')::uuid IS DISTINCT FROM canonical OR(plan->>'correction_id')::uuid IS DISTINCT FROM correction THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas rencana tidak cocok dengan writer kanonis';END IF;
 mapped:=plan->'mapped_input';revision:=(p->>'revision')::integer+1;day:=(plan->'preview'->>'date')::date;
 IF revision>1000000 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Batas revisi dokumen sudah tercapai';END IF;
 IF p->>'action'<>'delete'THEN
  FOR row IN SELECT value x,ordinality::integer n FROM jsonb_array_elements(p->'input'->'materials')WITH ORDINALITY LOOP
   IF(row.x->>'quantity')::numeric=0 THEN CONTINUE;END IF;
   lots:='[]';
   FOR lot IN SELECT value FROM jsonb_array_elements(row.x->'lots')LOOP
    IF original_aux IS NOT NULL AND EXISTS(SELECT FROM lajur.lot_fisik72 l WHERE(l.perusahaan_id,l.id,l.sumber_event)=(t,(lot->>'lot_id')::uuid,original_aux))THEN
     RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Hasil konversi asal tidak boleh menjadi bahan penggantinya sendiri';END IF;
    forecast:=(lot->>'revision')::integer;
    IF p->>'action'='update'AND EXISTS(SELECT FROM lajur.baris_lot72 b WHERE(b.perusahaan_id,b.event_id,b.lot_id,b.gudang_id)=(t,original_aux,(lot->>'lot_id')::uuid,actual.gudang_id)AND b.perubahan_jumlah<0)THEN
     forecast:=forecast+1;
    END IF;
    IF forecast>1000000 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Revisi lot setelah pembalik melampaui batas';END IF;
    lots:=lots||jsonb_build_array(lot||jsonb_build_object('revision',forecast));
   END LOOP;
   effective:=effective||jsonb_build_array(jsonb_build_object('source_item_key','material:'||row.n,'lots',lots));
  END LOOP;
 END IF;
 stored_plan:=plan||jsonb_build_object('effective_allocations',effective);
 -- Claim only after status reconciliation and an exact under-lock plan. Any
 -- following failure rolls back this claim, lazy initialization and both legs.
 IF NOT lajur.klaim_request_aset_kandidat(key,'conversion_lot72',p,event)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan jalur lain';END IF;
 PERFORM lajur._mulai_catatan_lot72(t);
 -- Deferred header/canonical FKs permit staging this trusted version BEFORE
 -- the old tail. The narrow lot-only correction predicate can now verify its
 -- exact actor, source and generic request receipt without a client override.
 INSERT INTO lajur.versi_konversi_lot72(perusahaan_id,dokumen_id,revisi,id,asal_id,permintaan_id,aksi,tanggal,pengguna_id,prinsipal,prinsipal_oid,canonical_id,inverse_id,payload,snapshot)
 VALUES(t,doc,revision,event,prior.id,key,p->>'action',day,a,session_user::name,role_id,canonical,correction,p,stored_plan);
 IF p->>'action'='create'THEN
  result_id:=lajur._catat_konversi33(canonical,create_key,plan->>'book_fingerprint',(mapped->>'gudang')::uuid,(mapped->>'tanggal')::date,
   (mapped->>'produk')::uuid,(mapped->>'revisi')::integer,mapped->>'referensi',(mapped->>'jumlah')::numeric,mapped->>'satuan',mapped->'bahan',mapped->'biaya',mapped->'samping',mapped->>'dasar');
 ELSE
  replacement_input:=CASE WHEN p->>'action'='delete'THEN'{}'::jsonb ELSE mapped-ARRAY['gudang','tanggal','produk','revisi']::text[]END;
  result_id:=lajur._catat_aksi_konversi_lot72(correction,prior.canonical_id,correction_key,plan->>'book_fingerprint',CASE p->>'action'WHEN'update'THEN'ubah'ELSE'hapus'END,replacement_input);
 END IF;
 IF result_id IS DISTINCT FROM coalesce(canonical,prior.canonical_id)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hasil writer kanonis tidak cocok dengan rencana';END IF;
 -- Explicit order is required even if root's final callbacks repeat these
 -- same stored arrays: inverse first, then replacement; mirror is idempotent.
 IF correction IS NOT NULL THEN PERFORM lajur._cerminkan_lot72(t,'conversion',correction,'balik',pins,NULL,NULL);END IF;
 IF canonical IS NOT NULL THEN PERFORM lajur._cerminkan_lot72(t,'conversion',canonical,'masuk',pins,stored_plan->'effective_allocations',p->'input'->'operational_allocation');END IF;
 PERFORM lajur._bukti_saldo_cermin_lot72(t,pairs,NULL,NULL);
 SELECT *INTO h FROM lajur.dokumen_konversi_lot72 WHERE(perusahaan_id,id)=(t,doc);
 IF h.id IS NULL THEN
  IF p->>'action'<>'create'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Header dokumen asal tidak tersedia';END IF;
  SELECT nomor INTO STRICT number FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(t,canonical);
  INSERT INTO lajur.dokumen_konversi_lot72(perusahaan_id,id,nomor)VALUES(t,doc,number);
 ELSE number:=h.nomor;END IF;
 RETURN jsonb_build_object('document_id',doc,'event_id',event,'revision',revision,'number',number,'replayed',false);
END $$;

CREATE FUNCTION lajur.batalkan_permintaan_konversi_lot72(p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;p jsonb;key uuid;event uuid;keys uuid[];known jsonb;payload jsonb;alias_key uuid;
BEGIN
 PERFORM lajur.awal_manufaktur28();PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 PERFORM lajur._kontrak_lot72();
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 p:=lajur._perintah_konversi_lot72(p_raw);
 IF(p->>'company_id')::uuid IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Permintaan bukan milik perusahaan aktif';END IF;
 IF jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR p->>'fingerprint'!~'^[0-9a-f]{64}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian permintaan asli dan fingerprint wajib untuk pemulihan';END IF;
 key:=(p->>'request_id')::uuid;event:=(p->>'event_id')::uuid;keys:=lajur._alias_permintaan_konversi_lot72(key);
 IF(SELECT count(DISTINCT x)FROM unnest(keys)x)<>4 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alias pemulihan bertabrakan';END IF;
 -- Identical alias set and ordering to apply: never race a child create,
 -- inverse or replacement by locking only the browser request identity.
 PERFORM lajur._kunci_request_aset62(t,keys);PERFORM lajur.kunci_request_stok26(t,keys);
 known:=lajur._status_permintaan_lot72(t,a,role_id,key,p);IF known IS NOT NULL THEN RETURN known;END IF;
 PERFORM lajur.validasi_request_stok26(t,keys);PERFORM lajur.cek_identitas_stok26(t,ARRAY[event],true);
 payload:=jsonb_build_object('purpose','cancel_unconfirmed_conversion_lot_command','original_command',p,'principal',session_user::text,'principal_oid',role_id);
 -- Persist retirement of the entire locked family. A later legacy entry
 -- cannot use a derived child key after the master was terminally cancelled.
 FOREACH alias_key IN ARRAY keys LOOP
  IF NOT lajur.klaim_request_aset_kandidat(alias_key,'conversion_lot72_cancel',payload,event)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemulihan keluarga permintaan tidak dapat direkonsiliasi';END IF;
 END LOOP;
 -- Terminal receipt only; no lazy activation, source revision, stock or journal.
 RETURN jsonb_build_object('state','cancelled','request_id',key);
END $$;

REVOKE ALL ON FUNCTION lajur._alias_permintaan_konversi_lot72(uuid),lajur._kunci_data_perintah_lot72(uuid,jsonb,uuid),
 lajur.pratinjau_konversi_lot72(jsonb),lajur.simpan_konversi_lot72(jsonb),lajur.batalkan_permintaan_konversi_lot72(jsonb)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
