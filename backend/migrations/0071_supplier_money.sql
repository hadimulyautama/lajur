-- Candidate71: supplier advance refunds and one-journal invoice payments.
-- PRIVATE, UNINSTALLED CANDIDATE. No marker, role grant or runtime activation.
-- Integrator must pin every altered function and prove all readers before release.
SET LOCAL ROLE lajur_pilot_owner;

CREATE TABLE lajur.nomor_uang_pemasok71(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),jenis text NOT NULL CHECK(jenis IN('advance_refund','batch_payment')),
 tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),terakhir bigint NOT NULL CHECK(terakhir>0),PRIMARY KEY(perusahaan_id,jenis,tahun)
);
CREATE TABLE lajur.dokumen_uang_pemasok71(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('advance_refund','batch_payment')),pemasok_id uuid NOT NULL,
 tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),urutan bigint NOT NULL CHECK(urutan>0),nomor text NOT NULL,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,id,jenis),UNIQUE(perusahaan_id,nomor),UNIQUE(perusahaan_id,jenis,tahun,urutan),
 FOREIGN KEY(perusahaan_id,pemasok_id)REFERENCES lajur.kontak(perusahaan_id,id),CHECK(nomor~'^(RDP|PGP)-[0-9]{4}-[0-9]{6,}$')
);
CREATE TABLE lajur.versi_uang_pemasok71(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,jenis text NOT NULL,revisi integer NOT NULL CHECK(revisi BETWEEN 1 AND 1000000),
 id uuid NOT NULL,asal_id uuid,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 aksi text NOT NULL CHECK(aksi IN('create','update','delete')),status text NOT NULL CHECK(status IN('aktif','dihapus')),
 tanggal date NOT NULL CHECK(isfinite(tanggal)),jumlah bigint NOT NULL CHECK(jumlah BETWEEN 1 AND 100000000000000),
 posting_id uuid,pembalik_id uuid,payload jsonb NOT NULL,snapshot jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,dokumen_id,jenis)REFERENCES lajur.dokumen_uang_pemasok71(perusahaan_id,id,jenis),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.versi_uang_pemasok71(perusahaan_id,id),
 FOREIGN KEY(posting_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 FOREIGN KEY(pembalik_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK(posting_id IS NULL OR pembalik_id IS NULL OR posting_id<>pembalik_id),
 CHECK((aksi='create')=(revisi=1)),CHECK((revisi=1)=(asal_id IS NULL)),CHECK((aksi='delete')=(status='dihapus')),
 CHECK((aksi='create'AND posting_id IS NOT NULL AND pembalik_id IS NULL)
 OR(aksi='update'AND posting_id IS NOT NULL AND pembalik_id IS NOT NULL)
 OR(aksi='delete'AND posting_id IS NULL AND pembalik_id IS NOT NULL)),
 CHECK(jsonb_typeof(payload)='object'AND jsonb_typeof(snapshot)='object')
);
CREATE TABLE lajur.leg_uang_pemasok71(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,dokumen_id uuid NOT NULL,versi_id uuid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('advance_refund','batch_payment')),asal_id uuid,
 tanggal date NOT NULL CHECK(isfinite(tanggal)),jumlah bigint NOT NULL CHECK(jumlah BETWEEN 1 AND 100000000000000),
 akun_kas text NOT NULL,dp_scope text,dp_owner uuid,dp_event uuid,akun_dp text,
 jurnal_id uuid NOT NULL,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,jurnal_id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,asal_id),
 FOREIGN KEY(perusahaan_id,dokumen_id,jenis)REFERENCES lajur.dokumen_uang_pemasok71(perusahaan_id,id,jenis),
 FOREIGN KEY(perusahaan_id,versi_id)REFERENCES lajur.versi_uang_pemasok71(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.leg_uang_pemasok71(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_kas)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_dp)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK(id=jurnal_id),CHECK(asal_id IS NULL OR asal_id<>id),
 CHECK((jenis='advance_refund'AND dp_scope IN('goods_order','asset_purchase','legacy_acquisition')AND num_nonnulls(dp_scope,dp_owner,dp_event,akun_dp)=4 AND akun_dp<>akun_kas)
 OR(jenis='batch_payment'AND num_nonnulls(dp_scope,dp_owner,dp_event,akun_dp)=0))
);
CREATE TABLE lajur.alokasi_bayar_pemasok71(
 perusahaan_id uuid NOT NULL,leg_id uuid NOT NULL,id uuid NOT NULL,asal_id uuid,
 tagihan_id uuid NOT NULL,sumber jsonb NOT NULL,akun_utang text NOT NULL,jumlah bigint NOT NULL CHECK(jumlah BETWEEN 1 AND 100000000000000),
 PRIMARY KEY(perusahaan_id,leg_id,tagihan_id),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,asal_id),
 FOREIGN KEY(perusahaan_id,leg_id)REFERENCES lajur.leg_uang_pemasok71(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.alokasi_bayar_pemasok71(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,tagihan_id)REFERENCES lajur.tagihan_pembelian65(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_utang)REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(jsonb_typeof(sumber)='object'),CHECK(asal_id IS NULL OR asal_id<>id)
);
CREATE INDEX daftar_uang_pemasok71 ON lajur.versi_uang_pemasok71(perusahaan_id,tanggal DESC,dokumen_id,revisi DESC);
CREATE INDEX refund_sumber71 ON lajur.leg_uang_pemasok71(perusahaan_id,dp_scope,dp_owner,dp_event,tanggal,id)WHERE jenis='advance_refund';
CREATE INDEX pembayaran_tagihan71 ON lajur.alokasi_bayar_pemasok71(perusahaan_id,tagihan_id,leg_id);
DO $tables71$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['nomor_uang_pemasok71','dokumen_uang_pemasok71','versi_uang_pemasok71','leg_uang_pemasok71','alokasi_bayar_pemasok71']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
  IF n<>'nomor_uang_pemasok71'THEN
   EXECUTE format('CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  END IF;
 END LOOP;
END $tables71$;

-- Read adapter only: child IDs are not entries in payment27 and cannot be
-- reversed with its single-payment writer. Parent71 owns all allocation legs.
CREATE FUNCTION lajur._pembayaran_pembelian71()RETURNS SETOF lajur.pembayaran_pembelian
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT *FROM lajur.pembayaran_pembelian
 UNION ALL
 SELECT e.perusahaan_id,a.id,a.tagihan_id,a.asal_id,CASE WHEN e.asal_id IS NULL THEN'bayar'ELSE'balik'END,
 e.tanggal,e.akun_kas,a.akun_utang,a.jumlah,
 coalesce(v.payload->'input'->>'reference',v.snapshot->'input'->>'reference',''),e.jurnal_id,
 lajur._kunci_anak_pembelian65(e.permintaan_id,a.id,'allocation71'),e.pengguna_id,
 jsonb_build_object('supplier_money71',e.dokumen_id,'version_id',e.versi_id),
 jsonb_build_object('supplier_money71',e.dokumen_id,'version_id',e.versi_id,'source',a.sumber,'akun_kas',jsonb_build_object('kode',e.akun_kas,'nama',coalesce((SELECT x->'account'->>'label'FROM jsonb_array_elements(v.snapshot->'preview'->'cash_effects')x WHERE x->'account'->>'value'=e.akun_kas LIMIT 1),r.nama))),v.waktu
 FROM lajur.leg_uang_pemasok71 e JOIN lajur.alokasi_bayar_pemasok71 a ON(a.perusahaan_id,a.leg_id)=(e.perusahaan_id,e.id)
 JOIN lajur.versi_uang_pemasok71 v ON(v.perusahaan_id,v.id)=(e.perusahaan_id,e.versi_id)
 JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(e.perusahaan_id,e.akun_kas)
 WHERE e.jenis='batch_payment'
$$;

CREATE FUNCTION lajur._refund_dp71(t uuid,scope text,owner_id uuid,dp uuid,cutoff date DEFAULT NULL,p_kecuali uuid DEFAULT NULL)
RETURNS TABLE(jumlah bigint,histori text)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE n numeric;BEGIN
 SELECT coalesce(sum(CASE WHEN e.asal_id IS NULL THEN e.jumlah::numeric ELSE-e.jumlah::numeric END),0),
 encode(sha256(convert_to(coalesce(jsonb_agg(to_jsonb(e)ORDER BY e.tanggal,e.id),'[]')::text,'UTF8')),'hex')INTO n,histori
 FROM lajur.leg_uang_pemasok71 e WHERE(e.perusahaan_id,e.jenis,e.dp_scope,e.dp_owner,e.dp_event)=(t,'advance_refund',scope,owner_id,dp)
 AND(cutoff IS NULL OR e.tanggal<=cutoff)AND(e.id IS DISTINCT FROM p_kecuali);
 IF n<0 OR n>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Refund DP tidak dapat direkonsiliasi';END IF;
 jumlah:=n::bigint;RETURN NEXT;
END $$;

CREATE FUNCTION lajur._sumber_refund71(t uuid,p_source jsonb,p_kecuali uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE scope text:=p_source->>'scope';owner_id uuid:=(p_source->>'owner_document_id')::uuid;
 v_dp_event uuid:=(p_source->>'advance_event_id')::uuid;old_scope text;dp record;used numeric;refunded record;
 supplier uuid;number text;dp_number text;dp_document uuid;source_url text;contact lajur.kontak%ROWTYPE;history jsonb;remaining numeric;
BEGIN
 old_scope:=CASE scope WHEN'goods_order'THEN'dokumen_barang'WHEN'asset_purchase'THEN'dokumen'WHEN'legacy_acquisition'THEN'aset_legacy'END;
 IF old_scope IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis DP tidak sesuai';END IF;
 IF scope='goods_order'AND lajur._tujuan_dokumen_pengadaan67(t,owner_id)<>'stok'
 OR scope='asset_purchase'AND lajur._tujuan_dokumen_pengadaan67(t,owner_id)<>'aset'THEN RAISE NO_DATA_FOUND;END IF;
 SELECT *INTO STRICT dp FROM lajur._kejadian_pengadaan65(old_scope,t,owner_id)e WHERE e.id=v_dp_event AND e.jenis='dp';
 IF EXISTS(SELECT FROM lajur._kejadian_pengadaan65(old_scope,t,owner_id)WHERE asal_id=dp.id)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP asal sudah dibalik';END IF;
 SELECT coalesce(sum(e.jumlah::numeric)FILTER(WHERE NOT EXISTS(
  SELECT FROM lajur._kejadian_pengadaan65(old_scope,t,owner_id)b WHERE b.asal_id=e.id)),0),
 coalesce(jsonb_agg(to_jsonb(e)ORDER BY e.id),'[]')INTO used,history
 FROM lajur._kejadian_pengadaan65(old_scope,t,owner_id)e WHERE e.jenis='alokasi'AND e.dp_id=dp.id;
 SELECT *INTO STRICT refunded FROM lajur._refund_dp71(t,scope,owner_id,dp.id,NULL,p_kecuali);
 remaining:=dp.jumlah-used-refunded.jumlah;
 IF remaining<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo DP tidak dapat direkonsiliasi';END IF;
 IF scope='legacy_acquisition'THEN
  SELECT h.pemasok_id,coalesce(h.nomor_tagihan,h.referensi) INTO STRICT supplier,number FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.id)=(t,owner_id);
  IF EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,perolehan_id)=(t,owner_id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan DP pada dokumen Pembelian induk';END IF;
 ELSE
  SELECT v.pemasok_id,h.nomor INTO STRICT supplier,number FROM lajur.dokumen_pembelian65 h
  JOIN LATERAL(SELECT z.pemasok_id FROM lajur.versi_dokumen_pembelian65 z WHERE(z.perusahaan_id,z.dokumen_id)=(h.perusahaan_id,h.id)ORDER BY z.revisi DESC LIMIT 1)v ON true
  WHERE(h.perusahaan_id,h.id)=(t,owner_id);
 END IF;
 BEGIN
  SELECT h.nomor,h.id INTO STRICT dp_number,dp_document FROM lajur.versi_uang_muka70 v
  JOIN lajur.dokumen_uang_muka70 h ON(h.perusahaan_id,h.id,h.jenis,h.pesanan_id)=(v.perusahaan_id,v.dokumen_id,'advance',owner_id)
  WHERE(v.perusahaan_id,v.posting_event)=(t,v_dp_event);
 EXCEPTION WHEN NO_DATA_FOUND THEN dp_number:=NULL;dp_document:=NULL;END;
 number:=coalesce(dp_number,number);
 source_url:=CASE WHEN dp_document IS NOT NULL THEN'/pembelian/penyelesaian/dp/dokumen/'||dp_document::text
 ELSE CASE scope WHEN'goods_order'THEN'/pembelian/dokumen/'WHEN'asset_purchase'THEN'/pembelian-aset/dokumen/'ELSE'/pembelian-aset/'END||owner_id::text END;
 SELECT *INTO STRICT contact FROM lajur.kontak WHERE(perusahaan_id,id)=(t,supplier);
 IF NOT('pemasok'=ANY(contact.tipe))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber DP tidak mempunyai pemasok yang sah';END IF;
 RETURN jsonb_build_object('source',p_source,'supplier_id',supplier,'supplier_label',contact.nama,'number',number,'source_path',source_url,'date',dp.tanggal,
 'amount_minor',dp.jumlah::text,'allocated_minor',used::bigint::text,'refunded_minor',refunded.jumlah::text,'remaining_minor',remaining::bigint::text,
 'account',dp.snapshot->>'debit','event',to_jsonb(dp),'allocation_history',history,'refund_history',refunded.histori);
END $$;

CREATE FUNCTION lajur._sumber_invoice_supplier71(t uuid,p_source jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE doc uuid:=(p_source->>'document_id')::uuid;scope text:=p_source->>'scope';h record;paid record;
 source_kind text;version_id uuid;revision integer;supplier uuid;contact lajur.kontak%ROWTYPE;remaining numeric;
BEGIN
 SELECT *INTO STRICT h FROM lajur._sumber_tagihan_pembelian65(t,doc);
 SELECT jenis INTO STRICT source_kind FROM lajur.tagihan_pembelian65 WHERE(perusahaan_id,id)=(t,doc);
 IF source_kind='stok'AND scope='direct_goods'THEN
  SELECT x.id,x.versi,x.pemasok_id INTO STRICT version_id,revision,supplier FROM lajur.pembelian_barang_stok x WHERE(x.perusahaan_id,x.id)=(t,doc);
 ELSIF source_kind='penerimaan'AND scope='receipt_invoice'THEN
  SELECT v.id,v.revisi,d.pemasok_id INTO STRICT version_id,revision,supplier FROM lajur.dokumen_penyelesaian69 d
  JOIN LATERAL(SELECT z.id,z.revisi FROM lajur.versi_penyelesaian69 z WHERE(z.perusahaan_id,z.dokumen_id)=(d.perusahaan_id,d.id)ORDER BY z.revisi DESC LIMIT 1)v ON true
  WHERE(d.perusahaan_id,d.id)=(t,doc);
 ELSIF source_kind='aset'AND scope='asset_purchase'THEN
  SELECT v.id,v.revisi,v.pemasok_id INTO STRICT version_id,revision,supplier FROM lajur.versi_dokumen_pembelian65 v
  WHERE(v.perusahaan_id,v.dokumen_id)=(t,doc)ORDER BY v.revisi DESC LIMIT 1;
 ELSE RAISE NO_DATA_FOUND;END IF;
 IF(version_id,revision)IS DISTINCT FROM((p_source->>'version_id')::uuid,(p_source->>'revision')::integer)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi tagihan berubah; periksa dampak terbaru';END IF;
 SELECT *INTO STRICT contact FROM lajur.kontak WHERE(perusahaan_id,id)=(t,supplier);
 SELECT dibayar,histori,jumlah_histori INTO STRICT paid FROM lajur._saldo_pembayaran_pembelian65(t,doc,NULL);
 remaining:=h.total-h.alokasi_dp-paid.dibayar;
 IF remaining<0 OR remaining>h.total THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Utang tidak dapat direkonsiliasi';END IF;
 RETURN jsonb_build_object('source',p_source,'number',h.nomor,'date',h.tanggal,'supplier_id',supplier,'supplier_label',contact.nama,
 'account',h.akun_utang,'gross_minor',h.total::text,'allocated_minor',h.alokasi_dp::text,'paid_minor',paid.dibayar::bigint::text,
 'remaining_minor',remaining::bigint::text,'payment_history',paid.histori,'source_snapshot',h.snapshot);
END $$;

CREATE FUNCTION lajur._perintah_supplier_money71(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE k text;v jsonb;s jsonb;i jsonb;row jsonb;amount numeric;total numeric:=0;ids uuid[];docs uuid[]:=ARRAY[]::uuid[];source_ids uuid[];
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['company_id','request_id','event_id','document_id','revision','kind','action','reason','input'])
 OR p-ARRAY['company_id','request_id','event_id','document_id','revision','kind','action','reason','input','fingerprint']::text[]<>'{}'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Format perintah uang pemasok tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['company_id','request_id','event_id','document_id','kind','action','reason']LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe perintah uang pemasok tidak sesuai';END IF;
 END LOOP;
 ids:=ARRAY[lajur._id_penerimaan68(p->>'request_id'),lajur._id_penerimaan68(p->>'event_id'),lajur._id_penerimaan68(p->>'document_id')];
 PERFORM lajur._id_penerimaan68(p->>'company_id');
 IF(SELECT count(DISTINCT x)FROM unnest(ids)x)<>3 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan, versi dan dokumen harus berbeda';END IF;
 IF p->>'kind'NOT IN('advance_refund','batch_payment')OR p->>'action'NOT IN('create','update','delete')
 OR jsonb_typeof(p->'revision')IS DISTINCT FROM'number'OR p->>'revision'!~'^(0|[1-9][0-9]{0,6})$'
 OR(p->>'revision')::integer>1000000 OR(p->>'action'='create')IS DISTINCT FROM((p->>'revision')::integer=0)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis, tindakan atau revisi uang pemasok tidak sesuai';END IF;
 PERFORM lajur._teks_penerimaan68(p->>'reason',240,p->>'action'<>'create');
 IF p?'fingerprint'AND p->'fingerprint'<>'null'::jsonb AND(jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR p->>'fingerprint'!~'^[0-9a-f]{64}$')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa dampak terbaru';END IF;
 i:=p->'input';
 IF p->>'action'='delete'THEN
  IF i IS DISTINCT FROM'null'::jsonb THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Hapus memakai transaksi tersimpan';END IF;
  RETURN p;
 END IF;
 IF jsonb_typeof(i)IS DISTINCT FROM'object'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Lengkapi isian transaksi';END IF;
 IF p->>'kind'='advance_refund'THEN
  IF NOT(i?&ARRAY['source','date','amount_minor','cash_account','reference'])OR i-ARRAY['source','date','amount_minor','cash_account','reference']::text[]<>'{}'::jsonb THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom refund DP tidak sesuai';END IF;
  s:=i->'source';
  IF jsonb_typeof(s)IS DISTINCT FROM'object'OR NOT(s?&ARRAY['scope','owner_document_id','advance_event_id'])
  OR s-ARRAY['scope','owner_document_id','advance_event_id']::text[]<>'{}'::jsonb
  OR s->>'scope'NOT IN('goods_order','asset_purchase','legacy_acquisition')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber DP wajib eksplisit';END IF;
  FOREACH k IN ARRAY ARRAY['scope','owner_document_id','advance_event_id']LOOP
   IF jsonb_typeof(s->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe sumber DP tidak sesuai';END IF;
  END LOOP;
  source_ids:=ARRAY[lajur._id_penerimaan68(s->>'owner_document_id'),lajur._id_penerimaan68(s->>'advance_event_id')];
  IF source_ids[1]=source_ids[2]OR source_ids&&ids THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas sumber DP bertabrakan';END IF;
 ELSE
  IF NOT(i?&ARRAY['supplier_id','date','amount_minor','cash_account','reference','allocations'])OR i-ARRAY['supplier_id','date','amount_minor','cash_account','reference','allocations']::text[]<>'{}'::jsonb
  OR jsonb_typeof(i->'supplier_id')IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom pembayaran gabungan tidak sesuai';END IF;
  IF lajur._id_penerimaan68(i->>'supplier_id')=ANY(ids)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pemasok bertabrakan';END IF;
  IF jsonb_typeof(i->'allocations')IS DISTINCT FROM'array'OR jsonb_array_length(i->'allocations')NOT BETWEEN 1 AND 100 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih satu sampai 100 tagihan';END IF;
  FOR row IN SELECT value FROM jsonb_array_elements(i->'allocations')LOOP
   IF jsonb_typeof(row)IS DISTINCT FROM'object'OR NOT(row?&ARRAY['source','amount_minor'])OR row-ARRAY['source','amount_minor']::text[]<>'{}'::jsonb
   OR jsonb_typeof(row->'amount_minor')IS DISTINCT FROM'string'OR row->>'amount_minor'!~'^[1-9][0-9]{0,14}$'THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alokasi tagihan harus berjumlah positif';END IF;
   amount:=(row->>'amount_minor')::numeric;
   IF amount>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah alokasi melebihi batas';END IF;
   total:=total+amount;
   s:=row->'source';
   IF jsonb_typeof(s)IS DISTINCT FROM'object'OR NOT(s?&ARRAY['scope','document_id','version_id','revision'])
   OR s-ARRAY['scope','document_id','version_id','revision']::text[]<>'{}'::jsonb
   OR s->>'scope'NOT IN('direct_goods','receipt_invoice','asset_purchase')
   OR jsonb_typeof(s->'revision')IS DISTINCT FROM'number'OR s->>'revision'!~'^[1-9][0-9]{0,6}$'OR(s->>'revision')::integer>1000000 THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi tagihan wajib eksplisit';END IF;
   FOREACH k IN ARRAY ARRAY['scope','document_id','version_id']LOOP
    IF jsonb_typeof(s->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe sumber tagihan tidak sesuai';END IF;
   END LOOP;
   source_ids:=ARRAY[lajur._id_penerimaan68(s->>'document_id'),lajur._id_penerimaan68(s->>'version_id')];
   -- DirectGoods is immutable and may legitimately use the same document/version ID.
   IF source_ids&&ids OR source_ids[1]=ANY(docs)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tagihan berulang atau identitas sumber bertabrakan';END IF;
   docs:=array_append(docs,source_ids[1]);
  END LOOP;
 END IF;
 FOREACH k IN ARRAY ARRAY['date','amount_minor','cash_account','reference']LOOP
  IF jsonb_typeof(i->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe isian transaksi tidak sesuai';END IF;
  PERFORM lajur._teks_penerimaan68(i->>k,240,true);
 END LOOP;
 IF i->>'date'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR NOT isfinite((i->>'date')::date)
 OR i->>'amount_minor'!~'^[1-9][0-9]{0,14}$'OR(i->>'amount_minor')::numeric>100000000000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau nominal transaksi tidak sah';END IF;
 IF p->>'kind'='batch_payment'AND total<>(i->>'amount_minor')::numeric THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total harus sama dengan seluruh alokasi tagihan';END IF;
 RETURN p;
END $$;

CREATE FUNCTION lajur._plan_supplier_money71(p_t uuid,p_actor uuid,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE p jsonb:=lajur._perintah_supplier_money71(p_raw);t uuid;a uuid;role_id oid;h lajur.dokumen_uang_pemasok71%ROWTYPE;
 prior lajur.versi_uang_pemasok71%ROWTYPE;old_leg lajur.leg_uang_pemasok71%ROWTYPE;
 input jsonb;old_input jsonb;periods jsonb;cash jsonb;source jsonb;facts jsonb;capacity jsonb;oldfacts jsonb;
 invoice_rows jsonb:='[]';invoice_effects jsonb:='[]';advance_effects jsonb:='[]';journal jsonb:='[]';inverse jsonb:='[]';cash_effects jsonb:='[]';
 supplier uuid;supplier_label text;day date;n bigint;old_amount bigint:=0;cash_delta numeric;old_per_invoice numeric;new_per_invoice numeric;
 before_value numeric;after_value numeric;old_paid numeric;after_paid numeric;entry record;doc uuid;account text;raw_source jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF(t,a)IS DISTINCT FROM(p_t,p_actor)OR t IS DISTINCT FROM(p->>'company_id')::uuid THEN RAISE NO_DATA_FOUND;END IF;
 doc:=(p->>'document_id')::uuid;
 SELECT *INTO h FROM lajur.dokumen_uang_pemasok71 WHERE(perusahaan_id,id)=(t,doc);
 SELECT *INTO prior FROM lajur.versi_uang_pemasok71 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
 IF p->>'action'='create'THEN
  IF h.id IS NOT NULL OR prior.id IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sudah ada; periksa hasil Simpan';END IF;
 ELSE
  IF h.id IS NULL OR prior.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF h.jenis IS DISTINCT FROM p->>'kind'OR prior.status<>'aktif'OR prior.revisi<>(p->>'revision')::integer THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Transaksi berubah atau sudah dihapus';END IF;
  SELECT *INTO STRICT old_leg FROM lajur.leg_uang_pemasok71 WHERE(perusahaan_id,id)=(t,prior.posting_id);
  IF old_leg.asal_id IS NOT NULL OR EXISTS(SELECT FROM lajur.leg_uang_pemasok71 WHERE(perusahaan_id,asal_id)=(t,old_leg.id))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal transaksi aktif tidak sesuai';END IF;
  old_amount:=old_leg.jumlah;old_input:=prior.payload->'input';
  PERFORM lajur._periode_penerimaan68(t,old_leg.tanggal);
  SELECT coalesce(jsonb_agg(jsonb_build_object('account',b.akun,'label',r.nama,'debit_minor',b.kredit::text,'credit_minor',b.debit::text)ORDER BY b.urutan),'[]')INTO inverse
  FROM lajur.baris_jurnal b JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)
  WHERE(b.perusahaan_id,b.jurnal_id)=(t,old_leg.jurnal_id);
  IF jsonb_array_length(inverse)NOT BETWEEN 2 AND 50 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal asal tidak lengkap';END IF;
 END IF;
 input:=CASE WHEN p->>'action'='delete'THEN old_input ELSE p->'input'END;
 day:=(input->>'date')::date;n:=(input->>'amount_minor')::bigint;
 IF day>(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal tidak boleh di masa depan';END IF;
 IF prior.id IS NOT NULL AND day<>prior.tanggal THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi memakai tanggal asal; periode tidak digeser';END IF;
 periods:=lajur._periode_penerimaan68(t,day);
 IF p->>'action'<>'delete'THEN cash:=lajur._rekening_pembayaran27(t,input->>'cash_account','kas');END IF;
 IF p->>'kind'='advance_refund'THEN
  IF prior.id IS NOT NULL AND input->'source'IS DISTINCT FROM old_input->'source'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi refund tetap memakai DP asal';END IF;
  source:=lajur._sumber_refund71(t,input->'source');
  capacity:=lajur._sumber_refund71(t,input->'source',old_leg.id);
  supplier:=(source->>'supplier_id')::uuid;supplier_label:=source->>'supplier_label';
  IF day<(source->>'date')::date THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal refund mendahului DP';END IF;
  IF p->>'action'<>'delete'AND n>(capacity->>'remaining_minor')::bigint THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Refund melebihi sisa DP sumber';END IF;
  before_value:=(source->>'remaining_minor')::numeric;after_value:=before_value+old_amount-CASE WHEN p->>'action'='delete'THEN 0 ELSE n END;
  IF after_value<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sisa DP negatif';END IF;
  advance_effects:=jsonb_build_array(jsonb_build_object('source',input->'source','number',source->>'number','before_minor',before_value::bigint::text,'after_minor',after_value::bigint::text));
  account:=source->>'account';
  IF p->>'action'<>'delete'THEN
   IF NOT lajur._akun_aset_nonkas62(t,account)OR account=input->>'cash_account'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun DP sumber tidak dapat diposting';END IF;
   journal:=jsonb_build_array(jsonb_build_object('account',input->>'cash_account','label',cash->>'nama','debit_minor',n::text,'credit_minor','0'),
    jsonb_build_object('account',account,'label',(SELECT nama FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,account)),'debit_minor','0','credit_minor',n::text));
  END IF;
 ELSE
  supplier:=(input->>'supplier_id')::uuid;
  SELECT nama INTO STRICT supplier_label FROM lajur.kontak WHERE(perusahaan_id,id)=(t,supplier)AND'pemasok'=ANY(tipe);
  FOR entry IN SELECT source_ref,coalesce(sum(new_amount),0)new_amount FROM(
   SELECT x->'source' AS source_ref,(x->>'amount_minor')::numeric AS new_amount FROM jsonb_array_elements(CASE WHEN p->>'action'='delete'THEN'[]'::jsonb ELSE input->'allocations'END)x
   UNION ALL SELECT x.sumber,0::numeric FROM lajur.alokasi_bayar_pemasok71 x WHERE(x.perusahaan_id,x.leg_id)=(t,old_leg.id)
  )u GROUP BY source_ref ORDER BY source_ref->>'document_id'LOOP
   facts:=lajur._sumber_invoice_supplier71(t,entry.source_ref);
   IF(facts->>'supplier_id')::uuid<>supplier THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Seluruh tagihan harus milik pemasok yang sama';END IF;
   IF day<(facts->>'date')::date THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal pembayaran mendahului tagihan';END IF;
   SELECT coalesce(sum(x.jumlah::numeric),0)INTO old_per_invoice FROM lajur.alokasi_bayar_pemasok71 x WHERE(x.perusahaan_id,x.leg_id,x.tagihan_id)=(t,old_leg.id,(entry.source_ref->>'document_id')::uuid);
   new_per_invoice:=entry.new_amount;before_value:=(facts->>'remaining_minor')::numeric;
   IF new_per_invoice>before_value+old_per_invoice THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi melebihi sisa salah satu tagihan';END IF;
   after_value:=before_value+old_per_invoice-new_per_invoice;old_paid:=(facts->>'paid_minor')::numeric;after_paid:=old_paid-old_per_invoice+new_per_invoice;
   IF after_value<0 OR after_paid<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo pembayaran tidak sesuai';END IF;
   invoice_effects:=invoice_effects||jsonb_build_array(jsonb_build_object('source',entry.source_ref,'number',facts->>'number',
    'account',jsonb_build_object('value',facts->>'account','label',(SELECT nama FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,facts->>'account'))),
    'before_minor',before_value::bigint::text,'after_minor',after_value::bigint::text,'applied_before_minor',old_per_invoice::bigint::text,'applied_after_minor',new_per_invoice::bigint::text));
   IF new_per_invoice>0 THEN
    IF NOT lajur.akun_biaya_terutang_sesuai(t,facts->>'account','utang')OR facts->>'account'=input->>'cash_account'THEN
     RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun utang sumber tidak dapat diposting';END IF;
    invoice_rows:=invoice_rows||jsonb_build_array(jsonb_build_object('source',entry.source_ref,'amount_minor',new_per_invoice::bigint::text,'account',facts->>'account','facts',facts));
   END IF;
  END LOOP;
  IF p->>'action'<>'delete'THEN
   SELECT coalesce(jsonb_agg(jsonb_build_object('account',code,'label',label,'debit_minor',amount::bigint::text,'credit_minor','0')ORDER BY code),'[]')INTO journal
   FROM(SELECT x->>'account'code,r.nama label,sum((x->>'amount_minor')::numeric)amount FROM jsonb_array_elements(invoice_rows)x
    JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(t,x->>'account')GROUP BY x->>'account',r.nama)g;
   IF jsonb_array_length(journal)>49 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Satu pembayaran maksimal 49 akun utang berbeda';END IF;
   journal:=journal||jsonb_build_array(jsonb_build_object('account',input->>'cash_account','label',cash->>'nama','debit_minor','0','credit_minor',n::text));
  END IF;
 END IF;
 IF h.id IS NOT NULL AND h.pemasok_id<>supplier THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi tidak memindahkan pemasok';END IF;
 -- Bank effects retain account detail even when aggregate cash change is zero.
 SELECT coalesce(jsonb_agg(jsonb_build_object('account',jsonb_build_object('value',code,'label',label),'change_minor',delta::bigint::text)ORDER BY code),'[]'),coalesce(sum(delta),0)
 INTO cash_effects,cash_delta FROM(
  SELECT code,r.nama label,sum(amount)delta FROM(
   SELECT old_leg.akun_kas code,CASE WHEN p->>'kind'='advance_refund'THEN-old_amount::numeric ELSE old_amount::numeric END amount WHERE old_leg.id IS NOT NULL
   UNION ALL SELECT input->>'cash_account',CASE WHEN p->>'kind'='advance_refund'THEN n::numeric ELSE-n::numeric END WHERE p->>'action'<>'delete'
  )raw JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(t,raw.code)GROUP BY code,r.nama
 )effects;
 RETURN jsonb_build_object('command',p-'fingerprint','company_id',t,'actor_id',a,'principal_oid',role_id,'prior',to_jsonb(prior),'old_leg',to_jsonb(old_leg),
 'input',input,'source',source,'invoice_rows',invoice_rows,'periods',periods,'date',day,'amount_minor',n::text,'supplier_id',supplier,
 'preview',jsonb_build_object('kind',p->>'kind','action',p->>'action','date',day,'supplier',jsonb_build_object('value',supplier,'label',supplier_label),
 'amount_minor',n::text,'cash_change_minor',cash_delta::bigint::text,'cash_effects',cash_effects,'advance_effects',advance_effects,'invoice_effects',invoice_effects,
 'journal',journal,'reversal_journal',inverse,'message',CASE p->>'kind'WHEN'advance_refund'THEN'Refund menambah kas/bank dan mengurangi sisa DP; utang serta persediaan tidak berubah.'
 ELSE'Satu pembayaran mengurangi utang tiap tagihan dan kas/bank satu kali; DP serta persediaan tidak berubah.'END));
END $$;

CREATE FUNCTION lajur._snapshot_supplier_money71(t uuid,a uuid,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE s jsonb;BEGIN
 s:=lajur._plan_supplier_money71(t,a,p);
 RETURN s->'preview'||jsonb_build_object('fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'));
END $$;

-- Shared balance provider: keep financial history once, including inverse legs.
ALTER FUNCTION lajur._saldo_pembayaran_pembelian65(uuid,uuid,uuid)RENAME TO _saldo_pembayaran_inti70_71;
CREATE FUNCTION lajur._saldo_pembayaran_pembelian65(p_t uuid,p_tagihan uuid,p_kecuali uuid DEFAULT NULL)
RETURNS TABLE(dibayar numeric,histori text,jumlah_histori bigint)
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT coalesce(sum(CASE WHEN jenis='bayar'THEN jumlah::numeric ELSE-jumlah::numeric END),0),
 encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(id,jenis,asal_id,tanggal,akun_kas,jumlah,jurnal_id)ORDER BY tanggal,id),'[]')::text,'UTF8')),'hex'),count(*)
 FROM lajur._pembayaran_pembelian71()WHERE(perusahaan_id,tagihan_id)=(p_t,p_tagihan)AND id IS DISTINCT FROM p_kecuali
