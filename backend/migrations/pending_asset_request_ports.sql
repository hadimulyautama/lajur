-- PRIVATE integrator ports. Not registered; full adoption remains fail-closed.
-- Purchasing retains acquisition/AP/DP/payment ownership. These ports reuse the
-- existing global request table, canonical draft/poster and source37 numbering.
-- Apply inside the one successor transaction while holding installer exclusive.
DO $nonce_contract$DECLARE old text;BEGIN
 IF NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND mode='ExclusiveLock'
 AND classid=(714602983771::bigint>>32)::oid AND objid=(714602983771::bigint&4294967295)::oid AND objsubid=1)THEN
 RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Port aset memerlukan kunci installer eksklusif';END IF;
 SELECT pg_get_constraintdef(oid)INTO STRICT old FROM pg_constraint
 WHERE conrelid='lajur.request_aset_kandidat'::regclass AND conname='request_aset_kandidat_jalur_check';
 IF old<>$expected$CHECK (((jalur = ANY (ARRAY['register'::text, 'penawaran'::text, 'perolehan'::text, 'nonstok'::text, 'penerimaan'::text, 'penyusutan'::text, 'posting_susut'::text, 'koreksi_susut'::text, 'profil_akun'::text])) OR (jalur = 'penyelesaian69'::text) OR (jalur = ANY (ARRAY['uang_muka70'::text, 'uang_muka70_cancel'::text])) OR (jalur = ANY (ARRAY['supplier_money71'::text, 'supplier_money71_cancel'::text])) OR (jalur = ANY (ARRAY['conversion_lot72'::text, 'conversion_lot72_cancel'::text]))))$expected$THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kontrak jalur request aset berubah';END IF;
 EXECUTE 'ALTER TABLE lajur.request_aset_kandidat DROP CONSTRAINT request_aset_kandidat_jalur_check';
 EXECUTE 'ALTER TABLE lajur.request_aset_kandidat ADD CONSTRAINT request_aset_kandidat_jalur_check CHECK ('
 ||substring(old FROM 8 FOR length(old)-8)||' OR jalur IN(''asset_adjustment'',''component_depreciation''))';
END $nonce_contract$;

-- Exact native schema75 canonical dependency binding; not an adoption token.
DO $ports_base$DECLARE r record;p pg_proc%ROWTYPE;BEGIN
 FOR r IN SELECT *FROM(VALUES ('lajur._konteks_susut63(text)','feaf4f3d616f0d7452af44fb90d7a5dc5e4320b2afcf1d421e6747e003008277','lajur_pilot_owner','{lajur_pilot_owner=X/lajur_pilot_owner}'),('lajur._kunci_request_aset62(uuid,uuid[])','832ef137ea708acc27983b7a379a288896c2071a4c73e6cfdc03df1e51afa1d5','lajur_pilot_owner','{lajur_pilot_owner=X/lajur_pilot_owner}'),('lajur._mulai_request_keuangan_aset62(uuid,text,jsonb,uuid)','88ff13efca4d4fa6e5901d7cfff715338d53ce41603fa65f515988cb065c13b5','lajur_pilot_owner','{lajur_pilot_owner=X/lajur_pilot_owner}'),('lajur._selesai_request_keuangan_aset62(uuid,text,jsonb,uuid)','a99880fd3aaefb3b05b089cccb87e750d2272b3300bd0f0f6c30cc14a69b2cc2','lajur_pilot_owner','{lajur_pilot_owner=X/lajur_pilot_owner}'),('lajur.cek_request_baru_biaya(uuid,uuid)','765bbac4f7d9634940dea4716b59a0b92b5ffd61c5ee990bc4965866fa3a1a54','lajur_pilot_owner','{lajur_pilot_owner=X/lajur_pilot_owner}'),('lajur.kunci_request_biaya(uuid,uuid[])','abfce6006b6762eb3398d501c02ee094d59308b34fd9ca3183c444fae2772f12','lajur_pilot_owner','{lajur_pilot_owner=X/lajur_pilot_owner}'),('lajur.posting_draf(uuid,integer,date,uuid)','a765b47a0f878abb9cb4e264972b84d98dfe265fd79baf8fb12924e9eb36a4cb','lajur_pilot_owner','{lajur_pilot_owner=X/lajur_pilot_owner,lajur_pilot_a=X/lajur_pilot_owner,lajur_pilot_b=X/lajur_pilot_owner}'))x(sig,sha,owner_name,acl)LOOP
  SELECT *INTO STRICT p FROM pg_proc WHERE oid=to_regprocedure(r.sig);
  IF encode(sha256(convert_to(pg_get_functiondef(p.oid),'UTF8')),'hex')IS DISTINCT FROM r.sha
  OR pg_get_userbyid(p.proowner)IS DISTINCT FROM r.owner_name OR p.proacl::text IS DISTINCT FROM r.acl THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dependensi port kanonis berubah';END IF;
 END LOOP;
