-- Generalized existing62 advance/allocation policy. Source adapters supply facts;
-- one engine validates, posts, reverses and records the exact request.
CREATE FUNCTION lajur._kejadian_pengadaan65(p_scope text,p_t uuid,p_root uuid)
RETURNS TABLE(id uuid,jenis text,asal_id uuid,dp_id uuid,tanggal date,jumlah bigint,bisnis text,jurnal_id uuid,snapshot jsonb,payload jsonb)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$BEGIN
 IF p_scope='aset_legacy'THEN
  RETURN QUERY SELECT e.id,e.jenis,e.asal_id,e.dp_id,e.tanggal,e.jumlah,e.bisnis,e.jurnal_id,e.snapshot,e.payload
   FROM lajur.event_nonstok_kandidat e WHERE(e.perusahaan_id,e.perolehan_id)=(p_t,p_root);
 ELSIF p_scope='dokumen'THEN
  RETURN QUERY SELECT e.id,e.jenis,e.asal_id,e.dp_id,e.tanggal,e.jumlah,e.bisnis,e.jurnal_id,e.snapshot,e.payload
   FROM lajur.peristiwa_pembelian_aset65 e WHERE(e.perusahaan_id,e.dokumen_id)=(p_t,p_root);
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis sumber pengadaan tidak dikenal';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._kejadian_pengadaan65(text,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._saldo_pengadaan65(p_scope text,p_t uuid,p_root uuid)RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 WITH history AS(SELECT * FROM lajur._kejadian_pengadaan65(p_scope,p_t,p_root)),
 active AS(SELECT e.* FROM history e WHERE e.jenis NOT IN('buat','balik')AND NOT EXISTS(SELECT FROM history b WHERE b.asal_id=e.id)),
 amounts AS(SELECT coalesce(sum(jumlah)FILTER(WHERE jenis='dp'),0)adv,coalesce(sum(jumlah)FILTER(WHERE jenis='akui'),0)gross,
  coalesce(sum(jumlah)FILTER(WHERE jenis='alokasi'),0)allocated,coalesce(sum(jumlah)FILTER(WHERE jenis='bayar'),0)oldpaid,
  count(*)FILTER(WHERE jenis='akui')ack,count(*)FILTER(WHERE jenis IN('alokasi','bayar'))used FROM active),
 payments AS(SELECT CASE WHEN p_scope='dokumen'THEN dibayar ELSE 0::numeric END dibayar,CASE WHEN p_scope='dokumen'THEN jumlah_histori ELSE 0::bigint END jumlah_histori,CASE WHEN p_scope='dokumen'THEN histori ELSE''END histori FROM lajur._saldo_pembayaran_pembelian65(p_t,p_root,NULL))
 SELECT jsonb_build_object('dp',adv-allocated,'aset',gross,'utang',gross-allocated-oldpaid-dibayar,
 'kas_keluar',adv+oldpaid+dibayar,'akui_aktif',ack,'pemakaian_aktif',used+jumlah_histori,
 'bayar',oldpaid+dibayar,'alokasi',allocated,'histori_bayar',jumlah_histori,'gross',gross,'net_due',gross-allocated,
 'histori',encode(sha256(convert_to(coalesce((SELECT jsonb_agg(to_jsonb(h)ORDER BY h.id)FROM history h),'[]')::text,'UTF8')),'hex'),
 'histori_pembayaran',histori)FROM amounts CROSS JOIN payments