$$;

ALTER FUNCTION lajur._sisa_dp_event70(uuid,uuid,uuid)RENAME TO _sisa_dp_event_inti70_71;
CREATE FUNCTION lajur._sisa_dp_event70(t uuid,dp uuid,p_kecuali uuid DEFAULT NULL)
RETURNS TABLE(jumlah bigint,terpakai bigint,sisa bigint,histori text)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE old record;refunded record;e lajur.peristiwa_pembelian_aset65%ROWTYPE;scope text;BEGIN
 SELECT *INTO STRICT old FROM lajur._sisa_dp_event_inti70_71(t,dp,p_kecuali);
 SELECT *INTO STRICT e FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,id,jenis)=(t,dp,'dp');
 scope:=CASE WHEN lajur._tujuan_dokumen_pengadaan67(t,e.dokumen_id)='stok'THEN'goods_order'ELSE'asset_purchase'END;
 SELECT *INTO STRICT refunded FROM lajur._refund_dp71(t,scope,e.dokumen_id,dp);
 IF old.terpakai::numeric+refunded.jumlah>old.jumlah THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi dan refund melebihi DP';END IF;
 jumlah:=old.jumlah;terpakai:=old.terpakai+refunded.jumlah;sisa:=jumlah-terpakai;
 histori:=encode(sha256(convert_to(jsonb_build_array(old.histori,refunded.histori)::text,'UTF8')),'hex');RETURN NEXT;
