DO $bridge_before$DECLARE r record;p pg_proc%ROWTYPE;a jsonb;BEGIN
 IF NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND mode='ExclusiveLock'
  AND classid=(714602983771::bigint>>32)::oid AND objid=(714602983771::bigint&4294967295)::oid AND objsubid=1)THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Bridge memerlukan kunci otoritas eksklusif installer';END IF;
 FOR r IN SELECT *FROM(VALUES ('lajur._sumber_nomor_jurnal37(uuid,uuid)','6f9dc86e5bcab432ba649336ae704b1f47209010f6825052bd35a34eb3ff8d05','[["lajur_pilot_owner","lajur_pilot_owner","EXECUTE",false]]'::jsonb))x(sig,sha,acl)LOOP
  SELECT *INTO STRICT p FROM pg_proc WHERE oid=to_regprocedure(r.sig);
  SELECT coalesce(jsonb_agg(jsonb_build_array(CASE WHEN x.grantee=0 THEN'PUBLIC'ELSE pg_get_userbyid(x.grantee)END,
   pg_get_userbyid(x.grantor),x.privilege_type,x.is_grantable)ORDER BY CASE WHEN x.grantee=0 THEN'PUBLIC'ELSE pg_get_userbyid(x.grantee)END,
   pg_get_userbyid(x.grantor),x.privilege_type,x.is_grantable),'[]')INTO a FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))x;
  IF pg_get_userbyid(p.proowner)<>'lajur_pilot_owner'OR encode(sha256(convert_to(pg_get_functiondef(p.oid),'UTF8')),'hex')<>r.sha OR a<>r.acl THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Definisi atau hak sumber bridge telah berubah';END IF;
 END LOOP;
END $bridge_before$;
CREATE FUNCTION lajur._sumber_nomor_jurnal_sebelum_next108(p_perusahaan uuid, p_jurnal uuid)
 RETURNS TABLE(mesin text, peristiwa_id uuid, kaki text, asal_jurnal uuid)
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog'
AS $$
DECLARE old record;c lajur.koreksi_pembayaran73%ROWTYPE;BEGIN
 SELECT *INTO STRICT old FROM lajur._sumber_nomor_jurnal_inti72_73(p_perusahaan,p_jurnal);
 SELECT *INTO c FROM lajur.koreksi_pembayaran73 x WHERE x.perusahaan_id=p_perusahaan AND p_jurnal IN(x.pembalik_id,x.pengganti_id);
 IF NOT FOUND THEN RETURN QUERY SELECT old.mesin,old.peristiwa_id,old.kaki,old.asal_jurnal;RETURN;END IF;
 IF old.mesin IS DISTINCT FROM'BPB'OR old.peristiwa_id IS DISTINCT FROM p_jurnal THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal koreksi mempunyai sumber bisnis lain';END IF;
 RETURN QUERY SELECT 'BPB'::text,c.id,CASE WHEN p_jurnal=c.pembalik_id THEN'balik'ELSE'catat'END,
  CASE WHEN p_jurnal=c.pembalik_id THEN c.asal_id END;
END $$;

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
 IF fresh.mesin IS NULL OR fresh.mesin NOT IN('AT','SUSUT')OR fresh.peristiwa_id IS NULL OR fresh.peristiwa_id='00000000-0000-0000-0000-000000000000'::uuid OR fresh.kaki IS NULL OR fresh.kaki NOT IN('catat','balik')
 OR(fresh.kaki='balik')IS DISTINCT FROM(fresh.asal_jurnal IS NOT NULL)OR fresh.asal_jurnal=p_jurnal OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id)=(p_perusahaan,p_jurnal))
 OR(fresh.asal_jurnal IS NOT NULL AND NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id)=(p_perusahaan,fresh.asal_jurnal)))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas sumber penyesuaian aset tidak sah';END IF;
 RETURN QUERY SELECT fresh.mesin,fresh.peristiwa_id,fresh.kaki,fresh.asal_jurnal;
END $$;

