"""Private source-bound cooldown projection; no DB, seal, clock or deploy action."""
from pathlib import Path
import re,hashlib,json
ROOT=Path(__file__).resolve().parents[2]
def once(s,a,b):
 if s.count(a)!=1:raise ValueError('Worker source anchor differs: '+a[:75])
 return s.replace(a,b,1)
def fn(s,n):
 rows=list(re.finditer(r'(?m)^CREATE (?:OR REPLACE )?FUNCTION lajur\.'+n+r'\(.*?\$\$;',s,re.S))
 if len(rows)!=1:raise ValueError('Exact worker definition required: '+n)
 return rows[0].group().split('AS $$',1)[1][:-3]
def patches():
 original=(ROOT/'rebuild/qa/aset_tetap/adjustment108/native/09_integrator_hooks.sql').read_text()
 runner=fn(original,'_jalankan_susut_penyesuaian');obligations=fn(original,'_kewajiban_susut_penyesuaian')
 after=once(runner,'DECLARE c lajur.komponen_penyesuaian_aset_kandidat%ROWTYPE;plan_id uuid;result jsonb;',
 'DECLARE a uuid;principal oid;attempt_id uuid:=gen_random_uuid();envelope jsonb;reason text;day date;known lajur.percobaan_komponen_penyesuaian108%ROWTYPE;plan lajur.rencana_komponen_aset_kandidat%ROWTYPE;c lajur.komponen_penyesuaian_aset_kandidat%ROWTYPE;plan_id uuid;result jsonb;')
 anchor=" result:=lajur._posting_susut_komponen_kandidat(c.aset_id,c.id,plan_id,p_ordinal,p_key);"
 after=once(after,anchor,""" PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.pengguna_id,k.prinsipal_oid INTO STRICT a,principal FROM lajur._konteks_susut63('sistem')k;
 PERFORM lajur._kunci_request_aset62(t,ARRAY[p_key]);
 envelope:=jsonb_build_object('aksi','penyusutan','aset',c.aset_id,'komponen',c.id,'rencana',plan_id,'ordinal',p_ordinal);
 SELECT *INTO known FROM lajur.percobaan_komponen_penyesuaian108 x WHERE(x.perusahaan_id,x.permintaan_id)=(t,p_key);
 IF known.id IS NOT NULL THEN
  IF(known.aset_id,known.komponen_id,known.rencana_id,known.ordinal,known.pengguna_id,known.prinsipal,known.prinsipal_oid,known.payload)
   IS DISTINCT FROM(c.aset_id,c.id,plan_id,p_ordinal,a,session_user::name,principal,envelope)
   OR NOT EXISTS(SELECT FROM lajur.request_aset_kandidat r WHERE(r.perusahaan_id,r.permintaan_id,r.pengguna_id,r.jalur,r.payload,r.hasil_id)=(t,p_key,a,'penyusutan',envelope,known.id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci percobaan komponen sudah dipakai dengan data lain';END IF;
  RETURN jsonb_build_object('jenis','gagal','jurnal',NULL,'alasan',known.alasan,'tanggal',known.tanggal,'company',t,'parent',c.aset_id,'component',c.id,'document_id',c.akar,'version_id',plan_id,'version',p_versi,'ordinal',p_ordinal);
 END IF;
 -- Locks and live System authority belong to the OUTER transaction. Failure in
 -- the posting subtransaction cannot release the source/nonce serialization.
 PERFORM lajur._kunci_shared_penyesuaian_aset(c.aset_id,p_key,envelope,'sistem');
 SELECT *INTO STRICT plan FROM lajur.rencana_komponen_aset_kandidat x WHERE(x.perusahaan_id,x.id)=(t,plan_id);
 day:=CASE WHEN plan.mulai IS NOT NULL THEN lajur.tanggal_susut63(plan.mulai,p_ordinal)END;
 IF EXISTS(SELECT FROM lajur.percobaan_komponen_penyesuaian108 x WHERE(x.perusahaan_id,x.rencana_id,x.ordinal)=(t,plan_id,p_ordinal)
  AND x.waktu>clock_timestamp()-interval'5 minutes')AND NOT EXISTS(SELECT FROM lajur.pelaksanaan_komponen_aset_kandidat x WHERE(x.perusahaan_id,x.rencana_id,x.ordinal)=(t,plan_id,p_ordinal))THEN
  result:=jsonb_build_object('jenis','menunggu_ulang','jurnal',NULL,'tanggal',day);
 ELSE
  BEGIN
   result:=lajur._posting_susut_komponen_kandidat(c.aset_id,c.id,plan_id,p_ordinal,p_key);
  EXCEPTION WHEN SQLSTATE 'P0003'THEN
   GET STACKED DIAGNOSTICS reason=MESSAGE_TEXT;
   -- A nonstarted/future/out-of-range request is not an overdue attempt and
   -- must not manufacture historical evidence or consume an ordinal.
   IF plan.mode<>'dengan'OR day IS NULL OR p_ordinal>plan.umur OR day>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN RAISE;END IF;
   reason:=left(reason,240);
   INSERT INTO lajur.percobaan_komponen_penyesuaian108(perusahaan_id,id,aset_id,komponen_id,rencana_id,ordinal,tanggal,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,alasan,payload)
   VALUES(t,attempt_id,c.aset_id,c.id,plan_id,p_ordinal,day,p_key,a,session_user,principal,reason,envelope);
   INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id)VALUES(t,p_key,a,'penyusutan',envelope,attempt_id);
   result:=jsonb_build_object('jenis','gagal','jurnal',NULL,'alasan',reason,'tanggal',day);
  END;
 END IF;""")
 newob=once(obligations,'coalesce(rv.formula_valid,false)formula_valid,','last_failure.waktu failure_time,last_failure.alasan failure_reason,coalesce(rv.formula_valid,false)formula_valid,')
 anchor="  WHERE s.perusahaan_id=t AND(s.mulai+make_interval(months=>g.ke-1))::date BETWEEN p_start AND least(p_end,p_today)"
 newob=once(newob,anchor,"""  LEFT JOIN LATERAL(SELECT failed.waktu,failed.alasan FROM lajur.percobaan_komponen_penyesuaian108 failed
   WHERE(failed.perusahaan_id,failed.rencana_id,failed.ordinal)=(t,s.version_id,g.ke)ORDER BY failed.waktu DESC,failed.id DESC LIMIT 1)last_failure ON true
"""+anchor)
 newob=once(newob,'attempted_at:=item.waktu;','attempted_at:=coalesce(item.waktu,item.failure_time);')
 newob=once(newob,"CASE WHEN item.entry_id IS NULL THEN NULL WHEN valid THEN", "CASE WHEN item.entry_id IS NULL THEN CASE WHEN item.failure_time IS NOT NULL THEN'gagal'END WHEN valid THEN")
 newob=once(newob,"   WHEN item.entry_id IS NOT NULL AND NOT valid THEN'Entri tidak membuktikan alokasi dan jurnal kanonis periode ini'END;", "   WHEN item.entry_id IS NOT NULL AND NOT valid THEN'Entri tidak membuktikan alokasi dan jurnal kanonis periode ini'\n   WHEN item.entry_id IS NULL THEN item.failure_reason END;")
 due=fn((ROOT/'backend/migrations/pending_asset_due_adapter.sql').read_text(),'_aset_susut_penyesuaian_jatuh_tempo')
 newdue=once(due,'FROM root_head x WHERE x.last_kind IS NULL',"""FROM root_head x WHERE(x.last_kind IS NULL OR(x.last_kind='gagal'AND x.amount_minor IS NULL))
 AND NOT EXISTS(SELECT FROM lajur.percobaan_komponen_penyesuaian108 failed WHERE(failed.perusahaan_id,failed.rencana_id,failed.ordinal)=(t,x.version_id,x.ordinal)
  AND failed.waktu>clock_timestamp()-interval'5 minutes')""")
 return [dict(signature=s,old=a,new=b,before_sha256=hashlib.sha256(a.encode()).hexdigest(),after_sha256=hashlib.sha256(b.encode()).hexdigest())for s,a,b in[
 ('lajur._jalankan_susut_penyesuaian(uuid,uuid,integer,integer,uuid)',runner,after),
 ('lajur._kewajiban_susut_penyesuaian(uuid,date,date,date)',obligations,newob),
 ('lajur._aset_susut_penyesuaian_jatuh_tempo(uuid,integer,uuid[])',due,newdue)]]
