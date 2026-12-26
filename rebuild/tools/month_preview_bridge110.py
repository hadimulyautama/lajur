"""PRIVATE read bridge proposal, not a sealed migration or runtime activation.

The monthly and locked-period projections use the same exact canonical query.
Two private helpers add only input bounds/paging; the existing public facade
retains its OID/ACL and all old modes. No new grant, writer or registry bypass.
Changing this facade invalidates the existing source76 metadata seal on purpose.
It must stay unmounted until an independent successor reference is reviewed.
"""
from pathlib import Path
import hashlib,json,re
import next108_closing_source as canonical
ROOT=Path(__file__).resolve().parents[2]
QUERY_SHA='d789ea253157b0b4b31d175030492cdd50fc8c6185fc87e9a63bdf78759903fe'
OLD_BODY_SHA='2d012e42103aca5accd3fa7e449f51aabcdc4f0961eeef20f1923d455924f462'
SOURCE76='c292fa0ece2dc0d593ad3df25fba728e57874787b2736984e554094a9fa2ae2a'
PRIVATE=('lajur._snapshot_bulanan_halaman110(uuid,date,date,date,integer,integer,integer)','lajur._pratinjau_bulanan110(jsonb)')
PUBLIC='lajur.baca_kontrol_periode_buku(text,jsonb)'
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def parts():
 query=canonical.query()
 if sha(query)!=QUERY_SHA:raise ValueError('Canonical source76 query differs')
 anchor='), bounds AS('
 if query.count('WITH p AS (')!=1 or query.count(anchor)!=1:raise ValueError('Canonical bounds ambiguous')
 # Only the caller-owned bound CTE changes; every ledger/due/source/correction
 # expression, ordering, count and fingerprint is inherited byte-for-byte.
 tail=query.split(anchor,1)[1]
 paged='WITH p AS(SELECT p_company company,p_start s,p_end e,p_today today,p_page page,p_account_page account_page,p_size per_page), bounds AS('+tail
 source=(ROOT/'backend/migrations/pending_period_control.sql').read_text()
 m=re.search(r'CREATE FUNCTION lajur.baca_kontrol_periode_buku\(p_kind text,p_filter jsonb\)RETURNS jsonb\nLANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS \$\$(.*?)\$\$;',source,re.S)
 if not m or sha(m.group(1))!=OLD_BODY_SHA:raise ValueError('Reviewed public period reader differs')
 old=m.group(1);anchor='\nBEGIN\n BEGIN\n'
 if old.count(anchor)!=1:raise ValueError('Public reader boundary ambiguous')
 new=old.replace(anchor,"\nBEGIN\n IF p_kind='month_preview'THEN RETURN lajur._pratinjau_bulanan110(p_filter);END IF;\n BEGIN\n",1)
 return query,paged,old,new
