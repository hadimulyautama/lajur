-- Candidate for an isolated, verified target only. Not applied by web.
-- An operator-controlled migrator must run this in one transaction. The fixed
-- lajur_draft_auditor role must already exist, without members or LOGIN.
DO $preflight$
DECLARE r pg_catalog.pg_roles%ROWTYPE; audit_oid oid; draft_oid oid;
BEGIN
  SELECT * INTO STRICT r FROM pg_catalog.pg_roles WHERE rolname='lajur_draft_auditor';
  audit_oid:=pg_catalog.to_regclass('lajur_identity.django_runtime_auditevent');
  draft_oid:=pg_catalog.to_regclass('lajur_identity.django_runtime_manualjournaldraft');
  IF r.rolcanlogin OR r.rolsuper OR r.rolbypassrls OR r.rolcreatedb OR r.rolcreaterole
     OR EXISTS(SELECT 1 FROM pg_catalog.pg_auth_members WHERE roleid=r.oid OR member=r.oid)
     OR audit_oid IS NULL OR draft_oid IS NULL
     OR pg_catalog.to_regprocedure('lajur_private.current_company()') IS NULL
     OR pg_catalog.to_regprocedure('lajur_private.current_actor()') IS NULL
     OR EXISTS(SELECT 1 FROM pg_catalog.pg_class WHERE oid=audit_oid AND (relrowsecurity OR relowner=r.oid))
     OR EXISTS(SELECT 1 FROM pg_catalog.pg_class WHERE oid=draft_oid AND relowner=r.oid)
     OR pg_catalog.has_table_privilege(r.oid,audit_oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES')
     OR EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid=audit_oid AND a.attnum>0 AND NOT a.attisdropped
                AND (pg_catalog.has_column_privilege(r.oid,audit_oid,a.attname,'INSERT')
                  OR pg_catalog.has_column_privilege(r.oid,audit_oid,a.attname,'UPDATE')
                  OR pg_catalog.has_column_privilege(r.oid,audit_oid,a.attname,'SELECT')))
     OR pg_catalog.to_regprocedure('lajur_identity.audit_draft_change()') IS NOT NULL
     OR EXISTS(SELECT 1 FROM pg_catalog.pg_trigger WHERE tgrelid=draft_oid AND tgname='draft_audit_atomic' AND NOT tgisinternal)
  THEN RAISE EXCEPTION 'draft audit prerequisites unavailable' USING ERRCODE='42501'; END IF;
END
$preflight$;

CREATE FUNCTION lajur_identity.audit_draft_change() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $function$
DECLARE bound_company uuid; bound_actor uuid; event_action text;
BEGIN
  bound_company:=lajur_private.current_company();
  bound_actor:=lajur_private.current_actor();
  IF bound_company IS NULL OR bound_actor IS NULL OR NEW.company_id IS DISTINCT FROM bound_company THEN
    RAISE EXCEPTION 'draft audit scope unavailable' USING ERRCODE='42501';
  END IF;
  IF TG_OP='INSERT' THEN
    IF NEW.created_by_id IS DISTINCT FROM bound_actor OR NEW.revision<>1 OR NEW.archived_at IS NOT NULL THEN
      RAISE EXCEPTION 'draft creation unavailable' USING ERRCODE='42501';
    END IF;
    event_action:='manual_draft.created';
  ELSIF TG_OP='UPDATE' THEN
    IF NEW.id IS DISTINCT FROM OLD.id OR NEW.company_id IS DISTINCT FROM OLD.company_id
       OR NEW.created_by_id IS DISTINCT FROM OLD.created_by_id OR NEW.revision IS DISTINCT FROM OLD.revision+1 THEN
      RAISE EXCEPTION 'draft identity unavailable' USING ERRCODE='42501';
    END IF;
    IF OLD.archived_at IS NULL AND NEW.archived_at IS NOT NULL THEN
      event_action:='manual_draft.archived';
    ELSIF OLD.archived_at IS NOT NULL AND NEW.archived_at IS NULL THEN
      event_action:='manual_draft.restored';
    ELSIF OLD.archived_at IS NULL AND NEW.archived_at IS NULL THEN
      event_action:='manual_draft.updated';
    ELSE
      RAISE EXCEPTION 'archived draft unavailable' USING ERRCODE='42501';
    END IF;
  ELSE
    RAISE EXCEPTION 'draft action unavailable' USING ERRCODE='42501';
  END IF;
  INSERT INTO lajur_identity.django_runtime_auditevent(actor_id,company_id,action,payload,created_at)
  VALUES (bound_actor,bound_company,event_action,
          pg_catalog.jsonb_build_object('draft_id',NEW.id::text,'revision',NEW.revision),pg_catalog.now());
  RETURN NEW;
END
$function$;

REVOKE ALL ON FUNCTION lajur_identity.audit_draft_change() FROM PUBLIC;
CREATE TRIGGER draft_audit_atomic AFTER INSERT OR UPDATE ON lajur_identity.django_runtime_manualjournaldraft
FOR EACH ROW EXECUTE FUNCTION lajur_identity.audit_draft_change();
-- CREATE is temporary, solely so PostgreSQL can transfer function ownership.
GRANT USAGE,CREATE ON SCHEMA lajur_identity TO lajur_draft_auditor;
ALTER FUNCTION lajur_identity.audit_draft_change() OWNER TO lajur_draft_auditor;
REVOKE CREATE ON SCHEMA lajur_identity FROM lajur_draft_auditor;
GRANT USAGE ON SCHEMA lajur_private TO lajur_draft_auditor;
GRANT EXECUTE ON FUNCTION lajur_private.current_company(),lajur_private.current_actor() TO lajur_draft_auditor;
GRANT INSERT (actor_id,company_id,action,payload,created_at)
  ON lajur_identity.django_runtime_auditevent TO lajur_draft_auditor;
GRANT USAGE ON SEQUENCE lajur_identity.django_runtime_auditevent_id_seq TO lajur_draft_auditor;
-- No runtime role grants: enable only after external effective-ACL review.
