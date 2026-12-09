-- IN-PROGRESS candidate, not a production installer. No marker/grant/rollout.
-- Shared posting37, payment27 and stock/cost29 remain canonical writers.
-- The sealed successor must prove exact68 + complete69 metadata before use.
SET LOCAL ROLE postgres;
DO $before69$BEGIN
 IF lajur.registri_penerimaan68() IS DISTINCT FROM 'e82f7354c3682c0827bef13caf17af126471082d6ebc89da75ab1542e7b16c84'
 OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi LIKE '0069%')
 OR to_regclass('lajur.dokumen_penyelesaian69') IS NOT NULL THEN
  RAISE EXCEPTION 'Exact68 and absent69 required';
 END IF;
END $before69$;
SET LOCAL ROLE lajur_pilot_owner;

CREATE TABLE lajur.nomor_penyelesaian69(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),jenis text NOT NULL CHECK(jenis IN('invoice','return','refund')),
 tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),terakhir bigint NOT NULL CHECK(terakhir>0),
 PRIMARY KEY(perusahaan_id,jenis,tahun)
);
CREATE TABLE lajur.dokumen_penyelesaian69(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('invoice','return','refund')),pemasok_id uuid NOT NULL,
 sumber_id uuid NOT NULL,sumber_versi uuid NOT NULL,sumber_revisi integer NOT NULL CHECK(sumber_revisi BETWEEN 1 AND 1000000),
 penerimaan_id uuid,penerimaan_versi uuid,penerimaan_revisi integer,
 sumber_internal_id uuid,sumber_internal_versi uuid,sumber_internal_revisi integer,
 tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),urutan bigint NOT NULL CHECK(urutan>0),nomor text NOT NULL,
 urutan_sumber bigint NOT NULL CHECK(urutan_sumber>0),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,nomor),UNIQUE(perusahaan_id,jenis,tahun,urutan),
 UNIQUE(perusahaan_id,id,jenis),
 UNIQUE(perusahaan_id,sumber_id,sumber_versi,urutan_sumber),
 FOREIGN KEY(perusahaan_id,pemasok_id)REFERENCES lajur.kontak(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,penerimaan_id,penerimaan_revisi,penerimaan_versi)
 REFERENCES lajur.versi_penerimaan_barang68(perusahaan_id,dokumen_id,revisi,id),
 CHECK((jenis='invoice'AND num_nonnulls(penerimaan_id,penerimaan_versi,penerimaan_revisi)=3)
 OR(jenis<>'invoice'AND num_nonnulls(penerimaan_id,penerimaan_versi,penerimaan_revisi)=0)),
 CHECK(jenis<>'invoice'OR(sumber_id,sumber_versi,sumber_revisi)=(penerimaan_id,penerimaan_versi,penerimaan_revisi)),
 CHECK((jenis='invoice'AND num_nonnulls(sumber_internal_id,sumber_internal_versi,sumber_internal_revisi)=0)
 OR(jenis<>'invoice'AND num_nonnulls(sumber_internal_id,sumber_internal_versi,sumber_internal_revisi)=3
 AND(sumber_id,sumber_versi,sumber_revisi)=(sumber_internal_id,sumber_internal_versi,sumber_internal_revisi))),
 CHECK(nomor~'^(TP|RP|RFP)-[0-9]{4}-[0-9]{6,}$'),
 CHECK(id<>sumber_id AND id<>sumber_versi)
);
CREATE TABLE lajur.versi_penyelesaian69(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi BETWEEN 1 AND 1000000),
 id uuid NOT NULL,asal_id uuid,permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 aksi text NOT NULL CHECK(aksi IN('create','update','delete')),status text NOT NULL CHECK(status IN('aktif','dihapus')),
 tanggal date NOT NULL,jatuh_tempo date,nomor_vendor text,akun text NOT NULL,total_minor bigint NOT NULL,
 alasan text NOT NULL,payload jsonb NOT NULL,snapshot jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),
 UNIQUE(perusahaan_id,dokumen_id,revisi,id),
 FOREIGN KEY(perusahaan_id,dokumen_id)REFERENCES lajur.dokumen_penyelesaian69(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.versi_penyelesaian69(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun)REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK((aksi='create')=(revisi=1)),CHECK((aksi='delete')=(status='dihapus')),
 CHECK((revisi=1)=(asal_id IS NULL)),CHECK(jatuh_tempo IS NULL OR jatuh_tempo>=tanggal),
 CHECK(tanggal BETWEEN '0001-01-01'::date AND '9999-12-31'::date),
 CHECK(total_minor BETWEEN 0 AND 100000000000000),CHECK(length(alasan)<=240 AND alasan=btrim(alasan)),
 CHECK(jsonb_typeof(payload)='object'AND jsonb_typeof(snapshot)='object')
);
ALTER TABLE lajur.dokumen_penyelesaian69 ADD CONSTRAINT sumber_internal69
 FOREIGN KEY(perusahaan_id,sumber_internal_id,sumber_internal_revisi,sumber_internal_versi)
 REFERENCES lajur.versi_penyelesaian69(perusahaan_id,dokumen_id,revisi,id);
