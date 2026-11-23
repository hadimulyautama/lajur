-- Disposable test only. This does not migrate or authorize a hosted ledger.
-- The runner must create this database and fixture roles in a fresh local
-- socket-only PostgreSQL 18.7 cluster before executing this file.
DO $guard$
BEGIN
 IF current_database() <> 'lajur_draft_fixture'
    OR current_user <> 'lajur_fixture_migrator'
    OR pg_catalog.inet_server_addr() IS NOT NULL
    OR pg_catalog.current_setting('listen_addresses') <> '127.0.0.1'
    OR pg_catalog.current_setting('server_version_num') <> '180007'
    OR pg_catalog.to_regnamespace('ledger') IS NOT NULL
    OR pg_catalog.to_regprocedure('lajur_private.current_company()') IS NULL
    OR (SELECT count(*) FROM pg_catalog.pg_roles WHERE rolname IN ('lajur_fixture_a','lajur_fixture_b')
        AND rolcanlogin AND NOT rolsuper AND NOT rolbypassrls AND NOT rolcreatedb AND NOT rolcreaterole) <> 2
 THEN RAISE EXCEPTION 'fixture target unavailable' USING ERRCODE='42501'; END IF;
END $guard$;

CREATE SCHEMA ledger;
CREATE FUNCTION ledger.current_company() RETURNS uuid
LANGUAGE sql STABLE SET search_path=pg_catalog
AS $$ SELECT lajur_private.current_company() $$;
REVOKE ALL ON FUNCTION ledger.current_company() FROM PUBLIC;
CREATE TABLE ledger.accounts (
 company_id uuid NOT NULL,
 id text NOT NULL,
 code text NOT NULL,
 name text NOT NULL,
 kind text NOT NULL CHECK(kind IN ('asset','liability','equity','revenue','expense')),
 system_role text,
 parent_id text,
 active integer NOT NULL DEFAULT 1,
 created_at text NOT NULL,
 PRIMARY KEY (company_id,id),
 UNIQUE (company_id,code),
 FOREIGN KEY (company_id,parent_id) REFERENCES ledger.accounts(company_id,id)
);
ALTER TABLE ledger.accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE ledger.accounts FORCE ROW LEVEL SECURITY;
CREATE POLICY company_scope ON ledger.accounts FOR SELECT TO lajur_fixture_a,lajur_fixture_b
 USING (company_id=ledger.current_company());
REVOKE ALL ON SCHEMA ledger FROM PUBLIC;
REVOKE ALL ON ledger.accounts FROM PUBLIC;
GRANT USAGE ON SCHEMA ledger TO lajur_fixture_a,lajur_fixture_b;
GRANT EXECUTE ON FUNCTION ledger.current_company() TO lajur_fixture_a,lajur_fixture_b;
GRANT SELECT ON ledger.accounts TO lajur_fixture_a,lajur_fixture_b;
