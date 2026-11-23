-- Disposable test schema only; not a product migration or release evidence.
DO $$ BEGIN
 IF current_database()<>'lajur_draft_fixture' OR current_user<>'lajur_fixture_admin'
    OR pg_catalog.inet_server_addr() IS NOT NULL OR current_setting('server_version_num')<>'180007'
    OR pg_catalog.to_regclass('ledger.journal_entries') IS NOT NULL THEN
   RAISE EXCEPTION 'fixture unavailable'; END IF;
END $$;
ALTER POLICY company_scope ON ledger.accounts TO lajur_fixture_a,lajur_fixture_b,lajur_fixture_read_a,lajur_fixture_read_b;
GRANT USAGE ON SCHEMA ledger TO lajur_fixture_read_a,lajur_fixture_read_b;
GRANT EXECUTE ON FUNCTION ledger.current_company() TO lajur_fixture_read_a,lajur_fixture_read_b;
GRANT SELECT ON ledger.accounts TO lajur_fixture_read_a,lajur_fixture_read_b;
CREATE TABLE ledger.journal_entries(company_id uuid NOT NULL,id text NOT NULL,effective_date text NOT NULL,state text NOT NULL,PRIMARY KEY(company_id,id));
CREATE TABLE ledger.journal_lines(company_id uuid NOT NULL,id text NOT NULL,entry_id text NOT NULL,account_id text NOT NULL,debit_minor bigint NOT NULL,credit_minor bigint NOT NULL,PRIMARY KEY(company_id,id),FOREIGN KEY(company_id,entry_id) REFERENCES ledger.journal_entries(company_id,id),FOREIGN KEY(company_id,account_id) REFERENCES ledger.accounts(company_id,id));
ALTER TABLE ledger.journal_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE ledger.journal_entries FORCE ROW LEVEL SECURITY;
ALTER TABLE ledger.journal_lines ENABLE ROW LEVEL SECURITY;
ALTER TABLE ledger.journal_lines FORCE ROW LEVEL SECURITY;
CREATE POLICY company_scope ON ledger.journal_entries FOR SELECT TO lajur_fixture_read_a,lajur_fixture_read_b USING(company_id=ledger.current_company());
CREATE POLICY company_scope ON ledger.journal_lines FOR SELECT TO lajur_fixture_read_a,lajur_fixture_read_b USING(company_id=ledger.current_company());
REVOKE ALL ON ledger.journal_entries,ledger.journal_lines FROM PUBLIC;
GRANT SELECT ON ledger.journal_entries,ledger.journal_lines TO lajur_fixture_read_a,lajur_fixture_read_b;
