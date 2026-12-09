CREATE FUNCTION lajur._ringkasan_uang70(t uuid,doc uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE h lajur.dokumen_uang_muka70%ROWTYPE;v lajur.versi_uang_muka70%ROWTYPE;remaining bigint:=0;pool record;BEGIN
 SELECT *INTO STRICT h FROM lajur.dokumen_uang_muka70 WHERE(perusahaan_id,id)=(t,doc);
 SELECT *INTO STRICT v FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
 IF v.status='aktif'THEN
  IF v.jenis='advance'THEN SELECT *INTO STRICT pool FROM lajur._sisa_dp_event70(t,v.posting_event);remaining:=pool.sisa;
  ELSE remaining:=v.jumlah;END IF;
 END IF;
 RETURN jsonb_build_object('document_id',doc,'event_id',v.id,'revision',v.revisi,'number',h.nomor,'kind',h.jenis,
  'status',CASE v.status WHEN'aktif'THEN'active'ELSE'deleted'END,'date',v.tanggal,'amount_minor',v.jumlah::text,'remaining_minor',remaining::text,
  'reference',v.referensi,'order_id',h.pesanan_id,'order_number',(SELECT nomor FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,h.pesanan_id)),
  'invoice_id',v.tagihan_id,'invoice_number',(SELECT nomor FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,v.tagihan_id)),
  'detail_path','/pembelian/uang-muka/dokumen/'||doc::text);