END $$;

ALTER FUNCTION lajur._saldo_pengadaan65(text,uuid,uuid)RENAME TO _saldo_pengadaan_inti70_71;
CREATE FUNCTION lajur._saldo_pengadaan65(p_scope text,p_t uuid,p_root uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE old jsonb;scope text;refunded numeric;hist jsonb;BEGIN
 scope:=CASE WHEN p_scope='aset_legacy'THEN'legacy_acquisition'WHEN p_scope='dokumen_barang'OR(p_scope='dokumen'AND lajur._tujuan_dokumen_pengadaan67(p_t,p_root)='stok')THEN'goods_order'ELSE'asset_purchase'END;
 -- Goods70's canonical helper already includes refunds and bulk payments.
 -- Returning it avoids subtracting the same refund for a second time.
 IF scope='goods_order'THEN RETURN lajur._saldo_barang_uang70(p_t,p_root);END IF;
 old:=lajur._saldo_pengadaan_inti70_71(p_scope,p_t,p_root);
 SELECT coalesce(sum(CASE WHEN e.asal_id IS NULL THEN e.jumlah::numeric ELSE-e.jumlah::numeric END),0),coalesce(jsonb_agg(to_jsonb(e)ORDER BY e.id),'[]')
 INTO refunded,hist FROM lajur.leg_uang_pemasok71 e WHERE(e.perusahaan_id,e.jenis,e.dp_scope,e.dp_owner)=(p_t,'advance_refund',scope,p_root);
 IF refunded<0 OR(old->>'dp')::numeric<refunded THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo DP setelah refund tidak sesuai';END IF;
 RETURN old||jsonb_build_object('dp',(old->>'dp')::numeric-refunded,'kas_keluar',(old->>'kas_keluar')::numeric-refunded,'refund_dp',refunded,
 'histori',encode(sha256(convert_to(jsonb_build_array(old->>'histori',hist)::text,'UTF8')),'hex'));
END $$;

-- Goods70 and asset/legacy65 share this last policy boundary. Refunded money
-- cannot be reused by an old allocation endpoint or reverse the original DP.
ALTER FUNCTION lajur._snapshot_uang_muka_pengadaan65(text,uuid,uuid,text,jsonb,uuid)RENAME TO _snapshot_uang_muka_inti70_71;
CREATE FUNCTION lajur._snapshot_uang_muka_pengadaan65(p_scope text,p_root uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;scope text;src record;source jsonb;facts jsonb;old jsonb;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_nonstok_kandidat();
 scope:=CASE WHEN p_scope='aset_legacy'THEN'legacy_acquisition'WHEN p_scope='dokumen_barang'OR(p_scope='dokumen'AND lajur._tujuan_dokumen_pengadaan67(t,p_root)='stok')THEN'goods_order'ELSE'asset_purchase'END;
 IF p_aksi='balik'THEN
  SELECT *INTO STRICT src FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)WHERE id=p_asal;
  IF src.jenis='dp'AND EXISTS(SELECT FROM lajur._refund_dp71(t,scope,p_root,src.id)WHERE jumlah>0)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP mempunyai refund aktif; koreksi atau hapus refund terlebih dahulu';END IF;
 ELSIF p_aksi='alokasi'THEN
  source:=jsonb_build_object('scope',scope,'owner_document_id',p_root,'advance_event_id',p_data->>'dp_sumber');
  facts:=lajur._sumber_refund71(t,source);
  IF(p_data->>'jumlah')::numeric>(facts->>'remaining_minor')::numeric THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi melebihi sisa DP setelah refund';END IF;
 END IF;
 old:=lajur._snapshot_uang_muka_inti70_71(p_scope,p_root,p_event,p_aksi,p_data,p_asal);
 RETURN old||CASE WHEN facts IS NULL THEN'{}'::jsonb ELSE jsonb_build_object('refund_state71',facts->>'refund_history')END;
END $$;

-- Same70 return contract, now inclusive of the common payment provider.
ALTER FUNCTION lajur._sumber_invoice_uang70(uuid,uuid,uuid,uuid)RENAME TO _sumber_invoice_uang_inti70_71;
CREATE FUNCTION lajur._sumber_invoice_uang70(t uuid,doc uuid,p_versi uuid DEFAULT NULL,p_kecuali uuid DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE old jsonb;paid record;remaining numeric;BEGIN
 old:=lajur._sumber_invoice_uang_inti70_71(t,doc,p_versi,p_kecuali);
 SELECT *INTO STRICT paid FROM lajur._saldo_pembayaran_pembelian65(t,doc,NULL);
 remaining:=(old->>'gross_minor')::numeric-(old->>'allocated_minor')::numeric-paid.dibayar;
 IF remaining<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sisa tagihan setelah pembayaran gabungan tidak sesuai';END IF;
 RETURN old||jsonb_build_object('paid_minor',paid.dibayar::bigint::text,'remaining_minor',remaining::bigint::text,'payment_history',paid.histori);
END $$;

-- Extend the existing canonical nonce family, not a second request table.
-- Exact70 input body is asserted; integrator must also pin resultant catalogue.
DO $nonce71$DECLARE sig text;src text;definition text;attrs jsonb;after_attrs jsonb;anchor text;replacement text;expr text;BEGIN
 sig:='lajur._mulai_request_keuangan_aset62(uuid,text,jsonb,uuid)';
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs FROM pg_proc p WHERE oid=to_regprocedure(sig);
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'5ab709ae33bb1f0e0a37b3331cd028f22b06c7395913801ac91c51a9c4ec33d7'THEN RAISE EXCEPTION 'Exact70 nonce source required';END IF;
 anchor:=$a$'uang_muka70','uang_muka70_cancel')$a$;replacement:=$r$'uang_muka70','uang_muka70_cancel','supplier_money71','supplier_money71_cancel')$r$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Exact70 nonce anchor required';END IF;
 EXECUTE replace(definition,src,replace(src,anchor,replacement));
 SELECT to_jsonb(p)-'prosrc'INTO STRICT after_attrs FROM pg_proc p WHERE oid=to_regprocedure(sig);
 IF after_attrs IS DISTINCT FROM attrs THEN RAISE EXCEPTION 'Nonce71 attributes changed';END IF;
 SELECT pg_get_expr(conbin,conrelid)INTO STRICT expr FROM pg_constraint WHERE conrelid='lajur.request_aset_kandidat'::regclass AND conname='request_aset_kandidat_jalur_check';
 IF expr NOT LIKE '%uang_muka70_cancel%'OR expr LIKE '%supplier_money71%'THEN RAISE EXCEPTION 'Exact70 nonce constraint required';END IF;
 ALTER TABLE lajur.request_aset_kandidat DROP CONSTRAINT request_aset_kandidat_jalur_check;
 EXECUTE 'ALTER TABLE lajur.request_aset_kandidat ADD CONSTRAINT request_aset_kandidat_jalur_check CHECK(('||expr||')OR jalur IN(''supplier_money71'',''supplier_money71_cancel''))';
