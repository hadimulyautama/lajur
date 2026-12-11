"""Common frozen physical resolver and correction planner from native47/50.
Inactive until correction writer, proof, API and reviewed lot map agree.
"""
from pathlib import Path
import hashlib,json
W=Path(__file__).resolve().parents[2];p=W/'docs/qa/direct_return74/UNBILLED74-NATIVE-PREDECESSORS.json'
assert hashlib.sha256(p.read_bytes()).hexdigest()=='668099cdf1b2dde0f27e3b3417f24feef9620db51b7ba4cb92b012ff29c64ebb'
rows=json.loads(p.read_text())['functions'];changes=[]
def row(name):return next(r for r in rows if r['name']==name)
def sub(s,a,b):assert s.count(a)==1,(a[:120],s.count(a));return s.replace(a,b)
def change(r,new):
 assert hashlib.sha256(r['body'].encode()).hexdigest()==r['body_sha256']
 changes.append(dict(signature=r['signature'],old=r['body'],new=new,old_sha256=r['body_sha256'],semantic_attributes=r['semantic_attributes'],owner=r['owner'],language=r['language'],result=r['result']))
def private(name,args,types,body,stable=False):
 return 'CREATE FUNCTION lajur.'+name+'('+args+')RETURNS jsonb LANGUAGE plpgsql '+('STABLE 'if stable else'VOLATILE ')+'SECURITY INVOKER SET search_path=pg_catalog AS $history74$'+body+'$history74$;\nREVOKE ALL ON FUNCTION lajur.'+name+'('+types+')FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;\n'
output='-- Inactive common frozen physical resolver/correction planner; no grants or event writer.\nSET LOCAL ROLE lajur_pilot_owner;\n'
r=row('_penyerahan_retur47');s=r['body']
a="  IF sj.aksi='hapus'OR EXISTS(SELECT FROM lajur.versi_pengiriman46 n WHERE(n.perusahaan_id,n.akar_id)=(t,sj.akar_id)AND n.revisi>sj.revisi)THEN"
b="""  IF(p_stock_before IS NOT NULL AND sj.ordinal_keluar>=p_stock_before)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pengiriman bukan sumber fisik sebelum peristiwa retur';END IF;
  IF sj.aksi='hapus'OR EXISTS(SELECT FROM lajur.versi_pengiriman46 n WHERE(n.perusahaan_id,n.akar_id)=(t,sj.akar_id)AND n.revisi>sj.revisi
   AND(p_stock_before IS NULL OR coalesce(n.ordinal_balik,n.ordinal_keluar)<p_stock_before))THEN"""
