-- PRODUCT CANDIDATE FOR REVIEW ONLY: not an installer and not target attestation.
-- The caller must first independently attest a new dedicated logical database
-- over verify-full TLS and run this inside its controlled migration transaction.
-- This file creates no role, credentials, marker value, grants or business data.
-- The role and temporary schema privilege must be provisioned separately and
-- reviewed; failed preconditions abort the caller's transaction.
DO $guard$
DECLARE
    marker_owner oid;
    migrator oid;
BEGIN
    SELECT oid INTO STRICT migrator FROM pg_catalog.pg_roles
    WHERE rolname = session_user AND session_user = current_user
      AND rolcanlogin AND NOT rolsuper AND NOT rolcreatedb
      AND NOT rolcreaterole AND NOT rolreplication AND NOT rolbypassrls;

    SELECT oid INTO STRICT marker_owner FROM pg_catalog.pg_roles
    WHERE rolname = 'lajur_marker_owner' AND NOT rolcanlogin AND NOT rolinherit
      AND NOT rolsuper AND NOT rolcreatedb AND NOT rolcreaterole
      AND NOT rolreplication AND NOT rolbypassrls;

    IF NOT pg_catalog.pg_has_role(migrator, marker_owner, 'MEMBER')
       OR NOT pg_catalog.has_schema_privilege(marker_owner, 'lajur_private', 'CREATE')
       OR pg_catalog.to_regclass('lajur_private.deployment_identity') IS NOT NULL
       OR EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members m
                  WHERE m.roleid = marker_owner AND m.member <> migrator)
       OR EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members m WHERE m.member = marker_owner)
       OR EXISTS (SELECT 1 FROM pg_catalog.pg_class c
                  JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
                  WHERE c.relowner=marker_owner AND n.nspname IN ('lajur_identity','lajur_ledger'))
    THEN RAISE EXCEPTION 'marker precondition unavailable' USING ERRCODE='42501';
    END IF;
END
$guard$;

CREATE TABLE lajur_private.deployment_identity (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton IS TRUE),
    target_id uuid NOT NULL,
    generation bigint NOT NULL CHECK (generation > 0)
);
ALTER TABLE lajur_private.deployment_identity OWNER TO lajur_marker_owner;
REVOKE ALL ON TABLE lajur_private.deployment_identity FROM PUBLIC;
