-- PRIVATE UNINSTALLED AP449; not a release installer or native admission.
-- Requires exclusive canonical installer lifecycle, before/after catalogue
-- and reviewed startup/recovery alignment before any COMMIT.
DO $ap449$
DECLARE f oid; attrs jsonb; after_attrs jsonb; body text; definition text; observed text;
BEGIN
 PERFORM pg_advisory_xact_lock(714602983771::bigint);
 f:=to_regprocedure('lajur.baca_penyelesaian_pembelian69(text,jsonb)');
 IF f IS NULL THEN RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Canonical AP reader required';END IF;
 SELECT to_jsonb(p)-'prosrc',p.prosrc,pg_get_functiondef(p.oid),
  encode(sha256(convert_to(p.prosrc,'UTF8')),'hex')
 INTO STRICT attrs,body,definition,observed FROM pg_proc p WHERE p.oid=f;
 IF pg_get_userbyid((attrs->>'proowner')::oid)<>'lajur_pilot_owner'
 OR attrs->>'prokind' IS DISTINCT FROM 'f' OR attrs->>'prorettype' IS DISTINCT FROM '3802'
 OR attrs->>'prosecdef' IS DISTINCT FROM 'true' OR attrs->>'provolatile' IS DISTINCT FROM 's'
 OR attrs->'proconfig' IS DISTINCT FROM '["search_path=pg_catalog"]'::jsonb
 OR EXISTS(SELECT FROM aclexplode(coalesce(
  (SELECT proacl FROM pg_proc WHERE oid=f),acldefault('f',(attrs->>'proowner')::oid)))a
  WHERE a.grantee<>(attrs->>'proowner')::oid AND(a.grantee=0 OR a.is_grantable))
 OR ARRAY(SELECT pg_get_userbyid(a.grantee)::text FROM aclexplode(coalesce(
  (SELECT proacl FROM pg_proc WHERE oid=f),acldefault('f',(attrs->>'proowner')::oid)))a
  WHERE a.grantee<>(attrs->>'proowner')::oid AND a.privilege_type='EXECUTE' ORDER BY 1)
  IS DISTINCT FROM ARRAY['lajur_pilot_a','lajur_pilot_b']::text[] THEN
  RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Canonical AP reader attributes/ACL changed';
 END IF;
 IF observed IN('340b3369d490c6bb62fb92a661e869f07a4c106c499713d568cd89963e0e95df','23d7c995fc6a0141bded2209f22aaf82a01053e31d5e298852a2f14918b831f6') THEN
  IF(length(definition)-length(replace(definition,body,'')))/length(body)<>1 THEN
   RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='AP definition body anchor changed';
  END IF;
  EXECUTE replace(definition,body,$body449$
DECLARE t uuid;a uuid;field text;kind text;account_kind text;day date;doc uuid;page_no integer;size_no integer;q text;selected text;
 v lajur.versi_penyelesaian69%ROWTYPE;h lajur.dokumen_penyelesaian69%ROWTYPE;
 ids uuid[];candidate uuid;rows jsonb:='[]';n bigint;summary jsonb;source jsonb;history jsonb;actions jsonb;probe jsonb;ignored jsonb;
 allowed boolean;reason text;action text;result jsonb;choice jsonb;selected_extra jsonb;total numeric;direct_allocations jsonb:='{}';direct_allocated numeric;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_kind IS NULL OR p_kind NOT IN('sources','source','choices','documents','document','history','payments','payments_compat71','request','payable_position','credit_position','payment_position71')
 OR jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['company_id','id','document_kind','account_kind','selected','q','page','per_page','as_of'])
 OR p-ARRAY['company_id','id','document_kind','account_kind','selected','q','page','per_page','as_of']::text[]<>'{}'::jsonb
 OR jsonb_typeof(p->'company_id')IS DISTINCT FROM'string'OR jsonb_typeof(p->'q')IS DISTINCT FROM'string'
 OR jsonb_typeof(p->'page')IS DISTINCT FROM'number'OR p->>'page'!~'^[1-9][0-9]{0,5}$'
 OR jsonb_typeof(p->'per_page')IS DISTINCT FROM'number'OR p->>'per_page'NOT IN('10','20','50','100')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter Pembelian tidak sesuai';END IF;
 IF lajur._id_penerimaan68(p->>'company_id')<>t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan tidak sesuai sesi';END IF;
 FOREACH field IN ARRAY ARRAY['id','document_kind','account_kind','selected','as_of']LOOP
  IF p->field IS DISTINCT FROM'null'::jsonb AND jsonb_typeof(p->field)IS DISTINCT FROM'string'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe filter Pembelian tidak sesuai';END IF;
 END LOOP;
 page_no:=(p->>'page')::integer;size_no:=(p->>'per_page')::integer;q:=lajur._teks_penerimaan68(p->>'q',160);
 IF page_no>(CASE WHEN p_kind IN('payments_compat71','payment_position71')THEN 100000 ELSE 10000 END)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Halaman melebihi batas';END IF;
 doc:=CASE WHEN p->'id'<>'null'::jsonb THEN lajur._id_penerimaan68(p->>'id')END;
 kind:=p->>'document_kind';account_kind:=p->>'account_kind';selected:=p->>'selected';
 IF((p_kind IN('source','document','history','payments','payments_compat71','request'))IS DISTINCT FROM(doc IS NOT NULL)AND p_kind<>'payment_position71')
 OR(p_kind IN('sources','source','documents'))IS DISTINCT FROM(kind IS NOT NULL)
 OR(kind IS NOT NULL AND kind NOT IN('invoice','return','refund'))
 OR(p_kind='choices')IS DISTINCT FROM(account_kind IS NOT NULL)
 OR(account_kind IS NOT NULL AND account_kind NOT IN('payable_account','vendor_credit_account','cash_account','asset_gain_account'))
 OR(p_kind<>'choices'AND selected IS NOT NULL)
 OR(p_kind NOT IN('sources','choices','documents')AND q<>'')
 OR(p_kind IN('source','document','request')AND(page_no<>1 OR size_no<>20))
 OR(p_kind IN('payable_position','credit_position','payment_position71'))IS DISTINCT FROM(p->'as_of'<>'null'::jsonb)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom filter tidak sesuai operasi';END IF;
 IF p_kind='payment_position71'THEN
  day:=lajur._tanggal_penerimaan68(p->>'as_of');
  -- Keep actual cash payments/history separate from cashless DP allocations.
  -- Both projections are scoped and aggregated once, before joining by invoice.
  WITH cash_position AS MATERIALIZED(
   SELECT pmt.tagihan_id,
    sum(CASE pmt.jenis WHEN 'bayar'THEN pmt.jumlah::numeric ELSE-pmt.jumlah::numeric END)paid,
    count(*)history_count,count(*)FILTER(WHERE pmt.jenis='bayar')original_count
   FROM lajur._pembayaran_pembelian71()pmt
   JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(pmt.perusahaan_id,pmt.jurnal_id)
   WHERE pmt.perusahaan_id=t AND(doc IS NULL OR pmt.tagihan_id=doc)
    AND j.tanggal<=day GROUP BY pmt.tagihan_id
  ), allocation_position AS MATERIALIZED(
   -- Same typed source/journal/cutoff spine as _alokasi_dp_barang_langsung77.
   SELECT a.tagihan_id,sum(a.jumlah::numeric)allocated
   FROM lajur.alokasi_bayar_pemasok71 a
   JOIN lajur.leg_uang_pemasok71 l ON(l.perusahaan_id,l.id)=(a.perusahaan_id,a.leg_id)
   JOIN lajur.referensi_dp_barang_langsung77 r ON(r.perusahaan_id,r.leg_id)=(l.perusahaan_id,l.id)
   JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(l.perusahaan_id,l.jurnal_id)
   WHERE a.perusahaan_id=t AND l.jenis='direct_goods_allocation'
    AND l.asal_id IS NULL AND(doc IS NULL OR a.tagihan_id=doc)
    AND j.tanggal<=day GROUP BY a.tagihan_id
  )
  SELECT coalesce(jsonb_agg(jsonb_build_object(
   'document_id',coalesce(c.tagihan_id,a.tagihan_id),
   'paid_minor',coalesce(c.paid,0)::bigint::text,
   'allocated_minor',coalesce(a.allocated,0)::bigint::text,
   'history_count',coalesce(c.history_count,0),
   'original_count',coalesce(c.original_count,0))
   ORDER BY coalesce(c.tagihan_id,a.tagihan_id)),'[]')INTO rows
  FROM cash_position c FULL JOIN allocation_position a ON a.tagihan_id=c.tagihan_id;
  RETURN jsonb_build_object('items',rows,'as_of',day);
 END IF;
 IF p_kind IN('payable_position','credit_position')THEN
  day:=lajur._tanggal_penerimaan68(p->>'as_of');total:=0;
  FOR candidate IN SELECT z.dokumen_id FROM(
   SELECT DISTINCT ON(x.dokumen_id)x.*FROM lajur.versi_penyelesaian69 x WHERE x.perusahaan_id=t ORDER BY x.dokumen_id,x.revisi DESC)z
   JOIN lajur.dokumen_penyelesaian69 d ON(d.perusahaan_id,d.id)=(z.perusahaan_id,z.dokumen_id)
   WHERE z.status='aktif'AND z.tanggal<=day AND d.jenis=CASE p_kind WHEN'payable_position'THEN'invoice'ELSE'return'END
   ORDER BY z.tanggal,z.dokumen_id LOOP
   summary:=lajur._ringkasan_penyelesaian69(t,candidate,day);total:=total+(summary->>'remaining_minor')::bigint;
   SELECT jsonb_build_object('account',akun,'due_on',jatuh_tempo)INTO STRICT choice FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id)=(t,candidate)ORDER BY revisi DESC LIMIT 1;
   rows:=rows||jsonb_build_array(summary||choice);
  END LOOP;
  RETURN jsonb_build_object('items',rows,'total_minor',total::bigint::text,'as_of',day);
 END IF;
 IF p_kind='request'THEN
  SELECT z.*INTO STRICT v FROM lajur.versi_penyelesaian69 z WHERE(z.perusahaan_id,z.permintaan_id,z.pengguna_id,z.prinsipal,z.prinsipal_oid)
   =(t,doc,a,session_user::name,(SELECT oid FROM pg_roles WHERE rolname=session_user));
  SELECT *INTO STRICT h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,v.dokumen_id);
  RETURN jsonb_build_object('document_id',h.id,'event_id',v.id,'revision',v.revisi,'number',h.nomor,'replayed',true);
 END IF;
 IF p_kind='source'THEN RETURN lajur._baca_sumber_penyelesaian69(t,kind,doc);END IF;
 IF p_kind='history'THEN RETURN lajur._riwayat_penyelesaian69(t,doc,page_no,size_no);END IF;
 IF p_kind IN('payments','payments_compat71')THEN
  -- The same authorized history reader accepts registry65 invoice families.
  -- Source validation is separate from rendering old immutable payment history.
  PERFORM 1 FROM lajur.tagihan_pembelian65 WHERE(perusahaan_id,id)=(t,doc);
  IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
  SELECT *INTO h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id,jenis)=(t,doc,'invoice');
  IF h.id IS NOT NULL THEN
   SELECT *INTO STRICT v FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
  ELSE
   v.status:='aktif';
   BEGIN PERFORM 1 FROM lajur._sumber_tagihan_pembelian65(t,doc);
   EXCEPTION WHEN SQLSTATE 'P0002'OR SQLSTATE 'P0003' THEN v.status:='dihapus';END;
  END IF;
  IF p_kind='payments_compat71'THEN
   SELECT count(*)INTO n FROM lajur._pembayaran_pembelian71()pmt WHERE(pmt.perusahaan_id,pmt.tagihan_id,pmt.jenis)=(t,doc,'bayar');
   SELECT coalesce(array_agg(z.id),ARRAY[]::uuid[])INTO ids FROM(
    SELECT pp.id FROM lajur._pembayaran_pembelian71()pp WHERE(pp.perusahaan_id,pp.tagihan_id,pp.jenis)=(t,doc,'bayar')
    ORDER BY pp.tanggal DESC,pp.waktu DESC,pp.id LIMIT size_no OFFSET(page_no-1)*size_no)z;
  ELSE
  SELECT count(*)INTO n FROM lajur._pembayaran_pembelian71() pmt WHERE(pmt.perusahaan_id,pmt.tagihan_id)=(t,doc);
  END IF;
  SELECT coalesce(jsonb_agg(lajur._riwayat_koreksi73(t,pmt.id,jsonb_build_object('id',pmt.id,'source_id',pmt.asal_id,'kind',CASE pmt.jenis WHEN'bayar'THEN'payment'ELSE'reversal'END,
   'date',pmt.tanggal,'amount_minor',pmt.jumlah::text,'cash',jsonb_build_object('value',pmt.akun_kas,'label',pmt.snapshot->'akun_kas'->>'nama'),
   'journal_id',pmt.jurnal_id,'reference',pmt.referensi,'actor_label',u.email,
   'recorded_at',to_char(pmt.waktu AT TIME ZONE'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
   'parent',CASE WHEN pmt.payload?'supplier_money71'THEN(SELECT jsonb_build_object('document_id',g.id,'number',g.nomor,
    'detail_path','/pembelian/penyelesaian/uangsupplier/dokumen/'||g.id::text)
    FROM lajur.dokumen_uang_pemasok71 g WHERE(g.perusahaan_id,g.id)=(t,(pmt.payload->>'supplier_money71')::uuid))END,
   'can_delete',NOT(pmt.payload?'supplier_money71')AND pmt.jenis='bayar'AND v.status='aktif'AND NOT EXISTS(SELECT FROM lajur._pembayaran_pembelian71() inv WHERE(inv.perusahaan_id,inv.asal_id)=(t,pmt.id))
    AND(SELECT count(*)=1 AND bool_and(per.terbuka)FROM lajur.periode per WHERE per.perusahaan_id=t AND pmt.tanggal BETWEEN per.awal AND per.akhir),
   'hold_reason',CASE WHEN pmt.payload?'supplier_money71'THEN'Kelola transaksi ini melalui detail pembayaran gabungan.' WHEN pmt.jenis<>'bayar'THEN'Ini jurnal pembalik, bukan pembayaran baru.'
    WHEN v.status<>'aktif'THEN'Tagihan sudah tidak aktif.'
    WHEN EXISTS(SELECT FROM lajur._pembayaran_pembelian71() inv WHERE(inv.perusahaan_id,inv.asal_id)=(t,pmt.id))THEN'Pembayaran sudah dihapus berjejak.'
    WHEN NOT(SELECT count(*)=1 AND bool_and(per.terbuka)FROM lajur.periode per WHERE per.perusahaan_id=t AND pmt.tanggal BETWEEN per.awal AND per.akhir)THEN'Periode pembayaran asal tertutup.'END))
   ORDER BY pmt.tanggal DESC,pmt.waktu DESC,pmt.id),'[]')INTO rows
  FROM(SELECT *FROM lajur._pembayaran_pembelian71() pp WHERE(pp.perusahaan_id,pp.tagihan_id)=(t,doc)
    AND(p_kind='payments'OR pp.id=ANY(ids)OR pp.asal_id=ANY(ids))
   ORDER BY pp.tanggal DESC,pp.waktu DESC,pp.id
   LIMIT CASE WHEN p_kind='payments_compat71'THEN size_no*2 ELSE size_no END
   OFFSET CASE WHEN p_kind='payments_compat71'THEN 0 ELSE(page_no-1)*size_no END)pmt JOIN lajur.pengguna u ON u.id=pmt.pengguna_id;
  RETURN jsonb_build_object('items',rows,'pagination',jsonb_build_object('page',page_no,'per_page',size_no,'total',n,'more',page_no::bigint*size_no<n));
 END IF;
 IF p_kind='document'THEN
  SELECT *INTO STRICT h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,doc);
  SELECT *INTO STRICT v FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
  summary:=lajur._ringkasan_penyelesaian69(t,doc);source:=lajur._baca_sumber_penyelesaian69(t,h.jenis,h.sumber_id,doc);
  actions:='{}';
  FOREACH action IN ARRAY ARRAY['update','delete','duplicate','create_return','refund','pay']LOOP
   allowed:=false;reason:=NULL;
   BEGIN
    IF action IN('update','delete')THEN
     IF v.status<>'aktif'THEN reason:='Dokumen sudah dihapus; riwayat tetap tersedia.';
     ELSE
      probe:=v.payload||jsonb_build_object('request_id',gen_random_uuid(),'event_id',gen_random_uuid(),'revision',v.revisi,
       'action',action,'reason','Pemeriksaan tindakan','fingerprint',NULL,'input',CASE action WHEN'delete'THEN NULL ELSE v.payload->'input'END);
      ignored:=lajur._snapshot_penyelesaian69(probe);allowed:=true;
     END IF;
    ELSIF action='duplicate'THEN
     ignored:=lajur._baca_sumber_penyelesaian69(t,h.jenis,h.sumber_id);allowed:=(ignored->>'can_create')::boolean;
     IF NOT allowed THEN reason:=ignored->>'hold_reason';END IF;
    ELSIF action='create_return'AND h.jenis='invoice'AND v.status='aktif'THEN
     ignored:=lajur._baca_sumber_penyelesaian69(t,'return',doc);allowed:=(ignored->>'can_create')::boolean;IF NOT allowed THEN reason:=ignored->>'hold_reason';END IF;
    ELSIF action='refund'AND h.jenis='return'AND v.status='aktif'THEN
     ignored:=lajur._baca_sumber_penyelesaian69(t,'refund',doc);allowed:=(ignored->>'can_create')::boolean;IF NOT allowed THEN reason:=ignored->>'hold_reason';END IF;
    ELSIF action='pay'AND h.jenis='invoice'AND v.status='aktif'THEN
     allowed:=(summary->>'remaining_minor')::bigint>0;IF NOT allowed THEN reason:='Tagihan sudah lunas.';END IF;
    ELSE reason:='Tindakan tidak tersedia untuk jenis atau status dokumen ini.';
    END IF;
   EXCEPTION WHEN SQLSTATE'P0002'THEN reason:='Sumber tidak lagi tersedia untuk tindakan ini.';
    WHEN SQLSTATE'22023'OR SQLSTATE'P0003'THEN GET STACKED DIAGNOSTICS reason=MESSAGE_TEXT;
    WHEN SQLSTATE'23514'THEN reason:='Bukti sumber perlu diperiksa sebelum koreksi.';
   END;
   actions:=actions||jsonb_build_object(action,jsonb_build_object('allowed',allowed,'reason',reason));
  END LOOP;
  history:=lajur._riwayat_penyelesaian69(t,doc,1,20);
  RETURN jsonb_build_object('summary',summary,'document',jsonb_build_object('document_id',doc,'event_id',v.id,'revision',v.revisi,'number',h.nomor,
   'kind',h.jenis,'source',source,'input',v.snapshot->'input'),'actions',actions,'history',history->'items','history_page',history->'pagination');
 END IF;
 IF p_kind='choices'THEN
  IF selected IS NOT NULL THEN PERFORM lajur._teks_penerimaan68(selected,64,true);END IF;
  FOR choice IN SELECT jsonb_build_object('value',r.kode,'label',r.kode||' · '||r.nama)FROM lajur.rekening r
   WHERE r.perusahaan_id=t AND r.aktif AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE(ch.perusahaan_id,ch.induk_kode)=(t,r.kode)AND ch.aktif)
   AND CASE account_kind WHEN'cash_account'THEN lajur.akun_biaya_terutang_sesuai(t,r.kode,'kas')
    WHEN'payable_account'THEN r.kategori='liabilitas'AND r.saldo_normal='kredit'
     AND NOT EXISTS(SELECT FROM lajur.versi_penerimaan_barang68 z WHERE(z.perusahaan_id,z.akun_grni)=(t,r.kode))
     AND NOT EXISTS(SELECT FROM lajur.akun_kontrol_pemasok68 k WHERE(k.perusahaan_id,k.kode,k.peran)=(t,r.kode,'pajak'))
    WHEN'asset_gain_account'THEN r.kategori='pendapatan'AND r.saldo_normal='kredit'
     AND NOT EXISTS(SELECT FROM lajur.akun_kontrol_pemasok68 k WHERE(k.perusahaan_id,k.kode)=(t,r.kode))
    ELSE r.kategori='aset'AND r.saldo_normal='debit'AND NOT lajur.akun_biaya_terutang_sesuai(t,r.kode,'kas')AND NOT lajur.akun_faktur_jasa(t,r.kode,'piutang')
     AND NOT EXISTS(SELECT FROM lajur.profil_persediaan f WHERE f.perusahaan_id=t AND r.kode IN(f.akun_persediaan,f.akun_hpp))
     AND NOT EXISTS(SELECT FROM lajur.akun_kontrol_pemasok68 k WHERE(k.perusahaan_id,k.kode)=(t,r.kode))END
   AND(position(lower(q)IN lower(r.kode||' '||r.nama))>0 OR r.kode=selected)ORDER BY r.kode LOOP
   IF choice->>'value'=selected THEN selected_extra:=choice;END IF;
   IF position(lower(q)IN lower(choice->>'label'))>0 THEN rows:=rows||jsonb_build_array(choice);END IF;
  END LOOP;
  n:=jsonb_array_length(rows);
  SELECT coalesce(jsonb_agg(x.r ORDER BY x.n),'[]')INTO rows FROM jsonb_array_elements(rows)WITH ORDINALITY x(r,n)
   WHERE x.n>(page_no-1)*20 AND x.n<=page_no*20;
  IF EXISTS(SELECT FROM jsonb_array_elements(rows)x WHERE x->>'value'=selected)THEN selected_extra:=NULL;END IF;
  RETURN jsonb_build_object('items',rows,'page',page_no,'more',page_no::bigint*20<n,'selected_extra',selected_extra);
 END IF;
 IF p_kind='documents'THEN
  WITH latest AS(SELECT DISTINCT ON(z.dokumen_id)z.*FROM lajur.versi_penyelesaian69 z WHERE z.perusahaan_id=t ORDER BY z.dokumen_id,z.revisi DESC),candidates AS(
   SELECT z.dokumen_id candidate_id,z.tanggal sort_day,root_doc.nomor doc_number FROM latest z
   JOIN lajur.dokumen_penyelesaian69 root_doc ON(root_doc.perusahaan_id,root_doc.id)=(z.perusahaan_id,z.dokumen_id)
   WHERE root_doc.jenis=kind AND position(lower(q)IN lower(root_doc.nomor||' '||coalesce(z.nomor_vendor,'')||' '||coalesce(z.snapshot->'source'->'supplier'->>'nama','')))>0
   UNION ALL SELECT legacy.id,legacy.tanggal_faktur,legacy.nomor FROM lajur.pembelian_barang_stok legacy
   WHERE legacy.perusahaan_id=t AND kind='invoice'AND legacy.jenis='masuk'
    AND position(lower(q)IN lower(legacy.nomor||' '||legacy.nomor_faktur||' '||coalesce(legacy.snapshot->'pemasok'->>'nama','')))>0)
 SELECT count(*)INTO n FROM candidates;
  WITH latest AS(SELECT DISTINCT ON(z.dokumen_id)z.*FROM lajur.versi_penyelesaian69 z WHERE z.perusahaan_id=t ORDER BY z.dokumen_id,z.revisi DESC),candidates AS(
   SELECT z.dokumen_id candidate_id,z.tanggal sort_day,root_doc.nomor doc_number FROM latest z
   JOIN lajur.dokumen_penyelesaian69 root_doc ON(root_doc.perusahaan_id,root_doc.id)=(z.perusahaan_id,z.dokumen_id)
   WHERE root_doc.jenis=kind AND position(lower(q)IN lower(root_doc.nomor||' '||coalesce(z.nomor_vendor,'')||' '||coalesce(z.snapshot->'source'->'supplier'->>'nama','')))>0
   UNION ALL SELECT legacy.id,legacy.tanggal_faktur,legacy.nomor FROM lajur.pembelian_barang_stok legacy
   WHERE legacy.perusahaan_id=t AND kind='invoice'AND legacy.jenis='masuk'
    AND position(lower(q)IN lower(legacy.nomor||' '||legacy.nomor_faktur||' '||coalesce(legacy.snapshot->'pemasok'->>'nama','')))>0)
 SELECT array_agg(paged.candidate_id ORDER BY paged.sort_day DESC,paged.doc_number,paged.candidate_id)INTO ids FROM(SELECT *FROM candidates ORDER BY sort_day DESC,doc_number,candidate_id LIMIT size_no OFFSET(page_no-1)*size_no)paged;
 ELSE
  IF kind='invoice'THEN
   WITH latest AS(SELECT DISTINCT ON(z.dokumen_id)z.*FROM lajur.versi_penerimaan_barang68 z WHERE z.perusahaan_id=t ORDER BY z.dokumen_id,z.revisi DESC),candidates AS(
    SELECT z.dokumen_id candidate_id,z.tanggal_kendali sort_day,root_doc.nomor doc_number FROM latest z
    JOIN lajur.penerimaan_barang68 root_doc ON(root_doc.perusahaan_id,root_doc.id)=(z.perusahaan_id,z.dokumen_id)
    WHERE z.status='diakui'AND position(lower(q)IN lower(root_doc.nomor||' '||coalesce(z.snapshot->'supplier'->>'nama','')))>0)
 SELECT count(*)INTO n FROM candidates;
   WITH latest AS(SELECT DISTINCT ON(z.dokumen_id)z.*FROM lajur.versi_penerimaan_barang68 z WHERE z.perusahaan_id=t ORDER BY z.dokumen_id,z.revisi DESC),candidates AS(
    SELECT z.dokumen_id candidate_id,z.tanggal_kendali sort_day,root_doc.nomor doc_number FROM latest z
    JOIN lajur.penerimaan_barang68 root_doc ON(root_doc.perusahaan_id,root_doc.id)=(z.perusahaan_id,z.dokumen_id)
    WHERE z.status='diakui'AND position(lower(q)IN lower(root_doc.nomor||' '||coalesce(z.snapshot->'supplier'->>'nama','')))>0)
 SELECT array_agg(paged.candidate_id ORDER BY paged.sort_day DESC,paged.doc_number,paged.candidate_id)INTO ids FROM(SELECT *FROM candidates ORDER BY sort_day DESC,doc_number,candidate_id LIMIT size_no OFFSET(page_no-1)*size_no)paged;
  ELSE
   WITH latest AS(SELECT DISTINCT ON(z.dokumen_id)z.*FROM lajur.versi_penyelesaian69 z WHERE z.perusahaan_id=t ORDER BY z.dokumen_id,z.revisi DESC),candidates AS(
    SELECT z.dokumen_id candidate_id,z.tanggal sort_day,root_doc.nomor doc_number FROM latest z
    JOIN lajur.dokumen_penyelesaian69 root_doc ON(root_doc.perusahaan_id,root_doc.id)=(z.perusahaan_id,z.dokumen_id)
    WHERE z.status='aktif'AND root_doc.jenis=CASE kind WHEN'return'THEN'invoice'ELSE'return'END
     AND position(lower(q)IN lower(root_doc.nomor||' '||coalesce(z.snapshot->'source'->'supplier'->>'nama','')))>0
    UNION ALL SELECT native.akar_id,native.tanggal,native.nomor FROM lajur.pembelian_barang_stok native
     WHERE native.perusahaan_id=t AND kind='return'AND native.jenis='masuk'
     AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok inverse WHERE(inverse.perusahaan_id,inverse.asal_id)=(t,native.id))
     AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok newer WHERE(newer.perusahaan_id,newer.akar_id)=(t,native.akar_id)AND newer.jenis='masuk'AND newer.versi>native.versi)
     AND position(lower(q)IN lower(native.nomor||' '||native.nomor_faktur||' '||coalesce(native.snapshot->'pemasok'->>'nama','')))>0
    UNION ALL SELECT registry.id,recognized.tanggal,asset_header.nomor
     FROM lajur.tagihan_pembelian65 registry JOIN lajur.dokumen_pembelian65 asset_header
      ON(asset_header.perusahaan_id,asset_header.id)=(registry.perusahaan_id,registry.aset_dokumen_id)
     JOIN LATERAL(SELECT *FROM lajur.versi_dokumen_pembelian65 asset_version
      WHERE(asset_version.perusahaan_id,asset_version.dokumen_id)=(asset_header.perusahaan_id,asset_header.id)
      ORDER BY asset_version.revisi DESC LIMIT 1)asset_version ON asset_version.status='disetujui'
     JOIN lajur.peristiwa_pembelian_aset65 recognized
      ON(recognized.perusahaan_id,recognized.dokumen_id,recognized.jenis)=(registry.perusahaan_id,registry.id,'akui')
     WHERE registry.perusahaan_id=t AND registry.jenis='aset'AND kind='return'
      AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 inverse WHERE(inverse.perusahaan_id,inverse.asal_id)=(t,recognized.id))
      AND position(lower(q)IN lower(asset_header.nomor||' '||coalesce(asset_version.snapshot->'pemasok'->>'nama','')))>0)
 SELECT count(*)INTO n FROM candidates;
   WITH latest AS(SELECT DISTINCT ON(z.dokumen_id)z.*FROM lajur.versi_penyelesaian69 z WHERE z.perusahaan_id=t ORDER BY z.dokumen_id,z.revisi DESC),candidates AS(
    SELECT z.dokumen_id candidate_id,z.tanggal sort_day,root_doc.nomor doc_number FROM latest z
    JOIN lajur.dokumen_penyelesaian69 root_doc ON(root_doc.perusahaan_id,root_doc.id)=(z.perusahaan_id,z.dokumen_id)
    WHERE z.status='aktif'AND root_doc.jenis=CASE kind WHEN'return'THEN'invoice'ELSE'return'END
     AND position(lower(q)IN lower(root_doc.nomor||' '||coalesce(z.snapshot->'source'->'supplier'->>'nama','')))>0
    UNION ALL SELECT native.akar_id,native.tanggal,native.nomor FROM lajur.pembelian_barang_stok native
     WHERE native.perusahaan_id=t AND kind='return'AND native.jenis='masuk'
     AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok inverse WHERE(inverse.perusahaan_id,inverse.asal_id)=(t,native.id))
     AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok newer WHERE(newer.perusahaan_id,newer.akar_id)=(t,native.akar_id)AND newer.jenis='masuk'AND newer.versi>native.versi)
     AND position(lower(q)IN lower(native.nomor||' '||native.nomor_faktur||' '||coalesce(native.snapshot->'pemasok'->>'nama','')))>0
    UNION ALL SELECT registry.id,recognized.tanggal,asset_header.nomor
     FROM lajur.tagihan_pembelian65 registry JOIN lajur.dokumen_pembelian65 asset_header
      ON(asset_header.perusahaan_id,asset_header.id)=(registry.perusahaan_id,registry.aset_dokumen_id)
     JOIN LATERAL(SELECT *FROM lajur.versi_dokumen_pembelian65 asset_version
      WHERE(asset_version.perusahaan_id,asset_version.dokumen_id)=(asset_header.perusahaan_id,asset_header.id)
      ORDER BY asset_version.revisi DESC LIMIT 1)asset_version ON asset_version.status='disetujui'
     JOIN lajur.peristiwa_pembelian_aset65 recognized
      ON(recognized.perusahaan_id,recognized.dokumen_id,recognized.jenis)=(registry.perusahaan_id,registry.id,'akui')
     WHERE registry.perusahaan_id=t AND registry.jenis='aset'AND kind='return'
      AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 inverse WHERE(inverse.perusahaan_id,inverse.asal_id)=(t,recognized.id))
      AND position(lower(q)IN lower(asset_header.nomor||' '||coalesce(asset_version.snapshot->'pemasok'->>'nama','')))>0)
 SELECT array_agg(paged.candidate_id ORDER BY paged.sort_day DESC,paged.doc_number,paged.candidate_id)INTO ids FROM(SELECT *FROM candidates ORDER BY sort_day DESC,doc_number,candidate_id LIMIT size_no OFFSET(page_no-1)*size_no)paged;
  END IF;
 END IF;
 -- Aggregate typed direct-goods allocations once for this authorized page.
 -- The detail and payment-position reader already use this source/journal spine.
 -- This is settlement, never a second cash payment or a write.
 IF p_kind='documents'AND kind='invoice'AND coalesce(cardinality(ids),0)>0 THEN
  SELECT coalesce(jsonb_object_agg(x.tagihan_id::text,x.allocated),'{}')INTO direct_allocations
  FROM(
   SELECT a.tagihan_id,sum(a.jumlah::numeric)allocated
   FROM lajur.alokasi_bayar_pemasok71 a
   JOIN lajur.leg_uang_pemasok71 l ON(l.perusahaan_id,l.id)=(a.perusahaan_id,a.leg_id)
   JOIN lajur.referensi_dp_barang_langsung77 r ON(r.perusahaan_id,r.leg_id)=(l.perusahaan_id,l.id)
   JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(l.perusahaan_id,l.jurnal_id)
   WHERE a.perusahaan_id=t AND a.tagihan_id=ANY(ids)
    AND l.jenis='direct_goods_allocation'AND l.asal_id IS NULL
   GROUP BY a.tagihan_id
  )x;
 END IF;
 FOREACH candidate IN ARRAY coalesce(ids,'{}'::uuid[])LOOP
  IF p_kind='documents'THEN
   result:=lajur._ringkasan_penyelesaian69(t,candidate);
   IF result->>'kind'='invoice'AND result->>'origin'='direct'AND result->>'status'='active'THEN
    direct_allocated:=coalesce((direct_allocations->>candidate::text)::numeric,0);
    IF direct_allocated<0 OR direct_allocated>(result->>'remaining_minor')::numeric THEN
     RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sisa tagihan dan alokasi DP langsung tidak dapat direkonsiliasi';
    END IF;
    result:=jsonb_set(result,'{remaining_minor}',to_jsonb(((result->>'remaining_minor')::numeric-direct_allocated)::bigint::text));
   END IF;
  ELSE result:=lajur._baca_sumber_penyelesaian69(t,kind,candidate)-ARRAY['warehouse','received_on','recognized_on','items']::text[];END IF;
  rows:=rows||jsonb_build_array(result);
 END LOOP;
 RETURN jsonb_build_object('items',rows,'pagination',jsonb_build_object('page',page_no,'per_page',size_no,'total',n,'more',page_no::bigint*size_no<n));
END $body449$);
 ELSIF observed<>'c89b8f9518ea1410761eb0841b991448b192682cbc144864eefc67f075c5ba69' THEN
  RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Unreviewed AP reader predecessor';
 END IF;
 SELECT to_jsonb(p)-'prosrc' INTO STRICT after_attrs FROM pg_proc p WHERE p.oid=f;
 IF after_attrs IS DISTINCT FROM attrs
 OR(SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex') FROM pg_proc WHERE oid=f)<>'c89b8f9518ea1410761eb0841b991448b192682cbc144864eefc67f075c5ba69' THEN
  RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='AP reader ABI/ACL or body changed unexpectedly';
 END IF;
END $ap449$;
