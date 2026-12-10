-- Inactive common correction orchestration and typed private boundary.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._simpan_koreksi_retur_inti74(p_doc uuid,p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb,p_fp text,p_kind text,p_source jsonb)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $correctcore74$
DECLARE t uuid;a uuid;role_id oid;raw jsonb;body jsonb;old jsonb;base jsonb;snap jsonb;keys jsonb;known lajur.peristiwa_penjualan47%ROWTYPE;
 event_id uuid:=gen_random_uuid();orders uuid[];r jsonb;src jsonb;mk bigint;discard uuid;BEGIN
 PERFORM lajur.awal_manufaktur28();SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 PERFORM pg_advisory_xact_lock_shared(7146094,hashtext(t::text));
 IF p_doc IS NULL OR p_akar IS NULL OR p_doc=p_akar OR p_key IS NULL OR p_key IN(p_doc,p_akar)OR p_revisi IS NULL OR p_revisi NOT BETWEEN 1 AND 2147483646
 OR p_aksi IS NULL OR p_aksi NOT IN('ubah','hapus')OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, tindakan atau ringkasan koreksi retur tidak sah';END IF;
 IF p_kind IS NULL OR p_kind NOT IN('invoice','unbilled_delivery')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis sumber koreksi retur tidak sah';END IF;
 raw:=lajur._isian_retur50(p_raw);
 IF p_kind='invoice'THEN
  IF p_source IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi tagihan memakai kontrak sumber tagihan';END IF;
  body:=jsonb_build_object('tagihan',p_doc,'akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'isian',raw,'fingerprint',p_fp);
  base:=lajur._dokumen_piutang49(t,p_doc);
 ELSE
  IF lajur._source_ref_retur_pengiriman74(t,p_source)IS DISTINCT FROM p_doc THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi sumber koreksi tidak cocok';END IF;
  body:=jsonb_build_object('source',p_source,'akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'isian',raw,'fingerprint',p_fp);
  SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
  IF FOUND THEN
   IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'retur',body,a,session_user::name,role_id)THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan koreksi retur dipakai untuk tindakan atau isian lain';END IF;RETURN known.id;
  END IF;
  SELECT jsonb_build_object('pesanan_id',v.pesanan_id,'source',p_source)INTO STRICT base
   FROM lajur.versi_pengiriman46 v WHERE(v.perusahaan_id,v.id)=(t,p_doc);
 END IF;
 orders:=CASE WHEN base->>'pesanan_id'IS NULL THEN ARRAY[]::uuid[]ELSE ARRAY[(base->>'pesanan_id')::uuid]END;
 PERFORM lajur._kunci_pesanan47(t,orders);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'retur',body,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan koreksi retur dipakai untuk tindakan atau isian lain';END IF;RETURN known.id;
 END IF;
 keys:=lajur._kunci_operasi_penjualan47(t,p_key,ARRAY['balik','catat']);PERFORM lajur._kunci_akar_penjualan47(t,ARRAY[CASE WHEN p_kind='invoice'THEN p_doc ELSE(base->'source'->>'document_id')::uuid END,p_akar]);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'retur',body,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan koreksi retur sudah dipakai';END IF;RETURN known.id;
 END IF;
 PERFORM lajur._validasi_kunci_penjualan47(t,keys);old:=lajur._retur_efektif50(t,p_akar);
 IF(old->>'revisi')::integer<>p_revisi OR coalesce(old->>'source_kind','invoice')IS DISTINCT FROM p_kind
 OR(p_kind='invoice'AND(old->>'tagihan_id')::uuid IS DISTINCT FROM p_doc)
 OR(p_kind='unbilled_delivery'AND(old->>'pengiriman46_versi_id')::uuid IS DISTINCT FROM p_doc)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Retur berubah atau tidak terkait tagihan ini';END IF;
 PERFORM lajur.kunci_dokumen_stok26(t,ARRAY[event_id],ARRAY[]::uuid[]);
 FOR mk IN SELECT DISTINCT k FROM(
  SELECT hashtextextended(t::text||(value->>'produk')::uuid::text,5)k FROM jsonb_array_elements(old->'item')
  UNION ALL SELECT hashtextextended(t::text||(value->>'gudang_id')::uuid::text,22)FROM jsonb_array_elements(old->'item')
  UNION ALL SELECT hashtextextended(t::text||(lajur._penyerahan_retur47(t,(value->>'sumber')::uuid,p_doc)->>'produk'),5)FROM jsonb_array_elements(raw->'item')
  UNION ALL SELECT hashtextextended(t::text||(value->>'gudang')::uuid::text,22)FROM jsonb_array_elements(raw->'item'))x ORDER BY k LOOP
  PERFORM pg_advisory_xact_lock(mk);
 END LOOP;
 FOR r IN SELECT jsonb_build_object('gudang',x.gudang,'produk',x.produk)FROM(
  SELECT DISTINCT value->>'gudang_id'gudang,value->>'produk'produk FROM jsonb_array_elements(old->'item')
  UNION SELECT DISTINCT value->>'gudang',lajur._penyerahan_retur47(t,(value->>'sumber')::uuid,p_doc)->>'produk'FROM jsonb_array_elements(raw->'item'))x ORDER BY x.gudang,x.produk LOOP
  PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,(r->>'gudang')::uuid)FOR UPDATE;
  PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(t,(r->>'produk')::uuid)FOR UPDATE;
  PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,(r->>'produk')::uuid)FOR UPDATE;
  PERFORM pg_advisory_xact_lock(7146092,hashtext(t::text||'/'||(r->>'gudang')||'/'||(r->>'produk')));
 END LOOP;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t AND(old->>'tanggal')::date BETWEEN awal AND akhir ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND(kode=raw->>'akun_kredit'OR kode IN(SELECT b.akun FROM lajur.baris_jurnal b JOIN lajur.kaki_jurnal_penjualan47 j
  ON(j.perusahaan_id,j.jurnal_id)=(b.perusahaan_id,b.jurnal_id)WHERE(j.perusahaan_id,j.peristiwa_id)=(t,(old->>'peristiwa_id')::uuid)))ORDER BY kode FOR SHARE;
 snap:=lajur._snapshot_koreksi_retur_inti74(t,p_doc,p_akar,p_revisi,p_aksi,raw,NULL,NULL,NULL,NULL,p_kind);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kuota, penyelesaian atau stok retur berubah; isian tetap, hitung kembali';END IF;
 INSERT INTO lajur.peristiwa_penjualan47(perusahaan_id,id,akar_id,jenis,revisi,basis_revisi,asal_id,aksi,tanggal,pengguna_id,prinsipal,prinsipal_oid,permintaan_id,payload,fingerprint,snapshot)
 VALUES(t,event_id,p_akar,'retur',p_revisi+1,p_revisi,(old->>'peristiwa_id')::uuid,p_aksi,(old->>'tanggal')::date,a,session_user,role_id,p_key,body,p_fp,snap);
 PERFORM lajur._tulis_detail_retur50(t,event_id,snap);
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'balik',(old->>'tanggal')::date,snap->'expected_jurnal'->'balik',(keys->>'balik')::uuid,(snap->>'jurnal_asal')::uuid);
 IF p_aksi='ubah'THEN discard:=lajur._posting_kaki_penjualan47(t,event_id,'catat',(old->>'tanggal')::date,snap->'expected_jurnal'->'catat',(keys->>'catat')::uuid);END IF;
 PERFORM lajur._catat_balik_retur_fisik47(t,event_id,(old->>'peristiwa_id')::uuid);
 IF p_aksi='ubah'THEN PERFORM lajur._catat_retur_fisik47(t,event_id);END IF;
 PERFORM lajur._reservasi_penjualan47(t,event_id,keys);
 RETURN event_id;