END $ports_base$;

CREATE FUNCTION lajur._kunci_shared_penyesuaian_aset(p_asset uuid,p_key uuid,p_payload jsonb,p_asal text)RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;principal oid;fresh record;acquisition uuid;source_journal uuid;known jsonb;BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,principal FROM lajur._konteks_susut63(p_asal)k;
 IF p_asal IS NULL OR p_asal NOT IN('manusia','sistem')OR p_asset IS NULL OR p_key IS NULL OR p_key=p_asset
 OR jsonb_typeof(p_payload)IS DISTINCT FROM'object'OR p_payload->>'aset'IS DISTINCT FROM p_asset::text
 OR current_setting('transaction_isolation')<>'read committed'OR current_setting('transaction_read_only')<>'off'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Batas request penyesuaian tidak sah';END IF;
 -- Exact existing namespace/order, never a new module-local nonce lock.
 PERFORM lajur._kunci_request_aset62(t,ARRAY[p_key]);
 known:=lajur._receipt_penyesuaian_aset(t,a,p_asset,p_key,p_payload,p_asal);
 IF known IS NOT NULL THEN
  IF NOT EXISTS(SELECT FROM lajur.receipt_penyesuaian_aset_kandidat own JOIN lajur.request_aset_kandidat global_receipt
   ON(global_receipt.perusahaan_id,global_receipt.permintaan_id,global_receipt.pengguna_id,global_receipt.payload,global_receipt.hasil_id)
   =(own.perusahaan_id,own.permintaan_id,own.pengguna_id,own.payload,own.hasil_id)
   WHERE(own.perusahaan_id,own.permintaan_id)=(t,p_key)AND global_receipt.jalur=CASE WHEN own.jenis='revisi'THEN'asset_adjustment'ELSE'component_depreciation'END)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Receipt lokal tidak mempunyai hasil global yang sama';END IF;
 ELSE
  PERFORM lajur.kunci_request_biaya(t,ARRAY[p_key]);PERFORM lajur.cek_request_baru_biaya(t,p_key);
 END IF;
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
 SELECT h.id INTO STRICT acquisition FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.aset_id)=(t,p_asset);
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||acquisition::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.id,h.aset_id)=(t,acquisition,p_asset)FOR UPDATE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 PERFORM 1 FROM lajur.aset_register x WHERE(x.perusahaan_id,x.id)=(t,p_asset)FOR SHARE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 -- Existing source claims plus the proposed source; no guessed raw source grant.
 -- Purchasing's typed allocation/dependency fence must use the same source lock.
 IF p_payload->>'aksi'='revisi'AND coalesce(p_payload->'data'->>'sumber','')<>''THEN
  source_journal:=lajur._uuid_penyesuaian_aset(split_part(p_payload->'data'->>'sumber',':',1));
 END IF;
 PERFORM 1 FROM lajur.jurnal j WHERE j.perusahaan_id=t AND(j.id=source_journal OR j.id IN(
  SELECT c.jurnal_sumber FROM lajur.klaim_sumber_penyesuaian_aset_kandidat c WHERE(c.perusahaan_id,c.aset_id)=(t,p_asset)))ORDER BY j.id FOR SHARE;
 IF source_journal IS NOT NULL AND NOT EXISTS(SELECT FROM lajur.jurnal j WHERE(j.perusahaan_id,j.id)=(t,source_journal))THEN RAISE NO_DATA_FOUND;END IF;
 PERFORM 1 FROM lajur.rekening x WHERE x.perusahaan_id=t ORDER BY x.kode FOR SHARE;
 PERFORM 1 FROM lajur.periode x WHERE x.perusahaan_id=t ORDER BY x.id FOR SHARE;
 SELECT k.*INTO STRICT fresh FROM lajur._konteks_susut63(p_asal)k;
 IF(fresh.perusahaan_id,fresh.pengguna_id,fresh.prinsipal_oid)IS DISTINCT FROM(t,a,principal)THEN
 RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Pelaku atau perusahaan berubah saat menunggu';END IF;
 PERFORM lajur._jaga_penyesuaian_aset();
END $$;

