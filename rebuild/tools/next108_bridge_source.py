"""Pure integrator-owned bridge preparation. Never reads a DB, changes ACL or seals a release."""
import hashlib,re
BASE='1308f6f714f8dc7afa482610ac80d4ef99113ece'
DISPATCH='lajur.jalankan_susut_aset62(uuid,integer,integer,uuid)'
SELECTOR='lajur.aset_susut_jatuh_tempo62(integer,uuid[])'
NUMBER='lajur._sumber_nomor_jurnal37(uuid,uuid)'
HOOKS=(
 'lajur._jalankan_susut_penyesuaian(uuid,uuid,integer,integer,uuid)',
 'lajur._aset_susut_lama_berlaku(uuid,uuid,date)',
 'lajur._aset_susut_penyesuaian_jatuh_tempo(uuid,integer,uuid[])',
 'lajur._sumber_jurnal_penyesuaian(uuid,uuid)',
 'lajur._kewajiban_susut_penyesuaian(uuid,date,date,date)',
)
ENGINE_CODES=('AJA','SKA')

def once(source,old,new):
 if source.count(old)!=1:raise ValueError('Stale or ambiguous bridge anchor')
 return source.replace(old,new,1)

def dispatch(source):
 s=once(source,'DECLARE t uuid;','DECLARE bridge_result jsonb;t uuid;')
 anchor="SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_susut63('sistem')k;"
 s=once(s,anchor,anchor+"""
 IF p_akar IS NULL OR p_key IS NULL OR p_versi IS NULL OR p_versi NOT BETWEEN 1 AND 1000000 OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 1200 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pelaksanaan efektif tidak sah';END IF;
 -- New callback takes the canonical request/acquisition locks and revalidates
 -- plan/fence. NULL means unmanaged only, never a skipped managed obligation.
 bridge_result:=lajur._jalankan_susut_penyesuaian(t,p_akar,p_versi,p_ordinal,p_key);
 IF bridge_result IS NOT NULL THEN
  IF jsonb_typeof(bridge_result)IS DISTINCT FROM'object'OR jsonb_typeof(bridge_result->'jenis')IS DISTINCT FROM'string'THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hasil penyusutan efektif tidak sah';END IF;
  RETURN bridge_result;
 END IF;""")
 anchor="PERFORM 1 FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.id)=(t,p.perolehan_id)FOR UPDATE;\n IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;"
 s=once(s,anchor,anchor+"""
 IF lajur._aset_susut_lama_berlaku(t,p_akar,bookday)IS NOT TRUE THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Rencana lama telah digantikan; penulisan lama tertahan';END IF;""")
 return s

def selector(source):
 s=once(source,'DECLARE t uuid;a uuid;BEGIN','DECLARE t uuid;a uuid;bridge_jobs jsonb;BEGIN')
 marker=" RETURN QUERY WITH pending AS("
 before,query=s.split(marker)if s.count(marker)==1 else(_ for _ in()).throw(ValueError('Stale selector anchor'))
 ending=' LIMIT p_batas;\nEND $$;'
 # pg_get_functiondef uses a generated dollar tag; source metadata is normalized
 # by the loader to $$, without changing the function body.
 if not query.endswith(ending):raise ValueError('Unknown selector terminator')
 oldquery='WITH pending AS('+query[:-len('\nEND $$;')]
 oldquery=once(oldquery,"'tanggal',j.due_day)","'tanggal',j.due_day,'last_attempt',j.last_attempt)")
 oldquery=once(oldquery,'AND(j.cutoff IS NULL OR j.due_day<j.cutoff)','AND lajur._aset_susut_lama_berlaku(t,j.aset_id,j.due_day)IS TRUE\n AND(j.cutoff IS NULL OR j.due_day<j.cutoff)')
 oldquery=oldquery.rstrip().removesuffix(';')
 validation="""
 SELECT coalesce(jsonb_agg(x),'[]')INTO bridge_jobs FROM lajur._aset_susut_penyesuaian_jatuh_tempo(t,p_batas,p_kecuali)x;
 IF jsonb_array_length(bridge_jobs)>p_batas OR EXISTS(SELECT FROM jsonb_array_elements(bridge_jobs)x
  WHERE jsonb_typeof(x)IS DISTINCT FROM'object'OR NOT(x?&ARRAY['company_id','akar','versi','ordinal','tanggal','last_attempt'])
  OR x-ARRAY['company_id','akar','versi','ordinal','tanggal','last_attempt']::text[]<>'{}'
  OR x->>'company_id'IS DISTINCT FROM t::text OR jsonb_typeof(x->'versi')IS DISTINCT FROM'number'
  OR jsonb_typeof(x->'ordinal')IS DISTINCT FROM'number'OR x->>'versi'!~'^[1-9][0-9]{0,6}$'OR x->>'ordinal'!~'^[1-9][0-9]{0,3}$'
  OR(x->>'ordinal')::integer>1200 OR(x->>'versi')::integer>1000000
  OR lajur._id_penerimaan68(x->>'akar')=ANY(p_kecuali)
  OR lajur._tanggal_penerimaan68(x->>'tanggal')>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Antrean rencana efektif tidak sesuai kontrak';END IF;
 IF(SELECT count(*)<>count(DISTINCT x->>'akar')FROM jsonb_array_elements(bridge_jobs)x)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Antrean komponen berulang';END IF;
 RETURN QUERY WITH legacy_jobs(job)AS(
 """
 return before+validation+oldquery+"""
 ), combined AS(SELECT job FROM legacy_jobs UNION ALL SELECT value FROM jsonb_array_elements(bridge_jobs))
 SELECT job-ARRAY['last_attempt','company_id']::text[] FROM combined
 ORDER BY (job->>'last_attempt')::timestamptz ASC NULLS FIRST,(job->>'tanggal')::date,(job->>'akar')::uuid LIMIT p_batas;
END $$;"""

