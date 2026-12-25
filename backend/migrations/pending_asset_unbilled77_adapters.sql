-- PRIVATE / UNREGISTERED77 canonical seams. Requires storage+basis first.
SET LOCAL ROLE lajur_pilot_owner;
DO $clones$DECLARE sig text;oldname text;newname text;definition text;BEGIN
 FOR sig,oldname,newname IN VALUES
 ('lajur.snapshot_nonstok_kandidat(uuid,uuid,text,jsonb,uuid)','snapshot_nonstok_kandidat','_snapshot_nonstok_inti76_serah77'),
 ('lajur._snapshot_keuangan_pembelian65(uuid,uuid,text,jsonb,uuid)','_snapshot_keuangan_pembelian65','_snapshot_keuangan_inti76_serah77'),
 ('lajur.simpan_keuangan_pembelian65(uuid,uuid,uuid,text,jsonb,uuid,text)','simpan_keuangan_pembelian65','_simpan_keuangan_inti77_serah77')
 LOOP
  IF EXISTS(SELECT FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname=newname)THEN RAISE EXCEPTION 'Seam already installed';END IF;
  SELECT pg_get_functiondef(oid)INTO STRICT definition FROM pg_proc WHERE oid=to_regprocedure(sig)
  AND proowner='lajur_pilot_owner'::regrole AND proconfig=ARRAY['search_path=pg_catalog'];
  IF strpos(definition,'CREATE OR REPLACE FUNCTION lajur.'||oldname||'(')<>1 THEN RAISE EXCEPTION 'Exact current source signature required';END IF;
  EXECUTE replace(definition,'CREATE OR REPLACE FUNCTION lajur.'||oldname||'(','CREATE FUNCTION lajur.'||newname||'(');
 END LOOP;
