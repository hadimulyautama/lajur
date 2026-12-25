-- PRIVATE / UNREGISTERED77. Read-only valuation prerequisite, NOT recognition.
-- Exact source65 allocation rule: approved commercial line price, six-decimal
-- unit quantities, integer-minor rounding, last unit receives the exact residual.
-- No invoice is invented, no account is seeded, no journal/asset/nonce is written.
-- Caller remains a private canonical port. PUBLIC/human/System have no EXECUTE.
-- GRNI/account arguments are validated proposed bindings, not company approval;
-- a future atomic writer must bind authorized configuration under its own locks.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._basis_serah_terima_aset77(
 p_doc uuid,p_receipt uuid,p_doc_revision integer,p_receipt_revision integer,
 p_day date,p_scope text,p_grni text,p_asset_accounts jsonb,p_default_revision integer)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $basis77$
DECLARE t uuid;a uuid;d lajur.dokumen_pembelian65%ROWTYPE;
 v lajur.versi_dokumen_pembelian65%ROWTYPE;r lajur.penerimaan_pembelian65%ROWTYPE;
 i lajur.item_dokumen_pembelian65%ROWTYPE;u lajur.unit_penerimaan_pembelian65%ROWTYPE;
 account_row jsonb;asset_account text;profile jsonb;periods jsonb;
 rows jsonb:='[]';line_total bigint;line_used bigint;part bigint;total bigint:=0;
 received numeric;last_unit uuid;unit_count integer;source_count integer:=0;asset uuid;