CREATE TABLE lajur.item_penyelesaian69(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,revisi integer NOT NULL,baris_pesanan uuid NOT NULL,urutan integer NOT NULL,
 produk_id uuid NOT NULL,gudang_id uuid NOT NULL,satuan text NOT NULL,satuan_dasar text NOT NULL,
 jumlah numeric NOT NULL,jumlah_dasar numeric NOT NULL,nilai_minor bigint NOT NULL,akun_persediaan text NOT NULL,snapshot jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi,baris_pesanan),UNIQUE(perusahaan_id,dokumen_id,revisi,urutan),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi)REFERENCES lajur.versi_penyelesaian69(perusahaan_id,dokumen_id,revisi),
 FOREIGN KEY(perusahaan_id,produk_id)REFERENCES lajur.profil_persediaan(perusahaan_id,produk_id),
 FOREIGN KEY(perusahaan_id,gudang_id)REFERENCES lajur.gudang(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_persediaan)REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(urutan BETWEEN 1 AND 40),
 CHECK(jumlah>0 AND jumlah<=1000000000 AND scale(jumlah)<=6),
 CHECK(jumlah_dasar>0 AND jumlah_dasar<=1000000000 AND scale(jumlah_dasar)<=6),
 CHECK(nilai_minor BETWEEN 0 AND 100000000000000),CHECK(jsonb_typeof(snapshot)='object')
);
-- Journal legs are evidence, not a second journal writer. Only return legs
-- participate in physical stock/cost dispatch; invoices/refunds never do.
CREATE TABLE lajur.leg_penyelesaian69(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,dokumen_id uuid NOT NULL,versi_id uuid NOT NULL,asal_id uuid,
 jenis text NOT NULL CHECK(jenis IN('posting','balik')),ordinal_stok bigint,
 tanggal date NOT NULL,jurnal_id uuid,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 total_minor bigint NOT NULL,snapshot jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,asal_id),UNIQUE(perusahaan_id,jurnal_id),UNIQUE(perusahaan_id,versi_id,jenis),
 UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,ordinal_stok),
 FOREIGN KEY(perusahaan_id,dokumen_id)REFERENCES lajur.dokumen_penyelesaian69(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,versi_id)REFERENCES lajur.versi_penyelesaian69(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.leg_penyelesaian69(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK((jenis='balik')=(asal_id IS NOT NULL)),CHECK(asal_id IS NULL OR asal_id<>id),
 CHECK(total_minor BETWEEN 0 AND 100000000000000),CHECK((jurnal_id IS NULL)=(total_minor=0)),
 CHECK(jurnal_id IS NULL OR jurnal_id=id),CHECK(ordinal_stok IS NULL OR ordinal_stok>0)
);
CREATE INDEX sumber_penyelesaian69 ON lajur.dokumen_penyelesaian69(perusahaan_id,sumber_id,sumber_versi,id);
CREATE INDEX daftar_penyelesaian69 ON lajur.versi_penyelesaian69(perusahaan_id,tanggal DESC,dokumen_id,revisi DESC);
CREATE INDEX versi_legs69 ON lajur.leg_penyelesaian69(perusahaan_id,versi_id,jenis);

DO $scope69$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['nomor_penyelesaian69','dokumen_penyelesaian69','versi_penyelesaian69','item_penyelesaian69','leg_penyelesaian69']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
  IF n<>'nomor_penyelesaian69'THEN
   EXECUTE format('CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  END IF;
 END LOOP;
END $scope69$;

CREATE FUNCTION lajur._alokasi_sumber69(source_qty numeric,source_value bigint,used_qty numeric,used_value bigint,requested numeric)
RETURNS bigint LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
BEGIN
 IF source_qty IS NULL OR source_value IS NULL OR used_qty IS NULL OR used_value IS NULL OR requested IS NULL
 OR source_qty NOT BETWEEN 0.000001 AND 1000000000 OR used_qty<0 OR requested<=0
 OR scale(source_qty)>6 OR scale(used_qty)>6 OR scale(requested)>6
 OR source_value NOT BETWEEN 0 AND 100000000000000 OR used_value NOT BETWEEN 0 AND source_value
 OR source_qty IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR used_qty IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR requested IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alokasi sumber tidak konsisten';END IF;
 IF used_qty>source_qty OR used_qty+requested>source_qty THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah melampaui sisa sumber yang tersedia';END IF;
 IF used_value<>round(source_value::numeric*used_qty/source_qty)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Urutan alokasi sumber berubah; periksa transaksi terkait';END IF;
 RETURN round(source_value::numeric*(used_qty+requested)/source_qty)::bigint-used_value;
END $$;
REVOKE ALL ON FUNCTION lajur._alokasi_sumber69(numeric,bigint,numeric,bigint,numeric)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._perintah_penyelesaian69(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE src jsonb;input jsonb;item jsonb;kind text;action text;n integer;day date;expected text;
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['company_id','request_id','event_id','document_id','revision','kind','action','source','reason','input'])
 OR p-ARRAY['company_id','request_id','event_id','document_id','revision','kind','action','source','reason','input','fingerprint']::text[]<>'{}'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Format perintah Pembelian tidak sesuai';END IF;
 IF EXISTS(SELECT FROM jsonb_each(p)x WHERE x.key IN('company_id','request_id','event_id','document_id','kind','action','reason')
 AND jsonb_typeof(x.value)IS DISTINCT FROM'string')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe isian perintah Pembelian tidak sesuai';END IF;
 PERFORM lajur._id_penerimaan68(p->>'company_id'),lajur._id_penerimaan68(p->>'request_id'),
  lajur._id_penerimaan68(p->>'event_id'),lajur._id_penerimaan68(p->>'document_id');
 IF p?'fingerprint'AND p->'fingerprint'<>'null'::jsonb AND
  (jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR(p->>'fingerprint')!~'^[0-9a-f]{64}$')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pratinjau perlu diperbarui sebelum Simpan';END IF;
 kind:=p->>'kind';action:=p->>'action';src:=p->'source';input:=p->'input';
 IF kind IS NULL OR kind NOT IN('invoice','return','refund')OR action IS NULL OR action NOT IN('create','update','delete')
 OR jsonb_typeof(p->'revision')IS DISTINCT FROM'number'OR(p->>'revision')!~'^(0|[1-9][0-9]{0,6})$'
 OR(p->>'revision')::integer>1000000 OR(action='create')IS DISTINCT FROM((p->>'revision')::integer=0)
 OR jsonb_typeof(p->'reason')IS DISTINCT FROM'string'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis, revisi atau tindakan Pembelian tidak sesuai';END IF;
 PERFORM lajur._teks_penerimaan68(p->>'reason',240,action<>'create');
 expected:=CASE kind WHEN'invoice'THEN'receipt'WHEN'return'THEN'invoice'ELSE'return'END;
 IF jsonb_typeof(src)IS DISTINCT FROM'object'OR NOT(src?&ARRAY['kind','document_id','version_id','revision'])
 OR src-ARRAY['kind','document_id','version_id','revision']::text[]<>'{}'::jsonb
 OR EXISTS(SELECT FROM jsonb_each(src)x WHERE x.key IN('kind','document_id','version_id')AND jsonb_typeof(x.value)IS DISTINCT FROM'string')
 OR src->>'kind'IS DISTINCT FROM expected OR jsonb_typeof(src->'revision')IS DISTINCT FROM'number'
 OR(src->>'revision')!~'^[1-9][0-9]{0,6}$'OR(src->>'revision')::integer>1000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber Pembelian tidak sesuai';END IF;
 PERFORM lajur._id_penerimaan68(src->>'document_id'),lajur._id_penerimaan68(src->>'version_id');
 IF(SELECT count(DISTINCT x)FROM unnest(ARRAY[p->>'request_id',p->>'event_id',p->>'document_id',src->>'document_id',src->>'version_id'])x)<>5 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan, peristiwa dan sumber harus berbeda';END IF;
 IF action='delete'THEN
  IF input IS DISTINCT FROM'null'::jsonb THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Hapus memakai transaksi tersimpan';END IF;
  RETURN p;
 END IF;
 IF jsonb_typeof(input)IS DISTINCT FROM'object'OR input->>'kind'IS DISTINCT FROM kind THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis isian Pembelian tidak sesuai';END IF;
 IF EXISTS(SELECT FROM jsonb_each(input)x WHERE x.key NOT IN('items','due_on')AND jsonb_typeof(x.value)IS DISTINCT FROM'string')
 OR(input?'due_on'AND jsonb_typeof(input->'due_on')NOT IN('string','null'))THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe rincian Pembelian tidak sesuai';END IF;
 IF kind='invoice'THEN
  IF NOT(input?&ARRAY['kind','invoice_on','due_on','vendor_number','payable_account','reference','items'])
  OR input-ARRAY['kind','invoice_on','due_on','vendor_number','payable_account','reference','items']::text[]<>'{}'::jsonb THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Harga, PPN atau komponen di luar kontrak tagihan sumber belum didukung';END IF;
  day:=lajur._tanggal_penerimaan68(input->>'invoice_on');
  IF input->'due_on'<>'null'::jsonb AND lajur._tanggal_penerimaan68(input->>'due_on')<day THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jatuh tempo tidak boleh sebelum tanggal faktur';END IF;
  PERFORM lajur._teks_penerimaan68(input->>'vendor_number',120,true),lajur._teks_penerimaan68(input->>'payable_account',64,true);
 ELSIF kind='return'THEN
  IF NOT(input?&ARRAY['kind','returned_on','vendor_credit_account','reference','items'])
  OR input-ARRAY['kind','returned_on','vendor_credit_account','reference','items']::text[]<>'{}'::jsonb THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Rincian retur Pembelian tidak sesuai';END IF;
  day:=lajur._tanggal_penerimaan68(input->>'returned_on');
  PERFORM lajur._teks_penerimaan68(input->>'vendor_credit_account',64,true);
 ELSE
  IF NOT(input?&ARRAY['kind','refunded_on','cash_account','amount_minor','reference'])
  OR input-ARRAY['kind','refunded_on','cash_account','amount_minor','reference']::text[]<>'{}'::jsonb THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Rincian refund Pembelian tidak sesuai';END IF;
  day:=lajur._tanggal_penerimaan68(input->>'refunded_on');
  PERFORM lajur._teks_penerimaan68(input->>'cash_account',64,true);
  IF lajur._jumlah_penerimaan68(input->>'amount_minor',true)NOT BETWEEN 1 AND 100000000000000 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi jumlah refund positif dalam batas transaksi';END IF;
 END IF;
 PERFORM lajur._teks_penerimaan68(input->>'reference',240,false);
 IF kind<>'refund'THEN
  IF jsonb_typeof(input->'items')IS DISTINCT FROM'array'OR jsonb_array_length(input->'items')NOT BETWEEN 1 AND 40 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi 1 sampai 40 baris transaksi';END IF;
  FOR item IN SELECT value FROM jsonb_array_elements(input->'items')LOOP
   IF jsonb_typeof(item)IS DISTINCT FROM'object'OR NOT(item?&ARRAY['order_item_id','quantity'])
   OR item-ARRAY['order_item_id','quantity']::text[]<>'{}'::jsonb
   OR EXISTS(SELECT FROM jsonb_each(item)x WHERE jsonb_typeof(x.value)IS DISTINCT FROM'string')THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Baris sumber Pembelian tidak sesuai';END IF;
   PERFORM lajur._id_penerimaan68(item->>'order_item_id');
   IF lajur._jumlah_penerimaan68(item->>'quantity')<=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah harus lebih dari nol';END IF;
  END LOOP;
  IF(SELECT count(DISTINCT value->>'order_item_id')FROM jsonb_array_elements(input->'items'))<>jsonb_array_length(input->'items')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Baris sumber tidak boleh berulang';END IF;
 END IF;
 RETURN p;
END $$;
REVOKE ALL ON FUNCTION lajur._perintah_penyelesaian69(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._sumber_penyelesaian69(t uuid,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE kind text:=p->>'kind';src jsonb:=p->'source';h lajur.penerimaan_barang68%ROWTYPE;
 v lajur.versi_penerimaan_barang68%ROWTYPE;d lajur.dokumen_penyelesaian69%ROWTYPE;
 e lajur.versi_penyelesaian69%ROWTYPE;leg lajur.leg_penerimaan_barang68%ROWTYPE;items jsonb;parent jsonb;
BEGIN
 IF kind='invoice'THEN
  SELECT * INTO h FROM lajur.penerimaan_barang68 WHERE(perusahaan_id,id)=(t,(src->>'document_id')::uuid);
  SELECT * INTO v FROM lajur.versi_penerimaan_barang68 WHERE(perusahaan_id,dokumen_id)=(t,h.id)ORDER BY revisi DESC LIMIT 1;
  IF h.id IS NULL OR v.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF(v.id,v.revisi)IS DISTINCT FROM((src->>'version_id')::uuid,(src->>'revision')::integer)OR v.status<>'diakui'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilih versi Penerimaan diakui yang masih aktif';END IF;
  SELECT * INTO STRICT leg FROM lajur.leg_penerimaan_barang68 WHERE(perusahaan_id,versi_id,jenis)=(t,v.id,'masuk');
  IF EXISTS(SELECT FROM lajur.leg_penerimaan_barang68 WHERE(perusahaan_id,asal_id)=(t,leg.id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan Penerimaan sudah dibalik';END IF;
  SELECT jsonb_agg(jsonb_build_object('order_item_id',i.baris_pesanan,'product_id',i.produk_id,
   'warehouse_id',v.gudang_id,'label',i.snapshot->>'label','source_unit',i.satuan_input,'base_unit',i.satuan_dasar,
   'quantity',trim_scale(i.jumlah)::text,'base_quantity',trim_scale(i.jumlah_dasar)::text,
   'value_minor',i.nilai_minor::text,'inventory_account',i.akun_persediaan,
   'ratio_source',i.rasio_satuan::text,'ratio_base',i.rasio_dasar::text,'source_snapshot',i.snapshot)ORDER BY i.urutan)
   INTO items FROM lajur.item_penerimaan_barang68 i WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,h.id,v.revisi);
  RETURN jsonb_build_object('receipt_id',h.id,'receipt_version',v.id,'receipt_revision',v.revisi,'receipt_number',h.nomor,
   'order_id',h.pesanan_id,'order_revision',h.revisi_pesanan,'order_version',h.versi_pesanan,
   'source_date',v.tanggal_kendali,'physical_date',v.tanggal_fisik,'supplier',v.snapshot->'supplier',
   'grni_account',v.akun_grni,'warehouse',v.snapshot->'warehouse','stock_leg',leg.id,'items',items);
 END IF;
 SELECT * INTO d FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,(src->>'document_id')::uuid);
 SELECT * INTO e FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id)=(t,d.id)ORDER BY revisi DESC LIMIT 1;
 IF d.id IS NULL OR e.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF e.status<>'aktif'OR(e.id,e.revisi)IS DISTINCT FROM((src->>'version_id')::uuid,(src->>'revision')::integer)
 OR d.jenis IS DISTINCT FROM(CASE kind WHEN'return'THEN'invoice'WHEN'refund'THEN'return'ELSE NULL END)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber Pembelian sudah berubah atau tidak aktif';END IF;
 parent:=e.snapshot->'source';
 SELECT jsonb_agg(i.snapshot||jsonb_build_object('quantity',trim_scale(i.jumlah)::text,'base_quantity',trim_scale(i.jumlah_dasar)::text,
  'value_minor',i.nilai_minor::text)ORDER BY i.urutan)INTO items FROM lajur.item_penyelesaian69 i
  WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,d.id,e.revisi);
 RETURN parent||jsonb_build_object('source_document',d.id,'source_version',e.id,'source_revision',e.revisi,
  'source_number',d.nomor,'source_date',e.tanggal,'credit_account',CASE WHEN d.jenis='return'THEN e.akun ELSE NULL END,
  'source_total_minor',e.total_minor::text,'items',coalesce(items,'[]'::jsonb));
END $$;
REVOKE ALL ON FUNCTION lajur._sumber_penyelesaian69(uuid,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._valuasi_retur69(t uuid,day date,rows jsonb,original uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE old lajur.leg_penyelesaian69%ROWTYPE;k lajur.kebijakan_biaya_stok%ROWTYPE;
 cost_before bigint;physical_before bigint;state jsonb;r jsonb;prior jsonb;balance jsonb;used jsonb;result jsonb:='[]';
 g uuid;product uuid;q numeric;pool_q numeric;pool_v numeric;cost numeric;seen text[]:='{}';pair text;
BEGIN
 SELECT * INTO k FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;
 IF k.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Metode biaya persediaan belum aktif; retur tidak menebak nilai stok';END IF;
 IF original IS NOT NULL THEN
  SELECT * INTO STRICT old FROM lajur.leg_penyelesaian69 WHERE(perusahaan_id,id,jenis)=(t,original,'posting');
  IF old.ordinal_stok IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber retur tidak memiliki jejak stok';END IF;
  PERFORM lajur._batas_biaya29(t,old.tanggal,old.id,'retur_pembelian');
  SELECT ordinal INTO STRICT cost_before FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,dokumen_id,modul,leg)=(t,old.id,'retur_pembelian','masuk');
  physical_before:=old.ordinal_stok;
  FOR prior IN SELECT i.snapshot FROM lajur.item_penyelesaian69 i JOIN lajur.versi_penyelesaian69 v
   ON(v.perusahaan_id,v.dokumen_id,v.revisi)=(i.perusahaan_id,i.dokumen_id,i.revisi)
   WHERE(v.perusahaan_id,v.id)=(t,old.versi_id)LOOP
   balance:=lajur._saldo_transfer25(t,(prior->>'warehouse_id')::uuid,(prior->>'product_id')::uuid,NULL,NULL);
   IF(balance->>'ordinal')::bigint IS DISTINCT FROM old.ordinal_stok THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada aktivitas stok setelah retur asal; koreksi berantai belum tersedia';END IF;
  END LOOP;
 END IF;
 PERFORM lajur._batas_biaya29(t,day,NULL,'retur_pembelian');
 state:=lajur._state_biaya29(t,cost_before);
 FOR r IN SELECT value FROM jsonb_array_elements(rows)LOOP
  g:=(r->>'warehouse_id')::uuid;product:=(r->>'product_id')::uuid;q:=(r->>'base_quantity')::numeric;
  pair:=g::text||'/'||product::text;
  SELECT coalesce(sum((x->>'jumlah')::numeric),0),coalesce(sum((x->>'nilai')::numeric),0)
   INTO pool_q,pool_v FROM jsonb_array_elements(state)x WHERE(x->>'gudang',x->>'produk')=(g::text,product::text);
  IF NOT pair=ANY(seen)THEN
   balance:=lajur._saldo_transfer25(t,g,product,NULL,physical_before);
   IF((balance->>'jumlah')::numeric,(balance->>'nilai')::numeric)IS DISTINCT FROM(pool_q,pool_v)THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Dasar biaya retur tidak cocok dengan ledger stok';END IF;
   IF(balance->>'terakhir')::date>day THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal retur mendahului aktivitas stok; tanggal tidak digeser otomatis';END IF;
   IF original IS NOT NULL AND(lajur._saldo_transfer25(t,g,product,NULL,NULL)->>'ordinal')::bigint>old.ordinal_stok THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Barang tambahan memiliki aktivitas stok setelah retur asal';END IF;
   seen:=array_append(seen,pair);
  END IF;
  IF pool_q<q THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Stok gudang tidak cukup untuk barang yang diretur';END IF;
  used:=lajur._pakai_biaya29(state,g,product,q,k.metode);cost:=(used->>'nilai')::numeric;
  IF cost IS DISTINCT FROM(r->>'value_minor')::bigint THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kredit pemasok berbeda dari biaya stok keluar. Alur selisih biaya belum tersedia; tidak ada perubahan disimpan';END IF;
  state:=used->'sisa';
  result:=result||jsonb_build_array(r||jsonb_build_object('cost_allocation',used->'alokasi',
   'stock_before',jsonb_build_object('quantity',trim_scale(pool_q)::text,'value_minor',pool_v::text),
   'stock_after',jsonb_build_object('quantity',trim_scale(pool_q-q)::text,'value_minor',(pool_v-cost)::text)));
 END LOOP;
 RETURN jsonb_build_object('method',k.metode,'policy_id',k.id,'cost_before',cost_before,'physical_before',physical_before,'items',result);
END $$;
REVOKE ALL ON FUNCTION lajur._valuasi_retur69(uuid,date,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_penyelesaian69(p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE p jsonb:=lajur._perintah_penyelesaian69(p_raw);t uuid;a uuid;role_id oid;kind text:=p->>'kind';
 d lajur.dokumen_penyelesaian69%ROWTYPE;prior lajur.versi_penyelesaian69%ROWTYPE;
 src jsonb;input jsonb;source_line jsonb;row_input jsonb;rows jsonb:='[]';lines jsonb:='[]';old_lines jsonb:='[]';
 account lajur.rekening%ROWTYPE;day date;due date;account_code text;doc uuid:=(p->>'document_id')::uuid;
 used_q numeric;used_v numeric;quantity numeric;base_quantity numeric;value bigint;total numeric:=0;
 periods jsonb;oldperiods jsonb;line_id uuid;credit numeric;valuation jsonb;oldleg lajur.leg_penyelesaian69%ROWTYPE;
BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF t::text IS DISTINCT FROM p->>'company_id'THEN RAISE NO_DATA_FOUND;END IF;
 SELECT * INTO d FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,doc);
 SELECT * INTO prior FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
 IF p->>'action'='create'THEN
  IF d.id IS NOT NULL OR prior.id IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sudah ada; periksa status permintaan';END IF;
 ELSE
  IF d.id IS NULL OR prior.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF d.jenis<>kind OR prior.status<>'aktif'OR prior.revisi<>(p->>'revision')::integer
  OR(d.sumber_id,d.sumber_versi,d.sumber_revisi)IS DISTINCT FROM
    ((p->'source'->>'document_id')::uuid,(p->'source'->>'version_id')::uuid,(p->'source'->>'revision')::integer)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen atau sumber sudah berubah';END IF;
  IF EXISTS(SELECT FROM lajur.dokumen_penyelesaian69 child WHERE(child.perusahaan_id,child.sumber_id)=(t,doc))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen memiliki riwayat lanjutan; tangani transaksi terkait dahulu';END IF;
  IF kind='invoice'AND EXISTS(SELECT FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,tagihan_id)=(t,doc))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan memiliki riwayat pembayaran; pembayaran tidak dipindahkan atau dihapus otomatis';END IF;
  IF EXISTS(SELECT FROM lajur.dokumen_penyelesaian69 later
   JOIN LATERAL(SELECT status FROM lajur.versi_penyelesaian69 z
    WHERE(z.perusahaan_id,z.dokumen_id)=(later.perusahaan_id,later.id)ORDER BY revisi DESC LIMIT 1)latest ON latest.status='aktif'
   WHERE(later.perusahaan_id,later.sumber_id,later.sumber_versi)=(t,d.sumber_id,d.sumber_versi)
   AND later.urutan_sumber>d.urutan_sumber)AND(p->>'action'='delete'OR(p->'input'->'items')IS DISTINCT FROM(prior.payload->'input'->'items')
   OR(p->'input'->>'amount_minor')IS DISTINCT FROM(prior.payload->'input'->>'amount_minor'))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada alokasi sumber berikutnya; koreksi urutan berikut lebih dahulu';END IF;
  oldperiods:=lajur._periode_penerimaan68(t,prior.tanggal);
  SELECT * INTO STRICT oldleg FROM lajur.leg_penyelesaian69 WHERE(perusahaan_id,versi_id,jenis)=(t,prior.id,'posting');
 END IF;
 src:=lajur._sumber_penyelesaian69(t,p);
 input:=CASE WHEN p->>'action'='delete'THEN prior.payload->'input'ELSE p->'input'END;
 day:=(CASE kind WHEN'invoice'THEN input->>'invoice_on'WHEN'return'THEN input->>'returned_on'ELSE input->>'refunded_on'END)::date;
 IF day<(src->>'source_date')::date OR day>(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tanggal asli transaksi; tanggal tidak digeser otomatis';END IF;
 IF prior.id IS NOT NULL AND day<>prior.tanggal THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi memakai tanggal transaksi asal; kejadian baru dicatat terpisah';END IF;
 periods:=lajur._periode_penerimaan68(t,day);
 account_code:=CASE kind WHEN'invoice'THEN input->>'payable_account'WHEN'return'THEN input->>'vendor_credit_account'ELSE input->>'cash_account'END;
 SELECT * INTO account FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,account_code)AND r.aktif
  AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE ch.perusahaan_id=t AND ch.induk_kode=r.kode AND ch.aktif);
 IF account.kode IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun aktif yang dapat diposting';END IF;
 IF kind='invoice'THEN
  IF account.kategori<>'liabilitas'OR account.saldo_normal<>'kredit'
   OR EXISTS(SELECT FROM lajur.versi_penerimaan_barang68 WHERE perusahaan_id=t AND akun_grni=account.kode)
   OR EXISTS(SELECT FROM lajur.akun_kontrol_pemasok68 WHERE(perusahaan_id,kode,peran)=(t,account.kode,'pajak'))THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun utang harus terpisah dari barang belum ditagih dan pajak';END IF;
  due:=nullif(input->>'due_on','')::date;
  IF EXISTS(WITH latest AS(SELECT DISTINCT ON(v.dokumen_id)v.* FROM lajur.versi_penyelesaian69 v WHERE v.perusahaan_id=t ORDER BY v.dokumen_id,v.revisi DESC)
   SELECT FROM latest v JOIN lajur.dokumen_penyelesaian69 h ON(h.perusahaan_id,h.id)=(v.perusahaan_id,v.dokumen_id)
   WHERE h.jenis='invoice'AND h.pemasok_id=(src->'supplier'->>'id')::uuid AND h.id<>doc AND v.status='aktif'
   AND lower(btrim(v.nomor_vendor))=lower(btrim(input->>'vendor_number')))
   OR EXISTS(SELECT FROM lajur.pembelian_barang_stok legacy
    WHERE(legacy.perusahaan_id,legacy.pemasok_id,legacy.jenis)=(t,(src->'supplier'->>'id')::uuid,'masuk')
    AND lower(btrim(legacy.nomor_faktur))=lower(btrim(input->>'vendor_number'))
    AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok inverse
     WHERE(inverse.perusahaan_id,inverse.asal_id)=(legacy.perusahaan_id,legacy.id)))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Nomor faktur pemasok sudah digunakan';END IF;
 ELSIF kind='return'THEN
  IF account.kategori<>'aset'OR account.saldo_normal<>'debit'OR lajur.akun_biaya_terutang_sesuai(t,account.kode,'kas')
   OR lajur.akun_faktur_jasa(t,account.kode,'piutang')OR account.kode=src->>'grni_account'
   OR EXISTS(SELECT FROM lajur.profil_persediaan WHERE perusahaan_id=t AND account.kode IN(akun_persediaan,akun_hpp))
   OR EXISTS(SELECT FROM lajur.akun_kontrol_pemasok68 WHERE(perusahaan_id,kode)=(t,account.kode))THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun kredit pemasok terpisah dari kas, persediaan, piutang pelanggan dan pajak';END IF;
 ELSE
  IF NOT lajur.akun_biaya_terutang_sesuai(t,account.kode,'kas')OR account.kode=src->>'credit_account'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih rekening kas atau bank yang sah';END IF;
 END IF;
 IF kind='refund'THEN
  WITH latest AS(SELECT DISTINCT ON(v.dokumen_id)v.* FROM lajur.versi_penyelesaian69 v WHERE v.perusahaan_id=t ORDER BY v.dokumen_id,v.revisi DESC)
  SELECT coalesce(sum(v.total_minor),0)INTO used_v FROM latest v JOIN lajur.dokumen_penyelesaian69 h ON(h.perusahaan_id,h.id)=(v.perusahaan_id,v.dokumen_id)
   WHERE(h.sumber_id,h.sumber_versi,h.jenis) =((p->'source'->>'document_id')::uuid,(p->'source'->>'version_id')::uuid,'refund')AND h.id<>doc AND v.status='aktif';
  total:=(input->>'amount_minor')::bigint;
  IF total+used_v>(src->>'source_total_minor')::bigint THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Refund melampaui kredit pemasok tersedia';END IF;
  lines:=jsonb_build_array(jsonb_build_object('account',account.kode,'debit_minor',total::text,'credit_minor','0'),
   jsonb_build_object('account',src->>'credit_account','debit_minor','0','credit_minor',total::text));
 ELSE
  FOR row_input IN SELECT x.value FROM jsonb_array_elements(input->'items')x LOOP
   line_id:=(row_input->>'order_item_id')::uuid;quantity:=(row_input->>'quantity')::numeric;
   SELECT x.value INTO source_line FROM jsonb_array_elements(src->'items')x WHERE x.value->>'order_item_id'=line_id::text;
   IF source_line IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Baris bukan milik sumber yang dipilih';END IF;
   WITH latest AS(SELECT DISTINCT ON(v.dokumen_id)v.* FROM lajur.versi_penyelesaian69 v WHERE v.perusahaan_id=t ORDER BY v.dokumen_id,v.revisi DESC)
   SELECT coalesce(sum(i.jumlah),0),coalesce(sum(i.nilai_minor),0)INTO used_q,used_v
    FROM latest v JOIN lajur.dokumen_penyelesaian69 h ON(h.perusahaan_id,h.id)=(v.perusahaan_id,v.dokumen_id)
    JOIN lajur.item_penyelesaian69 i ON(i.perusahaan_id,i.dokumen_id,i.revisi)=(v.perusahaan_id,v.dokumen_id,v.revisi)
    WHERE(h.sumber_id,h.sumber_versi,h.jenis)=((p->'source'->>'document_id')::uuid,(p->'source'->>'version_id')::uuid,kind)
     AND h.id<>doc AND v.status='aktif'AND i.baris_pesanan=line_id;
   value:=lajur._alokasi_sumber69((source_line->>'quantity')::numeric,(source_line->>'value_minor')::bigint,used_q,used_v::bigint,quantity);
   base_quantity:=lajur.konversi_jumlah_stok26(quantity,(source_line->>'ratio_source')::numeric,(source_line->>'ratio_base')::numeric);
   rows:=rows||jsonb_build_array(source_line||jsonb_build_object('quantity',trim_scale(quantity)::text,'base_quantity',trim_scale(base_quantity)::text,
    'value_minor',value::text,'allocated_before',used_q::text,'value_before',used_v::text,
    'remaining_after',trim_scale((source_line->>'quantity')::numeric-used_q-CASE WHEN p->>'action'='delete'THEN 0 ELSE quantity END)::text));
   total:=total+value;
  END LOOP;
  IF kind='invoice'THEN
   lines:=jsonb_build_array(jsonb_build_object('account',src->>'grni_account','debit_minor',total::text,'credit_minor','0'),
    jsonb_build_object('account',account.kode,'debit_minor','0','credit_minor',total::text));
  ELSE
   valuation:=lajur._valuasi_retur69(t,day,rows,oldleg.id);rows:=valuation->'items';
   SELECT coalesce(jsonb_agg(jsonb_build_object('account',z.account_code,'debit_minor','0','credit_minor',z.amount::text)ORDER BY z.account_code),'[]')INTO lines
    FROM(SELECT x->>'inventory_account'account_code,sum((x->>'value_minor')::bigint)::bigint amount
    FROM jsonb_array_elements(rows)x GROUP BY x->>'inventory_account'HAVING sum((x->>'value_minor')::bigint)>0)z;
   IF total>0 THEN lines:=jsonb_build_array(jsonb_build_object('account',account.kode,'debit_minor',total::text,'credit_minor','0'))||lines;END IF;
  END IF;
 END IF;
 IF total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total transaksi melampaui batas jurnal';END IF;
 IF total=0 THEN lines:='[]'::jsonb;END IF;
 IF oldleg.jurnal_id IS NOT NULL THEN
  SELECT jsonb_agg(jsonb_build_object('account',b.akun,'debit_minor',b.kredit::text,'credit_minor',b.debit::text)ORDER BY b.urutan)
   INTO old_lines FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,oldleg.jurnal_id);
 END IF;
 RETURN jsonb_build_object('contract',69,'company_id',t,'actor_id',a,'principal',session_user,'principal_oid',role_id,
  'command',p-'fingerprint','source',src,'input',input,'date',day,'due_on',due,'account',to_jsonb(account),'periods',periods,
  'prior_periods',oldperiods,'prior',CASE WHEN prior.id IS NULL THEN NULL ELSE jsonb_build_object(
   'id',prior.id,'revision',prior.revisi,'date',prior.tanggal,'account',prior.akun,'total_minor',prior.total_minor::text)END,'items',rows,
  'total_minor',total::text,'valuation',valuation-'items','journal_new',lines,'journal_inverse',old_lines,
  'journal',CASE WHEN p->>'action'='delete'THEN old_lines ELSE old_lines||lines END);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_penyelesaian69(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_penyelesaian_pembelian69(p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE s jsonb;items jsonb;lines jsonb;t uuid;
BEGIN
 s:=lajur._snapshot_penyelesaian69(p);t:=(s->>'company_id')::uuid;
 SELECT coalesce(jsonb_agg(jsonb_build_object('order_item_id',i->>'order_item_id','label',i->>'label',
  'unit',i->>'source_unit','quantity',i->>'quantity','base_quantity',i->>'base_quantity',
  'remaining_after',i->>'remaining_after','value_minor',i->>'value_minor')),'[]')INTO items FROM jsonb_array_elements(s->'items')i;
 SELECT coalesce(jsonb_agg(j||jsonb_build_object('label',r.nama)ORDER BY n),'[]')INTO lines
  FROM jsonb_array_elements(s->'journal')WITH ORDINALITY x(j,n)JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(t,j->>'account');
 RETURN jsonb_build_object('fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'),'items',items,'total_minor',s->>'total_minor',
  'journal',lines,'message',CASE WHEN p->>'action'='delete'THEN'Dampak asal dibalik berjejak; bukan retur fisik atau refund otomatis.'
   WHEN p->>'kind'='invoice'THEN'Memindahkan barang belum ditagih menjadi utang pemasok. Stok dan HPP tidak bertambah lagi.'
   WHEN p->>'kind'='return'THEN'Barang keluar dan kredit pemasok tercatat. Faktur, pembayaran dan kas tidak berubah otomatis.'
   ELSE'Catat uang yang benar-benar diterima dari pemasok. Mengurangi kredit pemasok, bukan pendapatan atau pelunasan tagihan otomatis.'END);
END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_penyelesaian_pembelian69(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._jurnal_penyelesaian69(t uuid,a uuid,event uuid,key uuid,s jsonb,original uuid DEFAULT NULL)
RETURNS uuid LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE old lajur.leg_penyelesaian69%ROWTYPE;lines jsonb;
BEGIN
 IF original IS NOT NULL THEN
  SELECT * INTO STRICT old FROM lajur.leg_penyelesaian69 WHERE(perusahaan_id,id)=(t,original);
  IF old.total_minor=0 THEN RETURN NULL;END IF;
  RETURN lajur.balik_jurnal_berjejak(old.jurnal_id,event,key,old.tanggal,'Pembalik Pembelian · '||old.dokumen_id::text);
 END IF;
 IF(s->>'total_minor')::bigint=0 THEN RETURN NULL;END IF;
 SELECT jsonb_agg(jsonb_build_object('akun',x->>'account','debit',(x->>'debit_minor')::bigint,
  'kredit',(x->>'credit_minor')::bigint)ORDER BY x->>'account')INTO lines FROM jsonb_array_elements(s->'journal_new')x;
 IF jsonb_array_length(coalesce(lines,'[]'))<2 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Dampak jurnal Pembelian tidak lengkap';END IF;
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
 VALUES(event,t,a,'Pembelian · '||(s->'command'->>'kind')||' · '||(s->'command'->>'document_id'),lines);
 RETURN lajur.posting_draf(event,1,(s->>'date')::date,key);
END $$;
REVOKE ALL ON FUNCTION lajur._jurnal_penyelesaian69(uuid,uuid,uuid,uuid,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Same canonical request -> PO -> document -> master -> stock-pair -> account
-- order as receiving68. Invoice/refund do not take stock locks or move stock.
CREATE FUNCTION lajur._kunci_penyelesaian69(t uuid,p jsonb)RETURNS void
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE src jsonb;po uuid;doc uuid:=(p->>'document_id')::uuid;event uuid:=(p->>'event_id')::uuid;
 code text;d uuid;n bigint;pair integer;ids uuid[];warehouses uuid[];products uuid[];
BEGIN
 src:=lajur._sumber_penyelesaian69(t,p);po:=(src->>'order_id')::uuid;
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||po::text,0));
 -- Re-read after waiting: the first source read grants no right to write.
 src:=lajur._sumber_penyelesaian69(t,p);
 ids:=ARRAY[event,lajur._kunci_anak_pembelian65(event,doc,'posting69'),lajur._kunci_anak_pembelian65(event,doc,'pembalik69')];
 IF p->>'action'='create'THEN ids:=array_prepend(doc,ids);END IF;
 PERFORM lajur.kunci_dokumen_stok26(t,ids,CASE WHEN p->>'action'='create'THEN ARRAY[]::uuid[]ELSE ARRAY[doc]END);
 FOR d IN SELECT DISTINCT x FROM unnest(ARRAY[doc,(p->>'event_id')::uuid,(p->'source'->>'document_id')::uuid,
  (p->'source'->>'version_id')::uuid,(src->>'receipt_id')::uuid])x WHERE x IS NOT NULL ORDER BY x LOOP
  PERFORM pg_advisory_xact_lock(hashtextextended('lajur/pembelian69/dokumen/'||t::text||'/'||d::text,0));
 END LOOP;
 IF p->>'kind'='return'THEN
  SELECT array_agg(DISTINCT(x->>'warehouse_id')::uuid),array_agg(DISTINCT(x->>'product_id')::uuid)
   INTO warehouses,products FROM jsonb_array_elements(src->'items')x;
  FOR n IN SELECT DISTINCT k FROM(
   SELECT hashtextextended(t::text||x::text,22)k FROM unnest(warehouses)x
   UNION ALL SELECT hashtextextended(t::text||x::text,5)FROM unnest(products)x)v ORDER BY k LOOP
   PERFORM pg_advisory_xact_lock(n);
  END LOOP;
  FOR d IN SELECT unnest(warehouses)ORDER BY 1 LOOP PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,d)FOR UPDATE;END LOOP;
  FOR d IN SELECT unnest(products)ORDER BY 1 LOOP
   PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(t,d)FOR UPDATE;
   PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,d)FOR UPDATE;
  END LOOP;
 END IF;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(src->'supplier'->>'id')::uuid)FOR UPDATE;
 IF p->>'kind'='return'THEN
  FOR pair IN SELECT DISTINCT hashtext(t::text||'/'||g::text||'/'||z::text)k
   FROM unnest(warehouses)g CROSS JOIN unnest(products)z ORDER BY k LOOP
   PERFORM pg_advisory_xact_lock(7146092,pair);
  END LOOP;
 END IF;
 FOR code IN SELECT DISTINCT x FROM unnest(ARRAY[src->>'grni_account',src->>'credit_account',
  p->'input'->>'payable_account',p->'input'->>'vendor_credit_account',p->'input'->>'cash_account',
  (SELECT akun FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1)])x
  UNION SELECT x->>'inventory_account'FROM jsonb_array_elements(src->'items')x WHERE p->>'kind'='return'
  ORDER BY 1 LOOP
  IF code IS NULL THEN CONTINUE;END IF;
  PERFORM 1 FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,code)FOR UPDATE;
 END LOOP;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t AND EXISTS(
  SELECT FROM unnest(ARRAY[(p->'input'->>'invoice_on')::date,(p->'input'->>'returned_on')::date,(p->'input'->>'refunded_on')::date,
   (SELECT tanggal FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1)])x
  WHERE x BETWEEN awal AND akhir)ORDER BY id FOR SHARE;
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_penyelesaian69(uuid,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Both official writers already lock the supplier contact FOR UPDATE. This
-- symmetric deferred guard also covers a legacy direct invoice created after
-- a receipt-backed invoice, without replacing either accounting writer.
CREATE FUNCTION lajur.jaga_nomor_vendor69()RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;supplier uuid;vendor_number text;h lajur.dokumen_penyelesaian69%ROWTYPE;v lajur.versi_penyelesaian69%ROWTYPE;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 IF NEW.perusahaan_id IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan faktur tidak sesuai';END IF;
 IF TG_TABLE_NAME='pembelian_barang_stok'THEN
  IF NEW.jenis<>'masuk'OR EXISTS(SELECT FROM lajur.pembelian_barang_stok z WHERE(z.perusahaan_id,z.asal_id)=(t,NEW.id))THEN RETURN NULL;END IF;
  supplier:=NEW.pemasok_id;vendor_number:=NEW.nomor_faktur;
 ELSE
  SELECT *INTO STRICT h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,NEW.dokumen_id);
  IF h.jenis<>'invoice'THEN RETURN NULL;END IF;
  SELECT *INTO STRICT v FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id)=(t,h.id)ORDER BY revisi DESC LIMIT 1;
  IF v.id<>NEW.id OR v.status<>'aktif'THEN RETURN NULL;END IF;
  supplier:=h.pemasok_id;vendor_number:=v.nomor_vendor;
 END IF;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,supplier)FOR KEY SHARE;
 IF(SELECT count(*)FROM(
  SELECT z.id FROM lajur.pembelian_barang_stok z WHERE(z.perusahaan_id,z.pemasok_id,z.jenis)=(t,supplier,'masuk')
   AND lower(btrim(z.nomor_faktur))=lower(btrim(vendor_number))
   AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok inverse WHERE(inverse.perusahaan_id,inverse.asal_id)=(t,z.id))
  UNION ALL
  SELECT latest.dokumen_id FROM(SELECT DISTINCT ON(x.dokumen_id)x.*FROM lajur.versi_penyelesaian69 x WHERE x.perusahaan_id=t ORDER BY x.dokumen_id,x.revisi DESC)latest
   JOIN lajur.dokumen_penyelesaian69 d ON(d.perusahaan_id,d.id)=(latest.perusahaan_id,latest.dokumen_id)
   WHERE(d.jenis,d.pemasok_id,latest.status)=('invoice',supplier,'aktif')
   AND lower(btrim(latest.nomor_vendor))=lower(btrim(vendor_number))
 )active)>1 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Nomor faktur pemasok sudah digunakan pada tagihan aktif';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_nomor_vendor69()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER nomor_vendor69 AFTER INSERT ON lajur.versi_penyelesaian69
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_nomor_vendor69();
CREATE CONSTRAINT TRIGGER nomor_vendor69 AFTER INSERT ON lajur.pembelian_barang_stok
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_nomor_vendor69();