END $clones$;
REVOKE ALL ON FUNCTION lajur._snapshot_nonstok_inti76_serah77(uuid,uuid,text,jsonb,uuid),
 lajur._snapshot_keuangan_inti76_serah77(uuid,uuid,text,jsonb,uuid),
 lajur._simpan_keuangan_inti77_serah77(uuid,uuid,uuid,text,jsonb,uuid,text)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_anak_serah77(p_id uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;u lajur.unit_serah_terima77%ROWTYPE;root lajur.pengakuan_serah_terima77%ROWTYPE;
 h lajur.perolehan_nonstok_kandidat%ROWTYPE;asset lajur.aset_register%ROWTYPE;
 profile lajur.profil_akun_aset62%ROWTYPE;src lajur.event_nonstok_kandidat%ROWTYPE;
 ctx lajur.konteks_adopsi_serah77%ROWTYPE;proof jsonb;periods jsonb;history jsonb;balance jsonb;
 day date;amount bigint;business text;debit text;credit text;expected text[];old_profile jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 SELECT *INTO STRICT u FROM lajur.unit_serah_terima77 WHERE(perusahaan_id,perolehan_id)=(t,p_id);
 SELECT *INTO STRICT root FROM lajur.pengakuan_serah_terima77 WHERE(perusahaan_id,dokumen_id)=(t,u.dokumen_id);
 SELECT *INTO STRICT h FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id,aset_id)=(t,p_id,u.aset_id);
 SELECT *INTO STRICT asset FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,u.aset_id);
 SELECT *INTO STRICT profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,u.aset_id)ORDER BY revisi DESC LIMIT 1;
 IF(profile.akun_aset,profile.akun_dp,profile.akun_utang)IS DISTINCT FROM(u.akun_aset,u.akun_dp,u.akun_utang)
 OR NOT EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 x WHERE(x.perusahaan_id,x.dokumen_id,x.unit_id,x.aset_id,x.perolehan_id)=(t,u.dokumen_id,u.unit_id,u.aset_id,p_id))
 OR NOT EXISTS(SELECT FROM lajur.konteks_pembelian_anak65 x WHERE(x.perusahaan_id,x.backend,x.transaksi,x.dokumen_id,x.perolehan_id,x.aksi)=(t,pg_backend_pid(),txid_current(),u.dokumen_id,p_id,p_aksi))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan/adopsi unit harus melalui sumber induk dan akun historis yang sama';END IF;
 IF EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat z WHERE(z.perusahaan_id,z.aset_id)=(t,u.aset_id))
 OR EXISTS(SELECT FROM lajur.entry_susut_kandidat z WHERE(z.perusahaan_id,z.aset_id)=(t,u.aset_id))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Adopsi setelah aktivasi penyusutan memerlukan penyesuaian prospektif berjejak';END IF;
 IF jsonb_typeof(p_data)IS DISTINCT FROM'object'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian unit tidak sah';END IF;
 balance:=lajur.saldo_nonstok_kandidat(p_id);
 IF p_aksi='akui'THEN
  expected:=ARRAY['tanggal','jumlah','nomor_tagihan','tanggal_tagihan','bukti','scope_pajak','bunga','biaya','penerimaan_id'];
  IF p_event IS DISTINCT FROM u.pengakuan_id OR p_asal IS NOT NULL OR h.nomor_tagihan IS NOT NULL
  OR p_data->'nomor_tagihan'IS DISTINCT FROM'null'::jsonb OR p_data->'tanggal_tagihan'IS DISTINCT FROM'null'::jsonb
  OR p_data->>'tanggal'IS DISTINCT FROM root.tanggal::text OR p_data->>'jumlah'IS DISTINCT FROM u.jumlah::text
  OR p_data->>'bukti'IS DISTINCT FROM'Pengakuan serah terima '||root.penerimaan_id::text||'/'||u.unit_id::text
  OR p_data->>'penerimaan_id'IS DISTINCT FROM u.bukti_id::text
  OR p_data->>'scope_pajak'IS DISTINCT FROM'tanpa_ppn_biaya_bunga'OR p_data->>'bunga'IS DISTINCT FROM'0'OR p_data->>'biaya'IS DISTINCT FROM'0'
  OR(balance->>'akui_aktif')::integer<>0 OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_event))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perintah unit bukan pengakuan serah terima asli yang belum diposting';END IF;
  proof:=lajur.bukti_aktif_aset_kandidat(p_id,u.bukti_id);
  IF proof IS NULL OR proof->'audit'->>'status'IS DISTINCT FROM'diterima'
  OR proof->'audit'->'payload'->'data'->>'penguasaan'IS DISTINCT FROM'terverifikasi'
  OR(proof->'bukti'->>'aset_id')::uuid IS DISTINCT FROM u.aset_id
  OR(proof->'bukti'->>'pemasok_id')::uuid IS DISTINCT FROM h.pemasok_id
  OR root.tanggal<(proof->'audit'->'payload'->'data'->>'tanggal_penguasaan')::date
  OR asset.tanggal_tiba IS NULL OR root.tanggal<asset.tanggal_tiba THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti penerimaan/penguasaan aset kanonis belum sah';END IF;
  day:=root.tanggal;amount:=u.jumlah;debit:=u.akun_aset;credit:=u.akun_akrual;business:=p_data->>'bukti';
 ELSIF p_aksi='balik'THEN
  expected:=ARRAY['bukti'];
  SELECT *INTO STRICT ctx FROM lajur.konteks_adopsi_serah77 WHERE(perusahaan_id,backend,transaksi,perolehan_id)=(t,pg_backend_pid(),txid_current(),p_id);
  SELECT *INTO STRICT src FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id,perolehan_id,jenis)=(t,u.pengakuan_id,p_id,'akui');
  IF p_asal IS DISTINCT FROM src.id OR p_event IS DISTINCT FROM ctx.event_balik OR p_data->>'bukti'IS DISTINCT FROM ctx.bukti
  OR ctx.dokumen_id<>u.dokumen_id OR ctx.tanggal<src.tanggal OR(balance->>'akui_aktif')::integer<>1
  OR(balance->>'pemakaian_aktif')::integer<>0 OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,asal_id)=(t,src.id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembalik akrual harus tertaut ke adopsi invoice aktif tanpa settlement anak';END IF;
  -- Current invoice day, never the old receipt day: preserve historical cutoffs.
  day:=ctx.tanggal;amount:=src.jumlah;debit:=u.akun_akrual;credit:=u.akun_aset;business:=ctx.bukti;
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tindakan bukan pengakuan/adopsi serah terima';END IF;
 IF(SELECT array_agg(k ORDER BY k COLLATE "C")FROM jsonb_object_keys(p_data)k)IS DISTINCT FROM(SELECT array_agg(k ORDER BY k COLLATE "C")FROM unnest(expected)k)
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom perintah unit tidak sesuai';END IF;
 IF day IS NULL OR NOT isfinite(day)OR day>CURRENT_DATE OR day>(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal unit tidak sah';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',p.id,'awal',p.awal,'akhir',p.akhir,'terbuka',p.terbuka)ORDER BY p.id)
 INTO periods FROM lajur.periode p WHERE p.perusahaan_id=t AND day BETWEEN p.awal AND p.akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal pengakuan/adopsi harus dalam tepat satu periode terbuka';END IF;
 IF NOT lajur._akun_aset_nonkas62(t,u.akun_aset)OR NOT lajur._akun_aset_nonkas62(t,u.akun_dp)
 OR NOT lajur.akun_biaya_terutang_sesuai(t,u.akun_utang,'utang')OR NOT lajur.akun_biaya_terutang_sesuai(t,u.akun_akrual,'utang')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun historis unit/akrual tidak sah';END IF;
 PERFORM 1 FROM lajur.kontak k WHERE(k.perusahaan_id,k.id)=(t,h.pemasok_id)AND k.aktif AND'pemasok'=ANY(k.tipe);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok sumber tidak aktif';END IF;
 SELECT coalesce(jsonb_agg(jsonb_build_array(e.id,e.jenis,e.asal_id,e.jumlah,e.tanggal,e.payload,e.snapshot)ORDER BY e.waktu,e.id),'[]')
 INTO history FROM lajur.event_nonstok_kandidat e WHERE(e.perusahaan_id,e.perolehan_id)=(t,p_id);
 old_profile:=jsonb_build_object('perusahaan_id',t,'akun_aset',u.akun_aset,'akun_dp',u.akun_dp,'akun_utang',u.akun_utang,'scope','tanpa_ppn_biaya_bunga','referensi',profile.referensi);
 RETURN jsonb_build_object('perusahaan',t,'aktor',a,'perolehan',to_jsonb(h),'aset',to_jsonb(asset),'profil',old_profile,
  'profil_revisi',profile.revisi,'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,'tanggal',day,'jumlah',amount,
  'bisnis',business,'debit',debit,'kredit',credit,'penerimaan',proof,'saldo',balance,'sumber_dp',NULL,'periode',periods,
  'histori',encode(sha256(convert_to(history::text,'UTF8')),'hex'),'source77',jsonb_build_object('kind','unbilled_asset_receipt77','document',u.dokumen_id,'receipt',root.penerimaan_id,'unit',u.unit_id));
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_anak_serah77(uuid,uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE OR REPLACE FUNCTION lajur.snapshot_nonstok_kandidat(p_id uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;u lajur.unit_serah_terima77%ROWTYPE;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_nonstok_kandidat();
 SELECT *INTO u FROM lajur.unit_serah_terima77 WHERE(perusahaan_id,perolehan_id)=(t,p_id);
 IF u.perolehan_id IS NOT NULL AND((p_aksi='akui'AND p_event=u.pengakuan_id)OR(p_aksi='balik'AND p_asal=u.pengakuan_id))THEN
  RETURN lajur._snapshot_anak_serah77(p_id,p_event,p_aksi,p_data,p_asal);END IF;
 RETURN lajur._snapshot_nonstok_inti76_serah77(p_id,p_event,p_aksi,p_data,p_asal);
END $$;
-- Original callable OID/ACL remains unchanged.

-- Use the validated snapshot date in the SAME existing canonical reversal call.
-- The baseline snapshot still returns source day for every pre-existing action.
DO $date_seam$DECLARE definition text;source text;attrs jsonb;after_attrs jsonb;
 anchor text:='balik_jurnal_berjejak(src.jurnal_id,p_event,p_key,src.tanggal,';
 replacement text:='balik_jurnal_berjejak(src.jurnal_id,p_event,p_key,(snap->>''tanggal'')::date,';
BEGIN
 SELECT pg_get_functiondef(oid),prosrc,to_jsonb(pg_proc)-'prosrc'INTO STRICT definition,source,attrs
 FROM pg_proc WHERE oid='lajur.simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)'::regprocedure
 AND proowner='lajur_pilot_owner'::regrole AND proconfig=ARRAY['search_path=pg_catalog'];
 IF(length(source)-length(replace(source,anchor,'')))/length(anchor)<>1 OR(length(definition)-length(replace(definition,source,'')))/length(source)<>1 THEN
  RAISE EXCEPTION 'Exact canonical reversal date anchor required';END IF;
 EXECUTE replace(definition,source,replace(source,anchor,replacement));
 SELECT to_jsonb(pg_proc)-'prosrc'INTO STRICT after_attrs FROM pg_proc WHERE oid='lajur.simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)'::regprocedure;
 IF attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Reversal seam changed callable attributes';END IF;
END $date_seam$;

CREATE OR REPLACE FUNCTION lajur._snapshot_keuangan_pembelian65(p_doc uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;s jsonb;h lajur.pengakuan_serah_terima77%ROWTYPE;BEGIN
 s:=lajur._snapshot_keuangan_inti76_serah77(p_doc,p_event,p_aksi,p_data,p_asal);
 IF p_aksi='akui'THEN
  SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_nonstok_kandidat();
  SELECT *INTO h FROM lajur.pengakuan_serah_terima77 WHERE(perusahaan_id,dokumen_id)=(t,p_doc);
  IF h.dokumen_id IS NOT NULL THEN
   RETURN s||jsonb_build_object('receipt_recognition77',jsonb_build_object('receipt',h.penerimaan_id,'request',h.permintaan_id,
    'date',h.tanggal,'amount',h.jumlah,'source_sha256',encode(sha256(convert_to(h.snapshot::text,'UTF8')),'hex')));
  END IF;
 END IF;
 RETURN s;
END $$;

CREATE OR REPLACE FUNCTION lajur.simpan_keuangan_pembelian65(p_doc uuid,p_event uuid,p_key uuid,p_aksi text,p_data jsonb,p_asal uuid,p_fp text)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h lajur.pengakuan_serah_terima77%ROWTYPE;u lajur.unit_serah_terima77%ROWTYPE;
 keys uuid[];slot text;data jsonb;reverse_event uuid;reverse_key uuid;fingerprint text;result uuid;new_day date;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 SELECT *INTO h FROM lajur.pengakuan_serah_terima77 WHERE(perusahaan_id,dokumen_id)=(t,p_doc);
 IF h.dokumen_id IS NULL OR p_aksi IS DISTINCT FROM'akui'
 OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 e WHERE(e.perusahaan_id,e.permintaan_id)=(t,p_key))THEN
  RETURN lajur._simpan_keuangan_inti77_serah77(p_doc,p_event,p_key,p_aksi,p_data,p_asal,p_fp);END IF;
 IF p_key IS NULL OR p_event IS NULL OR p_doc IN(p_key,p_event)OR p_key=p_event OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'
 OR p_asal IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, aksi dan preview adopsi wajib';END IF;
 keys:=ARRAY[p_key];
 FOR u IN SELECT *FROM lajur.unit_serah_terima77 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,p_doc)ORDER BY z.unit_id LOOP
  FOREACH slot IN ARRAY ARRAY['register','tiba','akun','perolehan','bukti','review','uang','serah_balik']LOOP
   keys:=array_append(keys,lajur._kunci_anak_pembelian65(p_key,u.unit_id,slot));END LOOP;
 END LOOP;
 IF cardinality(keys)<>(SELECT count(DISTINCT x)FROM unnest(keys)x)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Request anak adopsi berulang';END IF;
 -- All reverse and normal65 keys precede the document lock; no reversed lock order.
 PERFORM lajur._kunci_request_aset62(t,keys);
 IF NOT lajur._sumber_memenuhi_pesanan77(t,p_doc,NULL)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Posting invoice baru memerlukan Pemesanan asli yang disetujui';END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||p_doc::text,0));
 IF EXISTS(SELECT FROM lajur.adopsi_serah_terima77 WHERE(perusahaan_id,dokumen_id)=(t,p_doc))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Serah terima sudah diadopsi; gunakan replay invoice yang sama';END IF;
 fingerprint:=encode(sha256(convert_to(lajur._snapshot_keuangan_pembelian65(p_doc,p_event,p_aksi,p_data,p_asal)::text,'UTF8')),'hex');
 IF fingerprint<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber invoice atau serah terima berubah; periksa ulang';END IF;
 new_day:=(p_data->>'tanggal')::date;
 FOR u IN SELECT *FROM lajur.unit_serah_terima77 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,p_doc)ORDER BY z.unit_id LOOP
  reverse_event:=md5('lajur/unbilled77/adoption-reversal/'||p_event::text||'/'||u.unit_id::text)::uuid;
  reverse_key:=lajur._kunci_anak_pembelian65(p_key,u.unit_id,'serah_balik');
  data:=jsonb_build_object('bukti','Adopsi invoice '||p_event::text||'/'||u.unit_id::text);
  INSERT INTO lajur.konteks_adopsi_serah77 VALUES(t,pg_backend_pid(),txid_current(),u.perolehan_id,p_doc,p_event,reverse_event,new_day,data->>'bukti');
  INSERT INTO lajur.konteks_pembelian_anak65 VALUES(t,pg_backend_pid(),txid_current(),p_doc,u.perolehan_id,'balik');
  fingerprint:=encode(sha256(convert_to(lajur.snapshot_perolehan_aset62(u.perolehan_id,reverse_event,'balik',data,u.pengakuan_id)::text,'UTF8')),'hex');
  PERFORM lajur.simpan_perolehan_aset62(u.perolehan_id,reverse_event,reverse_key,'balik',data,u.pengakuan_id,fingerprint);
  DELETE FROM lajur.konteks_pembelian_anak65 WHERE(perusahaan_id,backend,transaksi,perolehan_id)=(t,pg_backend_pid(),txid_current(),u.perolehan_id);
  DELETE FROM lajur.konteks_adopsi_serah77 WHERE(perusahaan_id,backend,transaksi,perolehan_id)=(t,pg_backend_pid(),txid_current(),u.perolehan_id);
 END LOOP;
 -- Exactly the current canonical65/G1 implementation, after the linked reversals.
 result:=lajur._simpan_keuangan_inti77_serah77(p_doc,p_event,p_key,p_aksi,p_data,p_asal,p_fp);
 IF result<>p_event THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Receipt invoice kanonis berbeda';END IF;
 INSERT INTO lajur.adopsi_serah_terima77 VALUES(t,p_doc,p_event,p_key,a,new_day);
 RETURN result;