END $$;
REVOKE ALL ON FUNCTION lajur._ringkasan_uang70(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.baca_uang_muka_pembelian70(p_kind text,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;doc uuid;po uuid;page integer;size integer;offset_n bigint;total bigint;rows jsonb:='[]';r record;
 h lajur.dokumen_uang_muka70%ROWTYPE;v lajur.versi_uang_muka70%ROWTYPE;order_version lajur.versi_dokumen_pembelian65%ROWTYPE;
 q text;kind text;facts jsonb;allowed boolean;reason text;actions jsonb:='{}';probe jsonb;ignored jsonb;summary jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_pemesanan44();
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['company_id','id','order_id','document_kind','account_kind','q','page','per_page'])
 OR p-ARRAY['company_id','id','order_id','document_kind','account_kind','q','page','per_page']::text[]<>'{}'::jsonb
 OR jsonb_typeof(p->'company_id')IS DISTINCT FROM'string'OR p->>'company_id'IS DISTINCT FROM t::text
 OR p_kind IS NULL OR p_kind NOT IN('order','documents','detail','history','accounts','invoices','invoice','request')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Permintaan baca DP Pembelian tidak sesuai';END IF;
 IF jsonb_typeof(p->'page')IS DISTINCT FROM'number'OR(p->>'page')!~'^[1-9][0-9]{0,5}$'OR(p->>'page')::integer>100000
 OR jsonb_typeof(p->'per_page')IS DISTINCT FROM'number'OR(p->>'per_page')NOT IN('10','20','50','100')
 OR jsonb_typeof(p->'q')IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Paginasi DP Pembelian tidak sesuai';END IF;
 FOREACH kind IN ARRAY ARRAY['id','order_id','document_kind','account_kind']LOOP
  IF jsonb_typeof(p->kind)NOT IN('string','null')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe filter DP tidak sesuai';END IF;
 END LOOP;
 IF p->>'id'IS NOT NULL THEN doc:=lajur._id_penerimaan68(p->>'id');END IF;
 IF p->>'order_id'IS NOT NULL THEN po:=lajur._id_penerimaan68(p->>'order_id');END IF;
 IF p->>'document_kind'IS NOT NULL AND(p->>'document_kind')NOT IN('advance','allocation')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis DP tidak sesuai';END IF;
 IF p->>'account_kind'IS NOT NULL AND(p->>'account_kind')NOT IN('cash','advance')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis akun tidak sesuai';END IF;
 q:=btrim(p->>'q');PERFORM lajur._teks_penerimaan68(q,120,false);page:=(p->>'page')::integer;size:=(p->>'per_page')::integer;offset_n:=(page::bigint-1)*size;
 IF p_kind='request'THEN
  SELECT *INTO v FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,permintaan_id,pengguna_id)=(t,doc,a)
   AND prinsipal=session_user::name AND prinsipal_oid=(SELECT oid FROM pg_roles WHERE rolname=session_user);
  IF v.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  SELECT *INTO STRICT h FROM lajur.dokumen_uang_muka70 WHERE(perusahaan_id,id)=(t,v.dokumen_id);
  RETURN jsonb_build_object('document_id',h.id,'event_id',v.id,'revision',v.revisi,'number',h.nomor,'replayed',true);
 ELSIF p_kind='invoice'THEN
  RETURN lajur._sumber_invoice_uang70(t,doc);
 ELSIF p_kind='order'THEN
  IF po IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  SELECT *INTO STRICT order_version FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,po)ORDER BY revisi DESC LIMIT 1;
  IF order_version.status<>'disetujui'OR lajur._tujuan_dokumen_pengadaan67(t,po)<>'stok'OR NOT EXISTS(
   SELECT FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id,jenis)=(t,po,'pesanan'))THEN RAISE NO_DATA_FOUND;END IF;
  facts:=lajur._saldo_barang_uang70(t,po);
  RETURN jsonb_build_object('source',jsonb_build_object('document_id',po,'version_id',order_version.id,'revision',order_version.revisi),
   'number',(SELECT nomor FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,po)),
   'supplier',jsonb_build_object('value',order_version.pemasok_id,'label',order_version.snapshot->'pemasok'->>'nama'),
   'date',order_version.tanggal,'advance_remaining_minor',facts->>'dp',
   'payable_remaining_minor',facts->>'utang','detail_path','/pembelian/dokumen/'||po::text);
 ELSIF p_kind='detail'THEN
  SELECT *INTO STRICT h FROM lajur.dokumen_uang_muka70 WHERE(perusahaan_id,id)=(t,doc);
  SELECT *INTO STRICT v FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
  summary:=lajur._ringkasan_uang70(t,doc);
  FOREACH kind IN ARRAY ARRAY['update','delete']LOOP
   allowed:=false;reason:='Dokumen sudah dihapus';
   IF v.status='aktif'THEN
    BEGIN
     probe:=v.payload||jsonb_build_object('event_id',gen_random_uuid(),'request_id',gen_random_uuid(),'revision',v.revisi,'action',kind,
      'reason','Pemeriksaan tindakan','fingerprint',NULL,'input',CASE WHEN kind='delete'THEN'null'::jsonb ELSE v.payload->'input'END);
     ignored:=lajur._snapshot_uang70(probe);allowed:=true;reason:=NULL;
    EXCEPTION WHEN SQLSTATE'P0003'OR SQLSTATE'22023'OR SQLSTATE'P0002'THEN GET STACKED DIAGNOSTICS reason=MESSAGE_TEXT;
    END;
   END IF;
   actions:=actions||jsonb_build_object(kind,jsonb_build_object('allowed',allowed,'reason',reason));
  END LOOP;
  RETURN jsonb_build_object('summary',summary,'command',v.payload-'fingerprint','actions',actions);
 END IF;
 IF p_kind='accounts'THEN
  IF p->>'account_kind'IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis akun wajib';END IF;
  SELECT count(*)INTO total FROM lajur.rekening z WHERE z.perusahaan_id=t AND(q=''OR strpos(lower(z.kode||' '||z.nama),lower(q))>0)
   AND CASE p->>'account_kind'WHEN'cash'THEN lajur.akun_biaya_terutang_sesuai(t,z.kode,'kas')ELSE lajur._akun_aset_nonkas62(t,z.kode)END;
  SELECT coalesce(jsonb_agg(jsonb_build_object('value',z.kode,'label',z.kode||' · '||z.nama)ORDER BY z.kode),'[]')INTO rows FROM(
   SELECT z.kode,z.nama FROM lajur.rekening z WHERE z.perusahaan_id=t AND(q=''OR strpos(lower(z.kode||' '||z.nama),lower(q))>0)
   AND CASE p->>'account_kind'WHEN'cash'THEN lajur.akun_biaya_terutang_sesuai(t,z.kode,'kas')ELSE lajur._akun_aset_nonkas62(t,z.kode)END ORDER BY z.kode LIMIT size OFFSET offset_n)z;
 ELSIF p_kind='history'THEN
  PERFORM lajur._ringkasan_uang70(t,doc);
  SELECT count(*)INTO total FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,dokumen_id)=(t,doc);
  SELECT coalesce(jsonb_agg(jsonb_build_object('event_id',z.id,'revision',z.revisi,'action',z.aksi,'recorded_at',z.waktu,
   'actor_label',u.email,'reason',z.payload->>'reason','journal_ids',to_jsonb(array_remove(ARRAY[z.pembalik_event,z.posting_event],NULL)))ORDER BY z.revisi DESC),'[]')INTO rows
   FROM(SELECT *FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT size OFFSET offset_n)z
   JOIN lajur.pengguna u ON u.id=z.pengguna_id;
 ELSIF p_kind='invoices'THEN
  IF po IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  SELECT count(*)INTO total FROM lajur.dokumen_penyelesaian69 d JOIN lajur.penerimaan_barang68 rcpt ON(rcpt.perusahaan_id,rcpt.id)=(d.perusahaan_id,d.penerimaan_id)
   JOIN LATERAL(SELECT z.status FROM lajur.versi_penyelesaian69 z WHERE(z.perusahaan_id,z.dokumen_id)=(d.perusahaan_id,d.id)ORDER BY revisi DESC LIMIT 1)latest ON latest.status='aktif'
   WHERE(d.perusahaan_id,d.jenis,rcpt.pesanan_id)=(t,'invoice',po)AND(q=''OR strpos(lower(d.nomor),lower(q))>0);
  FOR r IN SELECT d.id FROM lajur.dokumen_penyelesaian69 d JOIN lajur.penerimaan_barang68 rcpt ON(rcpt.perusahaan_id,rcpt.id)=(d.perusahaan_id,d.penerimaan_id)
   JOIN LATERAL(SELECT z.status FROM lajur.versi_penyelesaian69 z WHERE(z.perusahaan_id,z.dokumen_id)=(d.perusahaan_id,d.id)ORDER BY revisi DESC LIMIT 1)latest ON latest.status='aktif'
   WHERE(d.perusahaan_id,d.jenis,rcpt.pesanan_id)=(t,'invoice',po)AND(q=''OR strpos(lower(d.nomor),lower(q))>0)ORDER BY d.nomor,d.id LIMIT size OFFSET offset_n LOOP
   facts:=lajur._sumber_invoice_uang70(t,r.id);rows:=rows||jsonb_build_array(facts);
  END LOOP;
 ELSE
  IF po IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  PERFORM 1 FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,po);IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
  SELECT count(*)INTO total FROM lajur.dokumen_uang_muka70 d JOIN LATERAL(SELECT *FROM lajur.versi_uang_muka70 z
   WHERE(z.perusahaan_id,z.dokumen_id)=(d.perusahaan_id,d.id)ORDER BY revisi DESC LIMIT 1)v ON true
   WHERE(d.perusahaan_id,d.pesanan_id)=(t,po)AND(p->>'document_kind'IS NULL OR d.jenis=p->>'document_kind')
   AND(q=''OR strpos(lower(d.nomor||' '||v.referensi),lower(q))>0);
  FOR r IN SELECT d.id FROM lajur.dokumen_uang_muka70 d JOIN LATERAL(SELECT *FROM lajur.versi_uang_muka70 z
   WHERE(z.perusahaan_id,z.dokumen_id)=(d.perusahaan_id,d.id)ORDER BY revisi DESC LIMIT 1)v ON true
   WHERE(d.perusahaan_id,d.pesanan_id)=(t,po)AND(p->>'document_kind'IS NULL OR d.jenis=p->>'document_kind')
   AND(q=''OR strpos(lower(d.nomor||' '||v.referensi),lower(q))>0)ORDER BY v.tanggal DESC,d.id LIMIT size OFFSET offset_n LOOP
   rows:=rows||jsonb_build_array(lajur._ringkasan_uang70(t,r.id));
  END LOOP;
 END IF;
 RETURN jsonb_build_object('items',rows,'pagination',jsonb_build_object('page',page,'per_page',size,'total',total,'more',offset_n+jsonb_array_length(rows)<total));
END $$;
REVOKE ALL ON FUNCTION lajur.baca_uang_muka_pembelian70(text,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