END $nonce71$;

CREATE FUNCTION lajur._status_supplier_money71(t uuid,a uuid,role_id oid,key uuid,expected jsonb DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE v lajur.versi_uang_pemasok71%ROWTYPE;h lajur.dokumen_uang_pemasok71%ROWTYPE;r lajur.request_aset_kandidat%ROWTYPE;BEGIN
 SELECT *INTO v FROM lajur.versi_uang_pemasok71 WHERE(perusahaan_id,permintaan_id)=(t,key);
 IF FOUND THEN
  IF(v.pengguna_id,v.prinsipal,v.prinsipal_oid)IS DISTINCT FROM(a,session_user::name,role_id)THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Akses permintaan tidak sesuai';END IF;
  IF expected IS NOT NULL AND v.payload IS DISTINCT FROM expected THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan dipakai dengan isian berbeda';END IF;
  SELECT *INTO STRICT h FROM lajur.dokumen_uang_pemasok71 WHERE(perusahaan_id,id)=(t,v.dokumen_id);
  RETURN jsonb_build_object('document_id',h.id,'event_id',v.id,'revision',v.revisi,'number',h.nomor,'replayed',true);
 END IF;
 SELECT *INTO r FROM lajur.request_aset_kandidat WHERE(perusahaan_id,permintaan_id,jalur)=(t,key,'supplier_money71_cancel');
 IF FOUND THEN
  IF(r.pengguna_id,r.payload->>'principal',(r.payload->>'principal_oid')::oid)IS DISTINCT FROM(a,session_user::text,role_id)THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Akses pemulihan tidak sesuai';END IF;
  IF expected IS NOT NULL AND r.payload->'original_command'IS DISTINCT FROM expected THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah ditutup dengan isian berbeda';END IF;
  RETURN jsonb_build_object('state','cancelled','request_id',key);
 END IF;
 RETURN NULL;
END $$;

CREATE FUNCTION lajur._cancel_supplier_money71(p_t uuid,p_actor uuid,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$DECLARE p jsonb:=lajur._perintah_supplier_money71(p_raw);t uuid;a uuid;role_id oid;key uuid:=(p->>'request_id')::uuid;known jsonb;payload jsonb;BEGIN
 IF current_setting('transaction_isolation')<>'read committed'OR current_setting('transaction_read_only')<>'off'THEN RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Pemulihan memerlukan transaksi READ COMMITTED baru';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF(t,a)IS DISTINCT FROM(p_t,p_actor)OR t IS DISTINCT FROM(p->>'company_id')::uuid THEN RAISE NO_DATA_FOUND;END IF;
 IF jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR p->>'fingerprint'!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian permintaan asli dan pratinjau wajib';END IF;
 PERFORM lajur._kunci_request_aset62(t,ARRAY[key]);PERFORM lajur.kunci_request_stok26(t,ARRAY[key]);
 known:=lajur._status_supplier_money71(t,a,role_id,key,p);IF known IS NOT NULL THEN RETURN known;END IF;
 PERFORM lajur.validasi_request_stok26(t,ARRAY[key]);
 PERFORM lajur.cek_identitas_stok26(t,ARRAY[(p->>'event_id')::uuid],true);
 payload:=jsonb_build_object('purpose','cancel_unconfirmed_supplier_money_command','original_command',p,'principal',session_user::text,'principal_oid',role_id);
 IF NOT lajur.klaim_request_aset_kandidat(key,'supplier_money71_cancel',payload,(p->>'event_id')::uuid)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemulihan tidak dapat direkonsiliasi';END IF;
 RETURN jsonb_build_object('state','cancelled','request_id',key);
END $$;

-- Global identity discovery retains exact70 bodies and all pg_proc attributes.
DO $identity71$DECLARE sig text;before_hash text;anchor text;replacement text;src text;definition text;attrs jsonb;after_attrs jsonb;BEGIN
 FOR sig,before_hash,anchor,replacement IN VALUES
 ('lajur.cek_identitas_stok26(uuid,uuid[],boolean)','d397606cb92124d59bb72397abc2d0beba0d8be7667e3869869d929cbeb570ef',
 $a$   UNION ALL SELECT id FROM lajur.versi_uang_muka70 WHERE perusahaan_id=p_t$a$,
 $r$   UNION ALL SELECT id FROM lajur.versi_uang_muka70 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.dokumen_uang_pemasok71 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.versi_uang_pemasok71 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.leg_uang_pemasok71 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.alokasi_bayar_pemasok71 WHERE perusahaan_id=p_t$r$),
 ('lajur.cek_kunci_transfer(uuid,uuid[])','5f8f2bb0ba6c369d45045427a3419829c0ee8ffa9a8bb8a3914ca5f02a1651cf',
 $a$ IF EXISTS(SELECT FROM lajur.versi_uang_muka70$a$,
 $r$ IF EXISTS(SELECT FROM lajur.versi_uang_pemasok71 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.versi_uang_muka70$r$)
 LOOP
  SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs FROM pg_proc p WHERE oid=to_regprocedure(sig);
  IF encode(sha256(convert_to(src,'UTF8')),'hex')<>before_hash OR(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN
   RAISE EXCEPTION 'Exact70 identity source required: %',sig;END IF;
  EXECUTE replace(definition,src,replace(src,anchor,replacement));
  SELECT to_jsonb(p)-'prosrc'INTO STRICT after_attrs FROM pg_proc p WHERE oid=to_regprocedure(sig);
  IF after_attrs IS DISTINCT FROM attrs THEN RAISE EXCEPTION 'Identity71 attributes changed: %',sig;END IF;
 END LOOP;
END $identity71$;

CREATE FUNCTION lajur._apply_supplier_money71(p_t uuid,p_actor uuid,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE p jsonb:=lajur._perintah_supplier_money71(p_raw);t uuid;a uuid;role_id oid;key uuid:=(p->>'request_id')::uuid;
 event uuid:=(p->>'event_id')::uuid;doc uuid:=(p->>'document_id')::uuid;post_id uuid;inverse_id uuid;post_key uuid;inverse_key uuid;
 keys uuid[];new_ids uuid[];known jsonb;prior lajur.versi_uang_pemasok71%ROWTYPE;h lajur.dokumen_uang_pemasok71%ROWTYPE;
 old_leg lajur.leg_uang_pemasok71%ROWTYPE;input jsonb;old_input jsonb;source_refs jsonb;link jsonb;invoice_ids uuid[];po_ids uuid[];
 po uuid;invoice uuid;scope text;source_owner uuid;supplier uuid;plan jsonb;lines jsonb;n bigint;day date;revision integer;yr integer;seq bigint;number text;
 old_allocation lajur.alokasi_bayar_pemasok71%ROWTYPE;row jsonb;allocation_id uuid;code text;new_post uuid;new_inverse uuid;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed'OR current_setting('transaction_read_only')<>'off'THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Simpan memerlukan transaksi READ COMMITTED baru';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF(t,a)IS DISTINCT FROM(p_t,p_actor)OR t IS DISTINCT FROM(p->>'company_id')::uuid THEN RAISE NO_DATA_FOUND;END IF;
 IF jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR p->>'fingerprint'!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa dampak terbaru sebelum Simpan';END IF;
 post_id:=lajur._kunci_anak_pembelian65(event,doc,'posting71');inverse_id:=lajur._kunci_anak_pembelian65(event,doc,'inverse71');
 post_key:=lajur._kunci_anak_pembelian65(key,event,'posting71');inverse_key:=lajur._kunci_anak_pembelian65(key,event,'inverse71');keys:=ARRAY[key,post_key,inverse_key];
 IF(SELECT count(DISTINCT x)FROM unnest(keys)x)<>3 OR post_id=inverse_id OR post_id IN(doc,event)OR inverse_id IN(doc,event)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas anak uang pemasok bertabrakan';END IF;
 PERFORM lajur._kunci_request_aset62(t,keys);PERFORM lajur.kunci_request_stok26(t,keys);
 known:=lajur._status_supplier_money71(t,a,role_id,key,p);
 IF known IS NOT NULL THEN
  IF known->>'state'='cancelled'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah ditutup tanpa posting';END IF;
  RETURN known;
 END IF;
 PERFORM lajur.validasi_request_stok26(t,keys);
 IF NOT lajur.klaim_request_aset_kandidat(key,'supplier_money71',p,event)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan dipakai jalur lain';END IF;
 -- Parent lock serializes its versions. Canonical PO/source locks below make
 -- old65/70 allocation, payment27 and invoice correction races see one balance.
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/uang-pemasok71/'||t::text||'/'||doc::text,0));
 SELECT *INTO prior FROM lajur.versi_uang_pemasok71 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
 IF p->>'action'<>'create'AND prior.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF prior.id IS NOT NULL AND(p->>'action'='create'OR prior.jenis IS DISTINCT FROM p->>'kind'
  OR prior.status<>'aktif'OR prior.revisi<>(p->>'revision')::integer)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Transaksi berubah atau sudah dihapus';END IF;
 IF prior.id IS NOT NULL THEN
  SELECT *INTO old_leg FROM lajur.leg_uang_pemasok71 WHERE(perusahaan_id,id)=(t,prior.posting_id);old_input:=prior.payload->'input';
 END IF;
 input:=CASE WHEN p->>'action'='delete'THEN old_input ELSE p->'input'END;
 IF p->>'kind'='advance_refund'THEN
  scope:=input->'source'->>'scope';source_owner:=(input->'source'->>'owner_document_id')::uuid;
  IF scope='legacy_acquisition'THEN
   PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
   PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||source_owner::text,0));
   PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,source_owner)FOR UPDATE;
  ELSE
   PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||source_owner::text,0));
  END IF;
  supplier:=(lajur._sumber_refund71(t,input->'source')->>'supplier_id')::uuid;invoice_ids:=ARRAY[]::uuid[];
 ELSE
  supplier:=(input->>'supplier_id')::uuid;
  SELECT coalesce(jsonb_agg(DISTINCT source),'[]')INTO source_refs FROM(
   SELECT x->'source'AS source FROM jsonb_array_elements(coalesce(input->'allocations','[]'))x
   UNION ALL SELECT x.sumber FROM lajur.alokasi_bayar_pemasok71 x WHERE(x.perusahaan_id,x.leg_id)=(t,old_leg.id)
  )refs;
  SELECT coalesce(array_agg(DISTINCT(source->>'document_id')::uuid ORDER BY(source->>'document_id')::uuid),ARRAY[]::uuid[])INTO invoice_ids FROM jsonb_array_elements(source_refs)source;
  -- Acquire ALL owner POs in a stable order before any receipt/document lock.
  -- Ordering invoice IDs alone can invert PO order for invoices from two POs.
  SELECT coalesce(array_agg(DISTINCT owner_id ORDER BY owner_id),ARRAY[]::uuid[])INTO po_ids FROM(
   SELECT r.id owner_id FROM lajur.tagihan_pembelian65 r WHERE r.perusahaan_id=t AND r.id=ANY(invoice_ids)AND r.jenis='aset'
   UNION ALL SELECT r.pesanan_id FROM lajur.tagihan_pembelian65 z JOIN lajur.dokumen_penyelesaian69 invoice_header ON(invoice_header.perusahaan_id,invoice_header.id)=(z.perusahaan_id,z.id)
    JOIN lajur.penerimaan_barang68 r ON(r.perusahaan_id,r.id)=(invoice_header.perusahaan_id,invoice_header.penerimaan_id)
    WHERE z.perusahaan_id=t AND z.id=ANY(invoice_ids)AND z.jenis='penerimaan'
  )owners;
  FOREACH po IN ARRAY po_ids LOOP PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||po::text,0));END LOOP;
  FOREACH invoice IN ARRAY invoice_ids LOOP PERFORM lajur._kunci_sumber_tagihan_pembelian65(t,invoice);END LOOP;
 END IF;
 new_ids:=array_remove(ARRAY[event,post_id,inverse_id,CASE WHEN p->>'action'='create'THEN doc END],NULL);
 IF p->>'kind'='batch_payment'THEN
  FOREACH invoice IN ARRAY invoice_ids LOOP
   new_ids:=new_ids||ARRAY[lajur._kunci_anak_pembelian65(post_id,invoice,'invoice71'),lajur._kunci_anak_pembelian65(inverse_id,invoice,'invoice71')];
  END LOOP;
 END IF;
 IF(SELECT count(DISTINCT x)FROM unnest(new_ids)x)<>cardinality(new_ids)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas alokasi bertabrakan';END IF;
 PERFORM lajur.kunci_dokumen_stok26(t,new_ids,invoice_ids||CASE WHEN p->>'action'='create'THEN ARRAY[]::uuid[]ELSE ARRAY[doc]END);
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,supplier)FOR SHARE;
 plan:=lajur._plan_supplier_money71(t,a,p);
 IF encode(sha256(convert_to(plan::text,'UTF8')),'hex')IS DISTINCT FROM p->>'fingerprint'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber, saldo atau periode berubah. Periksa dampak terbaru; isian tetap';END IF;
 n:=(plan->>'amount_minor')::bigint;day:=(plan->>'date')::date;revision:=(p->>'revision')::integer+1;
 SELECT *INTO h FROM lajur.dokumen_uang_pemasok71 WHERE(perusahaan_id,id)=(t,doc);
 IF h.id IS NULL THEN
  yr:=extract(year FROM day)::integer;
  INSERT INTO lajur.nomor_uang_pemasok71 AS c VALUES(t,p->>'kind',yr,1)ON CONFLICT(perusahaan_id,jenis,tahun)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO seq;
  number:=CASE p->>'kind'WHEN'advance_refund'THEN'RDP'ELSE'PGP'END||'-'||lpad(yr::text,4,'0')||'-'||lpad(seq::text,greatest(6,length(seq::text)),'0');
  INSERT INTO lajur.dokumen_uang_pemasok71 VALUES(t,doc,p->>'kind',supplier,yr,seq,number);
 ELSE number:=h.nomor;END IF;
 IF prior.id IS NOT NULL THEN
  PERFORM lajur.balik_jurnal_berjejak(old_leg.jurnal_id,inverse_id,inverse_key,old_leg.tanggal,'Pembalik '||number||' · '||(p->>'reason'));
  new_inverse:=inverse_id;
 END IF;
 IF p->>'action'<>'delete'THEN
  SELECT jsonb_agg(jsonb_build_object('akun',x->>'account','debit',(x->>'debit_minor')::bigint,'kredit',(x->>'credit_minor')::bigint)ORDER BY ord)INTO lines
  FROM jsonb_array_elements(plan->'preview'->'journal')WITH ORDINALITY rows(x,ord);
  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(post_id,t,a,number||' · '||(input->>'reference'),lines);
  PERFORM lajur.posting_draf(post_id,1,day,post_key);new_post:=post_id;
 END IF;
 INSERT INTO lajur.versi_uang_pemasok71(perusahaan_id,dokumen_id,jenis,revisi,id,asal_id,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,
 aksi,status,tanggal,jumlah,posting_id,pembalik_id,payload,snapshot)
 VALUES(t,doc,p->>'kind',revision,event,prior.id,key,a,session_user::name,role_id,p->>'action',CASE WHEN p->>'action'='delete'THEN'dihapus'ELSE'aktif'END,day,n,new_post,new_inverse,p,plan);
 IF new_inverse IS NOT NULL THEN
  INSERT INTO lajur.leg_uang_pemasok71(perusahaan_id,id,dokumen_id,versi_id,jenis,asal_id,tanggal,jumlah,akun_kas,dp_scope,dp_owner,dp_event,akun_dp,jurnal_id,permintaan_id,pengguna_id)
  VALUES(t,inverse_id,doc,event,p->>'kind',old_leg.id,old_leg.tanggal,old_leg.jumlah,old_leg.akun_kas,old_leg.dp_scope,old_leg.dp_owner,old_leg.dp_event,old_leg.akun_dp,inverse_id,inverse_key,a);
  FOR old_allocation IN SELECT *FROM lajur.alokasi_bayar_pemasok71 WHERE(perusahaan_id,leg_id)=(t,old_leg.id)ORDER BY tagihan_id LOOP
   allocation_id:=lajur._kunci_anak_pembelian65(inverse_id,old_allocation.tagihan_id,'invoice71');
   INSERT INTO lajur.alokasi_bayar_pemasok71 VALUES(t,inverse_id,allocation_id,old_allocation.id,old_allocation.tagihan_id,old_allocation.sumber,old_allocation.akun_utang,old_allocation.jumlah);
  END LOOP;
 END IF;
 IF new_post IS NOT NULL THEN
  INSERT INTO lajur.leg_uang_pemasok71(perusahaan_id,id,dokumen_id,versi_id,jenis,tanggal,jumlah,akun_kas,dp_scope,dp_owner,dp_event,akun_dp,jurnal_id,permintaan_id,pengguna_id)
  VALUES(t,post_id,doc,event,p->>'kind',day,n,input->>'cash_account',CASE WHEN p->>'kind'='advance_refund'THEN input->'source'->>'scope'END,
   CASE WHEN p->>'kind'='advance_refund'THEN(input->'source'->>'owner_document_id')::uuid END,
   CASE WHEN p->>'kind'='advance_refund'THEN(input->'source'->>'advance_event_id')::uuid END,
   CASE WHEN p->>'kind'='advance_refund'THEN plan->'source'->>'account'END,post_id,post_key,a);
  IF p->>'kind'='batch_payment'THEN
   FOR row IN SELECT value FROM jsonb_array_elements(plan->'invoice_rows')LOOP
    allocation_id:=lajur._kunci_anak_pembelian65(post_id,(row->'source'->>'document_id')::uuid,'invoice71');
    INSERT INTO lajur.alokasi_bayar_pemasok71 VALUES(t,post_id,allocation_id,NULL,(row->'source'->>'document_id')::uuid,row->'source',row->>'account',(row->>'amount_minor')::bigint);
   END LOOP;
  END IF;
 END IF;
 RETURN jsonb_build_object('document_id',doc,'event_id',event,'revision',revision,'number',number,'replayed',false);
