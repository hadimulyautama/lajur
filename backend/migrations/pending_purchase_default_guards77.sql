CREATE OR REPLACE FUNCTION lajur.simpan_uang_muka_pembelian70(p_raw jsonb)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'pg_catalog'
AS $function$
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
 IF p->>'kind'='advance'AND p->>'action'='create'THEN
  PERFORM lajur.verifikasi_default_pembelian77(p->'input','advance_account',NULL,true);
 ELSIF p->>'kind'='advance'AND p->>'action'='update'THEN
  IF p->'input'->>'advance_account'IS DISTINCT FROM prior.payload->'input'->>'advance_account'THEN
   RAISE EXCEPTION USING ERRCODE='40001',MESSAGE='Koreksi DP harus mempertahankan akun asal';
  END IF;
  PERFORM lajur._validasi_dp_pembelian77(t,p->'input'->>'advance_account');
 END IF;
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
END $function$;

CREATE OR REPLACE FUNCTION lajur._simpan_uang_muka_pengadaan65(p_scope text, p_root uuid, p_event uuid, p_key uuid, p_aksi text, p_data jsonb, p_asal uuid, p_fp text)
 RETURNS uuid
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'pg_catalog'
AS $function$
DECLARE t uuid;a uuid;payload jsonb;snap jsonb;known record;src record;fresh boolean;note text;supplier uuid;
BEGIN
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_scope='dokumen'AND lajur._tujuan_dokumen_pengadaan67(t,p_root)<>'aset'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen barang belum mendukung penerimaan atau keuangan melalui alur aset';END IF;
 IF p_scope IS NULL OR p_scope NOT IN('aset_legacy','dokumen','dokumen_barang')OR p_key IS NULL OR p_event IS NULL OR p_event=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN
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
 IF p_scope='dokumen_barang'AND p_aksi='dp'THEN
  PERFORM pg_advisory_xact_lock(7146099,hashtext(t::text||'/'||(p_data->>'akun_dp')));END IF;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 IF p_scope='aset_legacy'THEN SELECT pemasok_id INTO STRICT supplier FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_root);
 ELSE SELECT pemasok_id INTO STRICT supplier FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_root)ORDER BY revisi DESC LIMIT 1;END IF;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,supplier)FOR SHARE;
 IF p_scope='dokumen'AND p_aksi='dp'THEN
  PERFORM lajur.verifikasi_default_pembelian77(p_data,'akun_dp',NULL,true);
 END IF;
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
END $function$;

