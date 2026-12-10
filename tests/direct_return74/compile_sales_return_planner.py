"""Extract the common native50 planner; keep the invoice wrapper byte-parity.

Inactive source only. Native47 journal/cost/stock orchestration is not duplicated.
The typed source adapter controls the financial counterpart of the same physical
return. This is not an installer, positive posting test or release approval.
"""
from pathlib import Path
import hashlib,json
W=Path(__file__).resolve().parents[2]
p=W/'docs/qa/direct_return74/UNBILLED74-NATIVE-PREDECESSORS.json'
assert hashlib.sha256(p.read_bytes()).hexdigest()=='668099cdf1b2dde0f27e3b3417f24feef9620db51b7ba4cb92b012ff29c64ebb'
r,=[r for r in json.loads(p.read_text())['functions']if r['name']=='_snapshot_retur50']
s=r['body']
def sub(a,b):
 global s
 assert s.count(a)==1,(a[:100],s.count(a));s=s.replace(a,b)
sub('DECLARE raw jsonb;base jsonb;', 'DECLARE result74 jsonb;raw jsonb;base jsonb;')
sub(" IF p_doc IS NULL OR p_akar IS NULL", " IF p_kind IS NULL OR p_kind NOT IN('invoice','unbilled_delivery')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis sumber retur tidak sah';END IF;\n IF p_doc IS NULL OR p_akar IS NULL")
a=s.index(" raw:=lajur._isian_retur50(p_raw);base:=")
b=s.index(' SELECT jsonb_agg(',a)
legacy=s[a:b]
s=s[:a]+""" raw:=lajur._isian_retur50(p_raw);
 IF p_kind='invoice'THEN
"""+legacy[legacy.index('base:='):]+""" ELSE
  base:=lajur._dasar_retur_pengiriman74(t,p_doc,raw,p_event_before,p_kecuali,p_abaikan_akar,p_stock_before);
  IF(raw->>'tanggal')::date<(base->>'tanggal')::date THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal retur tidak boleh mendahului Pengiriman sumber';END IF;
 END IF;
"""+s[b:]
a=s.index('  SELECT value INTO item FROM jsonb_array_elements(')
b=s.index("  IF source->>'satuan'",a)
legacy=s[a:b]
s=s[:a]+"  IF p_kind='invoice'THEN\n"+legacy+"""  ELSE item:=base->'item'->0;END IF;
"""+s[b:]
sub("  source:=lajur._penyerahan_retur47(t,(r->>'sumber')::uuid,p_doc);", "  source:=CASE WHEN p_kind='invoice'THEN lajur._penyerahan_retur47(t,(r->>'sumber')::uuid,p_doc)ELSE lajur._penyerahan_retur_fisik74(t,(r->>'sumber')::uuid,p_doc,CASE WHEN p_event_before IS NOT NULL THEN p_stock_before END)END;")
a="  invoiced:=lajur._jumlah_retur_sumber50(t,(r->>'sumber')::uuid,(base->>'sasaran_id')::uuid,(item->>'id')::uuid,p_event_before,p_kecuali,p_abaikan_akar);"
sub(a,"""  IF p_kind='invoice'THEN
"""+a+"""
  ELSE invoiced:=lajur._retur_pengiriman_belum_tagih74(t,p_doc,NULL,p_event_before,p_kecuali,p_abaikan_akar);END IF;""")
