-- Candidate source only: never applied. Install as one transaction under a
-- separately reviewed owner. The release hold below is intentional and must
-- remain until the listed DB authority, ACL, RLS and helper contracts are proven.
CREATE TYPE lajur_ledger.manual_writer_line AS (
    account_id text, debit_minor bigint, credit_minor bigint, description text
);
REVOKE ALL ON TYPE lajur_ledger.manual_writer_line FROM PUBLIC;

CREATE FUNCTION lajur_ledger.post_manual_candidate(
    p_date date, p_description text, p_key text,
    p_lines lajur_ledger.manual_writer_line[], p_request jsonb
) RETURNS text
LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path = pg_catalog AS $writer$
DECLARE
    company uuid;
    actor uuid;
    binding record;
    prior record;
    snapshot record;
    line lajur_ledger.manual_writer_line;
    total_debit numeric := 0;
    total_credit numeric := 0;
    document_id text;
    entry_id text;
    number text;
    digest text;
    stamped text;
    locked_until text;
BEGIN
    -- Do not remove on the strength of offline checks. No DB proof exists yet.
    RAISE EXCEPTION 'manual writer awaiting authority and ACL acceptance' USING ERRCODE = '42501';

    IF pg_catalog.current_setting('transaction_isolation') <> 'read committed'
       OR pg_catalog.to_regprocedure('lajur_identity.lock_manual_post()') IS NULL
       OR pg_catalog.to_regprocedure('lajur_private.assert_manual_isolated(uuid)') IS NULL
       OR pg_catalog.to_regprocedure('lajur_private.manual_next_number(uuid)') IS NULL
       OR pg_catalog.to_regprocedure('lajur_private.manual_company_snapshot(uuid)') IS NULL
       OR pg_catalog.to_regprocedure('lajur_private.manual_request_hash(jsonb,date,text,lajur_ledger.manual_writer_line[])') IS NULL THEN
        RAISE EXCEPTION 'manual writer unavailable' USING ERRCODE = '42501';
    END IF;
    company := lajur_private.current_company();
    actor := lajur_private.current_actor();
    IF company IS NULL OR actor IS NULL THEN
        RAISE EXCEPTION 'manual writer unavailable' USING ERRCODE = '42501';
    END IF;
    PERFORM pg_catalog.set_config('lock_timeout', '3s', true);
    PERFORM pg_catalog.pg_advisory_xact_lock_shared(72340172838076673::bigint);
    PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(company::text, 727));
    SELECT * INTO STRICT binding FROM lajur_identity.lock_manual_post();
    IF binding.company_id IS DISTINCT FROM company OR binding.actor_id IS DISTINCT FROM actor
       OR binding.ledger_role::text IS DISTINCT FROM SESSION_USER::text
       OR binding.backend_pid IS DISTINCT FROM pg_catalog.pg_backend_pid()
       OR binding.allowed IS DISTINCT FROM true THEN
        RAISE EXCEPTION 'manual writer unavailable' USING ERRCODE = '42501';
    END IF;
    PERFORM lajur_private.assert_manual_isolated(company);
    IF p_key IS NULL OR p_key !~ '^[a-zA-Z0-9_-]{16,100}$' OR p_date IS NULL
       OR p_description IS NULL OR pg_catalog.length(pg_catalog.btrim(p_description)) = 0
       OR pg_catalog.length(p_description) > 500 OR p_lines IS NULL
       OR pg_catalog.array_ndims(p_lines) IS DISTINCT FROM 1
       OR pg_catalog.cardinality(p_lines) NOT BETWEEN 2 AND 50 THEN
        RAISE EXCEPTION 'manual input invalid' USING ERRCODE = '22023';
    END IF;
    digest := lajur_private.manual_request_hash(p_request, p_date, p_description, p_lines);
    IF digest IS NULL OR digest !~ '^[0-9a-f]{64}$' THEN
        RAISE EXCEPTION 'manual request hash unavailable' USING ERRCODE = '42501';
    END IF;
    SELECT actor_id, action, request_hash, result_id INTO prior
      FROM lajur_ledger.idempotency_keys WHERE company_id = company AND key = p_key;
    IF FOUND THEN
        IF prior.actor_id IS DISTINCT FROM actor::text OR prior.action IS DISTINCT FROM 'manual'
           OR prior.request_hash IS DISTINCT FROM digest THEN
            RAISE EXCEPTION 'manual key conflict' USING ERRCODE = '23505';
        END IF;
        RETURN prior.result_id;
    END IF;
    SELECT c.lock_date INTO STRICT locked_until FROM lajur_ledger.company c
     WHERE c.company_id = company AND c.id = 1;
    IF locked_until IS NOT NULL AND p_date::text <= locked_until THEN
        RAISE EXCEPTION 'period locked' USING ERRCODE = '22023';
    END IF;
    FOREACH line IN ARRAY p_lines LOOP
        IF line.account_id IS NULL OR line.description IS NULL OR pg_catalog.length(line.description) > 300
           OR line.debit_minor IS NULL OR line.credit_minor IS NULL
           OR line.debit_minor < 0 OR line.credit_minor < 0
           OR line.debit_minor > 100000000000000 OR line.credit_minor > 100000000000000
           OR ((line.debit_minor > 0) = (line.credit_minor > 0)) THEN
            RAISE EXCEPTION 'manual line invalid' USING ERRCODE = '22023';
        END IF;
        IF NOT EXISTS (SELECT 1 FROM lajur_ledger.accounts a WHERE a.company_id = company
                       AND a.id = line.account_id AND a.active = 1)
           OR EXISTS (SELECT 1 FROM lajur_ledger.accounts a WHERE a.company_id = company AND a.id = line.account_id
             AND a.system_role IN ('inventory','receivable','payable','grni','customer_advance','supplier_advance',
                                   'commission_payable','employee_claims','expense_payable','provider_mock_suspense'))
           OR EXISTS (SELECT 1 FROM lajur_ledger.inventory_items i WHERE i.company_id = company AND i.inventory_account_id = line.account_id)
           OR EXISTS (SELECT 1 FROM lajur_ledger.asset_profiles a WHERE a.company_id = company AND line.account_id IN (a.asset_account_id, a.accumulated_account_id))
           OR EXISTS (SELECT 1 FROM lajur_ledger.contact_control_accounts c WHERE c.company_id = company AND c.account_id = line.account_id) THEN
            RAISE EXCEPTION 'manual account unavailable' USING ERRCODE = '22023';
        END IF;
        total_debit := total_debit + line.debit_minor;
        total_credit := total_credit + line.credit_minor;
    END LOOP;
    IF total_debit <> total_credit OR total_debit NOT BETWEEN 1 AND 100000000000000 THEN
        RAISE EXCEPTION 'manual balance invalid' USING ERRCODE = '22023';
    END IF;
    number := lajur_private.manual_next_number(company);
    SELECT * INTO STRICT snapshot FROM lajur_private.manual_company_snapshot(company);
    document_id := pg_catalog.gen_random_uuid()::text;
    entry_id := pg_catalog.gen_random_uuid()::text;
    stamped := pg_catalog.to_char(pg_catalog.clock_timestamp() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS') || '+00:00';
    INSERT INTO lajur_ledger.documents(company_id,id,kind,number,effective_date,description,total_minor,status,created_at,created_by)
      VALUES(company,document_id,'manual',number,p_date::text,p_description,total_debit::bigint,'posted',stamped,actor::text);
    INSERT INTO lajur_ledger.financial_document_parties(company_id,document_id,identity_json,identity_sha256,status,profile_version_sha256,logo_sha256,captured_at)
      VALUES(company,document_id,snapshot.identity_json,snapshot.identity_sha256,'captured_at_creation',snapshot.profile_version_sha256,snapshot.logo_sha256,stamped);
    INSERT INTO lajur_ledger.journal_entries(company_id,id,document_id,effective_date,state,description,created_at)
      VALUES(company,entry_id,document_id,p_date::text,'draft',p_description,stamped);
    FOREACH line IN ARRAY p_lines LOOP
      INSERT INTO lajur_ledger.journal_lines(company_id,id,entry_id,account_id,debit_minor,credit_minor,description)
        VALUES(company,pg_catalog.gen_random_uuid()::text,entry_id,line.account_id,line.debit_minor,line.credit_minor,line.description);
    END LOOP;
    UPDATE lajur_ledger.journal_entries SET state='posted' WHERE company_id=company AND id=entry_id;
    INSERT INTO lajur_ledger.audit_events(company_id,actor_id,action,entity_type,entity_id,payload_json,created_at)
      VALUES(company,actor::text,'manual.posted','document',document_id,
             pg_catalog.json_build_object('total_minor',total_debit::bigint)::text,stamped);
    INSERT INTO lajur_ledger.idempotency_keys(company_id,key,actor_id,action,request_hash,result_id,created_at)
      VALUES(company,p_key,actor::text,'manual',digest,document_id,stamped);
    PERFORM lajur_private.assert_manual_isolated(company);
    RETURN document_id;
END;
$writer$;
REVOKE ALL ON FUNCTION lajur_ledger.post_manual_candidate(date,text,text,lajur_ledger.manual_writer_line[],jsonb) FROM PUBLIC;