PRIVATE_ACL="""DO $private_hooks$DECLARE sig text;id oid;BEGIN
 FOREACH sig IN ARRAY ARRAY[__HOOKS__]LOOP
  id:=to_regprocedure(sig);
  IF id IS NULL OR NOT EXISTS(SELECT FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner JOIN pg_language l ON l.oid=p.prolang
   WHERE p.oid=id AND r.rolname='lajur_pilot_owner'AND NOT p.prosecdef AND l.lanname IN('sql','plpgsql')
   AND NOT EXISTS(SELECT FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a WHERE a.privilege_type='EXECUTE'AND a.grantee<>p.proowner))THEN
   RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Hook aset native belum lengkap atau bukan privat';END IF;
 END LOOP;
END $private_hooks$;"""

def number(source):
 prefix='CREATE OR REPLACE FUNCTION lajur._sumber_nomor_jurnal37('
 if not source.startswith(prefix):raise ValueError('Expected canonical pg_get_functiondef header')
 if source.count('_sumber_nomor_jurnal37(')!=1:raise ValueError('Recursive source resolver is unsupported')
 backup=once(source,prefix,'CREATE FUNCTION lajur._sumber_nomor_jurnal_sebelum_next108(')
 wrapper="""
REVOKE ALL ON FUNCTION lajur._sumber_nomor_jurnal_sebelum_next108(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur._sumber_nomor_jurnal37(p_perusahaan uuid,p_jurnal uuid)
RETURNS TABLE(mesin text,peristiwa_id uuid,kaki text,asal_jurnal uuid)
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE old record;fresh record;n integer;BEGIN
 SELECT *INTO STRICT old FROM lajur._sumber_nomor_jurnal_sebelum_next108(p_perusahaan,p_jurnal);
 n:=0;
 FOR fresh IN SELECT *FROM lajur._sumber_jurnal_penyesuaian(p_perusahaan,p_jurnal)LIMIT 2 LOOP
  n:=n+1;IF n>1 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal mempunyai sumber ganda';END IF;
 END LOOP;
 IF n=0 THEN RETURN QUERY SELECT old.mesin,old.peristiwa_id,old.kaki,old.asal_jurnal;RETURN;END IF;
 IF n<>1 OR old.mesin<>'LAMA'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal mempunyai sumber ganda';END IF;
 IF fresh.mesin IS NULL OR fresh.mesin NOT IN('AJA','SKA')OR fresh.peristiwa_id IS NULL OR fresh.peristiwa_id='00000000-0000-0000-0000-000000000000'::uuid OR fresh.kaki IS NULL OR fresh.kaki NOT IN('catat','balik')
 OR(fresh.kaki='balik')IS DISTINCT FROM(fresh.asal_jurnal IS NOT NULL)OR fresh.asal_jurnal=p_jurnal OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id)=(p_perusahaan,p_jurnal))
 OR(fresh.asal_jurnal IS NOT NULL AND NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id)=(p_perusahaan,fresh.asal_jurnal)))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas sumber penyesuaian aset tidak sah';END IF;
 RETURN QUERY SELECT fresh.mesin,fresh.peristiwa_id,fresh.kaki,fresh.asal_jurnal;
END $$;
"""
 return backup+'\n'+wrapper