BEGIN
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_doc IS NULL OR p_receipt IS NULL OR p_doc_revision IS NULL OR p_doc_revision<1
 OR p_receipt_revision IS NULL OR p_receipt_revision<1 OR p_day IS NULL OR NOT isfinite(p_day)
 OR p_day>CURRENT_DATE OR p_day>(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date
 OR p_default_revision IS NULL OR p_default_revision<1
 OR p_scope IS DISTINCT FROM'tanpa_ppn_biaya_bunga'
 OR jsonb_typeof(p_asset_accounts)IS DISTINCT FROM'array'OR jsonb_array_length(p_asset_accounts)NOT BETWEEN 1 AND 40
 OR octet_length(p_asset_accounts::text)>32768 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi serah terima, tanggal, lingkup penilaian dan pemetaan akun harus eksplisit';END IF;
 SELECT *INTO STRICT d FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_doc);
 SELECT *INTO STRICT v FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)ORDER BY revisi DESC LIMIT 1;
 SELECT *INTO STRICT r FROM lajur.penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)ORDER BY revisi DESC LIMIT 1;
 IF d.jenis NOT IN('pesanan','pembelian')OR lajur._tujuan_dokumen_pengadaan67(t,p_doc)IS DISTINCT FROM'aset'
 OR(v.revisi,v.status)IS DISTINCT FROM(p_doc_revision,'disetujui'::text)
 OR(r.id,r.revisi,r.status,r.versi_dokumen,r.revisi_dokumen)
 IS DISTINCT FROM(p_receipt,p_receipt_revision,'diterima'::text,v.id,v.revisi)
 OR r.tanggal_penguasaan IS NULL OR p_day<r.tanggal_penguasaan OR p_day<v.tanggal THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penilaian harus memakai serah terima aset dan versi Pembelian aktif yang sama';END IF;
 IF EXISTS(SELECT FROM lajur.invoice_pembelian_aset65 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,p_doc))
 OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 z WHERE(z.perusahaan_id,z.dokumen_id,z.jenis)=(t,p_doc,'akui'))
 OR EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,p_doc))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber sudah memiliki invoice atau riwayat pengakuan; gunakan adopsi atau koreksi berjejak';END IF;
 PERFORM 1 FROM lajur.kontak k WHERE(k.perusahaan_id,k.id)=(t,v.pemasok_id)AND k.aktif AND'pemasok'=ANY(k.tipe);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok sumber tidak aktif';END IF;
 profile:=lajur.akun_pembelian_default77();
 IF(profile->>'revision')::integer<>p_default_revision THEN
  RAISE EXCEPTION USING ERRCODE='40001',MESSAGE='Default akun berubah sejak pratinjau';END IF;
 IF NOT lajur.akun_biaya_terutang_sesuai(t,p_grni,'utang')OR p_grni IS NULL
 OR p_grni=ANY(ARRAY[profile->>'advance_account',profile->>'payable_account'])THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun kewajiban belum ditagih harus sah dan terpisah dari DP serta utang faktur';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',p.id,'awal',p.awal,'akhir',p.akhir,'terbuka',p.terbuka)ORDER BY p.id)
 INTO periods FROM lajur.periode p WHERE p.perusahaan_id=t AND p_day BETWEEN p.awal AND p.akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal penilaian harus dalam tepat satu periode terbuka';END IF;
 IF EXISTS(SELECT FROM jsonb_array_elements(p_asset_accounts)x WHERE jsonb_typeof(x)<>'object'
  OR NOT(x?&ARRAY['line_id','asset_account'])OR x-ARRAY['line_id','asset_account']::text[]<>'{}'::jsonb
  OR jsonb_typeof(x->'line_id')<>'string'OR jsonb_typeof(x->'asset_account')<>'string')
 OR EXISTS(SELECT FROM jsonb_array_elements(p_asset_accounts)x GROUP BY x->>'line_id'HAVING count(*)>1)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pemetaan aset harus satu akun per identitas baris kanonis';END IF;
 FOR i IN SELECT *FROM lajur.item_dokumen_pembelian65 z
 WHERE(z.perusahaan_id,z.dokumen_id,z.revisi)=(t,p_doc,v.revisi)ORDER BY z.urutan LOOP
  source_count:=source_count+1;
  SELECT x INTO account_row FROM jsonb_array_elements(p_asset_accounts)x WHERE(x->>'line_id')::uuid=i.id;
  IF account_row IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pemetaan akun tidak mencakup setiap baris sumber';END IF;
  asset_account:=account_row->>'asset_account';
  IF NOT lajur._akun_aset_nonkas62(t,asset_account)OR asset_account IS NULL
  OR asset_account=ANY(ARRAY[p_grni,profile->>'advance_account',profile->>'payable_account'])THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun aset pada sumber tidak sah atau bertumpang tindih';END IF;
  SELECT sum(z.jumlah),count(*)INTO received,unit_count FROM lajur.unit_penerimaan_pembelian65 z
   WHERE(z.perusahaan_id,z.dokumen_id,z.revisi,z.item_id)=(t,p_doc,r.revisi,i.id);
  IF received IS DISTINCT FROM i.jumlah OR unit_count NOT BETWEEN 1 AND 200 THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kuantitas unit serah terima berbeda dari baris Pembelian';END IF;
  line_total:=round(i.jumlah*i.harga*100);line_used:=0;
  IF line_total IS DISTINCT FROM i.jumlah_minor::bigint OR line_total<=0 THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Basis komersial sumber tidak positif atau tidak dapat direkonsiliasi';END IF;
  SELECT z.id INTO STRICT last_unit FROM lajur.unit_penerimaan_pembelian65 z
   WHERE(z.perusahaan_id,z.dokumen_id,z.revisi,z.item_id)=(t,p_doc,r.revisi,i.id)ORDER BY z.urutan DESC LIMIT 1;
  FOR u IN SELECT *FROM lajur.unit_penerimaan_pembelian65 z
   WHERE(z.perusahaan_id,z.dokumen_id,z.revisi,z.item_id)=(t,p_doc,r.revisi,i.id)ORDER BY z.urutan LOOP
   part:=CASE WHEN u.id=last_unit THEN line_total-line_used ELSE round(u.jumlah*i.harga*100)END;
   IF part<=0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Basis unit harus positif; nilai nol tidak dinaikkan otomatis';END IF;
   line_used:=line_used+part;
   asset:=md5('lajur/pembelian65/asset/'||t::text||'/'||p_doc::text||'/'||u.id::text)::uuid;
   IF EXISTS(SELECT FROM lajur.aset_register z WHERE(z.perusahaan_id,z.id)=(t,asset))THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas aset sumber sudah ada; dilarang membuat kapitalisasi kedua';END IF;
   rows:=rows||jsonb_build_array(jsonb_build_object('unit_id',u.id,'line_id',i.id,'asset_id',asset,
    'quantity',trim_scale(u.jumlah)::text,'basis_minor',part,'asset_account',asset_account,
    'document_version_id',v.id,'receipt_id',r.id,'receipt_revision',r.revisi));
  END LOOP;
  IF line_used<>line_total THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Basis seluruh unit tidak sama dengan nilai baris';END IF;
  total:=total+line_total;
  IF total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Basis serah terima melampaui batas jurnal';END IF;
 END LOOP;
 IF source_count<>jsonb_array_length(p_asset_accounts)OR jsonb_array_length(rows)NOT BETWEEN 1 AND 200 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pemetaan dan jumlah unit harus tepat mengikuti sumber';END IF;
 RETURN jsonb_build_object('kind','asset_unbilled_basis77','company_id',t,'actor_id',a,
  'document_id',p_doc,'document_version_id',v.id,'document_revision',v.revisi,
  'receipt_id',r.id,'receipt_revision',r.revisi,'supplier_id',v.pemasok_id,'date',p_day,
  'currency','IDR','basis_source','approved_purchase_estimate','tax_scope',p_scope,
  'basis_minor',total,'units',rows,'unbilled_account',p_grni,'default_revision',p_default_revision,
  'periods',periods,'invoice_present',false,'posted',false,'activates_depreciation',false,
  'requires_authorized_account_binding',true,'requires_atomic_canonical_writer',true,
  'policy',lajur.baca_kebijakan_pembelian77());
END $basis77$;
REVOKE ALL ON FUNCTION lajur._basis_serah_terima_aset77(uuid,uuid,integer,integer,date,text,text,jsonb,integer)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
