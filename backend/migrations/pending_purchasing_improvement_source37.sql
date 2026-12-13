-- PRIVATE integration of Purchasing and adjustment provenance into ONE resolver.
DO $source_adapter$DECLARE p pg_proc%ROWTYPE;def text;BEGIN
 IF NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND mode='ExclusiveLock'
  AND classid=(714602983771::bigint>>32)::oid AND objid=(714602983771::bigint&4294967295)::oid AND objsubid=1)THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Sumber jurnal memerlukan kunci installer eksklusif';END IF;
 SELECT *INTO STRICT p FROM pg_proc WHERE oid='lajur._sumber_jurnal_penyesuaian(uuid,uuid)'::regprocedure;
 IF pg_get_userbyid(p.proowner)<>'lajur_pilot_owner'OR p.prosecdef OR p.proconfig<>ARRAY['search_path=pg_catalog']::text[]
 OR encode(sha256(convert_to(p.prosrc,'UTF8')),'hex')<>'78c61e6013708ac43ad5131e1fb20f5cfbbb0751171480a5d44b8b6ef06cb869'
 OR EXISTS(SELECT FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a WHERE a.privilege_type='EXECUTE'AND a.grantee<>p.proowner)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Adapter sumber Aset berubah atau tidak privat';END IF;
 def:=pg_get_functiondef(p.oid);
 IF strpos(def,'CREATE OR REPLACE FUNCTION lajur._sumber_jurnal_penyesuaian(')<>1 THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Header sumber Aset tidak sesuai';END IF;
 EXECUTE replace(def,'CREATE OR REPLACE FUNCTION lajur._sumber_jurnal_penyesuaian(','CREATE FUNCTION lajur._sumber_jurnal_aset_sebelum_perbaikan65(');
END $source_adapter$;
REVOKE ALL ON FUNCTION lajur._sumber_jurnal_aset_sebelum_perbaikan65(uuid,uuid)
FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur._sumber_jurnal_penyesuaian(t uuid,p_journal uuid)
RETURNS TABLE(mesin text,peristiwa_id uuid,kaki text,asal_jurnal uuid)
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT *FROM lajur._sumber_jurnal_aset_sebelum_perbaikan65(t,p_journal)
 UNION ALL SELECT *FROM lajur._sumber_jurnal_perbaikan_pembelian(t,p_journal)
$$;
-- The ONE outer source37 resolver checks old=LAMA and rejects 2 claims. OID/ACL
-- of this existing private adapter survive; no backfill, renumber or new tag.