END $$;

CREATE FUNCTION lajur._jaga_bukti_serah77()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE doc uuid;t uuid;h lajur.pengakuan_serah_terima77%ROWTYPE;u lajur.unit_serah_terima77%ROWTYPE;
 e lajur.event_nonstok_kandidat%ROWTYPE;count_rows integer:=0;total bigint:=0;dr numeric;cr numeric;lines integer;request_row lajur.request_aset_kandidat%ROWTYPE;
BEGIN
 t:=NEW.perusahaan_id;doc:=NEW.dokumen_id;
 SELECT *INTO STRICT h FROM lajur.pengakuan_serah_terima77 WHERE(perusahaan_id,dokumen_id)=(t,doc);
 SELECT *INTO STRICT request_row FROM lajur.request_aset_kandidat WHERE(perusahaan_id,permintaan_id)=(t,h.permintaan_id);
 IF(request_row.pengguna_id,request_row.jalur,request_row.hasil_id,request_row.payload)IS DISTINCT FROM(h.pengguna_id,'perolehan'::text,h.penerimaan_id,h.payload)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Receipt induk serah terima bukan nonce62 yang sama';END IF;
 FOR u IN SELECT *FROM lajur.unit_serah_terima77 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,doc)LOOP
  count_rows:=count_rows+1;total:=total+u.jumlah;
  SELECT *INTO STRICT e FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id,jenis,perolehan_id)=(t,u.pengakuan_id,'akui',u.perolehan_id);
  IF(e.permintaan_id,e.pengguna_id,e.tanggal,e.jumlah,e.jurnal_id,e.penerimaan_id)IS DISTINCT FROM(u.permintaan_id,h.pengguna_id,h.tanggal,u.jumlah,u.pengakuan_id,u.bukti_id)
  OR e.snapshot->'source77'->>'receipt'IS DISTINCT FROM h.penerimaan_id::text
  OR NOT EXISTS(SELECT FROM lajur.request_aset_kandidat r WHERE(r.perusahaan_id,r.permintaan_id,r.hasil_id,r.pengguna_id,r.jalur,r.payload)=(t,u.permintaan_id,e.id,h.pengguna_id,'nonstok',e.payload))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber unit/nonce/jurnal serah terima tidak sama';END IF;
  SELECT count(*),sum(b.debit),sum(b.kredit)INTO lines,dr,cr FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,e.jurnal_id);
  IF(lines,dr,cr)IS DISTINCT FROM(2,u.jumlah::numeric,u.jumlah::numeric)
  OR NOT EXISTS(SELECT FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id,b.akun,b.debit,b.kredit)=(t,e.id,u.akun_aset,u.jumlah,0))
  OR NOT EXISTS(SELECT FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id,b.akun,b.debit,b.kredit)=(t,e.id,u.akun_akrual,0,u.jumlah))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Leg pengakuan serah terima bukan Aset/GRNI tepat sekali';END IF;
 END LOOP;
 IF count_rows<>jsonb_array_length(h.snapshot->'units')OR count_rows<1 OR total<>h.jumlah THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah pengakuan unit berbeda dari sumber induk';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_bukti_serah77()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER bukti_serah77 AFTER INSERT ON lajur.pengakuan_serah_terima77 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_bukti_serah77();
