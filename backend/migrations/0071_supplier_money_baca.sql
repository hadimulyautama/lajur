-- Candidate typed readers and genuine-principal façades. Unregistered/private.
-- No GRANT until the integrator seals the complete module and fixture proof.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._calon_dp_supplier71(t uuid)
RETURNS TABLE(legacy boolean,owner_id uuid,event_id uuid,supplier_id uuid,number text,day date,reference text)
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT false,e.dokumen_id,e.id,v.pemasok_id,coalesce(dp.nomor,d.nomor),e.tanggal,coalesce(e.snapshot->'data'->>'bukti','')
 FROM lajur.peristiwa_pembelian_aset65 e JOIN lajur.dokumen_pembelian65 d ON(d.perusahaan_id,d.id)=(e.perusahaan_id,e.dokumen_id)
 JOIN LATERAL(SELECT z.pemasok_id FROM lajur.versi_dokumen_pembelian65 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,d.id)ORDER BY z.revisi DESC LIMIT 1)v ON true
 LEFT JOIN lajur.versi_uang_muka70 bridge ON(bridge.perusahaan_id,bridge.posting_event)=(t,e.id)
 LEFT JOIN lajur.dokumen_uang_muka70 dp ON(dp.perusahaan_id,dp.id)=(t,bridge.dokumen_id)
 WHERE(e.perusahaan_id,e.jenis)=(t,'dp')AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(t,e.id))
 UNION ALL
 SELECT true,e.perolehan_id,e.id,h.pemasok_id,coalesce(h.nomor_tagihan,h.referensi),e.tanggal,coalesce(h.referensi,'')
 FROM lajur.event_nonstok_kandidat e JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.id)=(t,e.perolehan_id)
 WHERE(e.perusahaan_id,e.jenis)=(t,'dp')AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat b WHERE(b.perusahaan_id,b.asal_id)=(t,e.id))
 AND NOT EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 u WHERE(u.perusahaan_id,u.perolehan_id)=(t,h.id))
$$;
CREATE FUNCTION lajur._calon_invoice_supplier71(t uuid)
RETURNS TABLE(scope text,document_id uuid,version_id uuid,revision integer,supplier_id uuid,number text,day date)
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT 'direct_goods',h.id,h.id,h.versi,h.pemasok_id,h.nomor,h.tanggal FROM lajur.pembelian_barang_stok h
 WHERE(h.perusahaan_id,h.jenis)=(t,'masuk')AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok b WHERE(b.perusahaan_id,b.asal_id)=(t,h.id))
 UNION ALL
 SELECT 'receipt_invoice',h.id,v.id,v.revisi,h.pemasok_id,h.nomor,v.tanggal FROM lajur.dokumen_penyelesaian69 h
 JOIN LATERAL(SELECT z.id,z.revisi,z.tanggal,z.status FROM lajur.versi_penyelesaian69 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,h.id)ORDER BY z.revisi DESC LIMIT 1)v ON v.status='aktif'
 WHERE(h.perusahaan_id,h.jenis)=(t,'invoice')
 UNION ALL
 SELECT 'asset_purchase',d.id,v.id,v.revisi,v.pemasok_id,d.nomor,v.tanggal FROM lajur.dokumen_pembelian65 d
 JOIN LATERAL(SELECT z.id,z.revisi,z.tanggal,z.status,z.pemasok_id FROM lajur.versi_dokumen_pembelian65 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,d.id)ORDER BY z.revisi DESC LIMIT 1)v ON v.status='disetujui'
 WHERE d.perusahaan_id=t AND EXISTS(SELECT FROM lajur.tagihan_pembelian65 r WHERE(r.perusahaan_id,r.id,r.jenis)=(t,d.id,'aset'))
 AND EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 e WHERE(e.perusahaan_id,e.dokumen_id,e.jenis)=(t,d.id,'akui')
  AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(t,e.id)))
