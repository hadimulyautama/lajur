"""Extract the native47 create orchestration and bind typed proof52.

Inactive source. No second event/journal/stock writer or helper grant. Correction and deletion share the typed planner; legacy paths retain payloads
and native lock/replay order. Final composition is still not a release approval.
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
r=row('simpan_retur47');s=r['body'].replace('p_tagihan','p_doc')
s=sub(s," raw:=lajur._isian_retur50(p_raw);body:=jsonb_build_object('tagihan',p_doc,'akar',p_akar,'aksi','buat','isian',raw,'fingerprint',p_fp);\n base:=lajur._dokumen_piutang49(t,p_doc);", """ IF p_kind IS NULL OR p_kind NOT IN('invoice','unbilled_delivery')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis sumber retur tidak sah';END IF;
 raw:=lajur._isian_retur50(p_raw);
 IF p_kind='invoice'THEN
  IF p_source IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Retur tagihan memakai kontrak sumber tagihan';END IF;
  body:=jsonb_build_object('tagihan',p_doc,'akar',p_akar,'aksi','buat','isian',raw,'fingerprint',p_fp);
  base:=lajur._dokumen_piutang49(t,p_doc);
 ELSE
  IF lajur._source_ref_retur_pengiriman74(t,p_source)IS DISTINCT FROM p_doc THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi sumber retur tidak cocok';END IF;
  body:=jsonb_build_object('source',p_source,'akar',p_akar,'aksi','buat','isian',raw,'fingerprint',p_fp);
  -- A committed result remains replayable even after a later legitimate
  -- correction/deletion. Authentication is current, historical actor is not
  -- replaced, and neither source eligibility nor a new lock precedes replay.
  SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
  IF FOUND THEN
   IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'retur',body,a,session_user::name,role_id)THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan retur dipakai untuk tindakan atau isian lain';END IF;RETURN known.id;
  END IF;
  -- Immutable source identity only before locks; current eligibility is
  -- evaluated after nonce/root locks and the second exact replay check.
  SELECT jsonb_build_object('pesanan_id',v.pesanan_id,'source',p_source)INTO STRICT base
   FROM lajur.versi_pengiriman46 v WHERE(v.perusahaan_id,v.id)=(t,p_doc);
 END IF;""")
s=sub(s," PERFORM lajur._validasi_kunci_penjualan47(t,keys);", " IF p_kind='unbilled_delivery'THEN base:=lajur._dasar_retur_pengiriman74(t,p_doc,raw,NULL,NULL,NULL);END IF;\n PERFORM lajur._validasi_kunci_penjualan47(t,keys);")
s=sub(s,"PERFORM lajur._kunci_akar_penjualan47(t,ARRAY[p_doc,p_akar]);", "PERFORM lajur._kunci_akar_penjualan47(t,ARRAY[CASE WHEN p_kind='invoice'THEN p_doc ELSE(base->'source'->>'document_id')::uuid END,p_akar]);")
a=" PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND(kode=base->>'akun_piutang'OR kode=raw->>'akun_kredit'"
b=""" IF p_kind='unbilled_delivery'THEN
  src:=lajur._penyerahan_retur47(t,(raw->'item'->0->>'sumber')::uuid,p_doc);
  base:=jsonb_set(base,'{item,0}',(base->'item'->0)||jsonb_build_object('akun_persediaan',src->>'akun_persediaan','akun_hpp',src->>'akun_hpp'));
 END IF;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND(kode=base->>'akun_piutang'OR kode=base->>'akun_belum_tagih'OR kode=raw->>'akun_kredit'"""
s=sub(s,a,b)
s=sub(s," snap:=lajur._snapshot_retur50(t,p_doc,p_akar,raw);", " snap:=lajur._snapshot_retur_inti74(t,p_doc,p_akar,raw,NULL,NULL,NULL,NULL,p_kind);")
s=sub(s," discard:=lajur._pastikan_sasaran49(t,p_doc);", " IF p_kind='invoice'THEN discard:=lajur._pastikan_sasaran49(t,p_doc);END IF;")
new="""-- Inactive shared native47 create orchestration, private and exact predecessor.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._simpan_retur_inti74(p_doc uuid,p_akar uuid,p_key uuid,p_raw jsonb,p_fp text,p_kind text,p_source jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $savecore74$"""+s+"$savecore74$;\nREVOKE ALL ON FUNCTION lajur._simpan_retur_inti74(uuid,uuid,uuid,jsonb,text,text,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;\n"
change(r,"\nBEGIN RETURN lajur._simpan_retur_inti74(p_tagihan,p_akar,p_key,p_raw,p_fp,'invoice',NULL);END \n")
new+="""
CREATE FUNCTION lajur.simpan_retur_sumber74(p_source jsonb,p_akar uuid,p_key uuid,p_raw jsonb,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $save74$
DECLARE t uuid;version_id uuid;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();
 version_id:=lajur._source_ref_retur_pengiriman74(t,p_source);
 IF p_akar IS NULL OR p_akar IN(version_id,(p_source->>'document_id')::uuid)OR p_key IN(version_id,(p_source->>'document_id')::uuid,p_akar)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas retur harus terpisah dari Pengiriman';END IF;
 RETURN lajur._simpan_retur_inti74(version_id,p_akar,p_key,p_raw,p_fp,'unbilled_delivery',p_source);
END $save74$;
REVOKE ALL ON FUNCTION lajur.simpan_retur_sumber74(jsonb,uuid,uuid,jsonb,text)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
"""
r=row('_validasi_peristiwa_penjualan52');s=r['body']
a="   expected:=lajur._snapshot_retur50(t,(e.payload->>'tagihan')::uuid,e.akar_id,e.payload->'isian',e.ordinal,e.id,m.ordinal,NULL);"
b="""   IF e.payload?'source'THEN
    target:=lajur._source_ref_retur_pengiriman74(t,e.payload->'source');
    expected:=lajur._snapshot_retur_inti74(t,target,e.akar_id,e.payload->'isian',e.ordinal,e.id,m.ordinal,NULL,'unbilled_delivery');
   ELSE
"""+a+"\n   END IF;"
s=sub(s,a,b)
a="   body:=jsonb_build_object('tagihan',e.payload->>'tagihan','akar',e.akar_id,'aksi',e.aksi,'isian',expected->'isian','fingerprint',e.fingerprint);"
b="""   IF e.payload?'source'THEN
    body:=jsonb_build_object('source',e.payload->'source','akar',e.akar_id,'aksi',e.aksi,'isian',expected->'isian','fingerprint',e.fingerprint);
   ELSE
"""+a+"\n   END IF;"
s=sub(s,a,b)
a="  ELSIF e.aksi IN('ubah','hapus')THEN\n   SELECT * INTO m FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,p_event,'retur_balik');"
b="""  ELSIF e.aksi IN('ubah','hapus')THEN
   SELECT * INTO m FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,p_event,'retur_balik');"""
s=sub(s,a,b)
a="   expected:=lajur._snapshot_koreksi_retur50(t,(e.payload->>'tagihan')::uuid,e.akar_id,e.basis_revisi,e.aksi,e.payload->'isian',e.id,e.ordinal,m.ordinal,c.ordinal);"
b="""   IF e.payload?'source'THEN
    target:=lajur._source_ref_retur_pengiriman74(t,e.payload->'source');
    expected:=lajur._snapshot_koreksi_retur_inti74(t,target,e.akar_id,e.basis_revisi,e.aksi,e.payload->'isian',e.id,e.ordinal,m.ordinal,c.ordinal,'unbilled_delivery');
   ELSE
"""+a+"\n   END IF;"
s=sub(s,a,b)
a="   body:=jsonb_build_object('tagihan',e.payload->>'tagihan','akar',e.akar_id,'basis_revisi',e.basis_revisi,'aksi',e.aksi,'isian',expected->'isian','fingerprint',e.fingerprint);"
b="""   IF e.payload?'source'THEN
    body:=jsonb_build_object('source',e.payload->'source','akar',e.akar_id,'basis_revisi',e.basis_revisi,'aksi',e.aksi,'isian',expected->'isian','fingerprint',e.fingerprint);
   ELSE
"""+a+"\n   END IF;"
s=sub(s,a,b);change(r,s)
a,_,b=(W/'backend/migrations/0074_purchase_return_bridge.sql').read_text().split('$payload_return74$');b=b[:b.index('CREATE CONSTRAINT TRIGGER bukti_penyelesaian74')];a=a[a.index('DO $bridge_return74$'):]
new+=a+'$payload_return74$'+json.dumps(changes,ensure_ascii=False)+'$payload_return74$'+b
p=W/'backend/migrations/0074_sales_return_write.sql';p.write_text(new)
print(json.dumps(dict(status='SOURCE_TRANSFORM_ONLY_NOT_DB_QA',functions=len(changes)+2,sha256=hashlib.sha256(p.read_bytes()).hexdigest())))