CREATE CONSTRAINT TRIGGER bukti_serah77 AFTER INSERT ON lajur.unit_serah_terima77 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_bukti_serah77();

CREATE FUNCTION lajur._jaga_adopsi_serah77()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE u lajur.unit_serah_terima77%ROWTYPE;old_event lajur.event_nonstok_kandidat%ROWTYPE;back_event lajur.event_nonstok_kandidat%ROWTYPE;
 invoice lajur.peristiwa_pembelian_aset65%ROWTYPE;n integer:=0;new_child uuid;BEGIN
 SELECT *INTO STRICT invoice FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,id,jenis,permintaan_id)=(NEW.perusahaan_id,NEW.dokumen_id,NEW.invoice_event,'akui',NEW.permintaan_id);
 IF invoice.tanggal<>NEW.tanggal OR invoice.pengguna_id<>NEW.pengguna_id THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Adopsi berbeda dari invoice asli';END IF;
 FOR u IN SELECT *FROM lajur.unit_serah_terima77 z WHERE(z.perusahaan_id,z.dokumen_id)=(NEW.perusahaan_id,NEW.dokumen_id)LOOP
  n:=n+1;
  SELECT *INTO STRICT old_event FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(u.perusahaan_id,u.pengakuan_id);
  SELECT *INTO STRICT back_event FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,asal_id,jenis)=(u.perusahaan_id,u.pengakuan_id,'balik');
  SELECT pengakuan_anak INTO STRICT new_child FROM lajur.pengakuan_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,peristiwa_id,unit_id)=(u.perusahaan_id,u.dokumen_id,NEW.invoice_event,u.unit_id);
  IF back_event.id<>md5('lajur/unbilled77/adoption-reversal/'||NEW.invoice_event::text||'/'||u.unit_id::text)::uuid
  OR back_event.tanggal<>NEW.tanggal OR back_event.jumlah<>old_event.jumlah
  OR NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat e WHERE(e.perusahaan_id,e.id,e.perolehan_id,e.jenis,e.tanggal)=(u.perusahaan_id,new_child,u.perolehan_id,'akui',NEW.tanggal))
  OR NOT EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 x WHERE(x.perusahaan_id,x.dokumen_id,x.unit_id,x.aset_id,x.perolehan_id)=(u.perusahaan_id,u.dokumen_id,u.unit_id,u.aset_id,u.perolehan_id))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Adopsi harus membalik sumber dan memakai identitas unit yang sama pada tanggal invoice';END IF;
 END LOOP;
 IF n=0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Adopsi tanpa unit';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_adopsi_serah77()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER bukti_adopsi77 AFTER INSERT ON lajur.adopsi_serah_terima77 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_adopsi_serah77();