$$;
CREATE FUNCTION lajur._ringkasan_supplier_money71(t uuid,doc uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE d lajur.dokumen_uang_pemasok71%ROWTYPE;v lajur.versi_uang_pemasok71%ROWTYPE;BEGIN
 SELECT *INTO STRICT d FROM lajur.dokumen_uang_pemasok71 x WHERE(x.perusahaan_id,x.id)=(t,doc);
 SELECT *INTO STRICT v FROM lajur.versi_uang_pemasok71 x WHERE(x.perusahaan_id,x.dokumen_id)=(t,doc)ORDER BY x.revisi DESC LIMIT 1;
 RETURN jsonb_build_object('document_id',d.id,'event_id',v.id,'revision',v.revisi,'number',d.nomor,'kind',d.jenis,
 'status',CASE v.status WHEN 'aktif'THEN 'active'ELSE 'deleted'END,'date',v.tanggal,'supplier',v.snapshot->'preview'->'supplier',
 'amount_minor',v.jumlah::text,'reference',v.snapshot->'input'->>'reference','detail_path','/pembelian/penyelesaian/uangsupplier/dokumen/'||doc::text);
END $$;
CREATE FUNCTION lajur.baca_uang_pemasok71(p_kind text,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;doc uuid;supplier uuid;kind text;q text;page_no integer;size_no integer;offset_no bigint;n bigint;rows jsonb:='[]';
 field text;candidate record;src jsonb;facts jsonb;path text;scope text;v lajur.versi_uang_pemasok71%ROWTYPE;summary jsonb;source_refs jsonb:='[]';cash_choice jsonb;ref_entry jsonb;ref_input jsonb;actions jsonb:='{}';action text;reason text;allowed boolean;probe jsonb;ignored jsonb;
BEGIN
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44()k;
 IF p_kind IS NULL OR p_kind NOT IN('advances','invoices','suppliers','accounts','documents','detail','history','request')
 OR jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['company_id','id','supplier_id','document_kind','q','page','per_page'])
 OR p-ARRAY['company_id','id','supplier_id','document_kind','q','page','per_page']::text[]<>'{}'::jsonb
 OR jsonb_typeof(p->'company_id')IS DISTINCT FROM'string'OR p->>'company_id'IS DISTINCT FROM t::text
 OR jsonb_typeof(p->'q')IS DISTINCT FROM'string'OR jsonb_typeof(p->'page')IS DISTINCT FROM'number'
 OR p->>'page'!~'^[1-9][0-9]{0,5}$'OR(p->>'page')::integer>100000
 OR jsonb_typeof(p->'per_page')IS DISTINCT FROM'number'OR p->>'per_page'NOT IN('10','20','50','100')THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter transaksi pemasok tidak sesuai';END IF;
 FOREACH field IN ARRAY ARRAY['id','supplier_id','document_kind']LOOP
  IF jsonb_typeof(p->field)NOT IN('string','null')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe filter tidak sesuai';END IF;
 END LOOP;
 doc:=CASE WHEN p->>'id'IS NOT NULL THEN lajur._id_penerimaan68(p->>'id')END;
 supplier:=CASE WHEN p->>'supplier_id'IS NOT NULL THEN lajur._id_penerimaan68(p->>'supplier_id')END;
 kind:=p->>'document_kind';q:=lajur._teks_penerimaan68(p->>'q',120,false);page_no:=(p->>'page')::integer;size_no:=(p->>'per_page')::integer;offset_no:=(page_no::bigint-1)*size_no;
 IF(p_kind IN('detail','history','request'))IS DISTINCT FROM(doc IS NOT NULL)
 OR(p_kind='invoices'AND supplier IS NULL)OR(supplier IS NOT NULL AND p_kind NOT IN('advances','invoices','documents'))
 OR(kind IS NOT NULL AND(p_kind<>'documents'OR kind NOT IN('advance_refund','batch_payment')))
 OR(p_kind IN('detail','history','request')AND q<>'')OR(p_kind IN('detail','request')AND(page_no<>1 OR size_no<>20))THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom filter tidak sesuai operasi';END IF;
 IF p_kind='request'THEN
  facts:=lajur._status_supplier_money71(t,a,role_id,doc);IF facts IS NULL THEN RAISE NO_DATA_FOUND;END IF;RETURN facts;
 ELSIF p_kind='detail'THEN
  summary:=lajur._ringkasan_supplier_money71(t,doc);
  SELECT *INTO STRICT v FROM lajur.versi_uang_pemasok71 x WHERE(x.perusahaan_id,x.dokumen_id)=(t,doc)ORDER BY x.revisi DESC LIMIT 1;
  FOREACH action IN ARRAY ARRAY['update','delete']LOOP
   allowed:=false;reason:='Dokumen sudah dihapus; riwayat tetap tersedia.';
   IF v.status='aktif'THEN
    BEGIN
     probe:=v.payload||jsonb_build_object('request_id',gen_random_uuid(),'event_id',gen_random_uuid(),'revision',v.revisi,'action',action,
      'reason','Pemeriksaan tindakan','fingerprint',NULL,'input',CASE WHEN action='delete'THEN'null'::jsonb ELSE v.snapshot->'input'END);
     ignored:=lajur._snapshot_supplier_money71(t,a,probe);allowed:=true;reason:=NULL;
    EXCEPTION WHEN SQLSTATE'P0002'OR SQLSTATE'P0003'OR SQLSTATE'22023'THEN GET STACKED DIAGNOSTICS reason=MESSAGE_TEXT;
    END;
   END IF;
   actions:=actions||jsonb_build_object(action,jsonb_build_object('allowed',allowed,'reason',reason));
  END LOOP;
  ref_input:=v.snapshot->'input';
  SELECT coalesce(x->'account',jsonb_build_object('value',ref_input->>'cash_account','label',ref_input->>'cash_account'))INTO cash_choice
   FROM jsonb_array_elements(v.snapshot->'preview'->'cash_effects')x WHERE x->'account'->>'value'=ref_input->>'cash_account' LIMIT 1;
  cash_choice:=coalesce(cash_choice,jsonb_build_object('value',ref_input->>'cash_account','label',ref_input->>'cash_account'));
  IF summary->>'kind'='advance_refund'THEN
   src:=ref_input->'source';scope:=src->>'scope';
   path:=coalesce(v.snapshot->'source'->>'source_path',CASE scope WHEN'goods_order'THEN'/pembelian/dokumen/'WHEN'asset_purchase'THEN'/pembelian-aset/dokumen/'ELSE'/pembelian-aset/'END||(src->>'owner_document_id'));
   source_refs:=jsonb_build_array(jsonb_build_object('number',v.snapshot->'preview'->'advance_effects'->0->>'number','source_path',path,'amount_minor',ref_input->>'amount_minor'));
  ELSE
   FOR ref_entry IN SELECT value FROM jsonb_array_elements(ref_input->'allocations')LOOP
    src:=ref_entry->'source';scope:=src->>'scope';
    path:=CASE scope WHEN'direct_goods'THEN'/pembelian/tagihan/'WHEN'receipt_invoice'THEN'/pembelian/penyelesaian/dokumen/'ELSE'/pembelian-aset/dokumen/'END||(src->>'document_id');
    SELECT x->>'number'INTO field FROM jsonb_array_elements(v.snapshot->'preview'->'invoice_effects')x WHERE x->'source'->>'document_id'=src->>'document_id' LIMIT 1;
    source_refs:=source_refs||jsonb_build_array(jsonb_build_object('number',field,'source_path',path,'amount_minor',ref_entry->>'amount_minor'));
   END LOOP;
  END IF;
  RETURN jsonb_build_object('summary',summary,'input',ref_input,'actions',actions,'sources',source_refs,'cash_account',cash_choice);
 ELSIF p_kind='history'THEN
  PERFORM lajur._ringkasan_supplier_money71(t,doc);
  SELECT count(*)INTO n FROM lajur.versi_uang_pemasok71 x WHERE(x.perusahaan_id,x.dokumen_id)=(t,doc);
  SELECT coalesce(jsonb_agg(jsonb_build_object('event_id',z.id,'revision',z.revisi,'action',z.aksi,'actor_id',z.pengguna_id,'actor_label',u.email,
   'recorded_at',to_char(z.waktu AT TIME ZONE'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),'reason',z.payload->>'reason',
   'journal_ids',to_jsonb(array_remove(ARRAY[z.pembalik_id,z.posting_id],NULL)),'stock_document_ids','[]'::jsonb)ORDER BY z.revisi DESC),'[]')INTO rows
   FROM(SELECT x.*FROM lajur.versi_uang_pemasok71 x WHERE(x.perusahaan_id,x.dokumen_id)=(t,doc)ORDER BY x.revisi DESC LIMIT size_no OFFSET offset_no)z
   JOIN lajur.pengguna u ON u.id=z.pengguna_id;
 ELSIF p_kind='accounts'THEN
  SELECT count(*)INTO n FROM lajur.rekening r WHERE r.perusahaan_id=t AND lajur.akun_biaya_terutang_sesuai(t,r.kode,'kas')AND(q=''OR strpos(lower(r.kode||' '||r.nama),lower(q))>0);
  SELECT coalesce(jsonb_agg(jsonb_build_object('value',r.kode,'label',r.kode||' · '||r.nama)ORDER BY r.kode),'[]')INTO rows FROM(
   SELECT x.kode,x.nama FROM lajur.rekening x WHERE x.perusahaan_id=t AND lajur.akun_biaya_terutang_sesuai(t,x.kode,'kas')AND(q=''OR strpos(lower(x.kode||' '||x.nama),lower(q))>0)
   ORDER BY x.kode LIMIT size_no OFFSET offset_no)r;
 ELSIF p_kind='suppliers'THEN
  SELECT count(*)INTO n FROM lajur.kontak c WHERE c.perusahaan_id=t AND c.aktif AND'pemasok'=ANY(c.tipe)AND(q=''OR strpos(lower(c.nama),lower(q))>0);
  SELECT coalesce(jsonb_agg(jsonb_build_object('value',c.id,'label',c.nama)ORDER BY c.nama,c.id),'[]')INTO rows FROM(
   SELECT x.id,x.nama FROM lajur.kontak x WHERE x.perusahaan_id=t AND x.aktif AND'pemasok'=ANY(x.tipe)AND(q=''OR strpos(lower(x.nama),lower(q))>0)
   ORDER BY x.nama,x.id LIMIT size_no OFFSET offset_no)c;
 ELSIF p_kind='advances'THEN
  SELECT count(*)INTO n FROM lajur._calon_dp_supplier71(t)x WHERE(supplier IS NULL OR x.supplier_id=supplier)AND(q=''OR strpos(lower(x.number||' '||x.reference||' '||x.event_id::text),lower(q))>0);
  FOR candidate IN SELECT x.*FROM lajur._calon_dp_supplier71(t)x WHERE(supplier IS NULL OR x.supplier_id=supplier)AND(q=''OR strpos(lower(x.number||' '||x.reference||' '||x.event_id::text),lower(q))>0)
   ORDER BY x.day DESC,x.event_id LIMIT size_no OFFSET offset_no LOOP
   scope:=CASE WHEN candidate.legacy THEN'legacy_acquisition'WHEN lajur._tujuan_dokumen_pengadaan67(t,candidate.owner_id)='stok'THEN'goods_order'ELSE'asset_purchase'END;
   src:=jsonb_build_object('scope',scope,'owner_document_id',candidate.owner_id,'advance_event_id',candidate.event_id);facts:=lajur._sumber_refund71(t,src);
   path:=facts->>'source_path';
   rows:=rows||jsonb_build_array(jsonb_build_object('source',src,'number',candidate.number,'date',candidate.day,'supplier',jsonb_build_object('value',candidate.supplier_id,'label',facts->>'supplier_label'),
    'amount_minor',facts->>'amount_minor','allocated_minor',facts->>'allocated_minor','refunded_minor',facts->>'refunded_minor','remaining_minor',facts->>'remaining_minor',
    'advance_account',jsonb_build_object('value',facts->>'account','label',(SELECT r.nama FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,facts->>'account'))),'source_path',path));
  END LOOP;
 ELSIF p_kind='invoices'THEN
  SELECT count(*)INTO n FROM lajur._calon_invoice_supplier71(t)x WHERE x.supplier_id=supplier AND(q=''OR strpos(lower(x.number),lower(q))>0);
  FOR candidate IN SELECT x.*FROM lajur._calon_invoice_supplier71(t)x WHERE x.supplier_id=supplier AND(q=''OR strpos(lower(x.number),lower(q))>0)
   ORDER BY x.day DESC,x.document_id LIMIT size_no OFFSET offset_no LOOP
   src:=jsonb_build_object('scope',candidate.scope,'document_id',candidate.document_id,'version_id',candidate.version_id,'revision',candidate.revision);facts:=lajur._sumber_invoice_supplier71(t,src);
   path:=CASE candidate.scope WHEN'direct_goods'THEN'/pembelian/tagihan/'WHEN'receipt_invoice'THEN'/pembelian/penyelesaian/dokumen/'ELSE'/pembelian-aset/dokumen/'END||candidate.document_id::text;
   rows:=rows||jsonb_build_array(jsonb_build_object('source',src,'number',candidate.number,'date',facts->>'date','supplier',jsonb_build_object('value',supplier,'label',facts->>'supplier_label'),
    'gross_minor',facts->>'gross_minor','paid_minor',facts->>'paid_minor','allocated_minor',facts->>'allocated_minor','remaining_minor',facts->>'remaining_minor',
    'payable_account',jsonb_build_object('value',facts->>'account','label',(SELECT r.nama FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,facts->>'account'))),'source_path',path));
  END LOOP;
 ELSE
  SELECT count(*)INTO n FROM lajur.dokumen_uang_pemasok71 d JOIN LATERAL(SELECT z.*FROM lajur.versi_uang_pemasok71 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,d.id)ORDER BY z.revisi DESC LIMIT 1)latest_version ON true
   WHERE d.perusahaan_id=t AND(supplier IS NULL OR d.pemasok_id=supplier)AND(kind IS NULL OR d.jenis=kind)AND(q=''OR strpos(lower(d.nomor||' '||coalesce(latest_version.snapshot->'input'->>'reference','')||' '||coalesce(latest_version.snapshot->'preview'->'supplier'->>'label','')),lower(q))>0);
  FOR candidate IN SELECT d.id FROM lajur.dokumen_uang_pemasok71 d JOIN LATERAL(SELECT z.*FROM lajur.versi_uang_pemasok71 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,d.id)ORDER BY z.revisi DESC LIMIT 1)latest_version ON true
   WHERE d.perusahaan_id=t AND(supplier IS NULL OR d.pemasok_id=supplier)AND(kind IS NULL OR d.jenis=kind)AND(q=''OR strpos(lower(d.nomor||' '||coalesce(latest_version.snapshot->'input'->>'reference','')||' '||coalesce(latest_version.snapshot->'preview'->'supplier'->>'label','')),lower(q))>0)
   ORDER BY latest_version.tanggal DESC,d.id LIMIT size_no OFFSET offset_no LOOP rows:=rows||jsonb_build_array(lajur._ringkasan_supplier_money71(t,candidate.id));END LOOP;
 END IF;
 RETURN jsonb_build_object('items',rows,'pagination',jsonb_build_object('page',page_no,'per_page',size_no,'more',offset_no+jsonb_array_length(rows)<n,'total',n));
END $$;
CREATE FUNCTION lajur.pratinjau_uang_pemasok71(p jsonb)RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;BEGIN SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_pemesanan44()k;RETURN lajur._snapshot_supplier_money71(t,a,p);END $$;
CREATE FUNCTION lajur.simpan_uang_pemasok71(p jsonb)RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;BEGIN SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_pemesanan44()k;RETURN lajur._apply_supplier_money71(t,a,p);END $$;
CREATE FUNCTION lajur.batalkan_permintaan_uang_pemasok71(p jsonb)RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;BEGIN SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_pemesanan44()k;RETURN lajur._cancel_supplier_money71(t,a,p);END $$;
DO $private_read71$DECLARE f record;BEGIN
 FOR f IN SELECT p.oid::regprocedure sig FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'
 AND p.proname IN('_calon_dp_supplier71','_calon_invoice_supplier71','_ringkasan_supplier_money71','baca_uang_pemasok71','pratinjau_uang_pemasok71','simpan_uang_pemasok71','batalkan_permintaan_uang_pemasok71')LOOP
 EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',f.sig);END LOOP;
END $private_read71$;