-- Private candidate writer. Public API grants, canonical adapters and deferred
-- proofs are intentionally not installed until the COMPLETE package passes.
CREATE FUNCTION lajur.simpan_penyelesaian_pembelian69(p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p jsonb:=lajur._perintah_penyelesaian69(p_raw);t uuid;a uuid;oid_role oid;
 doc uuid:=(p->>'document_id')::uuid;event uuid:=(p->>'event_id')::uuid;key uuid:=(p->>'request_id')::uuid;
 prior lajur.versi_penyelesaian69%ROWTYPE;known lajur.versi_penyelesaian69%ROWTYPE;h lajur.dokumen_penyelesaian69%ROWTYPE;
 oldleg lajur.leg_penyelesaian69%ROWTYPE;inverse uuid;incoming uuid;keys uuid[];j_old uuid;j_new uuid;
 s jsonb;input jsonb;src jsonb;row jsonb;idx integer:=0;year integer;seq bigint;number text;ord bigint;
 inverse_stock bigint;incoming_stock bigint;deleted boolean;
BEGIN
 PERFORM lajur.awal_manufaktur28();
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,oid_role FROM lajur._konteks_pemesanan44();
 IF t::text<>p->>'company_id'THEN RAISE NO_DATA_FOUND;END IF;
 IF jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR(p->>'fingerprint')!~'^[0-9a-f]{64}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pratinjau terbaru wajib sebelum Simpan';END IF;
 SELECT * INTO known FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,permintaan_id)=(t,key);
 IF FOUND THEN
  IF(known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p,a,session_user::name,oid_role)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah dipakai dengan isi atau pelaku berbeda';END IF;
  SELECT * INTO STRICT h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,known.dokumen_id);
  RETURN jsonb_build_object('document_id',h.id,'event_id',known.id,'revision',known.revisi,'number',h.nomor,'replayed',true);
 END IF;
 incoming:=lajur._kunci_anak_pembelian65(event,doc,'posting69');inverse:=lajur._kunci_anak_pembelian65(event,doc,'pembalik69');
 keys:=ARRAY[key,lajur._kunci_anak_pembelian65(key,event,'jurnal69'),lajur._kunci_anak_pembelian65(key,event,'balik69')];
 IF(SELECT count(DISTINCT x)FROM unnest(keys)x)<>3 OR incoming=inverse OR incoming IN(doc,event)OR inverse IN(doc,event)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas anak Pembelian bertabrakan';END IF;
 PERFORM lajur.kunci_request_stok26(t,keys);
 SELECT * INTO known FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,permintaan_id)=(t,key);
 IF FOUND THEN
  IF(known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p,a,session_user::name,oid_role)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah dipakai dengan isi atau pelaku berbeda';END IF;
  SELECT * INTO STRICT h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,known.dokumen_id);
  RETURN jsonb_build_object('document_id',h.id,'event_id',known.id,'revision',known.revisi,'number',h.nomor,'replayed',true);
 END IF;
 PERFORM lajur.validasi_request_stok26(t,keys);
 IF NOT lajur.klaim_request_aset_kandidat(key,'penyelesaian69',p,event)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah dipakai jalur lain';END IF;
 PERFORM lajur._kunci_penyelesaian69(t,p);
 s:=lajur._snapshot_penyelesaian69(p);
 IF encode(sha256(convert_to(s::text,'UTF8')),'hex')IS DISTINCT FROM p->>'fingerprint'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dampak atau sisa berubah. Periksa pratinjau terbaru';END IF;
 input:=s->'input';src:=s->'source';deleted:=p->>'action'='delete';
 SELECT * INTO prior FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
 IF prior.id IS NOT NULL THEN
  SELECT * INTO STRICT oldleg FROM lajur.leg_penyelesaian69 WHERE(perusahaan_id,versi_id,jenis)=(t,prior.id,'posting');
  j_old:=lajur._jurnal_penyelesaian69(t,a,inverse,keys[3],s,oldleg.id);
 END IF;
 IF NOT deleted THEN j_new:=lajur._jurnal_penyelesaian69(t,a,incoming,keys[2],s,NULL);END IF;
 SELECT * INTO h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,doc);
 IF h.id IS NULL THEN
  year:=extract(year FROM(s->>'date')::date)::integer;
  INSERT INTO lajur.nomor_penyelesaian69 AS c VALUES(t,p->>'kind',year,1)
   ON CONFLICT(perusahaan_id,jenis,tahun)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO seq;
  number:=CASE p->>'kind'WHEN'invoice'THEN'TP'WHEN'return'THEN'RP'ELSE'RFP'END||'-'||lpad(year::text,4,'0')||'-'||lpad(seq::text,greatest(6,length(seq::text)),'0');
  SELECT coalesce(max(urutan_sumber),0)+1 INTO ord FROM lajur.dokumen_penyelesaian69
   WHERE(perusahaan_id,sumber_id,sumber_versi)=(t,(p->'source'->>'document_id')::uuid,(p->'source'->>'version_id')::uuid);
  INSERT INTO lajur.dokumen_penyelesaian69(perusahaan_id,id,jenis,pemasok_id,sumber_id,sumber_versi,sumber_revisi,
   penerimaan_id,penerimaan_versi,penerimaan_revisi,sumber_internal_id,sumber_internal_versi,sumber_internal_revisi,tahun,urutan,nomor,urutan_sumber)
  VALUES(t,doc,p->>'kind',(src->'supplier'->>'id')::uuid,(p->'source'->>'document_id')::uuid,(p->'source'->>'version_id')::uuid,(p->'source'->>'revision')::integer,
   CASE WHEN p->>'kind'='invoice'THEN(src->>'receipt_id')::uuid END,CASE WHEN p->>'kind'='invoice'THEN(src->>'receipt_version')::uuid END,
   CASE WHEN p->>'kind'='invoice'THEN(src->>'receipt_revision')::integer END,
   CASE WHEN p->>'kind'<>'invoice'THEN(p->'source'->>'document_id')::uuid END,CASE WHEN p->>'kind'<>'invoice'THEN(p->'source'->>'version_id')::uuid END,
   CASE WHEN p->>'kind'<>'invoice'THEN(p->'source'->>'revision')::integer END,year,seq,number,ord);
 ELSE number:=h.nomor;END IF;
 INSERT INTO lajur.versi_penyelesaian69(perusahaan_id,dokumen_id,revisi,id,asal_id,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,
  aksi,status,tanggal,jatuh_tempo,nomor_vendor,akun,total_minor,alasan,payload,snapshot)
 VALUES(t,doc,(p->>'revision')::integer+1,event,prior.id,key,a,session_user,oid_role,p->>'action',CASE WHEN deleted THEN'dihapus'ELSE'aktif'END,
  (s->>'date')::date,(s->>'due_on')::date,input->>'vendor_number',s->'account'->>'kode',(s->>'total_minor')::bigint,p->>'reason',p,s);
 FOR row IN SELECT value FROM jsonb_array_elements(s->'items')LOOP
  idx:=idx+1;
  INSERT INTO lajur.item_penyelesaian69 VALUES(t,doc,(p->>'revision')::integer+1,(row->>'order_item_id')::uuid,idx,
   (row->>'product_id')::uuid,(row->>'warehouse_id')::uuid,row->>'source_unit',row->>'base_unit',
   (row->>'quantity')::numeric,(row->>'base_quantity')::numeric,(row->>'value_minor')::bigint,row->>'inventory_account',row);
 END LOOP;
 IF prior.id IS NOT NULL THEN
  IF p->>'kind'='return'THEN
   INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1)ON CONFLICT(perusahaan_id)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO inverse_stock;
  END IF;
  INSERT INTO lajur.leg_penyelesaian69(perusahaan_id,id,dokumen_id,versi_id,asal_id,jenis,ordinal_stok,tanggal,jurnal_id,permintaan_id,pengguna_id,total_minor,snapshot)
   VALUES(t,inverse,doc,event,oldleg.id,'balik',inverse_stock,oldleg.tanggal,j_old,keys[3],a,oldleg.total_minor,to_jsonb(oldleg));
 END IF;
 IF NOT deleted THEN
  IF p->>'kind'='return'THEN
   INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1)ON CONFLICT(perusahaan_id)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO incoming_stock;
  END IF;
  INSERT INTO lajur.leg_penyelesaian69(perusahaan_id,id,dokumen_id,versi_id,jenis,ordinal_stok,tanggal,jurnal_id,permintaan_id,pengguna_id,total_minor,snapshot)
   VALUES(t,incoming,doc,event,'posting',incoming_stock,(s->>'date')::date,j_new,keys[2],a,(s->>'total_minor')::bigint,s);
 END IF;
 IF p->>'kind'='return'THEN
  IF prior.id IS NOT NULL THEN PERFORM lajur._catat_biaya29(t,'retur_pembelian',inverse,'balik',oldleg.tanggal,lajur._id_biaya29(oldleg.id,'masuk'));END IF;
  IF NOT deleted THEN PERFORM lajur._catat_biaya29(t,'retur_pembelian',incoming,'masuk',(s->>'date')::date,NULL);END IF;
 END IF;
 IF p->>'kind'='invoice'AND p->>'action'='create'THEN
  INSERT INTO lajur.tagihan_pembelian65(perusahaan_id,id,jenis,penerimaan_tagihan_id)VALUES(t,doc,'penerimaan',doc);
 END IF;
 RETURN jsonb_build_object('document_id',doc,'event_id',event,'revision',(p->>'revision')::integer+1,'number',number,'replayed',false);
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_penyelesaian_pembelian69(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Extend the existing AP source registry; payment27 remains the only payable
-- payment writer. No fabricated stock-purchase header or second payment table.
ALTER TABLE lajur.tagihan_pembelian65 ADD COLUMN penerimaan_tagihan_id uuid;
ALTER TABLE lajur.tagihan_pembelian65 ADD CONSTRAINT sumber_penerimaan69
 FOREIGN KEY(perusahaan_id,penerimaan_tagihan_id)REFERENCES lajur.dokumen_penyelesaian69(perusahaan_id,id);
ALTER TABLE lajur.tagihan_pembelian65 DROP CONSTRAINT tagihan_pembelian65_jenis_check;
ALTER TABLE lajur.tagihan_pembelian65 DROP CONSTRAINT tagihan_pembelian65_check;
ALTER TABLE lajur.tagihan_pembelian65 ADD CONSTRAINT tagihan_pembelian65_jenis_check CHECK(jenis IN('stok','aset','penerimaan'));
ALTER TABLE lajur.tagihan_pembelian65 ADD CONSTRAINT tagihan_pembelian65_check CHECK(
 (jenis='stok'AND stok_id=id AND stok_id IS NOT NULL AND aset_dokumen_id IS NULL AND penerimaan_tagihan_id IS NULL)
 OR(jenis='aset'AND aset_dokumen_id=id AND aset_dokumen_id IS NOT NULL AND stok_id IS NULL AND penerimaan_tagihan_id IS NULL)
 OR(jenis='penerimaan'AND penerimaan_tagihan_id=id AND penerimaan_tagihan_id IS NOT NULL AND stok_id IS NULL AND aset_dokumen_id IS NULL));

ALTER FUNCTION lajur._sumber_tagihan_pembelian65(uuid,uuid)RENAME TO _sumber_tagihan_inti68_69;
REVOKE ALL ON FUNCTION lajur._sumber_tagihan_inti68_69(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur._sumber_tagihan_pembelian65(p_t uuid,p_tagihan uuid)
RETURNS TABLE(id uuid,akar_id uuid,nomor text,total bigint,tanggal date,akun_utang text,snapshot jsonb,alokasi_dp bigint)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE h lajur.dokumen_penyelesaian69%ROWTYPE;v lajur.versi_penyelesaian69%ROWTYPE;
BEGIN
 IF NOT EXISTS(SELECT FROM lajur.tagihan_pembelian65 x WHERE(x.perusahaan_id,x.id,x.jenis)=(p_t,p_tagihan,'penerimaan'))THEN
  RETURN QUERY SELECT * FROM lajur._sumber_tagihan_inti68_69(p_t,p_tagihan);RETURN;
 END IF;
 SELECT * INTO STRICT h FROM lajur.dokumen_penyelesaian69 x WHERE(x.perusahaan_id,x.id,x.jenis)=(p_t,p_tagihan,'invoice');
 SELECT * INTO STRICT v FROM lajur.versi_penyelesaian69 x WHERE(x.perusahaan_id,x.dokumen_id)=(p_t,h.id)ORDER BY x.revisi DESC LIMIT 1;
 IF v.status<>'aktif'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan tagihan aktif; tagihan sudah dihapus';END IF;
 RETURN QUERY SELECT h.id,h.id,h.nomor,v.total_minor,v.tanggal,v.akun,
  jsonb_build_object('pemasok',v.snapshot->'source'->'supplier','sumber_tagihan65',jsonb_build_object('jenis','penerimaan','versi',v.id,
   'penerimaan',h.penerimaan_id,'penerimaan_versi',h.penerimaan_versi,'invoice_asli',v.nomor_vendor,'tanggal_invoice',v.tanggal)),0::bigint;
END $$;
REVOKE ALL ON FUNCTION lajur._sumber_tagihan_pembelian65(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

ALTER FUNCTION lajur._kunci_sumber_tagihan_pembelian65(uuid,uuid)RENAME TO _kunci_sumber_tagihan_inti68_69;
REVOKE ALL ON FUNCTION lajur._kunci_sumber_tagihan_inti68_69(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur._kunci_sumber_tagihan_pembelian65(p_t uuid,p_tagihan uuid)RETURNS void
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$DECLARE h lajur.dokumen_penyelesaian69%ROWTYPE;po uuid;d uuid;BEGIN
 IF NOT EXISTS(SELECT FROM lajur.tagihan_pembelian65 WHERE(perusahaan_id,id,jenis)=(p_t,p_tagihan,'penerimaan'))THEN
  PERFORM lajur._kunci_sumber_tagihan_inti68_69(p_t,p_tagihan);RETURN;END IF;
 SELECT * INTO STRICT h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id,jenis)=(p_t,p_tagihan,'invoice');
 SELECT pesanan_id INTO STRICT po FROM lajur.penerimaan_barang68 WHERE(perusahaan_id,id)=(p_t,h.penerimaan_id);
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||p_t::text||'/'||po::text,0));
 FOR d IN SELECT x FROM unnest(ARRAY[h.id,h.penerimaan_id,h.penerimaan_versi])x ORDER BY x LOOP
  PERFORM pg_advisory_xact_lock(hashtextextended('lajur/pembelian69/dokumen/'||p_t::text||'/'||d::text,0));
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_sumber_tagihan_pembelian65(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

ALTER FUNCTION lajur._sumber_nomor_jurnal37(uuid,uuid)RENAME TO _sumber_nomor_jurnal_inti68_69;
REVOKE ALL ON FUNCTION lajur._sumber_nomor_jurnal_inti68_69(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur._sumber_nomor_jurnal37(p_perusahaan uuid,p_jurnal uuid)
RETURNS TABLE(mesin text,peristiwa_id uuid,kaki text,asal_jurnal uuid)
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE old record;l lajur.leg_penyelesaian69%ROWTYPE;h lajur.dokumen_penyelesaian69%ROWTYPE;original uuid;
BEGIN
 SELECT * INTO STRICT old FROM lajur._sumber_nomor_jurnal_inti68_69(p_perusahaan,p_jurnal);
 SELECT * INTO l FROM lajur.leg_penyelesaian69 WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal);
 IF NOT FOUND THEN RETURN QUERY SELECT old.mesin,old.peristiwa_id,old.kaki,old.asal_jurnal;RETURN;END IF;
 IF old.mesin<>'LAMA'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal mempunyai lebih dari satu sumber bisnis';END IF;
 SELECT * INTO STRICT h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(p_perusahaan,l.dokumen_id);
 IF l.asal_id IS NOT NULL THEN SELECT jurnal_id INTO STRICT original FROM lajur.leg_penyelesaian69 WHERE(perusahaan_id,id)=(p_perusahaan,l.asal_id);END IF;
 RETURN QUERY SELECT CASE h.jenis WHEN'invoice'THEN'TP'WHEN'return'THEN'RP'ELSE'RFP'END,l.versi_id,l.jenis,original;
END $$;
REVOKE ALL ON FUNCTION lajur._sumber_nomor_jurnal37(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Narrow additive alternative after AppSec review: retain the existing
-- receiving snapshot, role guard and AP view definitions unchanged. New
-- constraints enforce the additional source dependency atomically at COMMIT.
-- This adds no runtime role, grant, exception to RLS or private-function access.
CREATE FUNCTION lajur.jaga_hubungan_pembelian69()RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;receipt uuid;h lajur.dokumen_penyelesaian69%ROWTYPE;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 IF NEW.perusahaan_id IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan sumber tidak sesuai';END IF;
 IF TG_TABLE_NAME='versi_penerimaan_barang68'THEN receipt:=NEW.dokumen_id;
 ELSE
  SELECT * INTO STRICT h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,NEW.dokumen_id);
  IF h.jenis='invoice'THEN receipt:=h.penerimaan_id;
  ELSE receipt:=(NEW.snapshot->'source'->>'receipt_id')::uuid;END IF;
 END IF;
 IF EXISTS(
  WITH invoices AS(SELECT DISTINCT ON(v.dokumen_id)v.* FROM lajur.versi_penyelesaian69 v
   JOIN lajur.dokumen_penyelesaian69 d ON(d.perusahaan_id,d.id)=(v.perusahaan_id,v.dokumen_id)
   WHERE v.perusahaan_id=t AND d.jenis='invoice'AND d.penerimaan_id=receipt ORDER BY v.dokumen_id,v.revisi DESC),
  received AS(SELECT * FROM lajur.versi_penerimaan_barang68 WHERE(perusahaan_id,dokumen_id)=(t,receipt)ORDER BY revisi DESC LIMIT 1)
  SELECT FROM invoices v JOIN lajur.dokumen_penyelesaian69 d ON(d.perusahaan_id,d.id)=(v.perusahaan_id,v.dokumen_id)
  LEFT JOIN received r ON(r.perusahaan_id,r.id,r.revisi)=(d.perusahaan_id,d.penerimaan_versi,d.penerimaan_revisi)
  WHERE v.status='aktif'AND(r.id IS NULL OR r.status<>'diakui')
 )THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penerimaan sudah ditagih. Tangani tagihan terkait sebelum mengubah atau menghapus sumber';END IF;
 IF EXISTS(
  WITH invoices AS(SELECT DISTINCT ON(v.dokumen_id)v.* FROM lajur.versi_penyelesaian69 v
   JOIN lajur.dokumen_penyelesaian69 d ON(d.perusahaan_id,d.id)=(v.perusahaan_id,v.dokumen_id)
   WHERE v.perusahaan_id=t AND d.jenis='invoice'AND d.penerimaan_id=receipt ORDER BY v.dokumen_id,v.revisi DESC),
  allocated AS(SELECT i.baris_pesanan,sum(i.jumlah)q,sum(i.nilai_minor)amount FROM invoices v
   JOIN lajur.item_penyelesaian69 i ON(i.perusahaan_id,i.dokumen_id,i.revisi)=(v.perusahaan_id,v.dokumen_id,v.revisi)
   WHERE v.status='aktif'GROUP BY i.baris_pesanan),
  received AS(SELECT i.* FROM lajur.item_penerimaan_barang68 i JOIN lajur.versi_penerimaan_barang68 v
   ON(v.perusahaan_id,v.dokumen_id,v.revisi)=(i.perusahaan_id,i.dokumen_id,i.revisi)
   WHERE(i.perusahaan_id,i.dokumen_id)=(t,receipt)AND v.revisi=(SELECT max(revisi)FROM lajur.versi_penerimaan_barang68 WHERE(perusahaan_id,dokumen_id)=(t,receipt)))
  SELECT FROM allocated a LEFT JOIN received r ON r.baris_pesanan=a.baris_pesanan
  WHERE r.baris_pesanan IS NULL OR a.q>r.jumlah OR a.amount>r.nilai_minor
 )THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi tagihan melampaui jumlah atau nilai penerimaan';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_hubungan_pembelian69()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER hubungan_pembelian69 AFTER INSERT ON lajur.versi_penerimaan_barang68
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_hubungan_pembelian69();
CREATE CONSTRAINT TRIGGER hubungan_pembelian69 AFTER INSERT ON lajur.versi_penyelesaian69
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_hubungan_pembelian69();

CREATE FUNCTION lajur.jaga_akun_pembelian69()RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;code text;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 IF NEW.perusahaan_id IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan akun tidak sesuai';END IF;
 code:=CASE TG_TABLE_NAME WHEN'versi_penerimaan_barang68'THEN to_jsonb(NEW)->>'akun_grni'ELSE to_jsonb(NEW)->>'akun'END;
 IF code IS NOT NULL THEN PERFORM 1 FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,code)FOR KEY SHARE;END IF;
 -- VOLATILE: after a lock wait this statement sees the committed competing
 -- role assignment. Every writer takes the same account row before insertion.
 IF EXISTS(SELECT FROM lajur.versi_penerimaan_barang68 r
  JOIN lajur.versi_penyelesaian69 v ON(v.perusahaan_id,v.akun)=(r.perusahaan_id,r.akun_grni)
  JOIN lajur.dokumen_penyelesaian69 h ON(h.perusahaan_id,h.id)=(v.perusahaan_id,v.dokumen_id)
  WHERE r.perusahaan_id=t AND h.jenis='invoice')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun barang belum ditagih dan utang faktur harus terpisah, termasuk historinya';END IF;
 IF EXISTS(SELECT FROM lajur.versi_pajak r
  JOIN lajur.versi_penyelesaian69 v ON(v.perusahaan_id,v.akun)=(r.perusahaan_id,r.akun)
  JOIN lajur.dokumen_penyelesaian69 h ON(h.perusahaan_id,h.id)=(v.perusahaan_id,v.dokumen_id)
  WHERE r.perusahaan_id=t AND h.jenis='invoice')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun pajak dan utang faktur harus terpisah, termasuk historinya';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_akun_pembelian69()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER akun_pembelian69 AFTER INSERT ON lajur.versi_penerimaan_barang68
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_akun_pembelian69();
CREATE CONSTRAINT TRIGGER akun_pembelian69 AFTER INSERT ON lajur.versi_penyelesaian69
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_akun_pembelian69();
CREATE CONSTRAINT TRIGGER akun_pembelian69 AFTER INSERT ON lajur.versi_pajak
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_akun_pembelian69();

-- Separately reviewed narrow nonce adapter. Independent source reconstruction
-- and genuine fixture catalog readback matched every before/after body hash.
-- Unlike the rejected broad patch, this does NOT replace receiving snapshots,
-- role guards or AP views. Only register three new identity sources and one
-- operation label; preserve the complete existing auth/locking algorithm and
-- every pg_proc attribute (owner/signature/ACL/security/search_path included).
DO $nonce_adapter69$
DECLARE sig text;before_hash text;after_hash text;anchor text;replacement text;
 src text;def text;attrs jsonb;observed text;after_attrs jsonb;expr text;
BEGIN
 FOR sig,before_hash,after_hash,anchor,replacement IN VALUES
 ('lajur.cek_identitas_stok26(uuid,uuid[],boolean)',
  '0e093677371dfad6d0cda2389b550649d48bbe3f18e2e7daa5b6e53b0926a09c','fd43502001fdcd10e305648a2f56aac64622a3cbe55253b0bbffa3b62c164205',
  $a$   UNION ALL SELECT id FROM lajur.leg_penerimaan_barang68 WHERE perusahaan_id=p_t$a$,
  $r$   UNION ALL SELECT id FROM lajur.leg_penerimaan_barang68 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.dokumen_penyelesaian69 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.versi_penyelesaian69 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.leg_penyelesaian69 WHERE perusahaan_id=p_t$r$),
 ('lajur.cek_kunci_transfer(uuid,uuid[])',
  '5a05cb41cc309a4c052138d67eeae3f3028872cada611cdd9edc601ece4e8e21','290846a4c4918e91f1e3741e6ad25b8e0d1323dc5c1077259bda8bdd7aee682b',
  $a$ IF EXISTS(SELECT FROM lajur.leg_penerimaan_barang68$a$,
  $r$ IF EXISTS(SELECT FROM lajur.versi_penyelesaian69 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.leg_penyelesaian69 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.leg_penerimaan_barang68$r$),
 ('lajur._mulai_request_keuangan_aset62(uuid,text,jsonb,uuid)',
  'b9ef85bb22a9cfe3b6080bcaadf9e0a13dd67d18e2547a72cc0595967815c332','0330f87e4ce32a44a1f4c7fb382f7bd93f6c864e3a999dc0932ca45fc4a015f1',
  $a$'posting_susut','koreksi_susut','profil_akun')$a$,
  $r$'posting_susut','koreksi_susut','profil_akun','penyelesaian69')$r$)
 LOOP
  SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc'INTO STRICT src,def,attrs
   FROM pg_proc p WHERE p.oid=to_regprocedure(sig)AND p.proowner='lajur_pilot_owner'::regrole AND p.proconfig=ARRAY['search_path=pg_catalog'];
  IF encode(sha256(convert_to(src,'UTF8')),'hex')<>before_hash
   OR(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 OR(length(def)-length(replace(def,src,'')))/length(src)<>1 THEN
   RAISE EXCEPTION 'Exact source68 nonce definition differs: %',sig;END IF;
  EXECUTE replace(def,src,replace(src,anchor,replacement));
  SELECT p.prosrc,to_jsonb(p)-'prosrc'INTO STRICT observed,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure(sig);
  IF encode(sha256(convert_to(observed,'UTF8')),'hex')<>after_hash OR after_attrs IS DISTINCT FROM attrs THEN
   RAISE EXCEPTION 'Nonce adapter changed unrelated attributes: %',sig;END IF;
 END LOOP;
 SELECT pg_get_expr(conbin,conrelid)INTO STRICT expr FROM pg_constraint
  WHERE conrelid='lajur.request_aset_kandidat'::regclass AND conname='request_aset_kandidat_jalur_check';
 IF encode(sha256(convert_to(expr,'UTF8')),'hex')<>'4c6d3479296f4b8ded7b64cbe1e287e4024e842d83b7751c124289cfe636b76b'THEN
  RAISE EXCEPTION 'Exact source68 request-kind constraint differs';END IF;
 ALTER TABLE lajur.request_aset_kandidat DROP CONSTRAINT request_aset_kandidat_jalur_check;
 EXECUTE 'ALTER TABLE lajur.request_aset_kandidat ADD CONSTRAINT request_aset_kandidat_jalur_check CHECK(('||expr||')OR jalur=''penyelesaian69'')';
END $nonce_adapter69$;

-- User approval 9Dec: validate the new journal/tenant proof on a disposable
-- synthetic fixture first. No direct table/helper grant or Beta write here.
CREATE FUNCTION lajur.jaga_bukti_penyelesaian69()RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;event uuid;h lajur.dokumen_penyelesaian69%ROWTYPE;
 v lajur.versi_penyelesaian69%ROWTYPE;previous lajur.versi_penyelesaian69%ROWTYPE;
 oldleg lajur.leg_penyelesaian69%ROWTYPE;l lajur.leg_penyelesaian69%ROWTYPE;
 expected jsonb;actual jsonb;items jsonb;count_post bigint;count_inverse bigint;
BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF NEW.perusahaan_id IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan bukti tidak sesuai';END IF;
 IF TG_TABLE_NAME='versi_penyelesaian69'THEN event:=NEW.id;
 ELSIF TG_TABLE_NAME='leg_penyelesaian69'THEN event:=NEW.versi_id;
 ELSIF TG_TABLE_NAME='item_penyelesaian69'THEN
  SELECT id INTO STRICT event FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id,revisi)=(t,NEW.dokumen_id,NEW.revisi);
 ELSE
  SELECT id INTO STRICT event FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id,revisi)=(t,NEW.id,1);
 END IF;
 SELECT * INTO STRICT v FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,id)=(t,event);
 SELECT * INTO STRICT h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,v.dokumen_id);
 IF(v.pengguna_id,v.prinsipal,v.prinsipal_oid)IS DISTINCT FROM(a,session_user::name,role_id)
 OR(v.payload->>'company_id',v.payload->>'event_id',v.payload->>'document_id',v.payload->>'kind',v.payload->>'action',v.payload->>'reason')
  IS DISTINCT FROM(t::text,v.id::text,h.id::text,h.jenis,v.aksi,v.alasan)
 OR(v.payload->>'revision')::integer+1<>v.revisi
 OR v.snapshot->'command'IS DISTINCT FROM v.payload-'fingerprint'
 OR v.payload->>'fingerprint'IS DISTINCT FROM encode(sha256(convert_to(v.snapshot::text,'UTF8')),'hex')
 OR(v.snapshot->>'company_id',v.snapshot->>'actor_id',v.snapshot->>'principal',(v.snapshot->>'principal_oid')::oid)
  IS DISTINCT FROM(t::text,a::text,session_user::text,role_id)
 OR(v.tanggal,v.akun,v.total_minor)IS DISTINCT FROM((v.snapshot->>'date')::date,v.snapshot->'account'->>'kode',(v.snapshot->>'total_minor')::bigint)
 OR h.pemasok_id IS DISTINCT FROM(v.snapshot->'source'->'supplier'->>'id')::uuid
 OR(h.sumber_id,h.sumber_versi,h.sumber_revisi)IS DISTINCT FROM
  ((v.payload->'source'->>'document_id')::uuid,(v.payload->'source'->>'version_id')::uuid,(v.payload->'source'->>'revision')::integer)
 OR(v.aksi<>'delete'AND v.snapshot->'input'IS DISTINCT FROM v.payload->'input')
 OR NOT EXISTS(SELECT FROM lajur.request_aset_kandidat r WHERE(r.perusahaan_id,r.permintaan_id,r.pengguna_id,r.jalur,r.payload,r.hasil_id)
  =(t,v.permintaan_id,a,'penyelesaian69',v.payload,v.id))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti perintah Pembelian tidak sesuai pengguna, sumber atau perhitungan';END IF;
 IF v.revisi>1 THEN
  SELECT * INTO STRICT previous FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id,revisi)=(t,h.id,v.revisi-1);
  IF v.asal_id IS DISTINCT FROM previous.id OR previous.status<>'aktif'OR v.tanggal<>previous.tanggal THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hubungan koreksi Pembelian tidak sesuai';END IF;
  SELECT * INTO STRICT oldleg FROM lajur.leg_penyelesaian69 WHERE(perusahaan_id,versi_id,jenis)=(t,previous.id,'posting');
 END IF;
 SELECT coalesce(jsonb_agg(i.snapshot ORDER BY i.urutan),'[]')INTO items FROM lajur.item_penyelesaian69 i
  WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,h.id,v.revisi);
 IF items IS DISTINCT FROM v.snapshot->'items'OR EXISTS(
  SELECT FROM lajur.item_penyelesaian69 i WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,h.id,v.revisi)
  AND(i.baris_pesanan,i.produk_id,i.gudang_id,i.satuan,i.satuan_dasar,i.jumlah,i.jumlah_dasar,i.nilai_minor,i.akun_persediaan)
  IS DISTINCT FROM((i.snapshot->>'order_item_id')::uuid,(i.snapshot->>'product_id')::uuid,(i.snapshot->>'warehouse_id')::uuid,
   i.snapshot->>'source_unit',i.snapshot->>'base_unit',(i.snapshot->>'quantity')::numeric,(i.snapshot->>'base_quantity')::numeric,
   (i.snapshot->>'value_minor')::bigint,i.snapshot->>'inventory_account'))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rincian Pembelian berbeda dari snapshot sumber';END IF;
 IF h.jenis<>'refund'AND coalesce((SELECT sum(i.nilai_minor)FROM lajur.item_penyelesaian69 i
  WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,h.id,v.revisi)),0)<>v.total_minor THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah rincian Pembelian tidak sesuai total';END IF;
 SELECT count(*)FILTER(WHERE jenis='posting'),count(*)FILTER(WHERE jenis='balik')INTO count_post,count_inverse
  FROM lajur.leg_penyelesaian69 WHERE(perusahaan_id,versi_id)=(t,v.id);
 IF count_post<>(CASE WHEN v.status='aktif'THEN 1 ELSE 0 END)OR count_inverse<>(CASE WHEN v.revisi>1 THEN 1 ELSE 0 END)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah kaki jurnal Pembelian tidak sesuai tindakan';END IF;
 FOR l IN SELECT * FROM lajur.leg_penyelesaian69 WHERE(perusahaan_id,versi_id)=(t,v.id)LOOP
  IF(l.dokumen_id,l.pengguna_id)IS DISTINCT FROM(h.id,a)
  OR(l.jenis='balik'AND(l.asal_id,l.tanggal,l.total_minor)IS DISTINCT FROM(oldleg.id,oldleg.tanggal,oldleg.total_minor))
  OR(l.jenis='posting'AND(l.tanggal,l.total_minor)IS DISTINCT FROM(v.tanggal,v.total_minor))
  OR(l.jenis='posting'AND l.snapshot IS DISTINCT FROM v.snapshot)
  OR(l.jenis='balik'AND l.snapshot IS DISTINCT FROM to_jsonb(oldleg))
  OR(h.jenis='return')IS DISTINCT FROM(l.ordinal_stok IS NOT NULL)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kaki jurnal atau stok Pembelian tidak sesuai sumber';END IF;
  expected:=CASE l.jenis WHEN'posting'THEN v.snapshot->'journal_new'ELSE v.snapshot->'journal_inverse'END;
  SELECT coalesce(jsonb_agg(jsonb_build_array(x->>'account',(x->>'debit_minor')::bigint,(x->>'credit_minor')::bigint)
   ORDER BY x->>'account',(x->>'debit_minor')::bigint,(x->>'credit_minor')::bigint),'[]')INTO expected
   FROM jsonb_array_elements(expected)x WHERE(x->>'debit_minor')::bigint<>0 OR(x->>'credit_minor')::bigint<>0;
  SELECT coalesce(jsonb_agg(jsonb_build_array(b.akun,b.debit,b.kredit)ORDER BY b.akun,b.debit,b.kredit),'[]')INTO actual
   FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,l.jurnal_id);
  IF actual IS DISTINCT FROM expected OR(l.total_minor>0 AND NOT EXISTS(
   SELECT FROM lajur.jurnal j JOIN lajur.audit_posting z ON(z.perusahaan_id,z.jurnal_id)=(j.perusahaan_id,j.id)
   WHERE(j.perusahaan_id,j.id,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf,z.pengguna_id)
    =(t,l.id,l.permintaan_id,a,l.id,1,a)))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal kanonis Pembelian berbeda dari dampak yang dikonfirmasi';END IF;
 END LOOP;
 IF h.jenis='invoice'AND NOT EXISTS(SELECT FROM lajur.tagihan_pembelian65
  WHERE(perusahaan_id,id,jenis,penerimaan_tagihan_id)=(t,h.id,'penerimaan',h.id))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Tagihan harus terdaftar tepat sekali pada sumber pembayaran bersama';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_bukti_penyelesaian69()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