END $$;

-- Every immutable financial leg is tied back to the canonical journal and
-- exact parent snapshot. No allocation may become an independently reversible
-- payment. These constraints are deferred because one atomic command writes
-- journal, version and allocation facts in a single transaction.
CREATE FUNCTION lajur._jaga_leg_supplier_money71(t uuid,leg uuid)RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE e lajur.leg_uang_pemasok71%ROWTYPE;v lajur.versi_uang_pemasok71%ROWTYPE;old lajur.leg_uang_pemasok71%ROWTYPE;
 j lajur.jurnal%ROWTYPE;expected jsonb;actual jsonb;n numeric;links jsonb;expected_links jsonb;input jsonb;
BEGIN
 SELECT *INTO STRICT e FROM lajur.leg_uang_pemasok71 WHERE(perusahaan_id,id)=(t,leg);
 SELECT *INTO STRICT v FROM lajur.versi_uang_pemasok71 WHERE(perusahaan_id,id)=(t,e.versi_id);
 IF e.dokumen_id<>v.dokumen_id OR e.jenis<>v.jenis OR e.pengguna_id<>v.pengguna_id
 OR(e.asal_id IS NULL AND v.posting_id IS DISTINCT FROM e.id)OR(e.asal_id IS NOT NULL AND v.pembalik_id IS DISTINCT FROM e.id)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kaki keuangan dan versi dokumen tidak sesuai';END IF;
 SELECT *INTO STRICT j FROM lajur.jurnal WHERE(perusahaan_id,id)=(t,e.jurnal_id);
 IF(j.permintaan_id,j.diposting_oleh,j.tanggal,j.draf_id,j.revisi_draf)IS DISTINCT FROM(e.permintaan_id,e.pengguna_id,e.tanggal,e.id,1)
 OR NOT EXISTS(SELECT FROM lajur.audit_posting ap WHERE(ap.perusahaan_id,ap.jurnal_id,ap.pengguna_id)=(t,j.id,e.pengguna_id))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal atau audit kaki keuangan tidak sesuai';END IF;
 SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit)ORDER BY urutan)INTO actual FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,e.jurnal_id);
 IF e.asal_id IS NOT NULL THEN
  SELECT *INTO STRICT old FROM lajur.leg_uang_pemasok71 WHERE(perusahaan_id,id)=(t,e.asal_id);
  IF old.asal_id IS NOT NULL OR(old.dokumen_id,old.jenis,old.tanggal,old.jumlah,old.akun_kas,old.dp_scope,old.dp_owner,old.dp_event,old.akun_dp)
   IS DISTINCT FROM(e.dokumen_id,e.jenis,e.tanggal,e.jumlah,e.akun_kas,e.dp_scope,e.dp_owner,e.dp_event,e.akun_dp)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kaki pembalik tidak sesuai transaksi asal';END IF;
  SELECT jsonb_agg(jsonb_build_array(akun,kredit,debit)ORDER BY urutan)INTO expected FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,old.jurnal_id);
 ELSE
  input:=v.snapshot->'input';
  IF(e.tanggal,e.jumlah,e.akun_kas)IS DISTINCT FROM((input->>'date')::date,(input->>'amount_minor')::bigint,input->>'cash_account')THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nilai kaki keuangan tidak sesuai pratinjau';END IF;
  SELECT jsonb_agg(jsonb_build_array(x->>'account',(x->>'debit_minor')::bigint,(x->>'credit_minor')::bigint)ORDER BY ord)INTO expected
  FROM jsonb_array_elements(v.snapshot->'preview'->'journal')WITH ORDINALITY rows(x,ord);
  IF e.jenis='advance_refund'AND(e.dp_scope,e.dp_owner,e.dp_event,e.akun_dp)IS DISTINCT FROM
   (input->'source'->>'scope',(input->'source'->>'owner_document_id')::uuid,(input->'source'->>'advance_event_id')::uuid,v.snapshot->'source'->>'account')THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Refund tidak sesuai DP dan akun sumber';END IF;
 END IF;
 IF expected IS DISTINCT FROM actual THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal keuangan tidak sesuai snapshot kanonis';END IF;
 SELECT coalesce(sum(x.jumlah::numeric),0),coalesce(jsonb_agg(jsonb_build_array(x.tagihan_id,x.sumber,x.akun_utang,x.jumlah)ORDER BY x.tagihan_id),'[]')INTO n,links
 FROM lajur.alokasi_bayar_pemasok71 x WHERE(x.perusahaan_id,x.leg_id)=(t,e.id);
 IF e.jenis='advance_refund'THEN
  IF n<>0 OR links<>'[]'::jsonb THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Refund tidak boleh memiliki alokasi tagihan';END IF;
 ELSE
  IF n<>e.jumlah THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Total alokasi berbeda dari pembayaran';END IF;
  IF e.asal_id IS NOT NULL THEN
   SELECT coalesce(jsonb_agg(jsonb_build_array(x.tagihan_id,x.sumber,x.akun_utang,x.jumlah)ORDER BY x.tagihan_id),'[]')INTO expected_links
   FROM lajur.alokasi_bayar_pemasok71 x WHERE(x.perusahaan_id,x.leg_id)=(t,e.asal_id);
   IF EXISTS(SELECT FROM lajur.alokasi_bayar_pemasok71 x LEFT JOIN lajur.alokasi_bayar_pemasok71 b ON(b.perusahaan_id,b.id)=(x.perusahaan_id,x.asal_id)
    WHERE(x.perusahaan_id,x.leg_id)=(t,e.id)AND(b.id IS NULL OR b.leg_id<>e.asal_id OR(b.tagihan_id,b.sumber,b.akun_utang,b.jumlah)IS DISTINCT FROM(x.tagihan_id,x.sumber,x.akun_utang,x.jumlah)))THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi pembalik tidak sesuai sumber';END IF;
  ELSE
   SELECT coalesce(jsonb_agg(jsonb_build_array((x->'source'->>'document_id')::uuid,x->'source',x->>'account',(x->>'amount_minor')::bigint)ORDER BY x->'source'->>'document_id'),'[]')INTO expected_links
   FROM jsonb_array_elements(v.snapshot->'invoice_rows')x;
  END IF;
  IF links IS DISTINCT FROM expected_links THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi pembayaran tidak sesuai snapshot';END IF;
 END IF;
