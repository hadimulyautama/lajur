-- Private immutable input boundary. No stock, lot, journal or policy mutation.
-- Depends on scalar68 and pure lot planner72. Root owns install order and ACL seal.
SET LOCAL ROLE lajur_pilot_owner;

-- Input only (not command). Returns the exact argument shape of canonical30.
-- Lots and operational attribution are validated but NEVER enter book costing.
CREATE FUNCTION lajur._isian_konversi_lot72(p jsonb) RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE k text;r jsonb;l jsonb;a jsonb;s jsonb;op jsonb;outrow jsonb;
 wh uuid;product uuid;ident uuid;lot uuid;side_id uuid;d date;rev integer;
 qty numeric;q numeric;amount bigint;cost_total numeric:=0;side_total numeric:=0;ops_total numeric:=0;
 bahan jsonb:='[]';biaya jsonb:='[]';samping jsonb:='[]';seen_lots uuid[];output_ids uuid[];
 side_ids uuid[]:=ARRAY[]::uuid[];zero_side_ids uuid[]:=ARRAY[]::uuid[];seen_ops uuid[]:=ARRAY[]::uuid[];
 allocations integer:=0;positive_material boolean:=false;basis text;ref text;unit text;
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR octet_length(p::text)>262144
 OR NOT(p?&ARRAY['warehouse_id','date','manufactured_product_id','formula_revision','reference','output','materials','process_costs','byproducts','book_allocation_basis'])
 OR p-ARRAY['warehouse_id','date','manufactured_product_id','formula_revision','reference','output','materials','process_costs','byproducts','book_allocation_basis','operational_allocation']::text[]<>'{}'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom isian konversi lot tidak lengkap atau tidak dikenal';END IF;
 FOREACH k IN ARRAY ARRAY['warehouse_id','date','manufactured_product_id','reference','book_allocation_basis']LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, tanggal dan teks konversi harus berupa teks';END IF;
 END LOOP;
 wh:=lajur._id_penerimaan68(p->>'warehouse_id');product:=lajur._id_penerimaan68(p->>'manufactured_product_id');
 d:=lajur._tanggal_penerimaan68(p->>'date');ref:=lajur._teks_penerimaan68(p->>'reference',240,false);
 IF jsonb_typeof(p->'formula_revision')IS DISTINCT FROM'number'OR p->>'formula_revision'!~'^[1-9][0-9]{0,6}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Revisi formula harus berupa bilangan bulat positif';END IF;
 rev:=(p->>'formula_revision')::integer;
 IF rev>1000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Revisi formula melampaui batas';END IF;
 outrow:=p->'output';
 IF jsonb_typeof(outrow)IS DISTINCT FROM'object'OR NOT(outrow?&ARRAY['quantity','unit'])
 OR outrow-ARRAY['quantity','unit']::text[]<>'{}'::jsonb
 OR jsonb_typeof(outrow->'quantity')IS DISTINCT FROM'string'OR outrow->>'quantity'!~'^(0|[1-9][0-9]{0,9})([.][0-9]{1,6})?$'
 OR jsonb_typeof(outrow->'unit')IS DISTINCT FROM'string'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi jumlah aktual dan satuan hasil utama';END IF;
 qty:=lajur._jumlah_lot72(outrow->>'quantity',false);unit:=lajur._teks_penerimaan68(outrow->>'unit',80,true);
 IF jsonb_typeof(p->'materials')IS DISTINCT FROM'array'OR jsonb_typeof(p->'process_costs')IS DISTINCT FROM'array'
 OR jsonb_typeof(p->'byproducts')IS DISTINCT FROM'array'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bahan, biaya dan hasil samping harus berupa daftar';END IF;
 IF jsonb_array_length(p->'materials')NOT BETWEEN 1 AND 20 OR jsonb_array_length(p->'process_costs')>20 OR jsonb_array_length(p->'byproducts')>20 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi 1 sampai 20 bahan serta maksimal 20 biaya dan 20 hasil samping';END IF;
 -- WITH ORDINALITY is deliberately unnecessary here: append preserves every
 -- raw array ordinal before canonical30 aggregates repeated SKU inputs.
 FOR r IN SELECT value FROM jsonb_array_elements(p->'materials')LOOP
  IF jsonb_typeof(r)IS DISTINCT FROM'object'OR NOT(r?&ARRAY['product_id','unit','quantity','lots'])
  OR r-ARRAY['product_id','unit','quantity','lots']::text[]<>'{}'::jsonb
  OR jsonb_typeof(r->'product_id')IS DISTINCT FROM'string'OR jsonb_typeof(r->'unit')IS DISTINCT FROM'string'
  OR jsonb_typeof(r->'quantity')IS DISTINCT FROM'string'OR r->>'quantity'!~'^(0|[1-9][0-9]{0,9})([.][0-9]{1,6})?$'
  OR jsonb_typeof(r->'lots')IS DISTINCT FROM'array'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Baris bahan hanya menerima produk, satuan, jumlah dan pilihan lot';END IF;
  ident:=lajur._id_penerimaan68(r->>'product_id');PERFORM lajur._teks_penerimaan68(r->>'unit',80,true);
  q:=lajur._jumlah_lot72(r->>'quantity',true);positive_material:=positive_material OR q>0;
  IF(q=0)IS DISTINCT FROM(jsonb_array_length(r->'lots')=0)THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bahan positif wajib memiliki alokasi lot; bahan nol tidak memakai lot';END IF;
  allocations:=allocations+jsonb_array_length(r->'lots');
  IF allocations>100 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Maksimal 100 alokasi lot per konversi';END IF;
  seen_lots:=ARRAY[]::uuid[];
  FOR l IN SELECT value FROM jsonb_array_elements(r->'lots')LOOP
   IF jsonb_typeof(l)IS DISTINCT FROM'object'OR NOT(l?&ARRAY['lot_id','revision','quantity_base'])
   OR l-ARRAY['lot_id','revision','quantity_base']::text[]<>'{}'::jsonb
   OR jsonb_typeof(l->'lot_id')IS DISTINCT FROM'string'
   OR jsonb_typeof(l->'quantity_base')IS DISTINCT FROM'string'OR l->>'quantity_base'!~'^(0|[1-9][0-9]{0,9})([.][0-9]{1,6})?$'
   OR jsonb_typeof(l->'revision')IS DISTINCT FROM'number'OR l->>'revision'!~'^[1-9][0-9]{0,6}$'THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilihan lot hanya menerima identitas, revisi dan jumlah dasar';END IF;
   lot:=lajur._id_penerimaan68(l->>'lot_id');PERFORM lajur._jumlah_lot72(l->>'quantity_base',false);
   IF(l->>'revision')::integer>1000000 OR lot=ANY(seen_lots)THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Lot harus unik dalam satu baris dan memakai revisi sah';END IF;
   seen_lots:=array_append(seen_lots,lot);
  END LOOP;
  bahan:=bahan||jsonb_build_array(jsonb_build_object('produk',ident,'satuan',r->>'unit','jumlah',trim_scale(q)::text));
 END LOOP;
 IF NOT positive_material THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Konversi memerlukan sedikitnya satu bahan positif';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(p->'process_costs')LOOP
  IF jsonb_typeof(r)IS DISTINCT FROM'object'OR NOT(r?&ARRAY['account','amount_minor'])
  OR r-ARRAY['account','amount_minor']::text[]<>'{}'::jsonb OR jsonb_typeof(r->'account')IS DISTINCT FROM'string'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Baris biaya hanya menerima akun dan nilai minor';END IF;
  PERFORM lajur._teks_penerimaan68(r->>'account',240,true);amount:=lajur._nilai_lot72(r->'amount_minor');
  IF amount IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai biaya aktual wajib diisi; nol harus eksplisit';END IF;
  cost_total:=cost_total+amount;
  IF cost_total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total biaya melampaui batas jurnal';END IF;
  biaya:=biaya||jsonb_build_array(jsonb_build_object('akun',r->>'account','nilai',amount));
 END LOOP;
 output_ids:=ARRAY[product];
 basis:=lajur._teks_penerimaan68(p->>'book_allocation_basis',480,jsonb_array_length(p->'byproducts')>0);
 FOR r IN SELECT value FROM jsonb_array_elements(p->'byproducts')LOOP
  IF jsonb_typeof(r)IS DISTINCT FROM'object'OR NOT(r?&ARRAY['product_id','unit','quantity','book_value_minor'])
  OR r-ARRAY['product_id','unit','quantity','book_value_minor']::text[]<>'{}'::jsonb
  OR jsonb_typeof(r->'product_id')IS DISTINCT FROM'string'OR jsonb_typeof(r->'unit')IS DISTINCT FROM'string'
  OR jsonb_typeof(r->'quantity')IS DISTINCT FROM'string'OR r->>'quantity'!~'^(0|[1-9][0-9]{0,9})([.][0-9]{1,6})?$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Baris hasil samping tidak sesuai kontrak buku';END IF;
  ident:=lajur._id_penerimaan68(r->>'product_id');PERFORM lajur._teks_penerimaan68(r->>'unit',80,true);
  q:=lajur._jumlah_lot72(r->>'quantity',true);amount:=lajur._nilai_lot72(r->'book_value_minor');
  IF ident=ANY(output_ids)OR amount IS NULL OR(q=0 AND amount<>0)THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='SKU hasil harus berbeda; hasil nol wajib bernilai buku nol';END IF;
  output_ids:=array_append(output_ids,ident);side_ids:=array_append(side_ids,ident);
  IF q=0 THEN zero_side_ids:=array_append(zero_side_ids,ident);END IF;
  side_total:=side_total+amount;
  IF side_total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total nilai hasil samping melampaui batas jurnal';END IF;
  samping:=samping||jsonb_build_array(jsonb_build_object('produk',ident,'satuan',r->>'unit','jumlah',trim_scale(q)::text,'nilai',amount));
 END LOOP;
 op:=p->'operational_allocation';
 IF op IS NOT NULL AND op IS DISTINCT FROM'null'::jsonb THEN
  IF jsonb_typeof(op)IS DISTINCT FROM'object'OR NOT(op?&ARRAY['basis','side_values'])
  OR op-ARRAY['basis','side_values']::text[]<>'{}'::jsonb OR jsonb_typeof(op->'basis')IS DISTINCT FROM'string'
  OR jsonb_typeof(op->'side_values')IS DISTINCT FROM'array'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alokasi operasional harus memiliki dasar dan daftar nilai hasil samping';END IF;
  PERFORM lajur._teks_penerimaan68(op->>'basis',480,true);
  IF jsonb_array_length(op->'side_values')<>cardinality(side_ids)THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alokasi operasional memuat setiap hasil samping tepat sekali';END IF;
  FOR s IN SELECT value FROM jsonb_array_elements(op->'side_values')LOOP
   IF jsonb_typeof(s)IS DISTINCT FROM'object'OR NOT(s?&ARRAY['product_id','amount_minor'])
   OR s-ARRAY['product_id','amount_minor']::text[]<>'{}'::jsonb OR jsonb_typeof(s->'product_id')IS DISTINCT FROM'string'THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Baris alokasi operasional tidak sesuai';END IF;
   side_id:=lajur._id_penerimaan68(s->>'product_id');amount:=lajur._nilai_lot72(s->'amount_minor');
   IF NOT(side_id=ANY(side_ids))OR side_id=ANY(seen_ops)OR amount IS NULL OR(side_id=ANY(zero_side_ids)AND amount<>0)THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas dan nilai hasil samping operasional tidak sesuai';END IF;
   seen_ops:=array_append(seen_ops,side_id);ops_total:=ops_total+amount;
   IF ops_total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total alokasi operasional melampaui batas';END IF;
  END LOOP;
 END IF;
 -- Source ratios, capacities, per-SKU base-quantity totals, book side-total
 -- versus canonical cost and operational side-total versus known lot cost
 -- require server snapshots under the canonical repository transaction.
 RETURN jsonb_build_object('gudang',wh,'tanggal',d,'produk',product,'revisi',rev,'referensi',ref,
  'jumlah',qty,'satuan',unit,'bahan',bahan,'biaya',biaya,'samping',samping,'dasar',basis);
