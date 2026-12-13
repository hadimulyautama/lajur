"""Private overlay for visible source completeness and the existing worker.
No new schedule/policy, second calculation or grant. Lifetime claims remain the
canonical budget; cutoff status is delegated to the one source projection.
"""
from pathlib import Path
import re,json,hashlib
ROOT=Path(__file__).resolve().parents[2]
def once(s,a,b):
 if s.count(a)!=1:raise ValueError('Readiness source anchor differs')
 return s.replace(a,b,1)
def body(path,name):
 s=(ROOT/path).read_text();r=list(re.finditer(r'(?m)^CREATE (?:OR REPLACE )?FUNCTION lajur\.'+name+r'\(.*?\$\$;',s,re.S))
 if len(r)!=1:raise ValueError('One source body required')
 return r[0][0].split('AS $$',1)[1][:-3]
def patches():
 book=body('rebuild/qa/aset_tetap/adjustment108/native/02_book.sql','snapshot_penyesuaian_aset')
 newbook=once(book,'DECLARE t uuid;a uuid;b jsonb;BEGIN','DECLARE t uuid;a uuid;b jsonb;pending_count bigint;pending_value numeric;work_count bigint;BEGIN')
 anchor=" RETURN b||jsonb_build_object('book_value',(b->>'cost')::bigint-(b->>'accumulated')::bigint,'book_verified',true);"
 newbook=once(newbook,anchor,""" SELECT count(*)FILTER(WHERE x->'requires_review'='true'::jsonb),
 coalesce(sum((x->>'pending_minor')::numeric)FILTER(WHERE x->'requires_review'='true'::jsonb),0),
 count(*)FILTER(WHERE x->>'kind'='reklas_dari_pengerjaan'AND x->'ready_at_cutoff'='false'::jsonb AND(x->>'pending_minor')::numeric>0)
 INTO pending_count,pending_value,work_count FROM lajur._status_sumber_perbaikan108(t,p_asset,(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date)x;
 RETURN b||jsonb_build_object('book_value',(b->>'cost')::bigint-(b->>'accumulated')::bigint,'book_verified',pending_count=0,
 'pending_source_count',pending_count,'pending_source_minor',pending_value::text,'work_in_progress_count',work_count);""")
 posting=body('rebuild/qa/aset_tetap/adjustment108/native/05_component_posting.sql','_posting_susut_komponen_kandidat')
 newposting=once(posting,' b:=lajur._snapshot_penyesuaian_aset(p_asset);',""" IF EXISTS(SELECT FROM lajur._status_sumber_perbaikan108(t,p_asset,today_value)x WHERE x->'requires_review'='true'::jsonb)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber perbaikan belum lengkap diadopsi; penyusutan menunggu rekonsiliasi sumber';END IF;
 b:=lajur._snapshot_penyesuaian_aset(p_asset);""")
 return[dict(signature=s,old=a,new=b,before_sha256=hashlib.sha256(a.encode()).hexdigest(),after_sha256=hashlib.sha256(b.encode()).hexdigest())for s,a,b in[
 ('lajur.snapshot_penyesuaian_aset(uuid)',book,newbook),('lajur._posting_susut_komponen_kandidat(uuid,uuid,uuid,integer,uuid)',posting,newposting)]]
def compose():
 data=patches();tag='$source_ready108$';payload=json.dumps(data,sort_keys=True,separators=(',',':'))
 if tag in payload:raise ValueError('Ambiguous source delimiter')
 return """-- PRIVATE source completeness; original OID/ACL/actor/lock checks retained.
DO $source_ready_adapter108$DECLARE c jsonb;f oid;s text;d text;a jsonb;after_attrs jsonb;BEGIN
 IF current_user<>'lajur_pilot_owner'OR NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND mode='ExclusiveLock'
 AND classid=(714602983771::bigint>>32)::oid AND objid=(714602983771::bigint&4294967295)::oid AND objsubid=1)THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Kesiapan sumber memerlukan installer kanonis';END IF;
 FOR c IN SELECT *FROM jsonb_array_elements("""+tag+payload+tag+"""::jsonb)LOOP
  f:=to_regprocedure(c->>'signature');SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT s,d,a FROM pg_proc p WHERE oid=f;
  IF encode(sha256(convert_to(s,'UTF8')),'hex')IS DISTINCT FROM c->>'before_sha256'OR pg_get_userbyid((a->>'proowner')::oid)<>'lajur_pilot_owner'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber kesiapan aset berubah';END IF;
  IF(length(d)-length(replace(d,s,'')))/length(s)<>1 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Definisi kesiapan ambigu';END IF;
  EXECUTE replace(d,s,c->>'new');SELECT to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT after_attrs FROM pg_proc p WHERE oid=f;
  IF a IS DISTINCT FROM after_attrs OR(SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=f)IS DISTINCT FROM c->>'after_sha256'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Atribut atau izin kesiapan berubah';END IF;
 END LOOP;
END $source_ready_adapter108$;
"""