END $$;
CREATE FUNCTION lajur._jaga_supplier_money71()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;v lajur.versi_uang_pemasok71%ROWTYPE;claim lajur.request_aset_kandidat%ROWTYPE;leg uuid;
BEGIN
 IF TG_TABLE_NAME='versi_uang_pemasok71'THEN
  SELECT *INTO STRICT v FROM lajur.versi_uang_pemasok71 WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.id);
  SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
  IF(v.perusahaan_id,v.pengguna_id,v.prinsipal,v.prinsipal_oid,v.waktu)IS DISTINCT FROM(t,a,session_user::name,role_id,CURRENT_TIMESTAMP)
  OR v.payload-'fingerprint'IS DISTINCT FROM v.snapshot->'command'
  OR v.payload->>'fingerprint'IS DISTINCT FROM encode(sha256(convert_to(v.snapshot::text,'UTF8')),'hex')
  OR(v.tanggal,v.jumlah)IS DISTINCT FROM((v.snapshot->>'date')::date,(v.snapshot->>'amount_minor')::bigint)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Versi, pelaku atau fingerprint keuangan tidak sesuai';END IF;
  SELECT *INTO STRICT claim FROM lajur.request_aset_kandidat WHERE(perusahaan_id,permintaan_id)=(t,v.permintaan_id);
  IF(claim.pengguna_id,claim.jalur,claim.payload,claim.hasil_id)IS DISTINCT FROM(a,'supplier_money71'::text,v.payload,v.id)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nonce dan versi keuangan tidak sesuai';END IF;
  FOREACH leg IN ARRAY array_remove(ARRAY[v.posting_id,v.pembalik_id],NULL)LOOP PERFORM lajur._jaga_leg_supplier_money71(t,leg);END LOOP;
 ELSIF TG_TABLE_NAME='leg_uang_pemasok71'THEN PERFORM lajur._jaga_leg_supplier_money71(NEW.perusahaan_id,NEW.id);
 ELSE PERFORM lajur._jaga_leg_supplier_money71(NEW.perusahaan_id,NEW.leg_id);
 END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER bukti_uang_pemasok71 AFTER INSERT ON lajur.versi_uang_pemasok71 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_supplier_money71();