END $correctcore74$;
REVOKE ALL ON FUNCTION lajur._simpan_koreksi_retur_inti74(uuid,uuid,integer,uuid,text,jsonb,text,text,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_koreksi_retur_sumber74(p_source jsonb,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $correctpreview74$
DECLARE t uuid;version_id uuid;s jsonb;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();version_id:=lajur._source_ref_retur_pengiriman74(t,p_source);
 s:=lajur._snapshot_koreksi_retur_inti74(t,version_id,p_akar,p_revisi,p_aksi,p_raw,NULL,NULL,NULL,NULL,'unbilled_delivery');
 RETURN jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'));
END $correctpreview74$;
REVOKE ALL ON FUNCTION lajur.pratinjau_koreksi_retur_sumber74(jsonb,uuid,integer,text,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
CREATE FUNCTION lajur.simpan_koreksi_retur_sumber74(p_source jsonb,p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $correctsave74$
DECLARE t uuid;version_id uuid;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();version_id:=lajur._source_ref_retur_pengiriman74(t,p_source);
 IF p_akar IS NULL OR p_akar IN(version_id,(p_source->>'document_id')::uuid)OR p_key IN(version_id,(p_source->>'document_id')::uuid,p_akar)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas koreksi retur harus terpisah dari sumber';END IF;
 RETURN lajur._simpan_koreksi_retur_inti74(version_id,p_akar,p_revisi,p_key,p_aksi,p_raw,p_fp,'unbilled_delivery',p_source);
END $correctsave74$;
REVOKE ALL ON FUNCTION lajur.simpan_koreksi_retur_sumber74(jsonb,uuid,integer,uuid,text,jsonb,text)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
DO $bridge_return74$
DECLARE c jsonb;before_attrs jsonb;after_attrs jsonb;semantic_attrs jsonb;source text;definition text;f oid;
BEGIN
 FOR c IN SELECT * FROM jsonb_array_elements($payload_return74$[{"signature": "lajur.simpan_koreksi_retur47(uuid,uuid,integer,uuid,text,jsonb,text)", "old": "\nDECLARE t uuid;a uuid;role_id oid;raw jsonb;body jsonb;old jsonb;base jsonb;snap jsonb;keys jsonb;known lajur.peristiwa_penjualan47%ROWTYPE;\n event_id uuid:=gen_random_uuid();orders uuid[];r jsonb;src jsonb;mk bigint;discard uuid;BEGIN\n PERFORM lajur.awal_manufaktur28();SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();\n PERFORM pg_advisory_xact_lock_shared(7146094,hashtext(t::text));\n IF p_tagihan IS NULL OR p_akar IS NULL OR p_tagihan=p_akar OR p_key IS NULL OR p_key IN(p_tagihan,p_akar)OR p_revisi IS NULL OR p_revisi NOT BETWEEN 1 AND 2147483646\n OR p_aksi IS NULL OR p_aksi NOT IN('ubah','hapus')OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, tindakan atau ringkasan koreksi retur tidak sah';END IF;\n raw:=lajur._isian_retur50(p_raw);body:=jsonb_build_object('tagihan',p_tagihan,'akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'isian',raw,'fingerprint',p_fp);\n base:=lajur._dokumen_piutang49(t,p_tagihan);orders:=CASE WHEN base->>'pesanan_id'IS NULL THEN ARRAY[]::uuid[]ELSE ARRAY[(base->>'pesanan_id')::uuid]END;\n PERFORM lajur._kunci_pesanan47(t,orders);\n SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);\n IF FOUND THEN\n  IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'retur',body,a,session_user::name,role_id)THEN\n   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan koreksi retur dipakai untuk tindakan atau isian lain';END IF;RETURN known.id;\n END IF;\n keys:=lajur._kunci_operasi_penjualan47(t,p_key,ARRAY['balik','catat']);PERFORM lajur._kunci_akar_penjualan47(t,ARRAY[p_tagihan,p_akar]);\n SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);\n IF FOUND THEN\n  IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'retur',body,a,session_user::name,role_id)THEN\n   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan koreksi retur sudah dipakai';END IF;RETURN known.id;\n END IF;\n PERFORM lajur._validasi_kunci_penjualan47(t,keys);old:=lajur._retur_efektif50(t,p_akar);\n IF(old->>'revisi')::integer<>p_revisi OR(old->>'tagihan_id')::uuid IS DISTINCT FROM p_tagihan THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Retur berubah atau tidak terkait tagihan ini';END IF;\n PERFORM lajur.kunci_dokumen_stok26(t,ARRAY[event_id],ARRAY[]::uuid[]);\n FOR mk IN SELECT DISTINCT k FROM(\n  SELECT hashtextextended(t::text||(value->>'produk')::uuid::text,5)k FROM jsonb_array_elements(old->'item')\n  UNION ALL SELECT hashtextextended(t::text||(value->>'gudang_id')::uuid::text,22)FROM jsonb_array_elements(old->'item')\n  UNION ALL SELECT hashtextextended(t::text||(lajur._penyerahan_retur47(t,(value->>'sumber')::uuid,p_tagihan)->>'produk'),5)FROM jsonb_array_elements(raw->'item')\n  UNION ALL SELECT hashtextextended(t::text||(value->>'gudang')::uuid::text,22)FROM jsonb_array_elements(raw->'item'))x ORDER BY k LOOP\n  PERFORM pg_advisory_xact_lock(mk);\n END LOOP;\n FOR r IN SELECT jsonb_build_object('gudang',x.gudang,'produk',x.produk)FROM(\n  SELECT DISTINCT value->>'gudang_id'gudang,value->>'produk'produk FROM jsonb_array_elements(old->'item')\n  UNION SELECT DISTINCT value->>'gudang',lajur._penyerahan_retur47(t,(value->>'sumber')::uuid,p_tagihan)->>'produk'FROM jsonb_array_elements(raw->'item'))x ORDER BY x.gudang,x.produk LOOP\n  PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,(r->>'gudang')::uuid)FOR UPDATE;\n  PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(t,(r->>'produk')::uuid)FOR UPDATE;\n  PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,(r->>'produk')::uuid)FOR UPDATE;\n  PERFORM pg_advisory_xact_lock(7146092,hashtext(t::text||'/'||(r->>'gudang')||'/'||(r->>'produk')));\n END LOOP;\n PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t AND(old->>'tanggal')::date BETWEEN awal AND akhir ORDER BY id FOR SHARE;\n PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND(kode=raw->>'akun_kredit'OR kode IN(SELECT b.akun FROM lajur.baris_jurnal b JOIN lajur.kaki_jurnal_penjualan47 j\n  ON(j.perusahaan_id,j.jurnal_id)=(b.perusahaan_id,b.jurnal_id)WHERE(j.perusahaan_id,j.peristiwa_id)=(t,(old->>'peristiwa_id')::uuid)))ORDER BY kode FOR SHARE;\n snap:=lajur._snapshot_koreksi_retur50(t,p_tagihan,p_akar,p_revisi,p_aksi,raw);\n IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kuota, penyelesaian atau stok retur berubah; isian tetap, hitung kembali';END IF;\n INSERT INTO lajur.peristiwa_penjualan47(perusahaan_id,id,akar_id,jenis,revisi,basis_revisi,asal_id,aksi,tanggal,pengguna_id,prinsipal,prinsipal_oid,permintaan_id,payload,fingerprint,snapshot)\n VALUES(t,event_id,p_akar,'retur',p_revisi+1,p_revisi,(old->>'peristiwa_id')::uuid,p_aksi,(old->>'tanggal')::date,a,session_user,role_id,p_key,body,p_fp,snap);\n PERFORM lajur._tulis_detail_retur50(t,event_id,snap);\n discard:=lajur._posting_kaki_penjualan47(t,event_id,'balik',(old->>'tanggal')::date,snap->'expected_jurnal'->'balik',(keys->>'balik')::uuid,(snap->>'jurnal_asal')::uuid);\n IF p_aksi='ubah'THEN discard:=lajur._posting_kaki_penjualan47(t,event_id,'catat',(old->>'tanggal')::date,snap->'expected_jurnal'->'catat',(keys->>'catat')::uuid);END IF;\n PERFORM lajur._catat_balik_retur_fisik47(t,event_id,(old->>'peristiwa_id')::uuid);\n IF p_aksi='ubah'THEN PERFORM lajur._catat_retur_fisik47(t,event_id);END IF;\n PERFORM lajur._reservasi_penjualan47(t,event_id,keys);\n RETURN event_id;\nEND ", "new": "\nBEGIN RETURN lajur._simpan_koreksi_retur_inti74(p_tagihan,p_akar,p_revisi,p_key,p_aksi,p_raw,p_fp,'invoice',NULL);END \n", "old_sha256": "9b77d8a4d462bd7c17e6f39f075090ed8c32e76e448ae50d6f349b3601e2bbc5", "semantic_attributes": {"proacl": ["lajur_pilot_owner=X/lajur_pilot_owner"], "probin": null, "procost": 100, "prokind": "f", "proname": "simpan_koreksi_retur47", "prorows": 0, "pronargs": 7, "proconfig": ["search_path=pg_catalog"], "proretset": false, "prosecdef": true, "prosqlbody": null, "prosupport": "-", "proargmodes": null, "proargnames": ["p_tagihan", "p_akar", "p_revisi", "p_key", "p_aksi", "p_raw", "p_fp"], "proisstrict": false, "proparallel": "u", "protrftypes": null, "provariadic": "0", "provolatile": "v", "proleakproof": false, "proargdefaults": null, "pronargdefaults": 0}, "owner": "lajur_pilot_owner", "language": "plpgsql", "result": "uuid"}]$payload_return74$::jsonb)LOOP
  SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-'prosrc'INTO STRICT source,definition,before_attrs
   FROM pg_proc p WHERE oid=to_regprocedure(c->>'signature');
  f:=to_regprocedure(c->>'signature');
  SELECT(to_jsonb(p)-ARRAY['oid','pronamespace','proowner','prolang','prorettype','proargtypes','proallargtypes','proacl','prosrc'])
   ||jsonb_build_object('proacl',ARRAY(SELECT a::text FROM unnest(coalesce(p.proacl,acldefault('f',p.proowner)))a ORDER BY a::text))
   INTO STRICT semantic_attrs FROM pg_proc p WHERE p.oid=f;
  IF semantic_attrs IS DISTINCT FROM c->'semantic_attributes'
   OR(SELECT pg_get_userbyid(proowner)FROM pg_proc WHERE oid=f)IS DISTINCT FROM c->>'owner'
   OR(SELECT l.lanname FROM pg_proc p JOIN pg_language l ON l.oid=p.prolang WHERE p.oid=f)IS DISTINCT FROM c->>'language'
   OR pg_get_function_result(f)IS DISTINCT FROM c->>'result'THEN
    RAISE EXCEPTION 'Return74 predecessor semantic attributes drifted: %',c->>'signature';END IF;
  IF source IS DISTINCT FROM c->>'old'OR encode(sha256(convert_to(source,'UTF8')),'hex')IS DISTINCT FROM c->>'old_sha256'THEN
   RAISE EXCEPTION 'Exact73 return body differs: %',c->>'signature';END IF;
  EXECUTE replace(definition,source,c->>'new');
  SELECT to_jsonb(p)-'prosrc'INTO STRICT after_attrs FROM pg_proc p WHERE oid=to_regprocedure(c->>'signature');
  IF before_attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Return74 function attributes changed: %',c->>'signature';END IF;
 END LOOP;
END $bridge_return74$;
