BEGIN READ ONLY;
SELECT (SELECT count(*) FROM pg_catalog.pg_namespace WHERE nspname NOT IN ('public','information_schema') AND nspname NOT LIKE 'pg\_%' ESCAPE '\') || '|' ||
 (SELECT count(*) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname NOT IN ('information_schema') AND n.nspname NOT LIKE 'pg\_%' ESCAPE '\') || '|' ||
 (SELECT count(*) FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname NOT IN ('information_schema') AND n.nspname NOT LIKE 'pg\_%' ESCAPE '\') || '|' ||
 (SELECT count(*) FROM pg_catalog.pg_type t JOIN pg_catalog.pg_namespace n ON n.oid=t.typnamespace WHERE n.nspname NOT IN ('information_schema') AND n.nspname NOT LIKE 'pg\_%' ESCAPE '\') || '|' ||
 (SELECT count(*) FROM pg_catalog.pg_extension WHERE extname <> 'plpgsql') || '|' ||
 (SELECT count(*) FROM pg_catalog.pg_stat_activity WHERE datname=current_database() AND backend_type='client backend' AND pid<>pg_catalog.pg_backend_pid());
ROLLBACK;
