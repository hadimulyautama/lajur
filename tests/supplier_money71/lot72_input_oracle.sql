-- Standalone pure-parser oracle. Author did not execute this against any DB.
-- Run only in the disposable synthetic installation after scalar68/plan72/input72.
-- No tables, stock events, journals, policies or grants are written by this oracle.
DO $oracle$
DECLARE p jsonb;v jsonb;bad jsonb;m jsonb;canonical jsonb;changed jsonb;n integer:=0;
BEGIN
 p:='{
  "company_id":"00000002-1111-4111-8111-111111111111",
  "request_id":"00000003-1111-4111-8111-111111111111",
  "event_id":"00000004-1111-4111-8111-111111111111",
  "document_id":"00000005-1111-4111-8111-111111111111",
  "revision":0,"action":"create","reason":"","fingerprint":null,
  "input":{
   "warehouse_id":"00000010-1111-4111-8111-111111111111","date":"2026-12-09",
   "manufactured_product_id":"00000011-1111-4111-8111-111111111111","formula_revision":1,
   "reference":"QA gabah A/B sintetis","output":{"quantity":"6700","unit":"kg"},
   "materials":[{"product_id":"00000012-1111-4111-8111-111111111111","unit":"kg","quantity":"10000",
    "lots":[{"lot_id":"00000020-1111-4111-8111-111111111111","revision":1,"quantity_base":"6000"},
            {"lot_id":"00000021-1111-4111-8111-111111111111","revision":2,"quantity_base":"4000"}]}],
   "process_costs":[{"account":"5100","amount_minor":"5000000"}],
   "byproducts":[{"product_id":"00000030-1111-4111-8111-111111111111","unit":"kg","quantity":"100","book_value_minor":"500"},
                 {"product_id":"00000031-1111-4111-8111-111111111111","unit":"kg","quantity":"0","book_value_minor":"0"}],
   "book_allocation_basis":"Nilai samping tetap; sisa utama","operational_allocation":null
  }
 }'::jsonb;
 IF lajur._perintah_konversi_lot72(p)IS DISTINCT FROM p THEN RAISE EXCEPTION 'Parser must preserve exact command';END IF;
 -- Optional absent fields stay absent in the exact recovery payload; empty
 -- reference is legal and must not require an extra operator input.
 v:=(jsonb_set(p,'{input,reference}','""')-'fingerprint');v:=jsonb_set(v,'{input}',(v->'input')-'operational_allocation');
 IF lajur._perintah_konversi_lot72(v)IS DISTINCT FROM v THEN RAISE EXCEPTION 'Absent optional fields were rewritten';END IF;
 v:=(p||'{"action":"delete","revision":1,"reason":"Salah lot"}'::jsonb)-ARRAY['input','fingerprint'];
 IF lajur._perintah_konversi_lot72(v)IS DISTINCT FROM v THEN RAISE EXCEPTION 'Absent delete input was rewritten';END IF;
 canonical:=lajur._isian_konversi_lot72(p->'input');
 IF canonical->'bahan'IS DISTINCT FROM '[{"produk":"00000012-1111-4111-8111-111111111111","satuan":"kg","jumlah":"10000"}]'::jsonb
 OR canonical->'biaya'IS DISTINCT FROM '[{"akun":"5100","nilai":5000000}]'::jsonb
 OR canonical->'samping'->0->'nilai'IS DISTINCT FROM'500'::jsonb
 OR canonical-ARRAY['gudang','tanggal','produk','revisi','referensi','jumlah','satuan','bahan','biaya','samping','dasar']::text[]<>'{}'::jsonb
 OR canonical?'lots'OR canonical?'operational_allocation'OR canonical?'book_method'THEN
  RAISE EXCEPTION 'Canonical30 mapping or numeric money shape changed';END IF;
 -- Operational side cost300, different from book side500, never changes30 args.
 v:=jsonb_set(p,'{input,operational_allocation}','{"basis":"Biaya batch operasional","side_values":[{"product_id":"00000030-1111-4111-8111-111111111111","amount_minor":"300"},{"product_id":"00000031-1111-4111-8111-111111111111","amount_minor":"0"}]}');
 PERFORM lajur._perintah_konversi_lot72(v);
 IF lajur._isian_konversi_lot72(v->'input')IS DISTINCT FROM canonical THEN RAISE EXCEPTION 'Operational attribution changed book arguments';END IF;
 -- Same lot on another raw row of the same SKU is legal; retain both ordinals.
 m:=p#>'{input,materials,0}';v:=jsonb_set(p,'{input,materials}',jsonb_build_array(m,jsonb_set(m,'{quantity}','"1"')));
 PERFORM lajur._perintah_konversi_lot72(v);
 changed:=lajur._isian_konversi_lot72(v->'input');
 IF jsonb_array_length(changed->'bahan')<>2 OR changed#>>'{bahan,1,jumlah}'<>'1' THEN RAISE EXCEPTION 'Raw material rows were merged or reordered';END IF;
 -- Optional material0 is allowed only with no allocations.
 v:=jsonb_set(p,'{input,materials}',jsonb_build_array(m,jsonb_set(jsonb_set(m,'{quantity}','"0"'),'{lots}','[]')));
 PERFORM lajur._perintah_konversi_lot72(v);
 -- Delete carries no replacement input. Update keeps required reason/revision.
 v:=p||'{"action":"delete","revision":1,"reason":"Salah lot","input":null}'::jsonb;PERFORM lajur._perintah_konversi_lot72(v);
 v:=p||'{"action":"update","revision":1,"reason":"Koreksi bahan"}'::jsonb;PERFORM lajur._perintah_konversi_lot72(v);
 FOREACH bad IN ARRAY ARRAY[
  p||'{"actor_id":"forged"}'::jsonb,
  p||jsonb_build_object('request_id',p->>'company_id'),
  p||'{"revision":1}'::jsonb,p||'{"revision":0.5}'::jsonb,p||'{"revision":1000001}'::jsonb,
  p||'{"action":"SELECTED_LOT"}'::jsonb,p||'{"fingerprint":"ABC"}'::jsonb,
  p||'{"action":"delete","revision":1,"reason":"Hapus"}'::jsonb,
  p||'{"action":"update","revision":1}'::jsonb,
  jsonb_set(p,'{input,book_method}','"SELECTED_LOT"'),
  jsonb_set(p,'{input,actor_id}','"forged"'),
  jsonb_set(p,'{input,output,quantity}','"0"'),
  jsonb_set(p,'{input,output,quantity}','"01"'),
  jsonb_set(p,'{input,output,quantity}','"1.0000001"'),
  jsonb_set(p,'{input,output,quantity}','"1000000000.000001"'),
  jsonb_set(p,'{input,output,quantity}','1'),
  jsonb_set(p,'{input,formula_revision}','0'),
  jsonb_set(p,'{input,materials,0,lots,0,quantity_base}','"0"'),
  jsonb_set(p,'{input,materials,0,lots,0,price_minor}','"1"'),
  jsonb_set(p,'{input,materials,0,lots,0,revision}','0'),
  jsonb_set(p,'{input,materials,0,lots,0,lot_id}',p->'event_id'),
  jsonb_set(p,'{input,materials,0,lots,1,lot_id}',p#>'{input,materials,0,lots,0,lot_id}'),
  jsonb_set(p,'{input,materials,0,quantity}','"0"'),
  jsonb_set(p,'{input,materials,0,lots}','[]'),
  jsonb_set(p,'{input,process_costs,0,amount_minor}','null'),
  jsonb_set(p,'{input,process_costs,0,amount_minor}','"100000000000001"'),
  jsonb_set(p,'{input,byproducts,0,product_id}',p#>'{input,manufactured_product_id}'),
  jsonb_set(p,'{input,byproducts,1,book_value_minor}','"1"'),
  jsonb_set(p,'{input,book_allocation_basis}','""'),
  jsonb_set(p,'{input,operational_allocation}','{"basis":"Ops","side_values":[]}'),
  jsonb_set(p,'{input,materials}',(SELECT jsonb_agg(m)FROM generate_series(1,21))),
  jsonb_set(p,'{input,materials,0,lots}',(SELECT jsonb_agg(jsonb_build_object('lot_id',lpad(to_hex(i),8,'0')||'-2222-4222-8222-222222222222','revision',1,'quantity_base','1'))FROM generate_series(1,101)i))
 ]LOOP
  BEGIN
   PERFORM lajur._perintah_konversi_lot72(bad);
   RAISE EXCEPTION 'Invalid parser case unexpectedly accepted: %',n+1;
  EXCEPTION WHEN invalid_parameter_value THEN n:=n+1;
  END;
 END LOOP;
 IF n<>32 THEN RAISE EXCEPTION 'Expected 32 rejected cases, got %',n;END IF;
 RAISE NOTICE 'lot72_input_oracle: baseline/mapping/raw ordinal/zero/ops separation/delete/update and % invalid cases passed',n;
END $oracle$;
