"""Extract native50 Ubah/Hapus orchestration; typed source stays on its version.
No independent posting engine, payment writer or caller-selected function.
"""
from pathlib import Path
import hashlib,json
W=Path(__file__).resolve().parents[2];p=W/'docs/qa/direct_return74/UNBILLED74-NATIVE-PREDECESSORS.json'
assert hashlib.sha256(p.read_bytes()).hexdigest()=='668099cdf1b2dde0f27e3b3417f24feef9620db51b7ba4cb92b012ff29c64ebb'
r=next(r for r in json.loads(p.read_text())['functions']if r['name']=='simpan_koreksi_retur47');s=r['body'].replace('p_tagihan','p_doc')
def sub(a,b):
 global s
 assert s.count(a)==1,(a[:120],s.count(a));s=s.replace(a,b)
a=" raw:=lajur._isian_retur50(p_raw);body:=jsonb_build_object('tagihan',p_doc,'akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'isian',raw,'fingerprint',p_fp);\n base:=lajur._dokumen_piutang49(t,p_doc);orders:="
b=""" IF p_kind IS NULL OR p_kind NOT IN('invoice','unbilled_delivery')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis sumber koreksi retur tidak sah';END IF;
 raw:=lajur._isian_retur50(p_raw);
 IF p_kind='invoice'THEN
  IF p_source IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi tagihan memakai kontrak sumber tagihan';END IF;
  body:=jsonb_build_object('tagihan',p_doc,'akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'isian',raw,'fingerprint',p_fp);
  base:=lajur._dokumen_piutang49(t,p_doc);
 ELSE
  IF lajur._source_ref_retur_pengiriman74(t,p_source)IS DISTINCT FROM p_doc THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi sumber koreksi tidak cocok';END IF;
  body:=jsonb_build_object('source',p_source,'akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'isian',raw,'fingerprint',p_fp);
  SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
  IF FOUND THEN
   IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'retur',body,a,session_user::name,role_id)THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan koreksi retur dipakai untuk tindakan atau isian lain';END IF;RETURN known.id;
  END IF;
  SELECT jsonb_build_object('pesanan_id',v.pesanan_id,'source',p_source)INTO STRICT base
   FROM lajur.versi_pengiriman46 v WHERE(v.perusahaan_id,v.id)=(t,p_doc);
 END IF;
 orders:="""
sub(a,b)
sub("PERFORM lajur._kunci_akar_penjualan47(t,ARRAY[p_doc,p_akar]);", "PERFORM lajur._kunci_akar_penjualan47(t,ARRAY[CASE WHEN p_kind='invoice'THEN p_doc ELSE(base->'source'->>'document_id')::uuid END,p_akar]);")
sub("OR(old->>'tagihan_id')::uuid IS DISTINCT FROM p_doc THEN", "OR coalesce(old->>'source_kind','invoice')IS DISTINCT FROM p_kind\n OR(p_kind='invoice'AND(old->>'tagihan_id')::uuid IS DISTINCT FROM p_doc)\n OR(p_kind='unbilled_delivery'AND(old->>'pengiriman46_versi_id')::uuid IS DISTINCT FROM p_doc)THEN")
sub("snap:=lajur._snapshot_koreksi_retur50(t,p_doc,p_akar,p_revisi,p_aksi,raw);", "snap:=lajur._snapshot_koreksi_retur_inti74(t,p_doc,p_akar,p_revisi,p_aksi,raw,NULL,NULL,NULL,NULL,p_kind);")
output="""-- Inactive common correction orchestration and typed private boundary.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._simpan_koreksi_retur_inti74(p_doc uuid,p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb,p_fp text,p_kind text,p_source jsonb)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $correctcore74$"""+s+"$correctcore74$;\nREVOKE ALL ON FUNCTION lajur._simpan_koreksi_retur_inti74(uuid,uuid,integer,uuid,text,jsonb,text,text,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;\n"
output+="""
CREATE FUNCTION lajur.pratinjau_koreksi_retur_sumber74(p_source jsonb,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $correctpreview74$
DECLARE t uuid;version_id uuid;s jsonb;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();version_id:=lajur._source_ref_retur_pengiriman74(t,p_source);
 s:=lajur._snapshot_koreksi_retur_inti74(t,version_id,p_akar,p_revisi,p_aksi,p_raw,NULL,NULL,NULL,NULL,'unbilled_delivery');
 RETURN jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'));
END $correctpreview74$;
REVOKE ALL ON FUNCTION lajur.pratinjau_koreksi_retur_sumber74(jsonb,uuid,integer,text,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
CREATE FUNCTION lajur.simpan_koreksi_retur_sumber74(p_source jsonb,p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $correctsave74$
DECLARE t uuid;version_id uuid;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();version_id:=lajur._source_ref_retur_pengiriman74(t,p_source);
 IF p_akar IS NULL OR p_akar IN(version_id,(p_source->>'document_id')::uuid)OR p_key IN(version_id,(p_source->>'document_id')::uuid,p_akar)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas koreksi retur harus terpisah dari sumber';END IF;
 RETURN lajur._simpan_koreksi_retur_inti74(version_id,p_akar,p_revisi,p_key,p_aksi,p_raw,p_fp,'unbilled_delivery',p_source);
END $correctsave74$;
REVOKE ALL ON FUNCTION lajur.simpan_koreksi_retur_sumber74(jsonb,uuid,integer,uuid,text,jsonb,text)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
"""
wrapper="\nBEGIN RETURN lajur._simpan_koreksi_retur_inti74(p_tagihan,p_akar,p_revisi,p_key,p_aksi,p_raw,p_fp,'invoice',NULL);END \n"
c=dict(signature=r['signature'],old=r['body'],new=wrapper,old_sha256=r['body_sha256'],semantic_attributes=r['semantic_attributes'],owner=r['owner'],language=r['language'],result=r['result'])
a,_,b=(W/'backend/migrations/0074_purchase_return_bridge.sql').read_text().split('$payload_return74$');b=b[:b.index('CREATE CONSTRAINT TRIGGER bukti_penyelesaian74')];a=a[a.index('DO $bridge_return74$'):]
output+=a+'$payload_return74$'+json.dumps([c],ensure_ascii=False)+'$payload_return74$'+b
p=W/'backend/migrations/0074_sales_return_correction.sql';p.write_text(output)
print(json.dumps(dict(status='SOURCE_TRANSFORM_ONLY_NOT_DB_QA',functions=4,sha256=hashlib.sha256(p.read_bytes()).hexdigest())))