s=sub(s,a,b)
output+=private('_penyerahan_retur_fisik74','t uuid,p_sumber uuid,p_doc uuid,p_stock_before bigint','uuid,uuid,uuid,bigint',s,stable=True)
change(r,'\nBEGIN RETURN lajur._penyerahan_retur_fisik74(t,p_sumber,p_doc,NULL);END \n')
r=row('_retur_efektif50');s=r['body']
s=sub(s,'target lajur.sasaran_piutang47%ROWTYPE;items jsonb;', 'target lajur.sasaran_piutang47%ROWTYPE;result74 jsonb;items jsonb;')
a=' SELECT * INTO STRICT target FROM lajur.sasaran_piutang47 WHERE(perusahaan_id,id)=(t,r.sasaran_piutang_id);'
s=sub(s,a," IF r.pengiriman46_versi_id IS NULL THEN\n"+a+'\n END IF;')
s=sub(s," RETURN jsonb_build_object('id',p_akar", " result74:=jsonb_build_object('id',p_akar")
a="'snapshot',e.snapshot,'item',items);\nEND"
b="""'snapshot',e.snapshot,'item',items);
 IF r.pengiriman46_versi_id IS NOT NULL THEN
  IF e.snapshot->>'source_kind'IS DISTINCT FROM'unbilled_delivery'
   OR(e.snapshot->>'pengiriman46_versi_id')::uuid IS DISTINCT FROM r.pengiriman46_versi_id
   OR(e.payload->'source'->>'version_id')::uuid IS DISTINCT FROM r.pengiriman46_versi_id THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas sumber retur historis tidak cocok';END IF;
  result74:=(result74-'tagihan_id')||jsonb_build_object('source_kind','unbilled_delivery','source',e.payload->'source',
   'pengiriman46_versi_id',r.pengiriman46_versi_id,'akun_belum_tagih',r.akun_belum_tagih);
 END IF;
 RETURN result74;
END"""
s=sub(s,a,b);change(r,s)
r=row('_snapshot_koreksi_retur50');s=r['body'].replace('p_tagihan','p_doc')
s=sub(s," IF p_revisi IS NULL", " IF p_kind IS NULL OR p_kind NOT IN('invoice','unbilled_delivery')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis sumber koreksi retur tidak sah';END IF;\n IF p_revisi IS NULL")
s=sub(s,"OR(old->>'tagihan_id')::uuid IS DISTINCT FROM p_doc THEN", "OR coalesce(old->>'source_kind','invoice')IS DISTINCT FROM p_kind\n OR(p_kind='invoice'AND(old->>'tagihan_id')::uuid IS DISTINCT FROM p_doc)\n OR(p_kind='unbilled_delivery'AND(old->>'pengiriman46_versi_id')::uuid IS DISTINCT FROM p_doc)THEN")
a=" PERFORM lajur._jaga_urutan_retur50(t,(old->>'sasaran_piutang_id')::uuid,(old->>'tanggal')::date,p_event_before,p_akar,(old->>'ordinal')::bigint);"
s=sub(s,a," IF p_kind='invoice'THEN\n"+a+"\n END IF;")
a="   src:=lajur._penyerahan_retur47(t,(r->>'sumber')::uuid,p_doc);"
b="   src:=CASE WHEN p_kind='invoice'THEN lajur._penyerahan_retur47(t,(r->>'sumber')::uuid,p_doc)ELSE lajur._penyerahan_retur_fisik74(t,(r->>'sumber')::uuid,p_doc,CASE WHEN p_event_before IS NOT NULL THEN(basis->>'stock_before')::bigint END)END;"
s=sub(s,a,b)
s=sub(s,"after_doc:=lajur._snapshot_retur50(t,p_doc,p_akar,raw,p_event_before,p_kecuali,(basis->>'stock_before')::bigint,p_akar);", "after_doc:=lajur._snapshot_retur_inti74(t,p_doc,p_akar,raw,p_event_before,p_kecuali,(basis->>'stock_before')::bigint,p_akar,p_kind);")
a=" basis:=lajur._dasar_balik_retur50(t,(old->>'peristiwa_id')::uuid,p_stock_before,p_cost_before);"
b=""" IF p_kind='unbilled_delivery'THEN
  -- Event eligibility and valuation replay have different stock frontiers.
  -- First validate the SJ at this correction event, then replay the original
  -- return's stock basis below. Never let its earlier basis hide a replacement.
  IF p_event_before IS NOT NULL AND p_stock_before IS NULL THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Batas fisik peristiwa koreksi tidak lengkap';END IF;
  PERFORM lajur._penyerahan_retur_fisik74(t,(old->'snapshot'->'isian'->'item'->0->>'sumber')::uuid,p_doc,
   CASE WHEN p_event_before IS NOT NULL THEN p_stock_before END);
 END IF;
"""+a
s=sub(s,a,b)
a="'expected_jurnal',jsonb_build_object('catat','[]'::jsonb));\n END IF;"
b="""'expected_jurnal',jsonb_build_object('catat','[]'::jsonb));
  IF p_kind='unbilled_delivery'THEN after_doc:=after_doc||jsonb_build_object('kurang_belum_tagih_minor',0);END IF;
 END IF;"""
s=sub(s,a,b)
output+=private('_snapshot_koreksi_retur_inti74','t uuid,p_doc uuid,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb,p_kecuali uuid,p_event_before bigint,p_stock_before bigint,p_cost_before bigint,p_kind text','uuid,uuid,uuid,integer,text,jsonb,uuid,bigint,bigint,bigint,text',s)
change(r,"\nBEGIN RETURN lajur._snapshot_koreksi_retur_inti74(t,p_tagihan,p_akar,p_revisi,p_aksi,p_raw,p_kecuali,p_event_before,p_stock_before,p_cost_before,'invoice');END \n")
a,_,b=(W/'backend/migrations/0074_purchase_return_bridge.sql').read_text().split('$payload_return74$');b=b[:b.index('CREATE CONSTRAINT TRIGGER bukti_penyelesaian74')];a=a[a.index('DO $bridge_return74$'):]
output+=a+'$payload_return74$'+json.dumps(changes,ensure_ascii=False)+'$payload_return74$'+b
p=W/'backend/migrations/0074_sales_return_history.sql';p.write_text(output)
print(json.dumps(dict(status='SOURCE_TRANSFORM_ONLY_NOT_DB_QA',functions=len(changes)+2,sha256=hashlib.sha256(p.read_bytes()).hexdigest())))