CREATE CONSTRAINT TRIGGER bukti_uang_pemasok71 AFTER INSERT ON lajur.leg_uang_pemasok71 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_supplier_money71();
CREATE CONSTRAINT TRIGGER bukti_uang_pemasok71 AFTER INSERT ON lajur.alokasi_bayar_pemasok71 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_supplier_money71();

-- No public facade is installed by this fragment. Root owns the versioned
-- dispatcher, read model adaptations, catalogue pins and release gates.
DO $private71$DECLARE f record;BEGIN
 FOR f IN SELECT p.oid::regprocedure sig FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
 WHERE n.nspname='lajur'AND p.proname IN(
 '_pembayaran_pembelian71','_refund_dp71','_sumber_refund71','_sumber_invoice_supplier71','_perintah_supplier_money71','_plan_supplier_money71',
 '_snapshot_supplier_money71','_status_supplier_money71','_apply_supplier_money71','_cancel_supplier_money71','_jaga_leg_supplier_money71','_jaga_supplier_money71',
 '_saldo_pembayaran_inti70_71','_saldo_pembayaran_pembelian65','_sisa_dp_event_inti70_71','_sisa_dp_event70','_saldo_pengadaan_inti70_71','_saldo_pengadaan65',
 '_snapshot_uang_muka_inti70_71','_snapshot_uang_muka_pengadaan65','_sumber_invoice_uang_inti70_71','_sumber_invoice_uang70')LOOP
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',f.sig);
 END LOOP;
END $private71$;