END $$;
REVOKE ALL ON FUNCTION lajur._isian_konversi_lot72(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Preview permits null fingerprint; apply/cancel must require it at their own
-- public facade. Role, tenant, original correction date and period are not
-- inferred by this immutable syntax parser and must be checked under locks.
CREATE FUNCTION lajur._perintah_konversi_lot72(p jsonb) RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE k text;r jsonb;l jsonb;ids uuid[]:=ARRAY[]::uuid[];ident uuid;rev integer;input jsonb;
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR octet_length(p::text)>262144
 OR NOT(p?&ARRAY['company_id','request_id','event_id','document_id','revision','action','reason'])
 OR p-ARRAY['company_id','request_id','event_id','document_id','revision','action','reason','fingerprint','input']::text[]<>'{}'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom perintah konversi lot tidak lengkap atau tidak dikenal';END IF;
 FOREACH k IN ARRAY ARRAY['company_id','request_id','event_id','document_id']LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas konversi harus berupa teks';END IF;
  ident:=lajur._id_penerimaan68(p->>k);
  IF ident=ANY(ids)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas perusahaan, permintaan, kejadian dan dokumen harus berbeda';END IF;
  ids:=array_append(ids,ident);
 END LOOP;
 IF jsonb_typeof(p->'revision')IS DISTINCT FROM'number'OR p->>'revision'!~'^(0|[1-9][0-9]{0,6})$'
 OR jsonb_typeof(p->'action')IS DISTINCT FROM'string'OR p->>'action'NOT IN('create','update','delete')
 OR jsonb_typeof(p->'reason')IS DISTINCT FROM'string'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tindakan, versi atau alasan konversi tidak sah';END IF;
 rev:=(p->>'revision')::integer;
 IF rev>1000000 OR((p->>'action'='create')IS DISTINCT FROM(rev=0))THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi tidak sesuai dengan tindakan konversi';END IF;
 PERFORM lajur._teks_penerimaan68(p->>'reason',240,p->>'action'<>'create');
 IF p?'fingerprint'AND p->'fingerprint'IS DISTINCT FROM'null'::jsonb AND(jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR p->>'fingerprint'!~'^[0-9a-f]{64}$')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Fingerprint konversi harus SHA256 huruf kecil';END IF;
 IF p->>'action'='delete'THEN
  IF coalesce(p->'input','null'::jsonb)IS DISTINCT FROM'null'::jsonb THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Hapus memakai dokumen dan tanggal asli yang tersimpan';END IF;
  RETURN p;
 END IF;
 input:=p->'input';PERFORM lajur._isian_konversi_lot72(input);
 -- Sources cannot impersonate any identity in the command envelope. Repeated
 -- input SKU and the same lot in different raw rows remain explicitly legal.
 FOR ident IN
  SELECT(input->>'warehouse_id')::uuid UNION ALL SELECT(input->>'manufactured_product_id')::uuid
  UNION ALL SELECT(value->>'product_id')::uuid FROM jsonb_array_elements(input->'materials')
  UNION ALL SELECT(value->>'product_id')::uuid FROM jsonb_array_elements(input->'byproducts')
  UNION ALL SELECT(y.value->>'lot_id')::uuid FROM jsonb_array_elements(input->'materials')x CROSS JOIN LATERAL jsonb_array_elements(x.value->'lots')y
 LOOP
  IF ident=ANY(ids)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas sumber tidak boleh memakai identitas perusahaan atau transaksi';END IF;
 END LOOP;
 RETURN p;
END $$;
REVOKE ALL ON FUNCTION lajur._perintah_konversi_lot72(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
-- This file intentionally grants nothing and changes no registry/marker.