def normalized_definition(source):
 m=re.search(r'\bAS (\$[A-Za-z0-9_]*\$)',source)
 if not m or source.count(m[1])!=2 or(m[1]!='$$'and '$$'in source):raise ValueError('Unknown outer function body delimiter')
 return source.replace(m[1],'$$').rstrip().removesuffix(';')+';'

def literal(s):return "'"+s.replace("'","''")+"'"

def source_guard(entries):
 values=[]
 for sig,item in entries.items():
  if item.get('owner')!='lajur_pilot_owner'or type(item.get('acl'))is not list:raise ValueError('Exact owner/ACL receipt required')
  import json
  values.append('('+literal(sig)+','+literal(item['sha256'])+','+literal(json.dumps(item['acl'],separators=(',',':')))+'::jsonb)')
 return """DO $bridge_before$DECLARE r record;p pg_proc%ROWTYPE;a jsonb;BEGIN
 IF NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND mode='ExclusiveLock'
  AND classid=(714602983771::bigint>>32)::oid AND objid=(714602983771::bigint&4294967295)::oid AND objsubid=1)THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Bridge memerlukan kunci otoritas eksklusif installer';END IF;
 FOR r IN SELECT *FROM(VALUES """+','.join(values)+""")x(sig,sha,acl)LOOP
  SELECT *INTO STRICT p FROM pg_proc WHERE oid=to_regprocedure(r.sig);
  SELECT coalesce(jsonb_agg(jsonb_build_array(CASE WHEN x.grantee=0 THEN'PUBLIC'ELSE pg_get_userbyid(x.grantee)END,
   pg_get_userbyid(x.grantor),x.privilege_type,x.is_grantable)ORDER BY CASE WHEN x.grantee=0 THEN'PUBLIC'ELSE pg_get_userbyid(x.grantee)END,
   pg_get_userbyid(x.grantor),x.privilege_type,x.is_grantable),'[]')INTO a FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))x;
  IF pg_get_userbyid(p.proowner)<>'lajur_pilot_owner'OR encode(sha256(convert_to(pg_get_functiondef(p.oid),'UTF8')),'hex')<>r.sha OR a<>r.acl THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Definisi atau hak sumber bridge telah berubah';END IF;
 END LOOP;
END $bridge_before$;"""

def prepare(metadata,*,expected_metadata_sha256):
 """Input pins must come from the reviewed exact108 native catalogue artifact.
 Hash matching binds source only; this function neither approves nor seals it.
 """
 import json
 raw=json.dumps(metadata,sort_keys=True,separators=(',',':')).encode()
 if hashlib.sha256(raw).hexdigest()!=expected_metadata_sha256 or metadata.get('base_sha')!=BASE:raise ValueError('Source metadata mismatch')
 entries=metadata.get('functions',{})
 if set(entries)!={DISPATCH,SELECTOR,NUMBER}:raise ValueError('Complete exact bridge metadata required')
 values={}
 for sig,item in entries.items():
  definition=item.get('definition','')
  if hashlib.sha256(definition.encode()).hexdigest()!=item.get('sha256'):raise ValueError('Stale definition pin')
  values[sig]=normalized_definition(definition)
 private=PRIVATE_ACL.replace('__HOOKS__',','.join(literal(s)for s in HOOKS))
 no_collision="""DO $number_scope$BEGIN
 IF EXISTS(SELECT FROM lajur.nomor_jurnal37 WHERE mesin IN('AJA','SKA'))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kode mesin calon sudah dipakai; tinjau ulang reservasi';END IF;
END $number_scope$;"""
 return {'status':'PRIVATE_UNSEALED_BRIDGE_SOURCE',
  'worker_sql':source_guard({k:entries[k]for k in(DISPATCH,SELECTOR)})+'\n'+private+'\n'+dispatch(values[DISPATCH])+'\n'+selector(values[SELECTOR]),
  'source37_sql':source_guard({NUMBER:entries[NUMBER]})+'\n'+no_collision+'\n'+number(values[NUMBER]),
  'engine_codes':ENGINE_CODES,
  'limits':['Requires native Tim Dua hooks; no helper stubs are release evidence','Not a registry, grant, installer or deploy artifact']}
