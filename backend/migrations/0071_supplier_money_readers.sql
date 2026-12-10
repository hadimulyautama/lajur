-- Companion reader fragment for the same sealed71 migration, after the
-- canonical financial adapter. No writer, GRANT, role or history change here.
-- Existing public reader OIDs/ACLs are retained by CREATE OR REPLACE.
-- Allocation totals must be reconciled to their one canonical journal by the
-- posting adapter and synthetic integration QA before any release activation.

CREATE OR REPLACE FUNCTION lajur.posisi_utang_aset65(p_cutoff date)
RETURNS TABLE(modul text,id uuid,item integer,pemasok_id uuid,nama_pemasok text,tanggal date,jatuh_tempo date,nomor text,jumlah numeric,dibayar numeric,sisa numeric,akun_utang text)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;BEGIN
 PERFORM lajur._kontrak_aset62();SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 IF p_cutoff IS NULL OR NOT isfinite(p_cutoff)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal laporan tidak sah';END IF;
 RETURN QUERY WITH roots AS(
  SELECT 'aset'::text module,d.id root,v.pemasok_id supplier,v.snapshot->'pemasok'->>'nama' supplier_name,
   d.nomor||' · '||i.nomor number FROM lajur.dokumen_pembelian65 d
   JOIN lajur.invoice_pembelian_aset65 i ON(i.perusahaan_id,i.dokumen_id)=(d.perusahaan_id,d.id)
   JOIN LATERAL(SELECT x.* FROM lajur.versi_dokumen_pembelian65 x WHERE(x.perusahaan_id,x.dokumen_id)=(d.perusahaan_id,d.id)ORDER BY x.revisi DESC LIMIT 1)v ON true
   WHERE d.perusahaan_id=t
  UNION ALL
  SELECT 'aset_lama',h.id,h.pemasok_id,k.nama,coalesce(h.nomor_tagihan,h.referensi)
   FROM lajur.perolehan_nonstok_kandidat h JOIN lajur.kontak k ON(k.perusahaan_id,k.id)=(h.perusahaan_id,h.pemasok_id)
   WHERE h.perusahaan_id=t AND NOT EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 u WHERE(u.perusahaan_id,u.perolehan_id)=(t,h.id))
 ), events AS(
  -- Unit recognition/reversal carries the cost and AP, exactly once per unit.
  SELECT r.module,r.root,e.jurnal_id journal,CASE WHEN e.jenis='balik'THEN b.snapshot->>'kredit'ELSE e.snapshot->>'kredit'END account,'akui'::text kind
   FROM roots r JOIN lajur.identitas_unit_pembelian65 u ON u.perusahaan_id=t AND u.dokumen_id=r.root AND r.module='aset'
   JOIN lajur.event_nonstok_kandidat e ON(e.perusahaan_id,e.perolehan_id)=(t,u.perolehan_id)
   LEFT JOIN lajur.event_nonstok_kandidat b ON(b.perusahaan_id,b.id)=(t,e.asal_id)
   WHERE e.jenis='akui'OR(e.jenis='balik'AND b.jenis='akui')
  UNION ALL
  -- Parent allocation uses the original DP; it is not repeated for each unit.
  SELECT r.module,r.root,e.jurnal_id,CASE WHEN e.jenis='balik'THEN b.snapshot->>'debit'ELSE e.snapshot->>'debit'END,'alokasi'
   FROM roots r JOIN lajur.peristiwa_pembelian_aset65 e ON(e.perusahaan_id,e.dokumen_id)=(t,r.root)AND r.module='aset'
   LEFT JOIN lajur.peristiwa_pembelian_aset65 b ON(b.perusahaan_id,b.id)=(t,e.asal_id)
   WHERE e.jenis='alokasi'OR(e.jenis='balik'AND b.jenis='alokasi')
  UNION ALL
  -- Existing legacy asset invoices retain their own immutable historical events.
  SELECT r.module,r.root,e.jurnal_id,
   CASE coalesce(b.jenis,e.jenis)WHEN'akui'THEN coalesce(b.snapshot,e.snapshot)->>'kredit'ELSE coalesce(b.snapshot,e.snapshot)->>'debit'END,
   coalesce(b.jenis,e.jenis)
   FROM roots r JOIN lajur.event_nonstok_kandidat e ON(e.perusahaan_id,e.perolehan_id)=(t,r.root)AND r.module='aset_lama'
   LEFT JOIN lajur.event_nonstok_kandidat b ON(b.perusahaan_id,b.id)=(t,e.asal_id)
   WHERE e.jenis IN('akui','alokasi','bayar')OR(e.jenis='balik'AND b.jenis IN('akui','alokasi','bayar'))
  UNION ALL
  -- The same payment27 record used by stock purchases; no copied asset payment.
  SELECT r.module,r.root,p.jurnal_id,p.akun_utang,'bayar' FROM roots r JOIN lajur.pembayaran_pembelian p ON(p.perusahaan_id,p.tagihan_id)=(t,r.root)AND r.module='aset'
 ), ledger AS(
  SELECT e.module,e.root,e.account,e.kind,j.tanggal AS hari_jurnal,sum(b.kredit::numeric-b.debit::numeric)delta
   FROM events e JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(t,e.journal)
   JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id,b.akun)=(t,j.id,e.account)
   WHERE j.tanggal<=p_cutoff GROUP BY e.module,e.root,e.account,e.kind,j.id,j.tanggal

  UNION ALL
  -- Bulk journals may group one AP account across several invoices. Attribute
  -- only this invoice's immutable allocation; never repeat the whole GL line.
  SELECT r.module,r.root,p.akun_utang,'bayar',j.tanggal,
   CASE p.jenis WHEN 'bayar' THEN -p.jumlah::numeric ELSE p.jumlah::numeric END
   FROM roots r JOIN lajur._pembayaran_pembelian71()p
    ON(p.perusahaan_id,p.tagihan_id)=(t,r.root)AND r.module='aset'
   JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(t,p.jurnal_id)
   WHERE p.payload?'supplier_money71'AND j.tanggal<=p_cutoff
 ), grouped AS(
  SELECT l.module,l.root,l.account,min(l.hari_jurnal)FILTER(WHERE l.kind='akui')first_day,
   coalesce(sum(l.delta)FILTER(WHERE l.kind='akui'),0)gross,sum(l.delta)remaining FROM ledger l GROUP BY l.module,l.root,l.account
 )
 SELECT r.module,r.root,row_number()OVER(PARTITION BY r.module,r.root ORDER BY g.account)::integer,r.supplier,r.supplier_name,g.first_day,NULL::date,r.number,
  g.gross,g.gross-g.remaining,g.remaining,g.account FROM grouped g JOIN roots r ON(r.module,r.root)=(g.module,g.root);