def compose():
 data=patches();tag='$asset_retry108$';payload=json.dumps(data,sort_keys=True,separators=(',',':'))
 if tag in payload:raise ValueError('Ambiguous source delimiter')
 return """-- PRIVATE cooldown/failure projection, not a worker or separate writer.
DO $retry_bridge108$DECLARE c jsonb;f oid;s text;d text;a jsonb;after_attrs jsonb;BEGIN
 IF current_user<>'lajur_pilot_owner'OR NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND mode='ExclusiveLock'
 AND classid=(714602983771::bigint>>32)::oid AND objid=(714602983771::bigint&4294967295)::oid AND objsubid=1)THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Bridge retry memerlukan kunci installer kanonis';END IF;
 FOR c IN SELECT *FROM jsonb_array_elements("""+tag+payload+tag+"""::jsonb)LOOP
  f:=to_regprocedure(c->>'signature');
  SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT s,d,a FROM pg_proc p WHERE oid=f;
  IF encode(sha256(convert_to(s,'UTF8')),'hex')IS DISTINCT FROM c->>'before_sha256'OR pg_get_userbyid((a->>'proowner')::oid)<>'lajur_pilot_owner'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber retry komponen berubah';END IF;
  IF(length(d)-length(replace(d,s,'')))/length(s)<>1 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Definisi retry ambigu';END IF;
  EXECUTE replace(d,s,c->>'new');
  SELECT to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT after_attrs FROM pg_proc p WHERE oid=f;
  IF a IS DISTINCT FROM after_attrs OR(SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=f)IS DISTINCT FROM c->>'after_sha256'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Atribut/izin retry berubah';END IF;
 END LOOP;
END $retry_bridge108$;
"""
