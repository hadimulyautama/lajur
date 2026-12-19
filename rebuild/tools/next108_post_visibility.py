"""Separate volatile canonical posting from STABLE proof snapshot evaluation.
No weaker proof, new writer, grant or financial policy; original bodies are bound.
"""
from pathlib import Path
import re,json,hashlib
import next108_source_readiness as readiness
ROOT=Path(__file__).resolve().parents[2]
def once(s,a,b):
 if s.count(a)!=1:raise ValueError('Posting visibility source differs')
 return s.replace(a,b,1)
def patches():
 original=(ROOT/'rebuild/qa/aset_tetap/adjustment108/native/04_operations.sql').read_text()
 source=re.search(r'(?m)^CREATE FUNCTION lajur.simpan_penyesuaian_aset\(.*?\$\$;',original,re.S)[0].split('AS $$',1)[1][:-3]
 revised=once(source,'event_id uuid;previous_id uuid;plan_id uuid;journal uuid;','event_id uuid;previous_id uuid;plan_id uuid;journal uuid;posted_journal uuid;')
 revised=once(revised,"  IF lajur._posting_shared_penyesuaian_aset(p_asset,event_id,p_key,ef,q->'lines',q,'AT')IS DISTINCT FROM journal", "  posted_journal:=lajur._posting_shared_penyesuaian_aset(p_asset,event_id,p_key,ef,q->'lines',q,'AT');\n  -- A fresh SQL statement must observe the committed-in-this-transaction post.\n  IF posted_journal IS DISTINCT FROM journal")
 posting=next(p['new']for p in readiness.patches()if p['signature'].startswith('lajur._posting_susut_komponen_kandidat'))
 posted=once(posting,'revision_id uuid;event_id uuid;journal uuid;','revision_id uuid;event_id uuid;journal uuid;posted_journal uuid;')
 posted=once(posted,"  IF lajur._posting_shared_penyesuaian_aset(p_asset,event_id,p_key,due_day,lines,\n   jsonb_build_object('plan',to_jsonb(p),'book_proof',b->>'ledger_proof','ordinal',p_ordinal,'kind','penyusutan'),'SUSUT')IS DISTINCT FROM journal", "  posted_journal:=lajur._posting_shared_penyesuaian_aset(p_asset,event_id,p_key,due_day,lines,\n   jsonb_build_object('plan',to_jsonb(p),'book_proof',b->>'ledger_proof','ordinal',p_ordinal,'kind','penyusutan'),'SUSUT');\n  IF posted_journal IS DISTINCT FROM journal")
 return[dict(signature=s,old=a,new=b,before_sha256=hashlib.sha256(a.encode()).hexdigest(),after_sha256=hashlib.sha256(b.encode()).hexdigest())for s,a,b in[('lajur.simpan_penyesuaian_aset(uuid,uuid,jsonb,text)',source,revised),('lajur._posting_susut_komponen_kandidat(uuid,uuid,uuid,integer,uuid)',posting,posted)]]
def compose():
 data=patches();tag='$post_visibility108$';payload=json.dumps(data,sort_keys=True,separators=(',',':'))
 if tag in payload:raise ValueError('Ambiguous source delimiter')
 return """-- PRIVATE snapshot-order correction, same OID/ACL and all proof checks.
DO $post_visibility_adapter108$DECLARE c jsonb;f oid;s text;d text;a jsonb;observed jsonb;BEGIN
 IF current_user<>'lajur_pilot_owner'OR NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND mode='ExclusiveLock'
 AND classid=(714602983771::bigint>>32)::oid AND objid=(714602983771::bigint&4294967295)::oid AND objsubid=1)THEN
 RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Urutan bukti memerlukan installer kanonis';END IF;
 FOR c IN SELECT *FROM jsonb_array_elements("""+tag+payload+tag+"""::jsonb)LOOP
  f:=to_regprocedure(c->>'signature');SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT s,d,a FROM pg_proc p WHERE oid=f;
  IF encode(sha256(convert_to(s,'UTF8')),'hex')IS DISTINCT FROM c->>'before_sha256'OR pg_get_userbyid((a->>'proowner')::oid)<>'lajur_pilot_owner'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber posting berubah';END IF;
  IF(length(d)-length(replace(d,s,'')))/length(s)<>1 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Definisi posting ambigu';END IF;
  EXECUTE replace(d,s,c->>'new');SELECT to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT observed FROM pg_proc p WHERE oid=f;
  IF a IS DISTINCT FROM observed OR(SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=f)IS DISTINCT FROM c->>'after_sha256'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Izin atau atribut posting berubah';END IF;
 END LOOP;
END $post_visibility_adapter108$;
"""
