-- Run only inside a rollback-only synthetic transaction after source68.
DO $input68$
DECLARE p jsonb;bad jsonb;normalized jsonb;v bigint;q numeric;k text;
BEGIN
 p:=jsonb_build_object('company_id','11111111-1111-4111-8111-111111111111','request_id','22222222-2222-4222-8222-222222222222',
 'event_id','33333333-3333-4333-8333-333333333333','receipt_id','44444444-4444-4444-8444-444444444444','revision',0,
 'order_id','55555555-5555-4555-8555-555555555555','order_revision',1,'action','receive','reason','','fingerprint',NULL,
 'input',jsonb_build_object('warehouse_id','66666666-6666-4666-8666-666666666666','received_on','2026-01-31',
 'delivery_number','DO-UJI-1','reference','','items',jsonb_build_array(jsonb_build_object('order_item_id','77777777-7777-4777-8777-777777777777','quantity','60.000000')),'recognition',NULL));
 normalized:=lajur._isian_penerimaan68(p);
 IF normalized->'input'->'items'->0->>'quantity'<>'60' OR normalized->'input'->'recognition'IS DISTINCT FROM'null'::jsonb THEN RAISE EXCEPTION 'physical unknown is not zero';END IF;
 p:=jsonb_set(p,'{input,recognition}',jsonb_build_object('control_on','2026-01-31','grni_account','GRNI-UJI','evidence','Penguasaan diverifikasi',
 'costs',jsonb_build_array(jsonb_build_object('order_item_id','77777777-7777-4777-8777-777777777777','unit_cost_minor','25000000'))));
 PERFORM lajur._isian_penerimaan68(p);
 FOR bad IN SELECT value FROM jsonb_array_elements(jsonb_build_array(
  p||jsonb_build_object('actor_id','forged'),
  p||jsonb_build_object('company_id','00000000-0000-0000-0000-000000000000'),
  p||jsonb_build_object('revision',1),
  p||jsonb_build_object('reason',E'\n'),
  p||jsonb_build_object('fingerprint','not-a-hash'),
  jsonb_set(p,'{input,items,0,quantity}','"0"'),
  jsonb_set(p,'{input,items,0,quantity}','"0.0000001"'),
  jsonb_set(p,'{input,items,0,quantity}','"1000000001"'),
  jsonb_set(p,'{input,items,0,quantity}','"NaN"'),
  jsonb_set(p,'{input,items}',p->'input'->'items'||p->'input'->'items'),
  jsonb_set(p,'{input,received_on}','"2026-02-30"'),
  jsonb_set(p,'{input,recognition,control_on}','"2026-01-30"'),
  jsonb_set(p,'{input,recognition,costs,0,unit_cost_minor}','"0"'),
  jsonb_set(p,'{input,recognition,costs,0,unit_cost_minor}','"1.5"'),
  jsonb_set(p,'{input,recognition,costs,0,order_item_id}','"88888888-8888-4888-8888-888888888888"'),
  jsonb_set(p,'{input,recognition,evidence}','""')
 ))LOOP
  BEGIN PERFORM lajur._isian_penerimaan68(bad);RAISE EXCEPTION 'Invalid command accepted';EXCEPTION WHEN SQLSTATE'22023'OR SQLSTATE'22008'OR SQLSTATE'22007'THEN NULL;END;
 END LOOP;
 IF lajur._nilai_bertahap68(0,0,60,25000000)<>1500000000
 OR lajur._nilai_bertahap68(60,1500000000,40,25000000)<>1000000000 THEN RAISE EXCEPTION '60+40 valuation mismatch';END IF;
 v:=lajur._nilai_bertahap68(0,0,0.333333,1);
 IF v<>0 THEN RAISE EXCEPTION 'first fractional value must be proven zero';END IF;
 v:=v+lajur._nilai_bertahap68(0.333333,v,0.333333,1);
 IF v<>1 THEN RAISE EXCEPTION 'second fractional value must carry one cent';END IF;
 v:=v+lajur._nilai_bertahap68(0.666666,v,0.333334,1);
 IF v<>1 THEN RAISE EXCEPTION 'last fractional value must carry zero';END IF;
 IF lajur.konversi_jumlah_stok26(60,1,25)<>1500 OR lajur.konversi_jumlah_stok26(40,1,25)<>1000
 OR lajur.konversi_jumlah_stok26(0.333333,1,25)+lajur.konversi_jumlah_stok26(0.333333,1,25)+lajur.konversi_jumlah_stok26(0.333334,1,25)<>25 THEN
 RAISE EXCEPTION 'PO ratio conversion mismatch';END IF;
 BEGIN PERFORM lajur._nilai_bertahap68(0.666666,0,0.333334,1);RAISE EXCEPTION 'inconsistent prior valuation accepted';EXCEPTION WHEN SQLSTATE'23514'THEN NULL;END;
 BEGIN PERFORM lajur._nilai_bertahap68(0,0,0,1);RAISE EXCEPTION 'zero quantity accepted';EXCEPTION WHEN SQLSTATE'22023'THEN NULL;END;
 BEGIN PERFORM lajur._nilai_bertahap68(0,0,1,0);RAISE EXCEPTION 'unknown price converted to zero';EXCEPTION WHEN SQLSTATE'22023'THEN NULL;END;
 BEGIN PERFORM lajur._nilai_bertahap68(0,0,'NaN'::numeric,1);RAISE EXCEPTION 'NaN accepted';EXCEPTION WHEN SQLSTATE'22023'THEN NULL;END;
END $input68$;
