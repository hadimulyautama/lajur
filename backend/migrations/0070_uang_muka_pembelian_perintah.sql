-- Versioned bounded command. UUIDs, minor units and explicit source versions;
-- neither actor nor ledger balances can be supplied by the client.
CREATE FUNCTION lajur._perintah_uang70(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE source jsonb;link jsonb;input jsonb;kind text;action text;k text;allowed text[];BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['company_id','request_id','event_id','document_id','revision','kind','action','source','reason','input'])
 OR p-ARRAY['company_id','request_id','event_id','document_id','revision','kind','action','source','reason','input','fingerprint']::text[]<>'{}'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Format perintah DP Pembelian tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['company_id','request_id','event_id','document_id','kind','action','reason']LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe perintah DP Pembelian tidak sesuai';END IF;
 END LOOP;
 PERFORM lajur._id_penerimaan68(p->>'company_id'),lajur._id_penerimaan68(p->>'request_id'),lajur._id_penerimaan68(p->>'event_id'),lajur._id_penerimaan68(p->>'document_id');
 IF(SELECT count(DISTINCT x)FROM unnest(ARRAY[p->>'request_id',p->>'event_id',p->>'document_id'])x)<>3 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan, dokumen dan versi harus berbeda';END IF;
 IF p?'fingerprint'AND p->'fingerprint'<>'null'::jsonb AND(jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR(p->>'fingerprint')!~'^[0-9a-f]{64}$')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pratinjau perlu diperbarui';END IF;
 kind:=p->>'kind';action:=p->>'action';source:=p->'source';input:=p->'input';
 IF kind NOT IN('advance','allocation')OR action NOT IN('create','update','delete')
 OR jsonb_typeof(p->'revision')IS DISTINCT FROM'number'OR(p->>'revision')!~'^(0|[1-9][0-9]{0,6})$'
 OR(p->>'revision')::integer>1000000 OR(action='create')IS DISTINCT FROM((p->>'revision')::integer=0)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis, tindakan atau revisi DP tidak sesuai';END IF;
 PERFORM lajur._teks_penerimaan68(p->>'reason',240,action<>'create');
 IF jsonb_typeof(source)IS DISTINCT FROM'object'OR NOT(source?&ARRAY['order','advance','invoice'])
 OR source-ARRAY['order','advance','invoice']::text[]<>'{}'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber DP Pembelian tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['order','advance','invoice']LOOP
  link:=source->k;
  IF kind='advance'AND k IN('advance','invoice')THEN
   IF link IS DISTINCT FROM'null'::jsonb THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='DP baru hanya mengacu ke Pesanan';END IF;
   CONTINUE;
  END IF;
  IF jsonb_typeof(link)IS DISTINCT FROM'object'OR NOT(link?&ARRAY['document_id','version_id','revision'])
  OR link-ARRAY['document_id','version_id','revision']::text[]<>'{}'::jsonb
  OR jsonb_typeof(link->'document_id')IS DISTINCT FROM'string'OR jsonb_typeof(link->'version_id')IS DISTINCT FROM'string'
  OR jsonb_typeof(link->'revision')IS DISTINCT FROM'number'OR(link->>'revision')!~'^[1-9][0-9]{0,6}$'OR(link->>'revision')::integer>1000000 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi sumber harus eksplisit';END IF;
  PERFORM lajur._id_penerimaan68(link->>'document_id'),lajur._id_penerimaan68(link->>'version_id');
  IF(link->>'document_id')IN(p->>'request_id',p->>'event_id',p->>'document_id')
  OR(link->>'version_id')IN(p->>'request_id',p->>'event_id',p->>'document_id')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas sumber tidak boleh bertabrakan dengan permintaan';END IF;
 END LOOP;
 IF action='delete'THEN
  IF input IS DISTINCT FROM'null'::jsonb THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Hapus memakai transaksi yang tersimpan';END IF;
 ELSE
  allowed:=CASE kind WHEN'advance'THEN ARRAY['date','amount_minor','cash_account','advance_account','reference']ELSE ARRAY['date','amount_minor','reference']END;
  IF jsonb_typeof(input)IS DISTINCT FROM'object'OR(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(input)x)
   IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom isian DP atau alokasi tidak sesuai';END IF;
  FOREACH k IN ARRAY allowed LOOP
   IF jsonb_typeof(input->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian DP harus berupa teks';END IF;
   PERFORM lajur._teks_penerimaan68(input->>k,240,true);
  END LOOP;
  IF input->>'date'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR input->>'amount_minor'!~'^[1-9][0-9]{0,14}$'
  OR(input->>'amount_minor')::numeric>100000000000000 OR NOT isfinite((input->>'date')::date)THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau jumlah DP tidak sah';END IF;
 END IF;
 RETURN p;
END $$;
REVOKE ALL ON FUNCTION lajur._perintah_uang70(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_uang70(p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE p jsonb:=lajur._perintah_uang70(p_raw);t uuid;a uuid;oid_role oid;order_id uuid;order_version uuid;
 po lajur.versi_dokumen_pembelian65%ROWTYPE;h lajur.dokumen_uang_muka70%ROWTYPE;
 prior lajur.versi_uang_muka70%ROWTYPE;dp_h lajur.dokumen_uang_muka70%ROWTYPE;dp_v lajur.versi_uang_muka70%ROWTYPE;
 source jsonb:=p->'source';input jsonb;facts jsonb;pool record;old_policy jsonb;periods jsonb;accounts jsonb;
 n bigint;day date;debit text;credit text;excluded uuid;old_event uuid;legacy_data jsonb;balance jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,oid_role FROM lajur._konteks_pemesanan44();
 IF t::text IS DISTINCT FROM p->>'company_id'THEN RAISE NO_DATA_FOUND;END IF;
 order_id:=(source->'order'->>'document_id')::uuid;order_version:=(source->'order'->>'version_id')::uuid;
 SELECT *INTO STRICT po FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,order_id)ORDER BY revisi DESC LIMIT 1;
 IF(po.id,po.revisi,po.status)IS DISTINCT FROM(order_version,(source->'order'->>'revision')::integer,'disetujui'::text)
 OR lajur._tujuan_dokumen_pengadaan67(t,order_id)<>'stok'OR NOT EXISTS(
  SELECT FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id,jenis)=(t,order_id,'pesanan'))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan sumber berubah atau tidak aktif';END IF;
 IF NOT EXISTS(SELECT FROM lajur.kontak WHERE(perusahaan_id,id)=(t,po.pemasok_id)AND aktif AND'pemasok'=ANY(tipe))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok tidak aktif';END IF;
 SELECT *INTO h FROM lajur.dokumen_uang_muka70 WHERE(perusahaan_id,id)=(t,(p->>'document_id')::uuid);
 SELECT *INTO prior FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,dokumen_id)=(t,(p->>'document_id')::uuid)ORDER BY revisi DESC LIMIT 1;
 IF p->>'action'='create'THEN
  IF h.id IS NOT NULL OR prior.id IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sudah ada; periksa hasil Simpan';END IF;
 ELSE
  IF h.id IS NULL OR prior.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF h.jenis IS DISTINCT FROM p->>'kind'OR prior.status<>'aktif'OR prior.revisi<>(p->>'revision')::integer
  OR(h.pesanan_id,h.pesanan_versi)IS DISTINCT FROM(order_id,order_version)OR prior.payload->'source'IS DISTINCT FROM source THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen atau sumber sudah berubah';END IF;
  old_event:=prior.posting_event;
  old_policy:=lajur._snapshot_uang_barang70(order_id,lajur._kunci_anak_pembelian65((p->>'event_id')::uuid,(p->>'document_id')::uuid,'inverse70'),
   'balik',jsonb_build_object('bukti','Pembalik '||(p->>'document_id')||' v'||((p->>'revision')::integer+1)::text),old_event);
 END IF;
 input:=CASE WHEN p->>'action'='delete'THEN prior.payload->'input'ELSE p->'input'END;
 day:=(input->>'date')::date;n:=(input->>'amount_minor')::bigint;
 IF p->>'action'<>'create'AND day<>prior.tanggal THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi memakai tanggal asal; tidak memindahkan periode';END IF;
 IF day<po.tanggal OR day>(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal DP atau alokasi harus antara Pesanan dan hari ini';END IF;
 periods:=lajur._periode_penerimaan68(t,day);balance:=lajur._saldo_barang_uang70(t,order_id);
 IF p->>'kind'='advance'THEN
  debit:=input->>'advance_account';credit:=input->>'cash_account';
  IF p->>'action'<>'delete'AND(NOT lajur._akun_aset_nonkas62(t,debit)OR NOT lajur.akun_biaya_terutang_sesuai(t,credit,'kas'))THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun uang muka dan kas/bank aktif yang sah';END IF;
  legacy_data:=jsonb_build_object('tanggal',day::text,'jumlah',n::text,'akun_dp',debit,'akun_kas',credit,'bukti',btrim(input->>'reference'));
 ELSE
  SELECT *INTO STRICT dp_h FROM lajur.dokumen_uang_muka70 WHERE(perusahaan_id,id,jenis)=(t,(source->'advance'->>'document_id')::uuid,'advance');
  SELECT *INTO STRICT dp_v FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,dokumen_id)=(t,dp_h.id)ORDER BY revisi DESC LIMIT 1;
  IF(dp_v.id,dp_v.revisi,dp_v.status)IS DISTINCT FROM((source->'advance'->>'version_id')::uuid,(source->'advance'->>'revision')::integer,'aktif'::text)
  OR(dp_h.pesanan_id,dp_h.pesanan_versi)IS DISTINCT FROM(order_id,order_version)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP sumber berubah atau berasal dari Pesanan lain';END IF;
  excluded:=CASE WHEN p->>'action'='update'THEN old_event END;
  SELECT *INTO STRICT pool FROM lajur._sisa_dp_event70(t,dp_v.posting_event,excluded);
  facts:=lajur._sumber_invoice_uang70(t,(source->'invoice'->>'document_id')::uuid,(source->'invoice'->>'version_id')::uuid,excluded);
  IF(facts->>'revision')::integer<>(source->'invoice'->>'revision')::integer
  OR(facts->>'order_id')::uuid<>order_id OR(facts->>'order_version_id')::uuid<>order_version OR(facts->>'supplier_id')::uuid<>po.pemasok_id THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan tujuan harus dari versi Pesanan dan pemasok yang sama';END IF;
  IF day<dp_v.tanggal OR day<(facts->>'date')::date THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal alokasi mendahului DP atau tagihan';END IF;
  IF p->>'action'<>'delete'THEN n:=lajur._batas_alokasi_uang70(n,pool.sisa,(facts->>'remaining_minor')::numeric);END IF;
  debit:=facts->>'payable_account';credit:=dp_v.payload->'input'->>'advance_account';
  IF p->>'action'<>'delete'AND(NOT lajur.akun_biaya_terutang_sesuai(t,debit,'utang')OR NOT lajur._akun_aset_nonkas62(t,credit))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun utang atau DP sumber tidak aktif';END IF;
  legacy_data:=jsonb_build_object('tanggal',day::text,'jumlah',n::text,'bukti',btrim(input->>'reference'),
   'dp_sumber',dp_v.posting_event::text,'tagihan',source->'invoice'->>'document_id','tagihan_versi',source->'invoice'->>'version_id');
 END IF;
 IF debit IS NULL OR credit IS NULL OR debit=credit THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pemetaan jurnal DP tidak sesuai';END IF;
 SELECT jsonb_agg(to_jsonb(r)ORDER BY r.kode)INTO accounts FROM lajur.rekening r WHERE r.perusahaan_id=t AND r.kode IN(debit,credit);
 RETURN jsonb_build_object('company_id',t,'actor_id',a,'principal_oid',oid_role,'order',to_jsonb(po),'prior',to_jsonb(prior),'advance',to_jsonb(dp_v),
  'invoice',facts,'pool',CASE WHEN p->>'kind'='allocation'THEN to_jsonb(pool)END,'old_policy',old_policy,'date',day,'amount_minor',n::text,
  'debit',debit,'credit',credit,'legacy_data',legacy_data,'accounts',accounts,'periods',periods,'balance',balance,'command',p-'fingerprint');
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_uang70(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_uang_muka_pembelian70(p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE s jsonb;lines jsonb:='[]';old jsonb;old_amount numeric;new_amount numeric;delta numeric;
 dp_before numeric;dp_after numeric;ap_before numeric;ap_after numeric;invoice_before numeric;invoice_after numeric;cash_delta numeric:=0;BEGIN
 s:=lajur._snapshot_uang70(p);old:=s->'old_policy';
 IF p->>'action'<>'create'THEN
  lines:=lines||jsonb_build_array(jsonb_build_object('account',old->>'debit','debit_minor',old->>'jumlah','credit_minor','0','leg','reversal'),
   jsonb_build_object('account',old->>'kredit','debit_minor','0','credit_minor',old->>'jumlah','leg','reversal'));
 END IF;
 IF p->>'action'<>'delete'THEN
  lines:=lines||jsonb_build_array(jsonb_build_object('account',s->>'debit','debit_minor',s->>'amount_minor','credit_minor','0','leg','posting'),
   jsonb_build_object('account',s->>'credit','debit_minor','0','credit_minor',s->>'amount_minor','leg','posting'));
 END IF;
 old_amount:=coalesce((old->>'jumlah')::numeric,0);new_amount:=CASE WHEN p->>'action'='delete'THEN 0 ELSE(s->>'amount_minor')::numeric END;
 delta:=new_amount-old_amount;dp_before:=(s->'balance'->>'dp')::numeric;ap_before:=(s->'balance'->>'utang')::numeric;
 IF p->>'kind'='advance'THEN dp_after:=dp_before+delta;ap_after:=ap_before;cash_delta:=-delta;
 ELSE
  dp_after:=dp_before-delta;ap_after:=ap_before-delta;
  invoice_before:=coalesce((old->'invoice'->>'remaining_minor')::numeric,(s->'invoice'->>'remaining_minor')::numeric);
  invoice_after:=invoice_before-delta;
 END IF;
 IF dp_after<0 OR ap_after<0 OR invoice_after<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pratinjau saldo tidak dapat direkonsiliasi';END IF;
 RETURN jsonb_build_object('fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'),'amount_minor',s->>'amount_minor',
  'advance_before_minor',trim_scale(dp_before)::text,'advance_after_minor',trim_scale(dp_after)::text,
  'payable_before_minor',trim_scale(ap_before)::text,'payable_after_minor',trim_scale(ap_after)::text,
  'invoice_before_minor',trim_scale(invoice_before)::text,'invoice_after_minor',trim_scale(invoice_after)::text,
  'cash_change_minor',trim_scale(cash_delta)::text,
  'journal',lines,'message',CASE p->>'kind'WHEN'advance'THEN'DP menambah aset uang muka dan mengurangi kas/bank; utang tagihan belum berubah.'
  ELSE'Alokasi mengurangi sisa DP dan utang tagihan; tidak mengubah kas atau stok.'END);
END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_uang_muka_pembelian70(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.simpan_uang_muka_pembelian70(p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p jsonb:=lajur._perintah_uang70(p_raw);t uuid;a uuid;oid_role oid;
 doc uuid:=(p->>'document_id')::uuid;event uuid:=(p->>'event_id')::uuid;key uuid:=(p->>'request_id')::uuid;
 order_id uuid:=(p->'source'->'order'->>'document_id')::uuid;prior lajur.versi_uang_muka70%ROWTYPE;known lajur.versi_uang_muka70%ROWTYPE;
 h lajur.dokumen_uang_muka70%ROWTYPE;dp lajur.versi_uang_muka70%ROWTYPE;s jsonb;snap jsonb;data jsonb;reverse_data jsonb;
 incoming uuid;inverse uuid;keys uuid[];new_event uuid;back_event uuid;business text;reverse_business text;lock_text text;account_code text;
 action text;number text;yr integer;seq bigint;revision integer;old_event uuid;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,oid_role FROM lajur._konteks_pemesanan44();
 IF t::text IS DISTINCT FROM p->>'company_id'THEN RAISE NO_DATA_FOUND;END IF;
 IF jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR(p->>'fingerprint')!~'^[0-9a-f]{64}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa dampak terbaru sebelum Simpan';END IF;
 incoming:=lajur._kunci_anak_pembelian65(event,doc,'posting70');inverse:=lajur._kunci_anak_pembelian65(event,doc,'inverse70');
 keys:=ARRAY[key,lajur._kunci_anak_pembelian65(key,event,'posting70'),lajur._kunci_anak_pembelian65(key,event,'inverse70')];
 IF(SELECT count(DISTINCT x)FROM unnest(keys)x)<>3 OR incoming=inverse OR incoming IN(doc,event)OR inverse IN(doc,event)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas anak DP bertabrakan';END IF;
 -- Canonical request locks for both shared65 children precede every business,
 -- PO, account and period lock. No second nonce table or request engine.
 PERFORM lajur._kunci_request_aset62(t,keys);
 PERFORM lajur.kunci_request_stok26(t,keys);
 SELECT *INTO known FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,permintaan_id)=(t,key);
 IF FOUND THEN
  IF(known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p,a,session_user::name,oid_role)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah dipakai dengan isi atau pelaku lain';END IF;
  SELECT *INTO STRICT h FROM lajur.dokumen_uang_muka70 WHERE(perusahaan_id,id)=(t,known.dokumen_id);
  RETURN jsonb_build_object('document_id',h.id,'event_id',known.id,'revision',known.revisi,'number',h.nomor,'replayed',true);
 END IF;
 PERFORM lajur.validasi_request_stok26(t,keys);
 IF NOT lajur.klaim_request_aset_kandidat(key,'uang_muka70',p,event)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan dipakai jalur lain';END IF;
 revision:=(p->>'revision')::integer+1;
 action:=CASE p->>'kind'WHEN'advance'THEN'dp'ELSE'alokasi'END;
 business:='ump70/'||doc::text||'/v'||revision::text||'/'||action;
 reverse_business:='ump70/'||doc::text||'/v'||revision::text||'/balik';
 FOR lock_text IN SELECT x FROM unnest(ARRAY[action||'/'||business,'balik/'||reverse_business])x ORDER BY x LOOP
  PERFORM pg_advisory_xact_lock(hashtextextended('pengadaan65/business/'||t::text||'/'||lock_text,0));
 END LOOP;
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||order_id::text,0));
 PERFORM lajur.kunci_dokumen_stok26(t,array_remove(ARRAY[event,incoming,inverse,CASE WHEN p->>'action'='create'THEN doc END],NULL),CASE WHEN p->>'action'='create'THEN ARRAY[]::uuid[]ELSE ARRAY[doc]END);
 IF p->>'kind'='allocation'THEN
  PERFORM lajur._kunci_sumber_tagihan_pembelian65(t,(p->'source'->'invoice'->>'document_id')::uuid);
 END IF;
 SELECT *INTO prior FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
 IF p->>'kind'='advance'THEN
  FOR account_code IN SELECT DISTINCT x FROM unnest(ARRAY[p->'input'->>'advance_account',prior.payload->'input'->>'advance_account'])x
   WHERE x IS NOT NULL ORDER BY x LOOP
   PERFORM pg_advisory_xact_lock(7146099,hashtext(t::text||'/'||account_code));
  END LOOP;
 END IF;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(SELECT pemasok_id FROM lajur.versi_dokumen_pembelian65
  WHERE(perusahaan_id,dokumen_id)=(t,order_id)ORDER BY revisi DESC LIMIT 1))FOR SHARE;
 s:=lajur._snapshot_uang70(p);
 IF encode(sha256(convert_to(s::text,'UTF8')),'hex')IS DISTINCT FROM p->>'fingerprint'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber, saldo atau periode berubah. Periksa dampak terbaru; isian tetap';END IF;
 IF prior.id IS NOT NULL THEN
  old_event:=prior.posting_event;reverse_data:=jsonb_build_object('bukti',reverse_business);
  snap:=lajur._snapshot_uang_muka_pengadaan65('dokumen_barang',order_id,inverse,'balik',reverse_data,old_event);
  back_event:=lajur._simpan_uang_muka_pengadaan65('dokumen_barang',order_id,inverse,keys[3],'balik',reverse_data,old_event,encode(sha256(convert_to(snap::text,'UTF8')),'hex'));
 END IF;
 IF p->>'action'<>'delete'THEN
  data:=s->'legacy_data'||jsonb_build_object('bukti',business);
  -- Rebuild the child snapshot from the actual post-inverse state under the
  -- same PO lock. Never reuse preview state as a posting authorisation.
  snap:=lajur._snapshot_uang_muka_pengadaan65('dokumen_barang',order_id,incoming,action,data,NULL);
  new_event:=lajur._simpan_uang_muka_pengadaan65('dokumen_barang',order_id,incoming,keys[2],action,data,NULL,encode(sha256(convert_to(snap::text,'UTF8')),'hex'));
 END IF;
 SELECT *INTO h FROM lajur.dokumen_uang_muka70 WHERE(perusahaan_id,id)=(t,doc);
 IF h.id IS NULL THEN
  yr:=extract(year FROM(s->>'date')::date)::integer;
  INSERT INTO lajur.nomor_uang_muka70 AS c VALUES(t,p->>'kind',yr,1)
   ON CONFLICT(perusahaan_id,jenis,tahun)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO seq;
  number:=CASE p->>'kind'WHEN'advance'THEN'UMP'ELSE'ADP'END||'-'||lpad(yr::text,4,'0')||'-'||lpad(seq::text,greatest(6,length(seq::text)),'0');
  INSERT INTO lajur.dokumen_uang_muka70 VALUES(t,doc,p->>'kind',order_id,(p->'source'->'order'->>'revision')::integer,
   (p->'source'->'order'->>'version_id')::uuid,yr,seq,number);
 ELSE number:=h.nomor;END IF;
 INSERT INTO lajur.versi_uang_muka70(perusahaan_id,dokumen_id,jenis,revisi,id,asal_id,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,
  aksi,status,tanggal,jumlah,referensi,dp_dokumen,dp_revisi,dp_versi,tagihan_id,tagihan_revisi,tagihan_versi,posting_event,pembalik_event,payload,snapshot)
 VALUES(t,doc,p->>'kind',revision,event,prior.id,key,a,session_user::name,oid_role,p->>'action',
  CASE p->>'action'WHEN'delete'THEN'dihapus'ELSE'aktif'END,(s->>'date')::date,(s->>'amount_minor')::bigint,btrim(CASE WHEN p->>'action'='delete'THEN prior.referensi ELSE p->'input'->>'reference'END),
  (p->'source'->'advance'->>'document_id')::uuid,(p->'source'->'advance'->>'revision')::integer,(p->'source'->'advance'->>'version_id')::uuid,
  (p->'source'->'invoice'->>'document_id')::uuid,(p->'source'->'invoice'->>'revision')::integer,(p->'source'->'invoice'->>'version_id')::uuid,new_event,back_event,p,s);
 RETURN jsonb_build_object('document_id',doc,'event_id',event,'revision',revision,'number',number,'replayed',false);
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_uang_muka_pembelian70(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
