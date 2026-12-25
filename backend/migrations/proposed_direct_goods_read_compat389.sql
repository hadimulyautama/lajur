-- PRIVATE read compatibility389. Not installed, compiled or public.
SET LOCAL ROLE lajur_pilot_owner;
CREATE OR REPLACE FUNCTION lajur._ringkasan_supplier_money71(t uuid,doc uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE d lajur.dokumen_uang_pemasok71%ROWTYPE;v lajur.versi_uang_pemasok71%ROWTYPE;choice jsonb;origin text;supplier_label text;BEGIN
 SELECT *INTO STRICT d FROM lajur.dokumen_uang_pemasok71 x WHERE(x.perusahaan_id,x.id)=(t,doc);
 SELECT *INTO STRICT v FROM lajur.versi_uang_pemasok71 x WHERE(x.perusahaan_id,x.dokumen_id)=(t,doc)ORDER BY x.revisi DESC LIMIT 1;
 IF d.jenis IN('direct_goods_advance','direct_goods_allocation')THEN
  choice:=v.snapshot->'preview'->'supplier';origin:='source_snapshot';
  IF choice IS NULL OR choice='null'::jsonb THEN
   SELECT nama INTO STRICT supplier_label FROM lajur.kontak WHERE(perusahaan_id,id)=(t,d.pemasok_id);
   choice:=jsonb_build_object('value',d.pemasok_id,'label',supplier_label);origin:='current_company_master';
  ELSIF jsonb_typeof(choice)IS DISTINCT FROM'object'OR choice->>'value'IS DISTINCT FROM d.pemasok_id::text
   OR jsonb_typeof(choice->'label')IS DISTINCT FROM'string'OR choice->>'label'=''THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas pemasok historis tidak dapat diverifikasi';END IF;
  RETURN jsonb_build_object('document_id',d.id,'event_id',v.id,'revision',v.revisi,'number',d.nomor,'kind',d.jenis,
   'status',CASE v.status WHEN'aktif'THEN'active'ELSE'deleted'END,'date',v.tanggal,'supplier',choice,
   'supplier_label_origin',origin,'amount_minor',v.jumlah::text,'reference',v.payload->'input'->>'reference',
   'detail_path','/pembelian/penyelesaian/uangsupplier/dokumen/'||doc::text);
 END IF;
 RETURN jsonb_build_object('document_id',d.id,'event_id',v.id,'revision',v.revisi,'number',d.nomor,'kind',d.jenis,
 'status',CASE v.status WHEN 'aktif'THEN 'active'ELSE 'deleted'END,'date',v.tanggal,'supplier',v.snapshot->'preview'->'supplier',
 'amount_minor',v.jumlah::text,'reference',v.snapshot->'input'->>'reference','detail_path','/pembelian/penyelesaian/uangsupplier/dokumen/'||doc::text);
END $$;
CREATE FUNCTION lajur._baca_dp_barang_langsung77(p_kind text,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $read384$
DECLARE t uuid;a uuid;principal oid;supplier uuid;q text;page_no integer;size_no integer;answer jsonb;doc uuid;
 own_header lajur.dokumen_uang_pemasok71%ROWTYPE;own_version lajur.versi_uang_pemasok71%ROWTYPE;own_leg lajur.leg_uang_pemasok71%ROWTYPE;
 inp jsonb;summary jsonb;cash_choice jsonb;cash_origin text;source_number text;refs jsonb:='[]';
BEGIN
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,principal FROM lajur._konteks_pemesanan44()k;
 IF p_kind IS NULL OR p_kind NOT IN('direct_goods_advances77','purchase_defaults77','direct_goods_detail77')
 OR jsonb_typeof(p)IS DISTINCT FROM'object'
 OR NOT(p?&ARRAY['company_id','id','supplier_id','document_kind','q','page','per_page'])
 OR p-ARRAY['company_id','id','supplier_id','document_kind','q','page','per_page']::text[]<>'{}'::jsonb
 OR jsonb_typeof(p->'company_id')IS DISTINCT FROM'string'OR p->>'company_id'IS DISTINCT FROM t::text
 OR jsonb_typeof(p->'id')NOT IN('string','null')OR p->'document_kind'IS DISTINCT FROM'null'::jsonb
 OR jsonb_typeof(p->'q')IS DISTINCT FROM'string'
 OR jsonb_typeof(p->'page')IS DISTINCT FROM'number'OR p->>'page'!~'^[1-9][0-9]{0,5}$'
 OR(p->>'page')::integer>100000
 OR jsonb_typeof(p->'per_page')IS DISTINCT FROM'number'OR p->>'per_page'NOT IN('10','20','50','100')
 OR jsonb_typeof(p->'supplier_id')NOT IN('string','null')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter sumber DP langsung tidak sesuai';END IF;
 q:=lajur._teks_penerimaan68(p->>'q',120,false);page_no:=(p->>'page')::integer;size_no:=(p->>'per_page')::integer;
 IF p_kind='direct_goods_detail77'THEN
  IF jsonb_typeof(p->'id')IS DISTINCT FROM'string'OR p->>'supplier_id'IS NOT NULL
  OR q<>''OR page_no<>1 OR size_no<>20 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Detail DP langsung memakai satu identitas sumber';END IF;
  doc:=lajur._id_penerimaan68(p->>'id');
  SELECT *INTO STRICT own_header FROM lajur.dokumen_uang_pemasok71 x WHERE(x.perusahaan_id,x.id)=(t,doc)
   AND x.jenis IN('direct_goods_advance','direct_goods_allocation');
  SELECT *INTO STRICT own_version FROM lajur.versi_uang_pemasok71 x WHERE(x.perusahaan_id,x.dokumen_id)=(t,doc)ORDER BY x.revisi DESC LIMIT 1;
  IF own_version.jenis IS DISTINCT FROM own_header.jenis OR jsonb_typeof(own_version.payload->'input')IS DISTINCT FROM'object'THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas histori DP langsung tidak utuh';END IF;
  SELECT *INTO STRICT own_leg FROM lajur.leg_uang_pemasok71 x
   WHERE(x.perusahaan_id,x.id,x.dokumen_id,x.jenis)=(t,own_version.posting_id,doc,own_header.jenis);
  inp:=own_version.payload->'input';summary:=lajur._ringkasan_supplier_money71(t,doc);
  IF own_header.jenis='direct_goods_advance'THEN
   IF own_leg.akun_kas IS NULL OR inp->>'cash_account'IS DISTINCT FROM own_leg.akun_kas THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rekening DP sumber berbeda dari jejak posting';END IF;
   cash_choice:=own_version.snapshot->'preview'->'cash_effects'->0->'account';cash_origin:='source_snapshot';
   IF jsonb_typeof(cash_choice)='object'AND cash_choice->>'value'=own_leg.akun_kas
    AND jsonb_typeof(cash_choice->'label')='string'AND cash_choice->>'label'<>''THEN
    cash_choice:=jsonb_build_object('value',cash_choice->>'value','label',cash_choice->>'label');
   ELSIF jsonb_typeof(cash_choice)='object'AND cash_choice->>'kode'=own_leg.akun_kas
    AND jsonb_typeof(cash_choice->'nama')='string'AND cash_choice->>'nama'<>''THEN
    cash_choice:=jsonb_build_object('value',cash_choice->>'kode','label',cash_choice->>'nama');
   ELSIF cash_choice IS NULL OR cash_choice='null'::jsonb THEN
    SELECT nama INTO STRICT source_number FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,own_leg.akun_kas);
    cash_choice:=jsonb_build_object('value',own_leg.akun_kas,'label',source_number);cash_origin:='current_company_master';
   ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Label rekening historis tidak dapat diverifikasi';END IF;
  ELSE
   IF own_leg.akun_kas IS NOT NULL OR inp->'invoice'->>'scope'IS DISTINCT FROM'direct_goods'THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi bukan transaksi kas atau sumber invoice umum';END IF;
   SELECT h.nomor INTO STRICT source_number
   FROM lajur.referensi_dp_barang_langsung77 r
   JOIN lajur.leg_uang_pemasok71 dp ON(dp.perusahaan_id,dp.id)=(r.perusahaan_id,r.dp_leg_id)
   JOIN lajur.dokumen_uang_pemasok71 h ON(h.perusahaan_id,h.id)=(dp.perusahaan_id,dp.dokumen_id)
   JOIN lajur.versi_uang_pemasok71 pv ON(pv.perusahaan_id,pv.posting_id,pv.dokumen_id)=(dp.perusahaan_id,dp.id,h.id)
   WHERE(r.perusahaan_id,r.leg_id)=(t,own_leg.id)AND h.jenis='direct_goods_advance'
   AND(h.id,pv.id,pv.revisi)=((inp->'advance'->>'document_id')::uuid,(inp->'advance'->>'version_id')::uuid,(inp->'advance'->>'revision')::integer);
   refs:=jsonb_build_array(jsonb_build_object('kind','paid_advance',
    'source',inp->'advance'||jsonb_build_object('scope','direct_goods_advance'),'number',source_number,
    'source_path','/pembelian/penyelesaian/uangsupplier/dokumen/'||(inp->'advance'->>'document_id'),
    'amount_minor',own_version.jumlah::text));
   SELECT h.nomor INTO STRICT source_number FROM lajur.pembelian_barang_stok h
    WHERE(h.perusahaan_id,h.id,h.jenis)=(t,(inp->'invoice'->>'document_id')::uuid,'masuk');
   IF jsonb_typeof(own_version.snapshot->'invoice_snapshot'->'number')='string'AND own_version.snapshot->'invoice_snapshot'->>'number'<>''THEN
    source_number:=own_version.snapshot->'invoice_snapshot'->>'number';END IF;
   refs:=refs||jsonb_build_array(jsonb_build_object('kind','invoice','source',inp->'invoice','number',source_number,
    'source_path','/pembelian/tagihan/'||(inp->'invoice'->>'document_id'),'amount_minor',own_version.jumlah::text));
  END IF;
  RETURN jsonb_build_object('summary',summary,'input',inp,'cash_account',cash_choice,'cash_label_origin',cash_origin,
   'sources',refs,'actions',jsonb_build_object(
    'update',jsonb_build_object('allowed',false,'reason','Tindakan ini belum tersedia untuk jenis transaksi ini. Riwayat dan sumber tetap dapat dibaca.'),
    'delete',jsonb_build_object('allowed',false,'reason','Tindakan ini belum tersedia untuk jenis transaksi ini. Riwayat dan sumber tetap dapat dibaca.')));
 END IF;
 IF p->'id'IS DISTINCT FROM'null'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pemilih sumber tidak menerima identitas detail';END IF;
 IF p_kind='purchase_defaults77'THEN
  IF p->>'supplier_id'IS NOT NULL OR q<>''OR page_no<>1 OR size_no<>20 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengaturan memakai konteks perusahaan saat ini';END IF;
  RETURN lajur.proyeksi_default_pembelian77();
 END IF;
 IF p->>'supplier_id'IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih satu pemasok sebelum memilih sumber DP';END IF;
 supplier:=lajur._id_penerimaan68(p->>'supplier_id');
 WITH candidates AS MATERIALIZED(
  SELECT d.id,d.nomor,d.pemasok_id,v.id version_id,v.revisi,v.tanggal,
   coalesce(v.snapshot->'input'->>'reference','')reference,c.nama supplier_label
  FROM lajur.dokumen_uang_pemasok71 d
  JOIN LATERAL(SELECT z.id,z.revisi,z.tanggal,z.status,z.snapshot
   FROM lajur.versi_uang_pemasok71 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,d.id)
   ORDER BY z.revisi DESC LIMIT 1)v ON v.status='aktif'
  JOIN lajur.kontak c ON(c.perusahaan_id,c.id)=(d.perusahaan_id,d.pemasok_id)
  WHERE(d.perusahaan_id,d.jenis,d.pemasok_id)=(t,'direct_goods_advance',supplier)
  AND(q=''OR strpos(lower(d.nomor||' '||coalesce(v.snapshot->'input'->>'reference','')||' '||c.nama),lower(q))>0)
 ),page_rows AS(
  SELECT *FROM candidates ORDER BY tanggal DESC,id LIMIT size_no OFFSET(page_no::bigint-1)*size_no
 ),projected AS(
  SELECT x.id,x.tanggal,jsonb_build_object(
   'source',jsonb_build_object('scope','direct_goods_advance','document_id',x.id,'version_id',x.version_id,'revision',x.revisi),
   'number',x.nomor,'date',f.data->>'date',
   'supplier',jsonb_build_object('value',x.pemasok_id,'label',x.supplier_label),
   'amount_minor',f.data->>'amount_minor','allocated_minor',f.data->>'allocated_minor','remaining_minor',f.data->>'remaining_minor',
   'advance_account',jsonb_build_object('value',f.data->>'advance_account','label',r.nama),
   'source_path','/pembelian/penyelesaian/uangsupplier/dokumen/'||x.id::text,
   'label_origin','current_company_master')item
  FROM page_rows x
  CROSS JOIN LATERAL(SELECT lajur._sumber_dp_barang_langsung77(t,jsonb_build_object(
   'document_id',x.id,'version_id',x.version_id,'revision',x.revisi))data OFFSET 0)f
  JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(t,f.data->>'advance_account')
 )
 SELECT jsonb_build_object('items',(SELECT coalesce(jsonb_agg(item ORDER BY tanggal DESC,id),'[]')FROM projected),
 'pagination',jsonb_build_object('page',page_no,'per_page',size_no,'total',(SELECT count(*)FROM candidates),
 'more',(page_no::bigint-1)*size_no+(SELECT count(*)FROM projected)<(SELECT count(*)FROM candidates)))INTO answer;
 RETURN answer;