END $$;

CREATE OR REPLACE FUNCTION lajur._ringkasan_penyelesaian69(t uuid,doc uuid,cutoff date DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE s jsonb;allocated record;remaining numeric;bulk_paid numeric;BEGIN
 s:=lajur._ringkasan_penyelesaian_inti69_70(t,doc,cutoff);
 IF s->>'origin'='receipt'AND s->>'kind'='invoice'AND s->>'status'='active'THEN
  SELECT *INTO STRICT allocated FROM lajur._alokasi_tagihan70(t,doc,cutoff);
  remaining:=(s->>'remaining_minor')::numeric-allocated.jumlah;
  IF remaining<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sisa tagihan tidak dapat direkonsiliasi';END IF;
  s:=jsonb_set(s,'{remaining_minor}',to_jsonb(remaining::bigint::text));
 END IF;
 IF s->>'kind'='invoice'AND s->>'status'='active'THEN
  SELECT coalesce(sum(CASE p.jenis WHEN 'bayar' THEN p.jumlah::numeric ELSE -p.jumlah::numeric END),0)
   INTO bulk_paid FROM lajur._pembayaran_pembelian71()p JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(t,p.jurnal_id)
   WHERE(p.perusahaan_id,p.tagihan_id)=(t,doc)AND p.payload?'supplier_money71'AND(cutoff IS NULL OR j.tanggal<=cutoff);
  remaining:=(s->>'remaining_minor')::numeric-bulk_paid;
  IF remaining<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sisa tagihan dan pembayaran gabungan tidak dapat direkonsiliasi';END IF;
  s:=jsonb_set(s,'{remaining_minor}',to_jsonb(remaining::bigint::text));
 END IF;
 RETURN s;
END $$;

CREATE OR REPLACE FUNCTION lajur.baca_penyelesaian_pembelian69(p_kind text,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;field text;kind text;account_kind text;day date;doc uuid;page_no integer;size_no integer;q text;selected text;
 v lajur.versi_penyelesaian69%ROWTYPE;h lajur.dokumen_penyelesaian69%ROWTYPE;
 ids uuid[];candidate uuid;rows jsonb:='[]';n bigint;summary jsonb;source jsonb;history jsonb;actions jsonb;probe jsonb;ignored jsonb;
 allowed boolean;reason text;action text;result jsonb;choice jsonb;selected_extra jsonb;total numeric;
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
 OR(account_kind IS NOT NULL AND account_kind NOT IN('payable_account','vendor_credit_account','cash_account'))
 OR(p_kind<>'choices'AND selected IS NOT NULL)
 OR(p_kind NOT IN('sources','choices','documents')AND q<>'')
 OR(p_kind IN('source','document','request')AND(page_no<>1 OR size_no<>20))
 OR(p_kind IN('payable_position','credit_position','payment_position71'))IS DISTINCT FROM(p->'as_of'<>'null'::jsonb)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom filter tidak sesuai operasi';END IF;
 IF p_kind='payment_position71'THEN
  day:=lajur._tanggal_penerimaan68(p->>'as_of');
  SELECT coalesce(jsonb_agg(jsonb_build_object('document_id',z.tagihan_id,'paid_minor',z.paid::bigint::text,'history_count',z.history_count,'original_count',z.original_count)ORDER BY z.tagihan_id),'[]')INTO rows
   FROM(SELECT pmt.tagihan_id,sum(CASE pmt.jenis WHEN 'bayar'THEN pmt.jumlah::numeric ELSE-pmt.jumlah::numeric END)paid,count(*)history_count,count(*)FILTER(WHERE pmt.jenis='bayar')original_count
    FROM lajur._pembayaran_pembelian71()pmt JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(pmt.perusahaan_id,pmt.jurnal_id)
    WHERE pmt.perusahaan_id=t AND(doc IS NULL OR pmt.tagihan_id=doc)AND j.tanggal<=day GROUP BY pmt.tagihan_id)z;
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
  SELECT coalesce(jsonb_agg(jsonb_build_object('id',pmt.id,'source_id',pmt.asal_id,'kind',CASE pmt.jenis WHEN'bayar'THEN'payment'ELSE'reversal'END,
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
    WHEN NOT(SELECT count(*)=1 AND bool_and(per.terbuka)FROM lajur.periode per WHERE per.perusahaan_id=t AND pmt.tanggal BETWEEN per.awal AND per.akhir)THEN'Periode pembayaran asal tertutup.'END)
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


-- Order totals and Advance70 preview use this same actual refund-aware balance.
CREATE OR REPLACE FUNCTION lajur._saldo_barang_uang70(t uuid,po uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE history jsonb;refund_history jsonb;refunded numeric;adv numeric;allocated numeric;gross numeric:=0;paid numeric:=0;open numeric:=0;
 n integer:=0;payment_count bigint:=0;payment_history jsonb:='[]';item record;facts jsonb;
BEGIN
 IF lajur._tujuan_dokumen_pengadaan67(t,po)<>'stok'THEN RAISE NO_DATA_FOUND;END IF;
 SELECT coalesce(jsonb_agg(to_jsonb(e)ORDER BY e.id),'[]')INTO history
 FROM lajur.peristiwa_pembelian_aset65 e WHERE(e.perusahaan_id,e.dokumen_id)=(t,po);
 SELECT coalesce(sum(e.jumlah::numeric)FILTER(WHERE e.jenis='dp'),0),coalesce(sum(e.jumlah::numeric)FILTER(WHERE e.jenis='alokasi'),0)
 INTO adv,allocated FROM lajur.peristiwa_pembelian_aset65 e WHERE(e.perusahaan_id,e.dokumen_id)=(t,po)AND NOT EXISTS(
  SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(e.perusahaan_id,e.id));
 FOR item IN SELECT h.id FROM lajur.dokumen_penyelesaian69 h
  JOIN lajur.penerimaan_barang68 r ON(r.perusahaan_id,r.id)=(h.perusahaan_id,h.penerimaan_id)
  JOIN LATERAL(SELECT z.status FROM lajur.versi_penyelesaian69 z WHERE(z.perusahaan_id,z.dokumen_id)=(h.perusahaan_id,h.id)ORDER BY z.revisi DESC LIMIT 1)v ON v.status='aktif'
  WHERE(h.perusahaan_id,h.jenis,r.pesanan_id)=(t,'invoice',po)ORDER BY h.id LOOP
  facts:=lajur._sumber_invoice_uang70(t,item.id);n:=n+1;
  SELECT payment_count+count(*) INTO payment_count FROM lajur._pembayaran_pembelian71() WHERE(perusahaan_id,tagihan_id)=(t,item.id);
  payment_history:=payment_history||jsonb_build_array(jsonb_build_array(item.id,facts->>'payment_history'));
  gross:=gross+(facts->>'gross_minor')::numeric;paid:=paid+(facts->>'paid_minor')::numeric;open:=open+(facts->>'remaining_minor')::numeric;
 END LOOP;
 SELECT coalesce(sum(CASE WHEN e.asal_id IS NULL THEN e.jumlah::numeric ELSE-e.jumlah::numeric END),0),
  coalesce(jsonb_agg(to_jsonb(e)ORDER BY e.id),'[]')INTO refunded,refund_history
  FROM lajur.leg_uang_pemasok71 e WHERE(e.perusahaan_id,e.jenis,e.dp_scope,e.dp_owner)=(t,'advance_refund','goods_order',po);
 history:=history||refund_history;
 IF refunded<0 OR adv-allocated-refunded<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo DP pesanan tidak dapat direkonsiliasi';END IF;
 RETURN jsonb_build_object('dp',adv-allocated-refunded,'refund_dp',refunded,'gross',gross,'aset',0,'utang',open,'kas_keluar',adv+paid-refunded,'akui_aktif',n,
  'bayar',paid,'alokasi',allocated,'net_due',gross-allocated,'pemakaian_aktif',jsonb_array_length(history),
  'histori',encode(sha256(convert_to(history::text,'UTF8')),'hex'),'histori_bayar',payment_count,
  'histori_pembayaran',encode(sha256(convert_to(payment_history::text,'UTF8')),'hex'),'lingkup_pengadaan','dokumen_barang');
END $$;
