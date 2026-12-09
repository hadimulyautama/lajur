-- Synthetic rollback-only calibration. No business rows or grants are written.
DO $cost_order69$
DECLARE g uuid:='11111111-1111-4111-8111-111111111111';p uuid:='22222222-2222-4222-8222-222222222222';
 source uuid:='33333333-3333-4333-8333-333333333333';doc uuid:='44444444-4444-4444-8444-444444444444';
 state jsonb;move jsonb;ordered_plan jsonb;grouped_plan jsonb;ordered_value numeric;grouped_value numeric;
BEGIN
 state:=jsonb_build_array(jsonb_build_object('id',source,'gudang',g,'produk',p,'jumlah','7','nilai',2,
  'hari_asal','2026-12-09','urutan_asal',1,'asal_id',source));
 move:=jsonb_build_object('aksi','pakai','gudang',g,'produk',p,'jumlah','1');
 ordered_plan:=lajur._rencana_biaya29(doc,2,'2026-12-09','FIFO',state,jsonb_build_array(move,move,move));
 grouped_plan:=lajur._rencana_biaya29(doc,2,'2026-12-09','FIFO',state,jsonb_build_array(move||jsonb_build_object('jumlah','3')));
 SELECT sum((x->>'nilai')::numeric)INTO ordered_value FROM jsonb_array_elements(ordered_plan->'alokasi')x;
 SELECT sum((x->>'nilai')::numeric)INTO grouped_value FROM jsonb_array_elements(grouped_plan->'alokasi')x;
 IF ordered_value<>0 OR grouped_value<>1 THEN RAISE EXCEPTION 'Keep row order; remaining-halfup is not associative';END IF;
 IF(SELECT sum((x->>'jumlah')::numeric)FROM jsonb_array_elements(ordered_plan->'alokasi')x)<>3 THEN
  RAISE EXCEPTION 'Zero derived cost still consumes a positive quantity';END IF;
END $cost_order69$;