CREATE OR REPLACE FUNCTION lajur.simpan_keuangan_pembelian65(p_doc uuid, p_event uuid, p_key uuid, p_aksi text, p_data jsonb, p_asal uuid, p_fp text)
 RETURNS uuid
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'pg_catalog'
AS $function$
DECLARE t uuid;a uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;r lajur.penerimaan_pembelian65%ROWTYPE;known lajur.peristiwa_pembelian_aset65%ROWTYPE;src lajur.peristiwa_pembelian_aset65%ROWTYPE;
 snap jsonb;body jsonb;keys uuid[];u record;b jsonb;k text;asset uuid;acquisition uuid;proof_id uuid;child_event uuid;child_key uuid;child_data jsonb;child_snap jsonb;child_fp text;
 existing lajur.identitas_unit_pembelian65%ROWTYPE;profile lajur.profil_akun_aset62%ROWTYPE;meta_only boolean;fresh boolean;actual_sum bigint:=0;back_count integer:=0;ds jsonb;event_kind text;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF lajur._tujuan_dokumen_pengadaan67(t,p_doc)<>'aset'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen barang belum mendukung penerimaan atau keuangan melalui alur aset';END IF;
 IF p_aksi='akui'THEN PERFORM pg_advisory_xact_lock(hashtextextended('lajur/ppn-aset66/profil/'||t::text,0));END IF;
 IF p_aksi IN('dp','alokasi')OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,id)=(t,p_doc,p_asal)AND jenis IN('dp','alokasi')))THEN
  RETURN lajur._simpan_uang_muka_pengadaan65('dokumen',p_doc,p_event,p_key,p_aksi,p_data,p_asal,p_fp);
 END IF;
 IF p_aksi='bayar'OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,tagihan_id,id)=(t,p_doc,p_asal)))THEN
  SELECT * INTO STRICT u FROM lajur._pembayaran_grup_pembelian65(p_doc,p_event,p_aksi,p_data,p_asal);
  RETURN lajur._simpan_pembayaran27(p_event,p_doc,p_key,p_fp,u.tanggal,u.kas,u.jumlah,u.referensi,u.asal);
 END IF;
 IF p_doc IS NULL OR p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_doc=p_key OR p_doc=p_event OR p_aksi IS NULL OR p_aksi NOT IN('akui','balik')
 OR p_fp IS NULL OR(p_fp<>''AND p_fp!~'^[0-9a-f]{64}$')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan keuangan tidak sesuai';END IF;
 body:=jsonb_build_object('dokumen',p_doc,'event',p_event,'aksi',p_aksi,'isian',p_data,'asal',p_asal,'fingerprint',p_fp,'kontrak',65);
 keys:=ARRAY[p_key];
 IF p_aksi='akui'THEN
  FOR u IN SELECT x.id FROM lajur.unit_penerimaan_pembelian65 x JOIN lajur.penerimaan_pembelian65 z ON(z.perusahaan_id,z.dokumen_id,z.revisi)=(x.perusahaan_id,x.dokumen_id,x.revisi)
   WHERE(x.perusahaan_id,x.dokumen_id,z.id)=(t,p_doc,(p_data->>'penerimaan')::uuid)ORDER BY x.urutan LOOP
   FOREACH k IN ARRAY ARRAY['register','tiba','akun','perolehan','bukti','review','uang']LOOP keys:=array_append(keys,lajur._kunci_anak_pembelian65(p_key,u.id,k));END LOOP;
  END LOOP;
 ELSIF p_aksi='balik'THEN
  SELECT * INTO src FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,id)=(t,p_doc,p_asal);
  IF src.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF src.jenis='akui'THEN
   FOR u IN SELECT unit_id FROM lajur.pengakuan_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,peristiwa_id)=(t,p_doc,src.id)ORDER BY unit_id LOOP
    keys:=array_append(keys,lajur._kunci_anak_pembelian65(p_key,u.unit_id,'balik'));
   END LOOP;
  END IF;
 END IF;
 IF p_aksi='balik'AND src.jenis='akui'THEN
  FOR u IN SELECT x.baris_penerimaan FROM lajur.alokasi_perbaikan_pembelian x WHERE(x.perusahaan_id,x.peristiwa_id)=(t,p_asal)ORDER BY x.baris_penerimaan LOOP
   keys:=array_append(keys,lajur._kunci_anak_pembelian65(p_key,u.baris_penerimaan,'balik'));
  END LOOP;
 END IF;
 IF cardinality(keys)<>(SELECT count(DISTINCT x)FROM unnest(keys)x)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan anak berulang';END IF;
 -- Effective62/63 request contract: all7146071 keys precede documents and AST numbers.
 PERFORM lajur._kunci_request_aset62(t,keys);
 IF p_aksi='balik'AND src.jenis<>'akui'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber bukan pengakuan';END IF;
 meta_only:=true;fresh:=lajur.klaim_request_aset_kandidat(p_key,'perolehan',body,p_event);
 SELECT * INTO known FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF fresh OR(known.id,known.dokumen_id,known.pengguna_id,known.payload)IS DISTINCT FROM(p_event,p_doc,a,body)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request keuangan dipakai isian lain';END IF;
  RETURN p_event;
 END IF;
 IF NOT fresh THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request dipakai jalur lain';END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||p_doc::text,0));
 SELECT * INTO STRICT v FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)ORDER BY revisi DESC LIMIT 1;
 IF(p_aksi='akui'AND EXISTS(SELECT FROM lajur.tujuan_perbaikan_pembelian x WHERE(x.perusahaan_id,x.dokumen_id,x.versi_dokumen)=(t,p_doc,v.id)))OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.alokasi_perbaikan_pembelian x WHERE(x.perusahaan_id,x.peristiwa_id)=(t,p_asal)))THEN
  PERFORM lajur._jaga_penyesuaian_aset();
  PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
  FOR asset,acquisition IN SELECT DISTINCT h.aset_id,h.id FROM(
   SELECT x.aset_id FROM lajur.tujuan_perbaikan_pembelian x WHERE p_aksi='akui'AND(x.perusahaan_id,x.dokumen_id,x.versi_dokumen)=(t,p_doc,v.id)
   UNION SELECT x.aset_id FROM lajur.alokasi_perbaikan_pembelian x WHERE p_aksi='balik'AND(x.perusahaan_id,x.peristiwa_id)=(t,p_asal))target
   JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.aset_id)=(t,target.aset_id)ORDER BY h.id,h.aset_id LOOP
   PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||acquisition::text,0));
   PERFORM 1 FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.id,h.aset_id)=(t,acquisition,asset)FOR UPDATE;
  END LOOP;
 END IF;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,v.pemasok_id)FOR SHARE;
 IF p_aksi='akui'AND p_data->>'scope_pajak'='ppn_aset66'THEN
  PERFORM lajur._kunci_pajak_pembelian60(t,(SELECT coalesce(jsonb_agg(x),'[]')FROM jsonb_array_elements(p_data->'item')x WHERE x->>'mode_pajak'IN('termasuk','belum_termasuk')));
 END IF;
 IF p_aksi='akui'THEN
  PERFORM lajur.verifikasi_default_pembelian77(p_data,'akun_dp','akun_utang',true);
 END IF;
 snap:=lajur._snapshot_keuangan_pembelian65(p_doc,p_event,p_aksi,p_data,p_asal);
 IF p_fp<>''AND p_fp<>encode(sha256(convert_to(snap::text,'UTF8')),'hex')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dampak keuangan berubah; periksa ulang isian yang tetap tersimpan';END IF;
 IF EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,jenis,bisnis)=(t,p_aksi,snap->>'bisnis'))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti kejadian keuangan sudah dipakai';END IF;
 IF p_aksi='akui'THEN
  SELECT * INTO STRICT r FROM lajur.penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,id)=(t,p_doc,(p_data->>'penerimaan')::uuid);
  PERFORM lajur._kunci_invoice_aset65(t,v.pemasok_id,p_data->>'nomor_tagihan');
  IF EXISTS(SELECT FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.pemasok_id,lower(h.nomor_tagihan))=(t,v.pemasok_id,lower(btrim(p_data->>'nomor_tagihan')))
   AND NOT EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 x WHERE(x.perusahaan_id,x.perolehan_id,x.dokumen_id)=(t,h.id,p_doc)))THEN RAISE EXCEPTION USING ERRCODE='23505',MESSAGE='Invoice pemasok telah dimiliki Pembelian lain';END IF;
  INSERT INTO lajur.invoice_pembelian_aset65 VALUES(t,p_doc,v.pemasok_id,btrim(p_data->>'nomor_tagihan'),(p_data->>'tanggal_tagihan')::date)ON CONFLICT(perusahaan_id,dokumen_id)DO NOTHING;
  FOR b IN SELECT value FROM jsonb_array_elements(snap->'basis_unit')LOOP
   SELECT * INTO STRICT u FROM lajur.unit_penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,revisi,id)=(t,p_doc,r.revisi,(b->>'unit')::uuid);
   IF EXISTS(SELECT FROM lajur.tujuan_perbaikan_pembelian x WHERE(x.perusahaan_id,x.dokumen_id,x.revisi_dokumen,x.item_id)=(t,p_doc,u.revisi_dokumen,u.item_id))THEN
    child_event:=md5('lajur/pembelian65/recognition/'||p_event::text||'/'||u.id::text)::uuid;
    child_key:=lajur._kunci_anak_pembelian65(p_key,u.id,'uang');
    actual_sum:=actual_sum+lajur._akui_perbaikan_pembelian65(p_doc,p_event,child_event,child_key,u.id,b,snap);
    CONTINUE;
   END IF;
   SELECT * INTO existing FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,unit_id)=(t,p_doc,u.id);
   asset:=coalesce(existing.aset_id,md5('lajur/pembelian65/asset/'||t::text||'/'||p_doc::text||'/'||u.id::text)::uuid);
   acquisition:=coalesce(existing.perolehan_id,md5('lajur/pembelian65/acquisition/'||asset::text)::uuid);
   proof_id:=md5('lajur/pembelian65/proof/'||asset::text||'/'||r.id::text)::uuid;
   IF existing.aset_id IS NULL THEN
    PERFORM lajur.simpan_aset_register62(asset,0,lajur._kunci_anak_pembelian65(p_key,u.id,'register'),'tambah',jsonb_build_object('nomor','','nama',u.snapshot->'sumber'->>'nama','kategori',u.snapshot->'sumber'->>'jenis','catatan','Dari Pembelian '||p_doc::text,'mode','belum_ditentukan'));
    PERFORM lajur.simpan_aset_register62(asset,1,lajur._kunci_anak_pembelian65(p_key,u.id,'tiba'),'catat_tiba',jsonb_build_object('tanggal',r.tanggal::text));
    PERFORM lajur.simpan_profil_akun_aset62(asset,lajur._kunci_anak_pembelian65(p_key,u.id,'akun'),0,jsonb_build_object('akun_aset',b->>'akun_aset','akun_dp',b->>'akun_dp','akun_utang',b->>'akun_utang','akun_beban',NULL,'akun_akumulasi',NULL,'referensi','Pembelian '||p_doc::text));
    PERFORM lajur.buat_perolehan_aset62(acquisition,lajur._kunci_anak_pembelian65(p_key,u.id,'perolehan'),asset,v.pemasok_id,
     CASE WHEN(SELECT jenis FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_doc))='pembelian'THEN'langsung'ELSE'pesanan'END,
     CASE WHEN(SELECT jenis FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_doc))='pembelian'THEN NULL ELSE v.tanggal END,
     'Pembelian '||p_doc::text,'IDR');
    INSERT INTO lajur.identitas_unit_pembelian65 VALUES(t,p_doc,u.id,r.revisi,asset,acquisition);
    child_data:=jsonb_build_object('jenis','bast','nomor',r.nomor_bukti,'digest',encode(sha256(convert_to(jsonb_build_object('penerimaan',r.id,'snapshot',r.snapshot,'unit',u.id)::text,'UTF8')),'hex'),
     'tanggal_serah_terima',r.tanggal::text,'tanggal_diterima',r.tanggal::text,'referensi','Turunan data penerimaan '||r.id::text,'mengganti','');
    PERFORM lajur.simpan_penerimaan_aset62(acquisition,proof_id,md5('lajur/pembelian65/proof-record/'||proof_id::text)::uuid,lajur._kunci_anak_pembelian65(p_key,u.id,'bukti'),0,'catat',child_data);
    PERFORM lajur.simpan_penerimaan_aset62(acquisition,proof_id,md5('lajur/pembelian65/proof-review/'||proof_id::text)::uuid,lajur._kunci_anak_pembelian65(p_key,u.id,'review'),1,'terima',
     jsonb_build_object('penguasaan','terverifikasi','tanggal_penguasaan',r.tanggal_penguasaan::text,'referensi_review','Pengakuan berdasar review penerimaan '||r.id::text));
   ELSE
    SELECT * INTO STRICT profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,asset)ORDER BY revisi DESC LIMIT 1;
    IF(profile.akun_aset,profile.akun_dp,profile.akun_utang)IS DISTINCT FROM(b->>'akun_aset',b->>'akun_dp',b->>'akun_utang')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan akun unit historis berubah; koreksi akun memerlukan jalur berjejak';END IF;
   END IF;
   INSERT INTO lajur.konteks_pembelian_anak65 VALUES(t,pg_backend_pid(),txid_current(),p_doc,acquisition,'akui');
   IF snap->>'kontrak_ppn'='66'THEN INSERT INTO lajur.konteks_pajak_anak66 VALUES(t,pg_backend_pid(),txid_current(),acquisition,b);END IF;
   child_event:=md5('lajur/pembelian65/recognition/'||p_event::text||'/'||u.id::text)::uuid;child_key:=lajur._kunci_anak_pembelian65(p_key,u.id,'uang');
   child_data:=jsonb_build_object('tanggal',p_data->>'tanggal','jumlah',b->>'basis','nomor_tagihan',btrim(p_data->>'nomor_tagihan'),'tanggal_tagihan',p_data->>'tanggal_tagihan',
    'bukti','Alokasi unit '||child_event::text,'scope_pajak',CASE WHEN snap->>'kontrak_ppn'='66'THEN'ppn_aset66'ELSE'tanpa_ppn_biaya_bunga'END,'bunga','0','biaya','0','penerimaan_id',proof_id);
   child_snap:=lajur.snapshot_perolehan_aset62(acquisition,child_event,'akui',child_data,NULL);child_fp:=encode(sha256(convert_to(child_snap::text,'UTF8')),'hex');
   PERFORM lajur.simpan_perolehan_aset62(acquisition,child_event,child_key,'akui',child_data,NULL,child_fp);
   DELETE FROM lajur.konteks_pembelian_anak65 WHERE(perusahaan_id,backend,transaksi,perolehan_id)=(t,pg_backend_pid(),txid_current(),acquisition);
   INSERT INTO lajur.pengakuan_unit_pembelian65 VALUES(t,p_doc,p_event,u.id,child_event,(b->>'basis')::bigint);
   actual_sum:=actual_sum+coalesce(b->>'bruto',b->>'basis')::bigint;
  END LOOP;
  IF actual_sum<>(snap->>'jumlah')::bigint THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah pengakuan unit berbeda dari invoice induk';END IF;
 ELSIF meta_only THEN
  FOR u IN SELECT x.unit_id,x.pengakuan_anak,i.perolehan_id FROM lajur.pengakuan_unit_pembelian65 x JOIN lajur.identitas_unit_pembelian65 i ON(i.perusahaan_id,i.dokumen_id,i.unit_id)=(x.perusahaan_id,x.dokumen_id,x.unit_id)
   WHERE(x.perusahaan_id,x.dokumen_id,x.peristiwa_id)=(t,p_doc,p_asal)ORDER BY x.unit_id LOOP
   INSERT INTO lajur.konteks_pembelian_anak65 VALUES(t,pg_backend_pid(),txid_current(),p_doc,u.perolehan_id,'balik');
   child_event:=md5('lajur/pembelian65/reverse/'||p_event::text||'/'||u.unit_id::text)::uuid;child_key:=lajur._kunci_anak_pembelian65(p_key,u.unit_id,'balik');child_data:=jsonb_build_object('bukti','Pembalik alokasi unit '||child_event::text);
   child_snap:=lajur.snapshot_perolehan_aset62(u.perolehan_id,child_event,'balik',child_data,u.pengakuan_anak);child_fp:=encode(sha256(convert_to(child_snap::text,'UTF8')),'hex');
   PERFORM lajur.simpan_perolehan_aset62(u.perolehan_id,child_event,child_key,'balik',child_data,u.pengakuan_anak,child_fp);
   DELETE FROM lajur.konteks_pembelian_anak65 WHERE(perusahaan_id,backend,transaksi,perolehan_id)=(t,pg_backend_pid(),txid_current(),u.perolehan_id);
   back_count:=back_count+1;
  END LOOP;
  FOR u IN SELECT x.id,x.baris_penerimaan FROM lajur.alokasi_perbaikan_pembelian x WHERE(x.perusahaan_id,x.peristiwa_id)=(t,p_asal)ORDER BY x.baris_penerimaan LOOP
   child_event:=md5('lajur/pembelian65/reverse/'||p_event::text||'/'||u.baris_penerimaan::text)::uuid;
   child_key:=lajur._kunci_anak_pembelian65(p_key,u.baris_penerimaan,'balik');
   PERFORM lajur._balik_perbaikan_pembelian65(p_doc,p_event,child_event,child_key,u.id,snap);
   back_count:=back_count+1;
  END LOOP;
  IF back_count=0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pengakuan anak sumber tidak ditemukan';END IF;
 END IF;
 INSERT INTO lajur.peristiwa_pembelian_aset65(perusahaan_id,dokumen_id,id,permintaan_id,pengguna_id,jenis,asal_id,dp_id,tanggal,jumlah,bisnis,jurnal_id,payload,snapshot)
 VALUES(t,p_doc,p_event,p_key,a,p_aksi,p_asal,CASE WHEN p_aksi='alokasi'THEN(p_data->>'dp_sumber')::uuid END,(snap->>'tanggal')::date,(snap->>'jumlah')::bigint,snap->>'bisnis',CASE WHEN NOT meta_only THEN p_event END,body,snap);
 RETURN p_event;
END $function$;