a=s.index('  -- Credit belongs to this returned item.')
b=s.index('  PERFORM 1 FROM lajur.gudang',a)
legacy=s[a:b]
s=s[:a]+"  IF p_kind='invoice'THEN\n"+legacy+"  ELSE less_ar_item:=0;credit_item:=0;END IF;\n"+s[b:]
sub("'legacy_faktur31_id',CASE WHEN base->>'peristiwa_id'IS NULL THEN p_doc END", "'legacy_faktur31_id',CASE WHEN p_kind='invoice'AND base->>'peristiwa_id'IS NULL THEN p_doc END")
sub("'legacy_item31_urutan',CASE WHEN base->>'peristiwa_id'IS NULL THEN(item->>'urutan')::integer END", "'legacy_item31_urutan',CASE WHEN p_kind='invoice'AND base->>'peristiwa_id'IS NULL THEN(item->>'urutan')::integer END")
a="'umur_fifo_retur','tanggal_retur_baru','stok_tujuan_sebelum',stock));"
b=a+"""
  IF p_kind='unbilled_delivery'THEN
   rows:=jsonb_set(rows,ARRAY[(jsonb_array_length(rows)-1)::text],
    (rows->(jsonb_array_length(rows)-1))-ARRAY['tagihan_jumlah_sebelum','tagihan_neto_sebelum','tagihan_ppn_sebelum']::text[]
    ||jsonb_build_object('pengiriman46_versi_id',p_doc,'kurang_belum_tagih_minor',net+vat,
     'pengiriman_jumlah_sebelum',remain_inv::text,'pengiriman_neto_sebelum',remain_n,'pengiriman_ppn_sebelum',remain_v));
  END IF;"""
sub(a,b)
sub(" IF less_ar+credit<>total_n+total_v THEN", " IF p_kind='invoice'AND less_ar+credit<>total_n+total_v THEN")
sub(" signed:=signed||jsonb_build_array(jsonb_build_object('akun',base->>'akun_piutang','nilai',-less_ar));", """ IF p_kind='invoice'THEN
  signed:=signed||jsonb_build_array(jsonb_build_object('akun',base->>'akun_piutang','nilai',-less_ar));
 ELSE
  signed:=signed||jsonb_build_array(jsonb_build_object('akun',base->>'akun_belum_tagih','nilai',-total_n-total_v));
 END IF;""")
sub(" RETURN jsonb_build_object('versi_kontrak',50", " result74:=jsonb_build_object('versi_kontrak',50")
sub("  'expected_jurnal',jsonb_build_object('catat',lajur._baris_tagihan48(t,signed)));\nEND", """  'expected_jurnal',jsonb_build_object('catat',lajur._baris_tagihan48(t,signed)));
 IF p_kind='unbilled_delivery'THEN
  result74:=(result74-'tagihan')||jsonb_build_object('source_kind','unbilled_delivery','source',base->'source',
   'pengiriman',base,'pengiriman46_versi_id',p_doc,'akun_belum_tagih',base->>'akun_belum_tagih',
   'kurang_belum_tagih_minor',total_n+total_v);
 END IF;
 RETURN result74;
END""")
args='t uuid,p_doc uuid,p_akar uuid,p_raw jsonb,p_event_before bigint,p_kecuali uuid,p_stock_before bigint,p_abaikan_akar uuid,p_kind text'
new="""-- Inactive common planner only; no new public API or event writer.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._snapshot_retur_inti74("""+args+")RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $returncore74$"+s+"$returncore74$;\nREVOKE ALL ON FUNCTION lajur._snapshot_retur_inti74(uuid,uuid,uuid,jsonb,bigint,uuid,bigint,uuid,text)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;\n"
wrapper="\nBEGIN RETURN lajur._snapshot_retur_inti74(t,p_doc,p_akar,p_raw,p_event_before,p_kecuali,p_stock_before,p_abaikan_akar,'invoice');END \n"
change=dict(signature=r['signature'],old=r['body'],new=wrapper,old_sha256=r['body_sha256'],semantic_attributes=r['semantic_attributes'],owner=r['owner'],language=r['language'],result=r['result'])
a,_,b=(W/'backend/migrations/0074_purchase_return_bridge.sql').read_text().split('$payload_return74$')
b=b[:b.index('CREATE CONSTRAINT TRIGGER bukti_penyelesaian74')];a=a[a.index('DO $bridge_return74$'):]
new+=a+'$payload_return74$'+json.dumps([change],ensure_ascii=False)+'$payload_return74$'+b
out=W/'backend/migrations/0074_sales_return_planner.sql';out.write_text(new)
print(json.dumps(dict(status='SOURCE_TRANSFORM_ONLY_NOT_DB_QA',sha256=hashlib.sha256(out.read_bytes()).hexdigest())))