END $read384$;
DO $private_helper389$
DECLARE grant_row record;helper oid:=to_regprocedure('lajur._baca_dp_barang_langsung77(text,jsonb)');
BEGIN
 FOR grant_row IN SELECT DISTINCT a.grantee FROM pg_proc f
 CROSS JOIN LATERAL aclexplode(coalesce(f.proacl,acldefault('f',f.proowner)))a
 WHERE f.oid=helper AND a.grantee<>f.proowner LOOP
  IF grant_row.grantee=0 THEN REVOKE ALL ON FUNCTION lajur._baca_dp_barang_langsung77(text,jsonb)FROM PUBLIC;
  ELSE EXECUTE format('REVOKE ALL ON FUNCTION lajur._baca_dp_barang_langsung77(text,jsonb)FROM %I',pg_get_userbyid(grant_row.grantee));END IF;
 END LOOP;
END $private_helper389$;


CREATE OR REPLACE FUNCTION lajur.baca_uang_pemasok71(p_kind text,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;doc uuid;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();
 IF p_kind IN('direct_goods_advances77','purchase_defaults77')THEN RETURN lajur._baca_dp_barang_langsung77(p_kind,p);END IF;
 IF p_kind='detail'AND jsonb_typeof(p->'id')='string'AND EXISTS(SELECT FROM lajur.dokumen_uang_pemasok71 d WHERE(d.perusahaan_id,d.id)=(t,lajur._id_penerimaan68(p->>'id'))AND d.jenis IN('direct_goods_advance','direct_goods_allocation'))THEN RETURN lajur._baca_dp_barang_langsung77('direct_goods_detail77',p);END IF;
 IF p_kind='cash_projection'THEN RETURN lajur._cash_supplier71_projection(t,p);END IF;
 IF p_kind IN('detail','history','request')AND jsonb_typeof(p->'id')='string'THEN
  doc:=lajur._id_penerimaan68(p->>'id');
  IF(p_kind IN('detail','history')AND EXISTS(SELECT FROM lajur.pembayaran_pembelian x WHERE(x.perusahaan_id,x.id,x.jenis)=(t,doc,'bayar')))
  OR(p_kind='request'AND(EXISTS(SELECT FROM lajur.koreksi_pembayaran73 x WHERE(x.perusahaan_id,x.permintaan_id)=(t,doc))
   OR EXISTS(SELECT FROM lajur.request_aset_kandidat x WHERE(x.perusahaan_id,x.permintaan_id,x.jalur)=(t,doc,'supplier_money71_cancel')AND x.payload->>'purpose'='cancel_unconfirmed_single_payment73')))THEN
   RETURN lajur._baca_koreksi73(p_kind,p);
  END IF;
 END IF;
 RETURN lajur._baca_uang_inti72_73(p_kind,p);
END $$;
CREATE OR REPLACE FUNCTION lajur._baca_uang_inti72_73(p_kind text,p jsonb)RETURNS jsonb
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
   WHERE d.perusahaan_id=t AND(supplier IS NULL OR d.pemasok_id=supplier)AND(kind IS NULL OR d.jenis=kind)AND(q=''OR strpos(lower(d.nomor||' '||coalesce(latest_version.snapshot->'input'->>'reference','')||' '||coalesce(latest_version.snapshot->'preview'->'supplier'->>'label',CASE WHEN d.jenis IN('direct_goods_advance','direct_goods_allocation')THEN(SELECT contact.nama FROM lajur.kontak contact WHERE(contact.perusahaan_id,contact.id)=(d.perusahaan_id,d.pemasok_id))END,'')),lower(q))>0);
  FOR candidate IN SELECT d.id FROM lajur.dokumen_uang_pemasok71 d JOIN LATERAL(SELECT z.*FROM lajur.versi_uang_pemasok71 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,d.id)ORDER BY z.revisi DESC LIMIT 1)latest_version ON true
   WHERE d.perusahaan_id=t AND(supplier IS NULL OR d.pemasok_id=supplier)AND(kind IS NULL OR d.jenis=kind)AND(q=''OR strpos(lower(d.nomor||' '||coalesce(latest_version.snapshot->'input'->>'reference','')||' '||coalesce(latest_version.snapshot->'preview'->'supplier'->>'label',CASE WHEN d.jenis IN('direct_goods_advance','direct_goods_allocation')THEN(SELECT contact.nama FROM lajur.kontak contact WHERE(contact.perusahaan_id,contact.id)=(d.perusahaan_id,d.pemasok_id))END,'')),lower(q))>0)
   ORDER BY latest_version.tanggal DESC,d.id LIMIT size_no OFFSET offset_no LOOP rows:=rows||jsonb_build_array(lajur._ringkasan_supplier_money71(t,candidate.id));END LOOP;
 END IF;
 RETURN jsonb_build_object('items',rows,'pagination',jsonb_build_object('page',page_no,'per_page',size_no,'more',offset_no+jsonb_array_length(rows)<n,'total',n));
END $$;
RESET ROLE;