DO $proof69$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['dokumen_penyelesaian69','versi_penyelesaian69','item_penyelesaian69','leg_penyelesaian69']LOOP
  EXECUTE format('CREATE CONSTRAINT TRIGGER bukti_penyelesaian69 AFTER INSERT ON lajur.%I DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_bukti_penyelesaian69()',n);
 END LOOP;
END $proof69$;

-- User explicitly approved this shared-engine scope (9 Dec), fixture first.
-- Add a source adapter only: valuation algorithms and old dispatch stay intact.
DO $return_bridge69$
DECLARE src text;def text;anchor text;replacement text;expr text;
BEGIN
 IF(SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc
  WHERE oid=to_regprocedure('lajur.jaga_dokumen_biaya29()'))
  IS DISTINCT FROM'01bb811fbc1d9d3e0d719203eeba24e6f0a4c4722078c9d500908c57b5a11c24'
 OR(SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc
  WHERE oid=to_regprocedure('lajur._generasi_biaya29(uuid,text,uuid,text,bigint)'))
  IS DISTINCT FROM'5742aafa866f566156efc1de08208c246ff28f5106c9fd0a271a74f8467c3e2c'THEN
  RAISE EXCEPTION 'Exact68 canonical cost dispatch required';END IF;
 SELECT pg_get_viewdef('lajur.dokumen_fisik_stok'::regclass,true)INTO src;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.dokumen_fisik_stok WITH(security_barrier=true)AS '||rtrim(src,E';\n ')||$v$
 UNION ALL SELECT l.perusahaan_id,l.ordinal_stok,'retur_pembelian'::text,l.id,l.tanggal
 FROM lajur.leg_penyelesaian69 l JOIN lajur.dokumen_penyelesaian69 h
 ON(h.perusahaan_id,h.id)=(l.perusahaan_id,l.dokumen_id)
 WHERE h.jenis='return'AND l.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())$v$;
 SELECT pg_get_viewdef('lajur.peristiwa_stok'::regclass,true)INTO src;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.peristiwa_stok WITH(security_barrier=true)AS '||rtrim(src,E';\n ')||$v$
 UNION ALL SELECT l.perusahaan_id,i.gudang_id,i.produk_id,l.tanggal,0::integer,l.id,h.id,l.jurnal_id,h.nomor,v.revisi,
 'retur_pembelian_'||l.jenis,CASE WHEN l.jenis='balik'THEN i.jumlah_dasar ELSE-i.jumlah_dasar END,
 CASE WHEN l.jenis='balik'THEN i.nilai_minor::numeric ELSE-i.nilai_minor::numeric END,
 i.akun_persediaan,i.snapshot,original_version.snapshot->'source'->'warehouse',l.waktu,1::smallint,l.ordinal_stok,'retur_pembelian'::text
 FROM lajur.leg_penyelesaian69 l JOIN lajur.dokumen_penyelesaian69 h ON(h.perusahaan_id,h.id)=(l.perusahaan_id,l.dokumen_id)
 JOIN lajur.versi_penyelesaian69 v ON(v.perusahaan_id,v.id)=(l.perusahaan_id,l.versi_id)
 LEFT JOIN lajur.leg_penyelesaian69 original_leg ON(original_leg.perusahaan_id,original_leg.id)=(l.perusahaan_id,l.asal_id)
 JOIN lajur.versi_penyelesaian69 original_version ON(original_version.perusahaan_id,original_version.id)=(l.perusahaan_id,coalesce(original_leg.versi_id,l.versi_id))
 JOIN lajur.item_penyelesaian69 i ON(i.perusahaan_id,i.dokumen_id,i.revisi)=(h.perusahaan_id,h.id,original_version.revisi)
 WHERE h.jenis='return'AND l.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())$v$;
 SELECT pg_get_expr(conbin,conrelid)INTO STRICT expr FROM pg_constraint
 WHERE conrelid='lajur.dokumen_biaya_stok'::regclass AND conname='dokumen_biaya_stok_modul_check';
 ALTER TABLE lajur.dokumen_biaya_stok DROP CONSTRAINT dokumen_biaya_stok_modul_check;
 EXECUTE 'ALTER TABLE lajur.dokumen_biaya_stok ADD CONSTRAINT dokumen_biaya_stok_modul_check CHECK(('||expr||')OR modul=''retur_pembelian'')';
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.jaga_dokumen_biaya29()');
 anchor:=$a$ IF d.modul='penerimaan' THEN$a$;
 replacement:=$r$ IF d.modul='retur_pembelian'THEN
 SELECT l.tanggal,CASE WHEN l.jenis='balik'THEN lajur._id_biaya29(l.asal_id,'masuk')ELSE NULL END,
 CASE WHEN l.jenis='balik'THEN'balik'ELSE'masuk'END INTO STRICT day,parent,leg
 FROM lajur.leg_penyelesaian69 l JOIN lajur.dokumen_penyelesaian69 h ON(h.perusahaan_id,h.id)=(l.perusahaan_id,l.dokumen_id)
 WHERE(l.perusahaan_id,l.id,h.jenis)=(d.perusahaan_id,d.dokumen_id,'return');
 ELSIF d.modul='penerimaan' THEN$r$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Cost proof68 anchor differs';END IF;
 EXECUTE replace(def,anchor,replacement);