CREATE FUNCTION lajur._posting_shared_penyesuaian_aset(p_asset uuid,p_event uuid,p_key uuid,p_day date,p_lines jsonb,p_snapshot jsonb,p_machine text)RETURNS uuid
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;event jsonb;envelope jsonb;original_key uuid;book_date date;root uuid;actual_machine text;existing uuid;BEGIN
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63(CASE WHEN p_machine='SUSUT'THEN'sistem'ELSE'manusia'END)k;
 IF p_asset IS NULL OR p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_day IS NULL OR NOT isfinite(p_day)
 OR p_machine IS NULL OR p_machine NOT IN('AT','SUSUT')OR jsonb_typeof(p_lines)IS DISTINCT FROM'array'
 OR jsonb_typeof(p_snapshot)IS DISTINCT FROM'object'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas posting penyesuaian tidak sah';END IF;
 IF p_machine='AT'THEN
  SELECT r.permintaan_id,r.efektif,r.aset_id,jsonb_build_object('aksi','revisi','aset',r.aset_id,'data',r.payload,'fingerprint',r.fingerprint)
  INTO STRICT original_key,book_date,root,envelope FROM lajur.revisi_penyesuaian_aset_kandidat r
  WHERE(r.perusahaan_id,r.id,r.pengguna_id,r.jurnal_id,r.baris)=(t,p_event,a,p_event,p_lines);
  IF encode(sha256(convert_to(p_snapshot::text,'UTF8')),'hex')IS DISTINCT FROM envelope->>'fingerprint'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Snapshot posting revisi tidak cocok kejadian';END IF;
 ELSE
  SELECT e.permintaan_id,e.tanggal,e.aset_id,e.payload INTO STRICT original_key,book_date,root,envelope
  FROM lajur.pelaksanaan_komponen_aset_kandidat e WHERE(e.perusahaan_id,e.id,e.pengguna_id,e.jurnal_id,e.baris)=(t,p_event,a,p_event,p_lines);
 END IF;
 IF(original_key,book_date,root)IS DISTINCT FROM(p_key,p_day,p_asset)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kejadian dan request posting berbeda';END IF;
 PERFORM lajur._kunci_shared_penyesuaian_aset(p_asset,p_key,envelope,CASE WHEN p_machine='SUSUT'THEN'sistem'ELSE'manusia'END);
 event:=lajur._peristiwa_jurnal_penyesuaian(t,p_event);
 actual_machine:=CASE WHEN event->>'kind'='penyusutan'THEN'SUSUT'ELSE'AT'END;
 IF event IS NULL OR(event->>'parent',event->>'journal_id',event->>'event_id')IS DISTINCT FROM(p_asset::text,p_event::text,p_event::text)
 OR(event->>'book_date')::date IS DISTINCT FROM p_day OR event->'lines'IS DISTINCT FROM p_lines OR actual_machine IS DISTINCT FROM p_machine THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi jurnal tidak cocok sumber bertipe';END IF;
 IF(SELECT count(*)=1 AND bool_and(p.terbuka)FROM lajur.periode p WHERE p.perusahaan_id=t AND p.awal<=p_day AND p.akhir>=p_day)IS DISTINCT FROM true THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode posting tertutup; tanggal asli tidak digeser';END IF;
 SELECT j.id INTO existing FROM lajur.jurnal j WHERE(j.perusahaan_id,j.id)=(t,p_event);
 IF existing IS NOT NULL THEN
  IF NOT lajur._bukti_jurnal_penyesuaian_aset(t,p_event,p_key,a,p_day,p_lines,p_machine)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal lama berbeda dari kejadian penyesuaian';END IF;
  RETURN existing;
 END IF;
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
 VALUES(p_event,t,a,CASE WHEN p_machine='SUSUT'THEN'Penyusutan komponen Sistem · 'ELSE'Penyesuaian aset · 'END||p_asset::text,p_lines);
 existing:=lajur.posting_draf(p_event,1,p_day,p_key);
 IF existing IS DISTINCT FROM p_event THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Poster kanonis menghasilkan jurnal berbeda';END IF;
 -- Event rows already exist: allocate through the SAME canonical resolver now,
 -- so evidence can be checked within this transaction. Deferred queue replay
 -- later verifies/reuses this number, never allocates a second one.
 PERFORM lajur._alokasi_nomor_jurnal37(t,p_event,false);
 IF NOT lajur._bukti_jurnal_penyesuaian_aset(t,p_event,p_key,a,p_day,p_lines,p_machine)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal dan audit posting kanonis tidak cocok';END IF;
 RETURN existing;
END $$;