$$;
REVOKE ALL ON FUNCTION lajur._saldo_pengadaan65(text,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_uang_muka_pengadaan65(p_scope text,p_root uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;h lajur.perolehan_nonstok_kandidat%ROWTYPE;
 asset lajur.aset_register%ROWTYPE;profile lajur.profil_akun_aset62%ROWTYPE;src record;dp record;ack record;
 balance jsonb;periods jsonb;allowed text[];k text;day date;n bigint;business text;debit text;credit text;cash text;advance text;ap text;
 earliest date;legacy jsonb:='{}';source jsonb;used numeric;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_root IS NULL OR p_event IS NULL OR p_root=p_event OR p_aksi IS NULL OR p_aksi NOT IN('dp','alokasi','balik')OR jsonb_typeof(p_data)IS DISTINCT FROM'object'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tindakan uang muka/alokasi tidak sesuai';END IF;
 IF p_scope='aset_legacy'THEN
  SELECT * INTO STRICT h FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_root);
  IF EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,perolehan_id)=(t,p_root))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Keuangan unit Pembelian dikelola pada tagihan induk';END IF;
  SELECT * INTO STRICT asset FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,h.aset_id);
  SELECT * INTO STRICT profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,h.aset_id)ORDER BY revisi DESC LIMIT 1;
  IF asset.mode='dengan'AND(profile.akun_beban IS NULL OR profile.akun_akumulasi IS NULL)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Lengkapi pemetaan akun penyusutan';END IF;
  IF NOT lajur._akun_aset_nonkas62(t,profile.akun_aset)OR NOT lajur._akun_aset_nonkas62(t,profile.akun_dp)
   OR NOT lajur.akun_biaya_terutang_sesuai(t,profile.akun_utang,'utang')THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan aset, uang muka atau utang tidak sesuai';END IF;
  advance:=profile.akun_dp;ap:=profile.akun_utang;earliest:=NULL; -- Preserve the legacy date contract, including original-date reversals.
  
  PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,h.pemasok_id)AND aktif AND'pemasok'=ANY(tipe);
  source:=to_jsonb(h);legacy:=jsonb_build_object('perolehan',to_jsonb(h),'aset',to_jsonb(asset),'profil',to_jsonb(profile),'profil_revisi',profile.revisi,'penerimaan',NULL);
 ELSIF p_scope='dokumen'THEN
  SELECT * INTO STRICT v FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_root)ORDER BY revisi DESC LIMIT 1;
  IF v.status<>'disetujui'OR NOT EXISTS(SELECT FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_root)AND jenis IN('pesanan','pembelian'))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan Pembelian yang disetujui dan masih aktif';END IF;
  earliest:=v.tanggal;advance:=p_data->>'akun_dp';
  PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,v.pemasok_id)AND aktif AND'pemasok'=ANY(tipe);
  source:=v.snapshot;legacy:=jsonb_build_object('dokumen',p_root,'versi_dokumen',v.id,'revisi_dokumen',v.revisi,'sumber',v.snapshot,'kontrak',65);
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis sumber pengadaan tidak dikenal';END IF;
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok tidak aktif';END IF;
 allowed:=CASE p_aksi WHEN'dp'THEN CASE WHEN p_scope='dokumen'THEN ARRAY['tanggal','jumlah','akun_kas','akun_dp','bukti']ELSE ARRAY['tanggal','jumlah','akun_kas','bukti']END
  WHEN'alokasi'THEN ARRAY['tanggal','jumlah','bukti','dp_sumber']ELSE ARRAY['bukti']END;
 IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom uang muka/alokasi tidak sesuai';END IF;
 FOREACH k IN ARRAY allowed LOOP
  IF jsonb_typeof(p_data->k)IS DISTINCT FROM'string'OR length(p_data->>k)>240 OR(p_data->>k)~'[[:cntrl:]]'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian uang muka harus berupa teks yang sah';END IF;
 END LOOP;
 business:=btrim(p_data->>'bukti');IF business=''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bukti kejadian wajib';END IF;
 balance:=lajur._saldo_pengadaan65(p_scope,t,p_root);
 IF(balance->>'dp')::numeric<0 OR(balance->>'utang')::numeric<0 OR(balance->>'akui_aktif')::integer>1 THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rekonsiliasi pengadaan tidak sesuai';END IF;
 IF p_aksi='balik'THEN
  SELECT * INTO STRICT src FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)WHERE id=p_asal;
  IF src.jenis NOT IN('dp','alokasi')OR EXISTS(SELECT FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)WHERE asal_id=src.id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber bukan uang muka/alokasi aktif';END IF;
  IF src.jenis='dp'AND EXISTS(SELECT FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)e WHERE e.dp_id=src.id AND e.jenis='alokasi'
   AND NOT EXISTS(SELECT FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)b WHERE b.asal_id=e.id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP masih terpakai; balik alokasi dahulu';END IF;
  day:=src.tanggal;n:=src.jumlah;debit:=src.snapshot->>'kredit';credit:=src.snapshot->>'debit';
 ELSE
  IF p_asal IS NOT NULL OR p_data->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p_data->>'jumlah'!~'^[1-9][0-9]{0,14}$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal dan nilai minor harus eksplisit';END IF;
  day:=(p_data->>'tanggal')::date;n:=(p_data->>'jumlah')::bigint;
  IF p_aksi='dp'THEN
   IF NOT lajur._akun_aset_nonkas62(t,advance)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun uang muka nonkas yang sah';END IF;
   cash:=p_data->>'akun_kas';debit:=advance;credit:=cash;
  ELSE
   SELECT * INTO STRICT ack FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)e WHERE e.jenis='akui'AND NOT EXISTS(SELECT FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)b WHERE b.asal_id=e.id);
   IF n>(balance->>'utang')::bigint OR day<ack.tanggal THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi melebihi sisa utang atau mendahului pengakuan';END IF;
   SELECT * INTO STRICT dp FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)WHERE id=(p_data->>'dp_sumber')::uuid AND jenis='dp';
   IF day<dp.tanggal OR EXISTS(SELECT FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)WHERE asal_id=dp.id)THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber DP tidak aktif atau tanggal tidak sesuai';END IF;
   SELECT coalesce(sum(e.jumlah),0)INTO used FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)e WHERE e.jenis='alokasi'AND e.dp_id=dp.id
    AND NOT EXISTS(SELECT FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)b WHERE b.asal_id=e.id);
   IF n>dp.jumlah-used THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber DP tidak cukup';END IF;
   debit:=ack.snapshot->>'kredit';credit:=dp.snapshot->>'debit';
  END IF;
 END IF;
 IF n IS NULL OR n NOT BETWEEN 1 AND 100000000000000 OR day IS NULL OR NOT isfinite(day)OR day>CURRENT_DATE OR(earliest IS NOT NULL AND day<earliest)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau nominal pengadaan tidak sah';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods FROM lajur.periode WHERE perusahaan_id=t AND day BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal sumber harus dalam tepat satu periode terbuka; tidak digeser';END IF;
 IF p_aksi='dp'AND NOT lajur.akun_biaya_terutang_sesuai(t,cash,'kas')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih kas/bank kanonis aktif';END IF;
 IF p_aksi='alokasi'AND(NOT lajur.akun_biaya_terutang_sesuai(t,debit,'utang')OR NOT lajur._akun_aset_nonkas62(t,credit))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun utang atau DP asal tidak dapat diposting';END IF;
 IF debit IS NULL OR credit IS NULL OR debit=credit THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pemetaan jurnal pengadaan tidak sesuai';END IF;
 RETURN legacy||jsonb_build_object('perusahaan',t,'aktor',a,'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,
  'tanggal',day,'jumlah',n,'bisnis',business,'debit',debit,'kredit',credit,'saldo',balance,'sumber_dp',CASE WHEN p_aksi='alokasi'THEN to_jsonb(dp)END,
  'sumber_pembalik',CASE WHEN p_aksi='balik'THEN to_jsonb(src)END,'periode',periods,'histori',balance->>'histori','lingkup_pengadaan',p_scope);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_uang_muka_pengadaan65(text,uuid,uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._simpan_uang_muka_pengadaan65(p_scope text,p_root uuid,p_event uuid,p_key uuid,p_aksi text,p_data jsonb,p_asal uuid,p_fp text)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;snap jsonb;known record;src record;fresh boolean;note text;supplier uuid;
BEGIN
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_scope IS NULL OR p_scope NOT IN('aset_legacy','dokumen')OR p_key IS NULL OR p_event IS NULL OR p_event=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas dan pratinjau permintaan wajib';END IF;
 payload:=CASE WHEN p_scope='aset_legacy'THEN jsonb_build_object('perolehan',p_root,'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,'fingerprint',p_fp)
 ELSE jsonb_build_object('dokumen',p_root,'event',p_event,'aksi',p_aksi,'isian',p_data,'asal',p_asal,'fingerprint',p_fp,'kontrak',65)END;
 fresh:=lajur._mulai_request_keuangan_aset62(p_key,'nonstok',payload,p_event);
 IF p_scope='aset_legacy'THEN
  SELECT e.id,e.perolehan_id root,e.pengguna_id,e.payload INTO known FROM lajur.event_nonstok_kandidat e WHERE(e.perusahaan_id,e.permintaan_id)=(t,p_key);
 ELSE SELECT e.id,e.dokumen_id root,e.pengguna_id,e.payload INTO known FROM lajur.peristiwa_pembelian_aset65 e WHERE(e.perusahaan_id,e.permintaan_id)=(t,p_key);END IF;
 IF FOUND THEN
  IF fresh OR(known.id,known.root,known.pengguna_id,known.payload)IS DISTINCT FROM(p_event,p_root,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request dipakai isian atau pengguna lain';END IF;
  RETURN p_event;
 END IF;
 IF NOT fresh THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request dipakai jalur lain';END IF;
 IF current_setting('transaction_isolation')<>'read committed'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Posting baru memerlukan READ COMMITTED';END IF;
 IF p_aksi IS NULL OR p_aksi NOT IN('dp','alokasi','balik')OR jsonb_typeof(p_data)IS DISTINCT FROM'object'
 OR jsonb_typeof(p_data->'bukti')IS DISTINCT FROM'string'OR length(btrim(p_data->>'bukti'))NOT BETWEEN 1 AND 240 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bukti kejadian pengadaan wajib';END IF;
 -- One business-event lock spans both storage adapters, before either source document.
 PERFORM pg_advisory_xact_lock(hashtextextended('pengadaan65/business/'||t::text||'/'||p_aksi||'/'||btrim(p_data->>'bukti'),0));
 IF p_scope='aset_legacy'THEN
  PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
  PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p_root::text,0));
  PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_root)FOR UPDATE;
  PERFORM 1 FROM lajur.aset_register a JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.aset_id)=(a.perusahaan_id,a.id)WHERE(h.perusahaan_id,h.id)=(t,p_root)FOR SHARE OF a;
  PERFORM 1 FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,(SELECT aset_id FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_root)))ORDER BY revisi FOR SHARE;
 ELSE
  PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||p_root::text,0));
 END IF;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 IF p_scope='aset_legacy'THEN SELECT pemasok_id INTO STRICT supplier FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_root);
 ELSE SELECT pemasok_id INTO STRICT supplier FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_root)ORDER BY revisi DESC LIMIT 1;END IF;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,supplier)FOR SHARE;
 snap:=lajur._snapshot_uang_muka_pengadaan65(p_scope,p_root,p_event,p_aksi,p_data,p_asal);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo/bukti/akun/periode berubah; isian tetap';END IF;
 IF EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_event))OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,id)=(t,p_event))
 OR EXISTS(SELECT FROM lajur.jurnal WHERE id=p_event)OR EXISTS(SELECT FROM lajur.draf WHERE id=p_event)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas event telah dipakai';END IF;
 IF EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,jenis,bisnis)=(t,p_aksi,snap->>'bisnis'))
 OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,jenis,bisnis)=(t,p_aksi,snap->>'bisnis'))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti event bisnis sudah dipakai';END IF;
 note:=CASE WHEN p_scope='aset_legacy'THEN'Aset nonstok sintetis'ELSE'Pembelian'END||' · '||p_aksi||' · '||(snap->>'bisnis');
 IF p_aksi='balik'THEN
  SELECT * INTO STRICT src FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)WHERE id=p_asal;
  PERFORM lajur.balik_jurnal_berjejak(src.jurnal_id,p_event,p_key,src.tanggal,'Pembalik '||note);
 ELSE
  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(p_event,t,a,note,
   jsonb_build_array(jsonb_build_object('akun',snap->>'debit','debit',(snap->>'jumlah')::bigint,'kredit',0),jsonb_build_object('akun',snap->>'kredit','debit',0,'kredit',(snap->>'jumlah')::bigint)));
  PERFORM lajur.posting_draf(p_event,1,(snap->>'tanggal')::date,p_key);
 END IF;
 IF p_scope='aset_legacy'THEN
  INSERT INTO lajur.event_nonstok_kandidat(perusahaan_id,id,perolehan_id,permintaan_id,pengguna_id,jenis,asal_id,dp_id,tanggal,jumlah,bisnis,jurnal_id,payload,snapshot)
   VALUES(t,p_event,p_root,p_key,a,p_aksi,p_asal,CASE WHEN p_aksi='alokasi'THEN(p_data->>'dp_sumber')::uuid END,(snap->>'tanggal')::date,(snap->>'jumlah')::bigint,snap->>'bisnis',p_event,payload,snap);
 ELSE
  INSERT INTO lajur.peristiwa_pembelian_aset65(perusahaan_id,dokumen_id,id,permintaan_id,pengguna_id,jenis,asal_id,dp_id,tanggal,jumlah,bisnis,jurnal_id,payload,snapshot)
   VALUES(t,p_root,p_event,p_key,a,p_aksi,p_asal,CASE WHEN p_aksi='alokasi'THEN(p_data->>'dp_sumber')::uuid END,(snap->>'tanggal')::date,(snap->>'jumlah')::bigint,snap->>'bisnis',p_event,payload,snap);
 END IF;
 PERFORM lajur._selesai_request_keuangan_aset62(p_key,'nonstok',payload,p_event);
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur._simpan_uang_muka_pengadaan65(text,uuid,uuid,uuid,text,jsonb,uuid,text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.saldo_pengadaan65(p_scope text,p_root uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE t uuid;BEGIN
 PERFORM lajur._kontrak_aset62();SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_nonstok_kandidat();
 IF p_scope='dokumen'THEN
  IF NOT EXISTS(SELECT FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_root))THEN RAISE NO_DATA_FOUND;END IF;
 ELSIF p_scope='aset_legacy'THEN
  IF NOT EXISTS(SELECT FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_root))THEN RAISE NO_DATA_FOUND;END IF;
  IF EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,perolehan_id)=(t,p_root))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Keuangan unit mengikuti tagihan induk Pembelian';END IF;
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis sumber pengadaan tidak dikenal';END IF;
 RETURN lajur._saldo_pengadaan65(p_scope,t,p_root);
END $$;
REVOKE ALL ON FUNCTION lajur.saldo_pengadaan65(text,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.saldo_pengadaan65(text,uuid)TO lajur_pilot_a,lajur_pilot_b;