END $return_bridge69$;

ALTER FUNCTION lajur._generasi_biaya29(uuid,text,uuid,text,bigint)RENAME TO _generasi_biaya_inti68_69;
REVOKE ALL ON FUNCTION lajur._generasi_biaya_inti68_69(uuid,text,uuid,text,bigint)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur._generasi_biaya29(p_t uuid,p_mod text,p_doc uuid,p_leg text,p_n bigint)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE h lajur.leg_penyelesaian69%ROWTYPE;revision integer;method text;moves jsonb;
BEGIN
 IF p_mod<>'retur_pembelian'THEN RETURN lajur._generasi_biaya_inti68_69(p_t,p_mod,p_doc,p_leg,p_n);END IF;
 SELECT l.*INTO STRICT h FROM lajur.leg_penyelesaian69 l JOIN lajur.dokumen_penyelesaian69 d
 ON(d.perusahaan_id,d.id)=(l.perusahaan_id,l.dokumen_id)WHERE(l.perusahaan_id,l.id,d.jenis)=(p_t,p_doc,'return');
 IF p_leg IS DISTINCT FROM(CASE h.jenis WHEN'balik'THEN'balik'ELSE'masuk'END)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kaki biaya Retur tidak sesuai';END IF;
 IF h.jenis='balik'THEN RETURN lajur._rencana_balik_biaya29(p_t,lajur._id_biaya29(h.asal_id,'masuk'),p_n);END IF;
 SELECT v.revisi INTO STRICT revision FROM lajur.versi_penyelesaian69 v WHERE(v.perusahaan_id,v.id)=(p_t,h.versi_id);
 SELECT metode INTO STRICT method FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=p_t;
 SELECT jsonb_agg(jsonb_build_object('aksi','pakai','gudang',i.gudang_id,'produk',i.produk_id,
  'jumlah',trim_scale(i.jumlah_dasar)::text)ORDER BY i.urutan)INTO moves
 FROM lajur.item_penyelesaian69 i WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(p_t,h.dokumen_id,revision);
 IF moves IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rincian sumber Retur tidak lengkap';END IF;
 RETURN lajur._rencana_biaya29(lajur._id_biaya29(p_doc,p_leg),p_n,h.tanggal,method,lajur._state_biaya29(p_t,p_n),moves);
END $$;
REVOKE ALL ON FUNCTION lajur._generasi_biaya29(uuid,text,uuid,text,bigint)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
