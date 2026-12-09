-- Part of the same sealed69 migration, after the canonical writer fragment.
-- Read-only, no public table privileges and no alternate accounting writer.
CREATE FUNCTION lajur._baca_sumber_penyelesaian69(t uuid,target text,doc uuid,exclude_doc uuid DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE source_kind text;version_id uuid;revision integer;number text;src jsonb;pinned jsonb;v lajur.versi_penyelesaian69%ROWTYPE;
 receipt lajur.versi_penerimaan_barang68%ROWTYPE;rows jsonb:='[]';r jsonb;used_q numeric;used_v numeric;
 available numeric:=0;can_create boolean:=false;total numeric;remaining numeric;result jsonb;
BEGIN
 source_kind:=CASE target WHEN'invoice'THEN'receipt'WHEN'return'THEN'invoice'WHEN'refund'THEN'return'END;
 IF source_kind IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis sumber tidak sesuai';END IF;
 IF exclude_doc IS NOT NULL THEN
  SELECT z.*INTO STRICT v FROM lajur.versi_penyelesaian69 z
   WHERE(z.perusahaan_id,z.dokumen_id)=(t,exclude_doc)ORDER BY z.revisi DESC LIMIT 1;
  IF v.payload->>'kind'<>target OR(v.payload->'source'->>'document_id')::uuid<>doc THEN RAISE NO_DATA_FOUND;END IF;
  src:=v.snapshot->'source';pinned:=v.payload->'source';version_id:=(pinned->>'version_id')::uuid;revision:=(pinned->>'revision')::integer;
 ELSIF target='invoice'THEN
  SELECT z.*INTO STRICT receipt FROM lajur.versi_penerimaan_barang68 z
   WHERE(z.perusahaan_id,z.dokumen_id)=(t,doc)ORDER BY z.revisi DESC LIMIT 1;
  version_id:=receipt.id;revision:=receipt.revisi;
 ELSE
  SELECT z.*INTO STRICT v FROM lajur.versi_penyelesaian69 z
   WHERE(z.perusahaan_id,z.dokumen_id)=(t,doc)ORDER BY z.revisi DESC LIMIT 1;
  version_id:=v.id;revision:=v.revisi;
 END IF;
 IF exclude_doc IS NULL THEN
  src:=lajur._sumber_penyelesaian69(t,jsonb_build_object('kind',target,
   'source',jsonb_build_object('kind',source_kind,'document_id',doc,'version_id',version_id,'revision',revision)));
 END IF;
 SELECT z.*INTO STRICT receipt FROM lajur.versi_penerimaan_barang68 z WHERE(z.perusahaan_id,z.id)=(t,(src->>'receipt_version')::uuid);
 IF target='invoice'THEN SELECT h.nomor INTO STRICT number FROM lajur.penerimaan_barang68 h WHERE(h.perusahaan_id,h.id)=(t,doc);
 ELSE SELECT h.nomor INTO STRICT number FROM lajur.dokumen_penyelesaian69 h WHERE(h.perusahaan_id,h.id)=(t,doc);END IF;
 IF target='refund'THEN
  WITH latest AS(SELECT DISTINCT ON(z.dokumen_id)z.*FROM lajur.versi_penyelesaian69 z WHERE z.perusahaan_id=t ORDER BY z.dokumen_id,z.revisi DESC)
  SELECT coalesce(sum(z.total_minor),0)INTO used_v FROM latest z JOIN lajur.dokumen_penyelesaian69 h ON(h.perusahaan_id,h.id)=(z.perusahaan_id,z.dokumen_id)
  WHERE(h.sumber_id,h.sumber_versi,h.jenis)=(doc,version_id,'refund')AND h.id IS DISTINCT FROM exclude_doc AND z.status='aktif';
  available:=(src->>'source_total_minor')::bigint-used_v;can_create:=available>0;
 ELSE
  FOR r IN SELECT x.value FROM jsonb_array_elements(src->'items')x LOOP
   WITH latest AS(SELECT DISTINCT ON(z.dokumen_id)z.*FROM lajur.versi_penyelesaian69 z WHERE z.perusahaan_id=t ORDER BY z.dokumen_id,z.revisi DESC)
   SELECT coalesce(sum(i.jumlah),0),coalesce(sum(i.nilai_minor),0)INTO used_q,used_v
   FROM latest z JOIN lajur.dokumen_penyelesaian69 h ON(h.perusahaan_id,h.id)=(z.perusahaan_id,z.dokumen_id)
   JOIN lajur.item_penyelesaian69 i ON(i.perusahaan_id,i.dokumen_id,i.revisi)=(z.perusahaan_id,z.dokumen_id,z.revisi)
   WHERE(h.sumber_id,h.sumber_versi,h.jenis)=(doc,version_id,target)AND h.id IS DISTINCT FROM exclude_doc
    AND z.status='aktif'AND i.baris_pesanan=(r->>'order_item_id')::uuid;
   remaining:=(r->>'quantity')::numeric-used_q;available:=available+(r->>'value_minor')::bigint-used_v;
   IF remaining<0 OR (r->>'value_minor')::bigint-used_v<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi sumber perlu direkonsiliasi';END IF;
   can_create:=can_create OR remaining>0;
   rows:=rows||jsonb_build_array(jsonb_build_object('order_item_id',r->>'order_item_id','label',r->>'label','unit',r->>'source_unit',
    'base_unit',r->>'base_unit','quantity',r->>'quantity','remaining',trim_scale(remaining)::text,'value_minor',r->>'value_minor'));
  END LOOP;
 END IF;
 result:=jsonb_build_object('kind',source_kind,'document_id',doc,'version_id',version_id,'revision',revision,'number',number,
  'supplier',jsonb_build_object('value',src->'supplier'->>'id','label',src->'supplier'->>'nama'),
  'warehouse',jsonb_build_object('value',receipt.gudang_id,'label',concat_ws(' · ',receipt.snapshot->'warehouse'->>'kode',receipt.snapshot->'warehouse'->>'nama')),
  'received_on',receipt.tanggal_fisik,'recognized_on',receipt.tanggal_kendali,'source_on',src->>'source_date',
  'available_minor',available::bigint::text,'items',rows,'can_create',can_create,
  'hold_reason',CASE WHEN NOT can_create THEN'Sumber sudah seluruhnya dialokasikan.'END);
 RETURN result;
END $$;
REVOKE ALL ON FUNCTION lajur._baca_sumber_penyelesaian69(uuid,text,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._ringkasan_penyelesaian69(t uuid,doc uuid,cutoff date DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE h lajur.dokumen_penyelesaian69%ROWTYPE;v lajur.versi_penyelesaian69%ROWTYPE;used numeric:=0;
 legacy lajur.pembelian_barang_stok%ROWTYPE;state text;
BEGIN
 SELECT *INTO h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,doc);
 IF NOT FOUND THEN
  SELECT z.*INTO STRICT legacy FROM lajur.pembelian_barang_stok z WHERE(z.perusahaan_id,z.id,z.jenis)=(t,doc,'masuk');
  state:=CASE WHEN EXISTS(SELECT FROM lajur.koreksi_pembelian_barang_stok k WHERE(k.perusahaan_id,k.asal_id)=(t,doc))THEN'replaced'
   WHEN EXISTS(SELECT FROM lajur.pembelian_barang_stok z WHERE(z.perusahaan_id,z.asal_id)=(t,doc))THEN'deleted'ELSE'active'END;
  SELECT coalesce(sum(CASE z.jenis WHEN'bayar'THEN z.jumlah::numeric ELSE-z.jumlah::numeric END),0)INTO used
   FROM lajur.pembayaran_pembelian z WHERE(z.perusahaan_id,z.tagihan_id)=(t,doc)AND(cutoff IS NULL OR z.tanggal<=cutoff);
  RETURN jsonb_build_object('document_id',doc,'event_id',doc,'revision',legacy.versi,'number',legacy.nomor,'kind','invoice','status',state,
   'date',legacy.tanggal_faktur,'supplier',jsonb_build_object('value',legacy.pemasok_id,'label',legacy.snapshot->'pemasok'->>'nama'),
   'source_number',legacy.nomor_faktur,'total_minor',legacy.total::text,'remaining_minor',CASE WHEN state='active'THEN(legacy.total-used)::bigint::text ELSE'0'END,
   'origin','direct','detail_path','/pembelian/tagihan/'||doc::text);
 END IF;
 SELECT *INTO STRICT v FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
 IF h.jenis='invoice'THEN
  SELECT coalesce(sum(CASE p.jenis WHEN'bayar'THEN p.jumlah::numeric ELSE-p.jumlah::numeric END),0)INTO used
  FROM lajur.pembayaran_pembelian p WHERE(p.perusahaan_id,p.tagihan_id)=(t,doc)AND(cutoff IS NULL OR p.tanggal<=cutoff);
 ELSIF h.jenis='return'THEN
  WITH latest AS(SELECT DISTINCT ON(z.dokumen_id)z.*FROM lajur.versi_penyelesaian69 z WHERE z.perusahaan_id=t ORDER BY z.dokumen_id,z.revisi DESC)
  SELECT coalesce(sum(z.total_minor),0)INTO used FROM latest z JOIN lajur.dokumen_penyelesaian69 d ON(d.perusahaan_id,d.id)=(z.perusahaan_id,z.dokumen_id)
  WHERE(d.sumber_id,d.sumber_versi,d.jenis)=(doc,v.id,'refund')AND z.status='aktif'AND(cutoff IS NULL OR z.tanggal<=cutoff);
 END IF;
 RETURN jsonb_build_object('document_id',doc,'event_id',v.id,'revision',v.revisi,'number',h.nomor,'kind',h.jenis,
  'status',CASE v.status WHEN'aktif'THEN'active'ELSE'deleted'END,'date',v.tanggal,
  'supplier',jsonb_build_object('value',h.pemasok_id,'label',v.snapshot->'source'->'supplier'->>'nama'),
  'source_number',coalesce(v.snapshot->'source'->>'source_number',v.snapshot->'source'->>'receipt_number'),
  'total_minor',v.total_minor::text,'remaining_minor',CASE WHEN v.status='dihapus'THEN'0'ELSE(v.total_minor-used)::bigint::text END,
  'origin','receipt','detail_path','/pembelian/penyelesaian/dokumen/'||doc::text);
END $$;
REVOKE ALL ON FUNCTION lajur._ringkasan_penyelesaian69(uuid,uuid,date)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._riwayat_penyelesaian69(t uuid,doc uuid,p_page integer,p_size integer)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE rows jsonb;n bigint;
BEGIN
 PERFORM lajur._ringkasan_penyelesaian69(t,doc);
 SELECT count(*)INTO n FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id)=(t,doc);
 SELECT coalesce(jsonb_agg(jsonb_build_object('event_id',v.id,'revision',v.revisi,'action',v.aksi,'actor_id',v.pengguna_id,'actor_label',u.email,
  'recorded_at',to_char(v.waktu AT TIME ZONE'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),'reason',v.alasan,
  'journal_ids',(SELECT coalesce(jsonb_agg(l.jurnal_id ORDER BY l.jenis)FILTER(WHERE l.jurnal_id IS NOT NULL),'[]')FROM lajur.leg_penyelesaian69 l WHERE(l.perusahaan_id,l.versi_id)=(t,v.id)),
  'stock_document_ids',(SELECT coalesce(jsonb_agg(l.id ORDER BY l.ordinal_stok)FILTER(WHERE l.ordinal_stok IS NOT NULL),'[]')FROM lajur.leg_penyelesaian69 l WHERE(l.perusahaan_id,l.versi_id)=(t,v.id)))ORDER BY v.revisi DESC),'[]')INTO rows
 FROM(SELECT *FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT p_size OFFSET(p_page-1)*p_size)v
 JOIN lajur.pengguna u ON u.id=v.pengguna_id;
 RETURN jsonb_build_object('items',rows,'pagination',jsonb_build_object('page',p_page,'per_page',p_size,'total',n,'more',p_page::bigint*p_size<n));
END $$;
REVOKE ALL ON FUNCTION lajur._riwayat_penyelesaian69(uuid,uuid,integer,integer)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.baca_penyelesaian_pembelian69(p_kind text,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;field text;kind text;account_kind text;day date;doc uuid;page_no integer;size_no integer;q text;selected text;
 v lajur.versi_penyelesaian69%ROWTYPE;h lajur.dokumen_penyelesaian69%ROWTYPE;
 ids uuid[];candidate uuid;rows jsonb:='[]';n bigint;summary jsonb;source jsonb;history jsonb;actions jsonb;probe jsonb;ignored jsonb;
 allowed boolean;reason text;action text;result jsonb;choice jsonb;selected_extra jsonb;total numeric;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_kind IS NULL OR p_kind NOT IN('sources','source','choices','documents','document','history','payments','request','payable_position','credit_position')
 OR jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['company_id','id','document_kind','account_kind','selected','q','page','per_page','as_of'])
 OR p-ARRAY['company_id','id','document_kind','account_kind','selected','q','page','per_page','as_of']::text[]<>'{}'::jsonb
 OR jsonb_typeof(p->'company_id')IS DISTINCT FROM'string'OR jsonb_typeof(p->'q')IS DISTINCT FROM'string'
 OR jsonb_typeof(p->'page')IS DISTINCT FROM'number'OR p->>'page'!~'^[1-9][0-9]{0,4}$'
 OR jsonb_typeof(p->'per_page')IS DISTINCT FROM'number'OR p->>'per_page'NOT IN('10','20','50','100')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter Pembelian tidak sesuai';END IF;
 IF lajur._id_penerimaan68(p->>'company_id')<>t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan tidak sesuai sesi';END IF;
 FOREACH field IN ARRAY ARRAY['id','document_kind','account_kind','selected','as_of']LOOP
  IF p->field IS DISTINCT FROM'null'::jsonb AND jsonb_typeof(p->field)IS DISTINCT FROM'string'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe filter Pembelian tidak sesuai';END IF;
 END LOOP;
 page_no:=(p->>'page')::integer;size_no:=(p->>'per_page')::integer;q:=lajur._teks_penerimaan68(p->>'q',160);
 IF page_no>10000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Halaman melebihi batas';END IF;
 doc:=CASE WHEN p->'id'<>'null'::jsonb THEN lajur._id_penerimaan68(p->>'id')END;
 kind:=p->>'document_kind';account_kind:=p->>'account_kind';selected:=p->>'selected';
 IF(p_kind IN('source','document','history','payments','request'))IS DISTINCT FROM(doc IS NOT NULL)
 OR(p_kind IN('sources','source','documents'))IS DISTINCT FROM(kind IS NOT NULL)
 OR(kind IS NOT NULL AND kind NOT IN('invoice','return','refund'))
 OR(p_kind='choices')IS DISTINCT FROM(account_kind IS NOT NULL)
 OR(account_kind IS NOT NULL AND account_kind NOT IN('payable_account','vendor_credit_account','cash_account'))
 OR(p_kind<>'choices'AND selected IS NOT NULL)
 OR(p_kind NOT IN('sources','choices','documents')AND q<>'')
 OR(p_kind IN('source','document','request')AND(page_no<>1 OR size_no<>20))
 OR(p_kind IN('payable_position','credit_position'))IS DISTINCT FROM(p->'as_of'<>'null'::jsonb)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom filter tidak sesuai operasi';END IF;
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
 IF p_kind='payments'THEN
  SELECT *INTO STRICT h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id,jenis)=(t,doc,'invoice');
  SELECT *INTO STRICT v FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
  SELECT count(*)INTO n FROM lajur.pembayaran_pembelian pmt WHERE(pmt.perusahaan_id,pmt.tagihan_id)=(t,doc);
  SELECT coalesce(jsonb_agg(jsonb_build_object('id',pmt.id,'source_id',pmt.asal_id,'kind',CASE pmt.jenis WHEN'bayar'THEN'payment'ELSE'reversal'END,
   'date',pmt.tanggal,'amount_minor',pmt.jumlah::text,'cash',jsonb_build_object('value',pmt.akun_kas,'label',pmt.snapshot->'akun_kas'->>'nama'),
   'journal_id',pmt.jurnal_id,'reference',pmt.referensi,'actor_label',u.email,
   'can_delete',pmt.jenis='bayar'AND v.status='aktif'AND NOT EXISTS(SELECT FROM lajur.pembayaran_pembelian inv WHERE(inv.perusahaan_id,inv.asal_id)=(t,pmt.id))
    AND(SELECT count(*)=1 AND bool_and(per.terbuka)FROM lajur.periode per WHERE per.perusahaan_id=t AND pmt.tanggal BETWEEN per.awal AND per.akhir),
   'hold_reason',CASE WHEN pmt.jenis<>'bayar'THEN'Ini jurnal pembalik, bukan pembayaran baru.'
    WHEN v.status<>'aktif'THEN'Tagihan sudah tidak aktif.'
    WHEN EXISTS(SELECT FROM lajur.pembayaran_pembelian inv WHERE(inv.perusahaan_id,inv.asal_id)=(t,pmt.id))THEN'Pembayaran sudah dihapus berjejak.'
    WHEN NOT(SELECT count(*)=1 AND bool_and(per.terbuka)FROM lajur.periode per WHERE per.perusahaan_id=t AND pmt.tanggal BETWEEN per.awal AND per.akhir)THEN'Periode pembayaran asal tertutup.'END)
   ORDER BY pmt.tanggal DESC,pmt.waktu DESC,pmt.id),'[]')INTO rows
  FROM(SELECT *FROM lajur.pembayaran_pembelian pp WHERE(pp.perusahaan_id,pp.tagihan_id)=(t,doc)
   ORDER BY pp.tanggal DESC,pp.waktu DESC,pp.id LIMIT size_no OFFSET(page_no-1)*size_no)pmt JOIN lajur.pengguna u ON u.id=pmt.pengguna_id;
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
     AND position(lower(q)IN lower(root_doc.nomor||' '||coalesce(z.snapshot->'source'->'supplier'->>'nama','')))>0)
 SELECT count(*)INTO n FROM candidates;
   WITH latest AS(SELECT DISTINCT ON(z.dokumen_id)z.*FROM lajur.versi_penyelesaian69 z WHERE z.perusahaan_id=t ORDER BY z.dokumen_id,z.revisi DESC),candidates AS(
    SELECT z.dokumen_id candidate_id,z.tanggal sort_day,root_doc.nomor doc_number FROM latest z
    JOIN lajur.dokumen_penyelesaian69 root_doc ON(root_doc.perusahaan_id,root_doc.id)=(z.perusahaan_id,z.dokumen_id)
    WHERE z.status='aktif'AND root_doc.jenis=CASE kind WHEN'return'THEN'invoice'ELSE'return'END
     AND position(lower(q)IN lower(root_doc.nomor||' '||coalesce(z.snapshot->'source'->'supplier'->>'nama','')))>0)
 SELECT array_agg(paged.candidate_id ORDER BY paged.sort_day DESC,paged.doc_number,paged.candidate_id)INTO ids FROM(SELECT *FROM candidates ORDER BY sort_day DESC,doc_number,candidate_id LIMIT size_no OFFSET(page_no-1)*size_no)paged;
  END IF;
 END IF;
 FOREACH candidate IN ARRAY coalesce(ids,'{}'::uuid[])LOOP
  IF p_kind='documents'THEN result:=lajur._ringkasan_penyelesaian69(t,candidate);
  ELSE result:=lajur._baca_sumber_penyelesaian69(t,kind,candidate)-ARRAY['warehouse','received_on','recognized_on','items']::text[];END IF;
  rows:=rows||jsonb_build_array(result);
 END LOOP;
 RETURN jsonb_build_object('items',rows,'pagination',jsonb_build_object('page',page_no,'per_page',size_no,'total',n,'more',page_no::bigint*size_no<n));
END $$;
REVOKE ALL ON FUNCTION lajur.baca_penyelesaian_pembelian69(text,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
