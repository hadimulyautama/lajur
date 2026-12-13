"""Private typed additions to EXISTING62 public RPCs; no new grant/identity.
The old register read/write behavior remains the fallback, without copied logic.
"""
from pathlib import Path
import re,hashlib,json
ROOT=Path(__file__).resolve().parents[2]
def once(s,a,b):
 if s.count(a)!=1:raise ValueError('Existing asset entry source differs: '+a[:70])
 return s.replace(a,b,1)
def definition(name):
 s=(ROOT/'rebuild/migrations/0062_aset_tetap.sql').read_text();rows=list(re.finditer(r'(?m)^CREATE (?:OR REPLACE )?FUNCTION lajur\.'+name+r'\(.*?\$\$;',s,re.S))
 if len(rows)!=1:raise ValueError('Existing public RPC definition required')
 return rows[0].group().split('AS $$',1)[1][:-3]
def patches():
 writer=definition('simpan_aset_register62');reader=definition('snapshot_perolehan_aset62')
 anchor=' PERFORM lajur._kunci_request_aset62(t,ARRAY[$3]);'
 newwriter=once(writer,anchor,anchor+"""
 IF $4 IN('penyesuaian','siap_perbaikan')THEN
  -- Variant uses the domain preview fingerprint/version, never a physical
  -- register revision to pretend a new book version. Existing actions unchanged.
  IF $2 IS DISTINCT FROM 0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tindakan penyesuaian memakai versi pratinjau sumber';END IF;
  IF $4='siap_perbaikan'THEN RETURN lajur._siap_perbaikan_pembelian65($1,$3,data);END IF;
  IF jsonb_typeof(data)IS DISTINCT FROM'object'OR NOT(data?&ARRAY['input','fingerprint'])
  OR data-ARRAY['input','fingerprint']::text[]<>'{}'::jsonb OR jsonb_typeof(data->'input')IS DISTINCT FROM'object'
  OR jsonb_typeof(data->'fingerprint')IS DISTINCT FROM'string'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian dan fingerprint penyesuaian wajib';END IF;
  RETURN(lajur.simpan_penyesuaian_aset($1,$3,data->'input',data->>'fingerprint')->>'id')::uuid;
 END IF;""")
 newreader=once(reader,'BEGIN\n PERFORM lajur._kontrak_aset62();','DECLARE t uuid;parent uuid;BEGIN\n PERFORM lajur._kontrak_aset62();')
 anchor=' RETURN lajur.snapshot_nonstok_kandidat($1,$2,$3,$4,$5);'
 newreader=once(newreader,anchor,""" IF $3 IN('penyesuaian','sumber_penyesuaian','buku_penyesuaian','kesiapan_sumber_perbaikan')THEN
  PERFORM lajur._batas_baca_penyesuaian_aset();
  SELECT k.perusahaan_id INTO STRICT t FROM lajur._konteks_susut63('manusia')k;
  IF $5 IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pembaca penyesuaian tidak menerima asal pembalik';END IF;
  SELECT h.aset_id INTO STRICT parent FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.id)=(t,$1);
  IF $3='penyesuaian'THEN RETURN lajur.pratinjau_penyesuaian_aset(parent,$4);END IF;
  IF $3='kesiapan_sumber_perbaikan'THEN RETURN lajur._baca_status_sumber_perbaikan108(t,parent,$4);END IF;
  IF $4 IS DISTINCT FROM'{}'::jsonb THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pembaca sumber tidak menerima filter tersembunyi';END IF;
  IF $3='sumber_penyesuaian'THEN RETURN lajur.pilihan_sumber_penyesuaian_aset(parent);END IF;
  RETURN lajur.snapshot_penyesuaian_aset(parent);
 END IF;
"""+anchor)
 receipt_source=(ROOT/'rebuild/migrations/0067_pengadaan_barang_komersial.sql').read_text()
 receipt=re.search(r'(?m)^CREATE (?:OR REPLACE )?FUNCTION lajur\.simpan_penerimaan_pembelian65\(.*?\$\$;',receipt_source,re.S).group().split('AS $$',1)[1][:-3]
 old=" OR EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc))THEN"
 newreceipt=once(receipt,old,old[:-4]+"\n OR EXISTS(SELECT FROM lajur.alokasi_perbaikan_pembelian src WHERE(src.perusahaan_id,src.dokumen_id)=(t,p_doc))THEN")
 return [dict(signature=s,old=a,new=b,before_sha256=hashlib.sha256(a.encode()).hexdigest(),after_sha256=hashlib.sha256(b.encode()).hexdigest())for s,a,b in[
 ('lajur.simpan_aset_register62(uuid,integer,uuid,text,jsonb)',writer,newwriter),
 ('lajur.snapshot_perolehan_aset62(uuid,uuid,text,jsonb,uuid)',reader,newreader),
 ('lajur.simpan_penerimaan_pembelian65(uuid,uuid,uuid,integer,integer,text,jsonb)',receipt,newreceipt)]]
def compose():
 data=patches();tag='$asset_entry108$';payload=json.dumps(data,sort_keys=True,separators=(',',':'))
 if tag in payload:raise ValueError('Ambiguous source delimiter')
 return """-- PRIVATE, same public signatures/OID/ACL. No GRANT, raw read or new role.
DO $asset_entry_adapter108$DECLARE c jsonb;f oid;s text;d text;a jsonb;after_attrs jsonb;BEGIN
 IF current_user<>'lajur_pilot_owner'OR NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND mode='ExclusiveLock'
 AND classid=(714602983771::bigint>>32)::oid AND objid=(714602983771::bigint&4294967295)::oid AND objsubid=1)THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Adaptor RPC aset memerlukan installer kanonis';END IF;
 FOR c IN SELECT *FROM jsonb_array_elements("""+tag+payload+tag+"""::jsonb)LOOP
  f:=to_regprocedure(c->>'signature');
  SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT s,d,a FROM pg_proc p WHERE oid=f;
  IF encode(sha256(convert_to(s,'UTF8')),'hex')IS DISTINCT FROM c->>'before_sha256'OR pg_get_userbyid((a->>'proowner')::oid)<>'lajur_pilot_owner'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber RPC aset berbeda dari baseline yang direview';END IF;
  IF(length(d)-length(replace(d,s,'')))/length(s)<>1 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Definisi RPC aset ambigu';END IF;
  EXECUTE replace(d,s,c->>'new');
  SELECT to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT after_attrs FROM pg_proc p WHERE oid=f;
  IF a IS DISTINCT FROM after_attrs OR(SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=f)IS DISTINCT FROM c->>'after_sha256'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Atribut atau hak RPC aset berubah';END IF;
 END LOOP;
END $asset_entry_adapter108$;
"""
