-- Product candidate, not activated. Install only on independently attested
-- dedicated target, in one transaction after identity/registry provisioning.
-- Authority changes acquire the global exclusive lock via DB triggers.
DO $guard$
DECLARE owner_oid oid; table_oid oid; object_name text;
BEGIN
 SELECT oid INTO STRICT owner_oid FROM pg_catalog.pg_roles
 WHERE rolname='lajur_draft_fence_owner' AND NOT rolcanlogin AND NOT rolinherit
 AND NOT rolsuper AND NOT rolcreatedb AND NOT rolcreaterole AND NOT rolreplication AND NOT rolbypassrls;
 IF EXISTS(SELECT 1 FROM pg_catalog.pg_auth_members WHERE roleid=owner_oid OR member=owner_oid)
    OR pg_catalog.to_regprocedure('lajur_identity.lock_draft_authority()') IS NOT NULL
    OR pg_catalog.to_regprocedure('lajur_identity.lock_authority_writer()') IS NOT NULL
    OR pg_catalog.to_regprocedure('lajur_private.current_company()') IS NULL
    OR pg_catalog.to_regprocedure('lajur_private.current_actor()') IS NULL
 THEN RAISE EXCEPTION 'draft fence unavailable' USING ERRCODE='42501'; END IF;
 FOREACH object_name IN ARRAY ARRAY['lajur_identity.django_runtime_company',
   'lajur_identity.django_runtime_companyrole','lajur_identity.django_runtime_membership',
   'lajur_identity.django_runtime_hostedadminadmission','lajur_identity.django_runtime_user',
   'lajur_private.principal_registry'] LOOP
   table_oid:=pg_catalog.to_regclass(object_name);
   IF table_oid IS NULL OR EXISTS(SELECT 1 FROM pg_catalog.pg_class WHERE oid=table_oid AND (relowner=owner_oid OR relrowsecurity))
      OR pg_catalog.has_table_privilege(owner_oid,table_oid,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES')
      OR EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid=table_oid AND a.attnum>0 AND NOT a.attisdropped
        AND (pg_catalog.has_column_privilege(owner_oid,table_oid,a.attname,'INSERT')
          OR pg_catalog.has_column_privilege(owner_oid,table_oid,a.attname,'UPDATE')
          OR pg_catalog.has_column_privilege(owner_oid,table_oid,a.attname,'REFERENCES')))
      OR EXISTS(SELECT 1 FROM pg_catalog.pg_trigger WHERE tgrelid=table_oid AND tgname='draft_authority_writer_lock' AND NOT tgisinternal)
   THEN RAISE EXCEPTION 'draft authority table unavailable' USING ERRCODE='42501'; END IF;
 END LOOP;
END
$guard$;

CREATE FUNCTION lajur_identity.lock_authority_writer() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $function$
BEGIN
 PERFORM pg_catalog.pg_advisory_xact_lock(72340172838076673::bigint);
 RETURN NULL;
END
$function$;
REVOKE ALL ON FUNCTION lajur_identity.lock_authority_writer() FROM PUBLIC;
CREATE TRIGGER draft_authority_writer_lock BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON lajur_identity.django_runtime_company FOR EACH STATEMENT EXECUTE FUNCTION lajur_identity.lock_authority_writer();
CREATE TRIGGER draft_authority_writer_lock BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON lajur_identity.django_runtime_companyrole FOR EACH STATEMENT EXECUTE FUNCTION lajur_identity.lock_authority_writer();
CREATE TRIGGER draft_authority_writer_lock BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON lajur_identity.django_runtime_membership FOR EACH STATEMENT EXECUTE FUNCTION lajur_identity.lock_authority_writer();
CREATE TRIGGER draft_authority_writer_lock BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON lajur_identity.django_runtime_hostedadminadmission FOR EACH STATEMENT EXECUTE FUNCTION lajur_identity.lock_authority_writer();
CREATE TRIGGER draft_authority_writer_lock BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON lajur_identity.django_runtime_user FOR EACH STATEMENT EXECUTE FUNCTION lajur_identity.lock_authority_writer();
CREATE TRIGGER draft_authority_writer_lock BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON lajur_private.principal_registry FOR EACH STATEMENT EXECUTE FUNCTION lajur_identity.lock_authority_writer();

CREATE FUNCTION lajur_identity.lock_draft_authority()
RETURNS TABLE(actor_id uuid,company_id uuid,ledger_role name,backend_pid integer,allowed boolean)
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $function$
DECLARE v_company uuid; v_actor uuid;
BEGIN
 IF pg_catalog.current_setting('transaction_isolation') <> 'read committed' THEN
   RAISE EXCEPTION 'draft authority unavailable' USING ERRCODE='42501'; END IF;
 PERFORM pg_catalog.set_config('lock_timeout','3s',true);
 PERFORM pg_catalog.pg_advisory_xact_lock_shared(72340172838076673::bigint);
 v_company:=lajur_private.current_company();v_actor:=lajur_private.current_actor();
 IF v_company IS NULL OR v_actor IS NULL THEN RETURN; END IF;
 PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(v_company::text,727));
 RETURN QUERY SELECT v_actor,v_company,session_user::name,pg_catalog.pg_backend_pid(),true
 FROM lajur_identity.django_runtime_membership m
 JOIN lajur_identity.django_runtime_user u ON u.id=m.user_id
 JOIN lajur_identity.django_runtime_company c ON c.id=m.company_id
 JOIN lajur_identity.django_runtime_companyrole r ON r.id=m.role_id AND r.company_id=c.id
 JOIN lajur_identity.django_runtime_hostedadminadmission a ON a.membership_id=m.id
 WHERE m.user_id=v_actor AND m.company_id=v_company AND u.is_active AND m.active AND c.active AND a.active
 AND r.base_role IN ('owner','accountant') AND pg_catalog.jsonb_typeof(r.permissions->'write')='array'
 AND ((r.permissions->'write') ? '*' OR (r.permissions->'write') ? 'accounting');
END
$function$;
REVOKE ALL ON FUNCTION lajur_identity.lock_draft_authority() FROM PUBLIC;
GRANT USAGE,CREATE ON SCHEMA lajur_identity TO lajur_draft_fence_owner;
ALTER FUNCTION lajur_identity.lock_draft_authority() OWNER TO lajur_draft_fence_owner;
REVOKE CREATE ON SCHEMA lajur_identity FROM lajur_draft_fence_owner;
GRANT USAGE ON SCHEMA lajur_private TO lajur_draft_fence_owner;
GRANT EXECUTE ON FUNCTION lajur_private.current_company(),lajur_private.current_actor() TO lajur_draft_fence_owner;
GRANT SELECT (id,is_active) ON lajur_identity.django_runtime_user TO lajur_draft_fence_owner;
GRANT SELECT (id,active) ON lajur_identity.django_runtime_company TO lajur_draft_fence_owner;
GRANT SELECT (id,user_id,company_id,role_id,active) ON lajur_identity.django_runtime_membership TO lajur_draft_fence_owner;
GRANT SELECT (id,company_id,base_role,permissions) ON lajur_identity.django_runtime_companyrole TO lajur_draft_fence_owner;
GRANT SELECT (membership_id,active) ON lajur_identity.django_runtime_hostedadminadmission TO lajur_draft_fence_owner;
-- No caller, web, or provisioning role receives a grant in this file.
