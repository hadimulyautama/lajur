-- Run separately in the fixture's postgres and template1 databases.
BEGIN READ ONLY;
SELECT (current_database() IN ('postgres','template1') AND session_user='postgres'
 AND current_user='postgres' AND inet_server_addr() IS NULL AND current_setting('listen_addresses')=''
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_namespace WHERE nspname NOT IN ('public','information_schema') AND nspname NOT LIKE 'pg\_%' ESCAPE '\')
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname NOT IN ('information_schema') AND n.nspname NOT LIKE 'pg\_%' ESCAPE '\')
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname NOT IN ('information_schema') AND n.nspname NOT LIKE 'pg\_%' ESCAPE '\')
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_type t JOIN pg_catalog.pg_namespace n ON n.oid=t.typnamespace WHERE n.nspname NOT IN ('information_schema') AND n.nspname NOT LIKE 'pg\_%' ESCAPE '\')
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_extension WHERE extname<>'plpgsql')
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_operator o JOIN pg_catalog.pg_namespace n ON n.oid=o.oprnamespace WHERE n.nspname NOT IN ('information_schema') AND n.nspname NOT LIKE 'pg\_%' ESCAPE '\')
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_collation o JOIN pg_catalog.pg_namespace n ON n.oid=o.collnamespace WHERE n.nspname NOT IN ('information_schema') AND n.nspname NOT LIKE 'pg\_%' ESCAPE '\')
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_conversion o JOIN pg_catalog.pg_namespace n ON n.oid=o.connamespace WHERE n.nspname NOT IN ('information_schema') AND n.nspname NOT LIKE 'pg\_%' ESCAPE '\')
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_foreign_data_wrapper)
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_foreign_server)
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_user_mapping)
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_publication)
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_subscription)
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_largeobject_metadata)
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_db_role_setting WHERE setdatabase IN (0,(SELECT oid FROM pg_catalog.pg_database WHERE datname=current_database())))
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_event_trigger)
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_default_acl)
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_stat_activity WHERE datname=current_database() AND backend_type='client backend' AND pid<>pg_catalog.pg_backend_pid())
 )::int AS fixture_empty_catalog_and_sessions;
ROLLBACK;