CREATE FUNCTION lajur._jaga_dependensi_serah77()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE h lajur.pengakuan_serah_terima77%ROWTYPE;BEGIN
 SELECT *INTO h FROM lajur.pengakuan_serah_terima77 WHERE(perusahaan_id,dokumen_id)=(NEW.perusahaan_id,NEW.dokumen_id);
 IF h.dokumen_id IS NULL THEN RETURN NULL;END IF;
 IF(TG_TABLE_NAME='versi_dokumen_pembelian65'AND NEW.id=h.versi_dokumen)
 OR(TG_TABLE_NAME='penerimaan_pembelian65'AND NEW.id=h.penerimaan_id)THEN RETURN NULL;END IF;
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber sudah diakui; koreksi/retur memerlukan penyelesaian dependensi serah terima berjejak';
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_dependensi_serah77()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER dependensi_serah77 AFTER INSERT ON lajur.versi_dokumen_pembelian65 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_dependensi_serah77();
CREATE CONSTRAINT TRIGGER dependensi_serah77 AFTER INSERT ON lajur.penerimaan_pembelian65 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_dependensi_serah77();

CREATE FUNCTION lajur._jaga_konteks_serah77()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 IF EXISTS(SELECT FROM lajur.konteks_adopsi_serah77 WHERE(perusahaan_id,backend,transaksi)=(NEW.perusahaan_id,NEW.backend,NEW.transaksi))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Konteks adopsi belum ditutup';END IF;RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_konteks_serah77()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER konteks_serah77 AFTER INSERT ON lajur.konteks_adopsi_serah77 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_konteks_serah77();