CREATE FUNCTION lajur._selesai_shared_penyesuaian_aset(p_asset uuid,p_key uuid,p_payload jsonb,p_result jsonb,p_asal text)RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;r lajur.receipt_penyesuaian_aset_kandidat%ROWTYPE;
 rev lajur.revisi_penyesuaian_aset_kandidat%ROWTYPE;e lajur.pelaksanaan_komponen_aset_kandidat%ROWTYPE;
 global_receipt lajur.request_aset_kandidat%ROWTYPE;h integer;path text;valid boolean;BEGIN
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_susut63(p_asal)k;
 IF p_asset IS NULL OR p_key IS NULL OR p_asal IS NULL OR p_asal NOT IN('manusia','sistem')THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Finalisasi request aset tidak sah';END IF;
 h:=hashtext(t::text||'/'||p_key::text);
 IF NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND objsubid=2
 AND classid=7146071 AND objid=((h::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci global request tidak dimiliki';END IF;
 SELECT *INTO STRICT r FROM lajur.receipt_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.permintaan_id)=(t,p_key);
 IF(r.aset_id,r.pengguna_id,r.prinsipal,r.prinsipal_oid,r.asal,r.payload,r.hasil)
 IS DISTINCT FROM(p_asset,a,session_user::name,role_id,p_asal,p_payload,p_result)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Receipt penyesuaian tidak cocok hasil committed';END IF;
 IF r.jenis='revisi'THEN
  path:='asset_adjustment';SELECT *INTO STRICT rev FROM lajur.revisi_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.id,x.aset_id,x.permintaan_id,x.pengguna_id)=(t,r.revisi_id,p_asset,p_key,a);
  IF r.hasil IS DISTINCT FROM jsonb_build_object('id',rev.id,'versi',rev.versi,'jurnal',rev.jurnal_id,'aset',p_asset)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Receipt revisi tidak cocok identitas hasil';END IF;
  valid:=rev.jurnal_id IS NULL AND rev.baris='[]'::jsonb OR(rev.jurnal_id IS NOT NULL AND lajur._bukti_jurnal_penyesuaian_aset(t,rev.id,p_key,a,rev.efektif,rev.baris,'AT'));
 ELSIF r.jenis='penyusutan'THEN
  path:='component_depreciation';SELECT *INTO STRICT e FROM lajur.pelaksanaan_komponen_aset_kandidat x WHERE(x.perusahaan_id,x.id,x.aset_id)=(t,r.pelaksanaan_id,p_asset);
  IF r.hasil-ARRAY['jenis']::text[]IS DISTINCT FROM jsonb_build_object('id',e.id,'jurnal',e.jurnal_id,'ordinal',e.ordinal,'jumlah',e.jumlah,'tanggal',e.tanggal)
  OR(r.hasil->>'jenis'IN(CASE WHEN e.jumlah=0 THEN'nol'ELSE'berhasil'END,'sudah'))IS DISTINCT FROM true
  OR NOT EXISTS(SELECT FROM lajur.receipt_komponen_penyesuaian_aset rv WHERE(rv.perusahaan_id,rv.version_id,rv.ordinal)=(t,e.rencana_id,e.ordinal)AND rv.formula_valid)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Receipt komponen tidak cocok alokasi dan hasil';END IF;
  valid:=e.jumlah=0 AND e.jurnal_id IS NULL AND e.baris='[]'::jsonb OR(e.jumlah>0 AND lajur._bukti_jurnal_penyesuaian_aset(t,e.id,e.permintaan_id,e.pengguna_id,e.tanggal,e.baris,'SUSUT'));
 ELSE valid:=false;END IF;
 IF valid IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Finalisasi tanpa bukti kejadian dan jurnal sah';END IF;
 SELECT *INTO global_receipt FROM lajur.request_aset_kandidat x WHERE(x.perusahaan_id,x.permintaan_id)=(t,p_key);
 IF global_receipt.permintaan_id IS NOT NULL THEN
  IF(global_receipt.pengguna_id,global_receipt.jalur,global_receipt.payload,global_receipt.hasil_id)IS DISTINCT FROM(a,path,p_payload,r.hasil_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah dipakai hasil global lain';END IF;
  RETURN;
 END IF;
 INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id)
 VALUES(t,p_key,a,path,p_payload,r.hasil_id);
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_shared_penyesuaian_aset(uuid,uuid,jsonb,text),
lajur._posting_shared_penyesuaian_aset(uuid,uuid,uuid,date,jsonb,jsonb,text),
lajur._selesai_shared_penyesuaian_aset(uuid,uuid,jsonb,jsonb,text)
FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
