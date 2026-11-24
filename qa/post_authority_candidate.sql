-- Local product candidate; do not apply before independent target, owner, ACL,
-- source-version and PostgreSQL concurrency acceptance. No grants or seed.
BEGIN;
CREATE FUNCTION lajur_identity.lock_manual_post()
RETURNS TABLE(actor_id uuid, company_id uuid, ledger_role name, backend_pid integer, allowed boolean)
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path = pg_catalog
AS $function$
DECLARE
  v_company uuid;
  v_actor uuid;
  v_company_again uuid;
  v_actor_again uuid;
  v_member uuid;
  v_base_role text;
  v_permissions jsonb;
  v_admitted boolean;
BEGIN
  IF pg_catalog.current_setting('transaction_isolation') <> 'read committed' THEN
    RAISE EXCEPTION 'manual authority unavailable' USING ERRCODE='42501';
  END IF;
  IF NOT EXISTS (
      SELECT 1 FROM pg_catalog.pg_roles p
      WHERE p.rolname = SESSION_USER AND p.rolcanlogin
        AND NOT p.rolsuper AND NOT p.rolcreatedb AND NOT p.rolcreaterole
        AND NOT p.rolreplication AND NOT p.rolbypassrls
        AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members am WHERE am.member=p.oid)
  ) THEN RAISE EXCEPTION 'manual authority unavailable' USING ERRCODE='42501'; END IF;

  PERFORM pg_catalog.set_config('lock_timeout','3s',true);
  PERFORM pg_catalog.pg_advisory_xact_lock_shared(72340172838076673::bigint);
  SELECT reg.company_id, reg.actor_id INTO STRICT v_company,v_actor
    FROM lajur_private.principal_registry AS reg
    JOIN pg_catalog.pg_roles AS principal
      ON principal.oid=reg.principal_oid AND principal.rolname=reg.principal
   WHERE reg.principal=SESSION_USER;
  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(v_company::text,727));
  PERFORM 1 FROM lajur_identity.django_runtime_company AS company
   WHERE company.id=v_company AND company.active IS TRUE FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'manual authority unavailable' USING ERRCODE='42501'; END IF;
  SELECT reg.company_id,reg.actor_id INTO STRICT v_company_again,v_actor_again
    FROM lajur_private.principal_registry AS reg
    JOIN pg_catalog.pg_roles AS principal
      ON principal.oid=reg.principal_oid AND principal.rolname=reg.principal
   WHERE reg.principal=SESSION_USER FOR KEY SHARE OF reg;
  IF v_company_again IS DISTINCT FROM v_company OR v_actor_again IS DISTINCT FROM v_actor THEN
    RAISE EXCEPTION 'manual authority unavailable' USING ERRCODE='42501';
  END IF;

  -- Re-read and lock existing identity rows after Company is locked.
  SELECT member.id,role.base_role,role.permissions
    INTO STRICT v_member,v_base_role,v_permissions
    FROM lajur_identity.django_runtime_membership AS member
    JOIN lajur_identity.django_runtime_user AS person ON person.id=member.user_id
    JOIN lajur_identity.django_runtime_companyrole AS role
      ON role.id=member.role_id AND role.company_id=member.company_id
   WHERE member.company_id=v_company AND member.user_id=v_actor
     AND member.active IS TRUE AND person.is_active IS TRUE
   FOR SHARE OF member,person,role;
  IF v_base_role='accountant' THEN
    SELECT admission.active INTO STRICT v_admitted
      FROM lajur_identity.django_runtime_hostedadminadmission AS admission
     WHERE admission.membership_id=v_member FOR SHARE OF admission;
    IF v_admitted IS DISTINCT FROM true THEN
      RAISE EXCEPTION 'manual authority unavailable' USING ERRCODE='42501';
    END IF;
  ELSIF v_base_role IS DISTINCT FROM 'owner' THEN
    RAISE EXCEPTION 'manual authority unavailable' USING ERRCODE='42501';
  END IF;
  IF NOT (coalesce((v_permissions->'write') @> '["accounting"]'::jsonb,false)
          OR coalesce((v_permissions->'write') @> '["*"]'::jsonb,false)) THEN
    RAISE EXCEPTION 'manual authority unavailable' USING ERRCODE='42501';
  END IF;
  RETURN QUERY SELECT v_actor,v_company,SESSION_USER::name,pg_catalog.pg_backend_pid(),true;
EXCEPTION WHEN no_data_found OR too_many_rows THEN
  RAISE EXCEPTION 'manual authority unavailable' USING ERRCODE='42501';
END
$function$;
REVOKE ALL ON FUNCTION lajur_identity.lock_manual_post() FROM PUBLIC;
COMMIT;