def compose():
 _,paged,old,new=parts()
 kernel='''CREATE FUNCTION lajur._snapshot_bulanan_halaman110(p_company uuid,p_start date,p_end date,p_today date,p_page integer,p_account_page integer,p_size integer)RETURNS jsonb
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $month_query110$
'''+paged+'\n$month_query110$;\n'
 validator='''CREATE FUNCTION lajur._pratinjau_bulanan110(p jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $month_bounds110$
DECLARE t uuid;s date;e date;today date;page integer;account_page integer;size integer;
BEGIN
 IF current_setting('transaction_isolation')<>'repeatable read'OR current_setting('transaction_read_only')<>'on'THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Pratinjau bulanan memerlukan snapshot baca saja';END IF;
 BEGIN SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 EXCEPTION WHEN NO_DATA_FOUND OR TOO_MANY_ROWS THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Periode tidak tersedia';END;
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['company_id','from','to','page','account_page','per_page'])
 OR p-ARRAY['company_id','from','to','page','account_page','per_page']::text[]<>'{}'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter pratinjau bulanan tidak sah';END IF;
 IF jsonb_typeof(p->'company_id')IS DISTINCT FROM'string'OR(p->>'company_id')::uuid IS DISTINCT FROM t THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Periode tidak tersedia';END IF;
 IF jsonb_typeof(p->'from')IS DISTINCT FROM'string'OR jsonb_typeof(p->'to')IS DISTINCT FROM'string'
 OR(p->>'from')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR(p->>'to')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
 OR jsonb_typeof(p->'page')IS DISTINCT FROM'number'OR(p->>'page')!~'^[1-9][0-9]{0,6}$'
 OR jsonb_typeof(p->'account_page')IS DISTINCT FROM'number'OR(p->>'account_page')!~'^[1-9][0-9]{0,6}$'
 OR jsonb_typeof(p->'per_page')IS DISTINCT FROM'number'OR(p->>'per_page')NOT IN('10','20','50','100')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tanggal dan halaman10,20,50 atau100';END IF;
 s:=(p->>'from')::date;e:=(p->>'to')::date;today:=(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date;
 page:=(p->>'page')::integer;account_page:=(p->>'account_page')::integer;size:=(p->>'per_page')::integer;
 IF NOT isfinite(s)OR NOT isfinite(e)OR s<>date_trunc('month',s)::date OR e<>(date_trunc('month',s)+interval'1 month -1 day')::date
 OR s>today OR page>1000000 OR account_page>1000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih satu bulan buku yang sudah dimulai';END IF;
 RETURN lajur._snapshot_bulanan_halaman110(t,s,e,today,page,account_page,size);
END $month_bounds110$;
'''
 revokes=''.join('REVOKE ALL ON FUNCTION '+f+'FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;\n' for f in PRIVATE)
 # Typed installer patch uses the original complete definition, keeping OID,
 # owner, security, volatility, search_path and ACL byte-identical.
 payload=json.dumps(dict(signature=PUBLIC,old=old,new=new,before_sha256=sha(old),after_sha256=sha(new)),sort_keys=True,separators=(',',':'))
 patch='''DO $month_facade110$DECLARE c jsonb;f oid;s text;d text;a jsonb;after_attrs jsonb;BEGIN
 c:=$month_patch110$'''+payload+'''$month_patch110$::jsonb;f:=to_regprocedure(c->>'signature');
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT s,d,a FROM pg_proc p WHERE oid=f;
 IF encode(sha256(convert_to(s,'UTF8')),'hex')IS DISTINCT FROM c->>'before_sha256'OR pg_get_userbyid((a->>'proowner')::oid)<>'lajur_pilot_owner'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber pembaca periode berbeda';END IF;
 IF(length(d)-length(replace(d,s,'')))/length(s)<>1 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Definisi pembaca periode ambigu';END IF;
 EXECUTE replace(d,s,c->>'new');
 SELECT to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT after_attrs FROM pg_proc p WHERE oid=f;
 IF a IS DISTINCT FROM after_attrs OR(SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=f)IS DISTINCT FROM c->>'after_sha256'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Atribut pembaca periode berubah';END IF;
END $month_facade110$;
'''
 pre='''-- PRIVATE ONLY: requires a separately reviewed source reference/seal before mounting.
DO $month_owner110$BEGIN
 IF current_user<>'lajur_pilot_owner'OR NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND mode='ExclusiveLock'
 AND classid=(714602983771::bigint>>32)::oid AND objid=(714602983771::bigint&4294967295)::oid AND objsubid=1)THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Adaptor baca bulanan memerlukan installer kanonis';END IF;
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0076_laporan_periode_aset')IS DISTINCT FROM'''+"'"+SOURCE76+"'"+'''THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber76 belum cocok';END IF;
END $month_owner110$;
'''
 return pre+kernel+validator+revokes+patch
def manifest():
 _,paged,old,new=parts();raw=compose()
 return dict(status='PRIVATE_UNSEALED_READ_BRIDGE_NOT_ACTIVATABLE',source76=SOURCE76,canonical_query_sha256=QUERY_SHA,paged_query_sha256=sha(paged),before_public_body_sha256=sha(old),after_public_body_sha256=sha(new),bridge_sql_sha256=sha(raw),public_signature=PUBLIC,new_private_helpers=list(PRIVATE),acl_changed=False,writer_changed=False,registry_changed=False,requires_independent_reference_and_reseal=True)
