-- REVIEW/fixture only. No row data, role secrets, or object definitions.
BEGIN READ ONLY;
WITH databases AS (
 SELECT d.oid,d.datname,d.datdba,d.datallowconn,d.datistemplate,d.datconnlimit,r.rolname
 FROM pg_catalog.pg_database d JOIN pg_catalog.pg_roles r ON r.oid=d.datdba
 WHERE d.datname IN ('postgres','template1')
), actual AS (
 SELECT d.oid,a.grantee,a.grantor,a.privilege_type,a.is_grantable
 FROM databases d CROSS JOIN LATERAL pg_catalog.aclexplode(
  coalesce((SELECT datacl FROM pg_catalog.pg_database WHERE oid=d.oid),pg_catalog.acldefault('d',d.datdba))) a
), expected AS (
 SELECT d.oid,a.grantee,a.grantor,a.privilege_type,a.is_grantable
 FROM databases d CROSS JOIN LATERAL pg_catalog.aclexplode(pg_catalog.acldefault('d',d.datdba)) a
 WHERE NOT (d.datname='template1' AND a.grantee=0 AND a.privilege_type='TEMPORARY')
), missing AS (SELECT * FROM expected EXCEPT SELECT * FROM actual),
extra AS (SELECT * FROM actual EXCEPT SELECT * FROM expected)
SELECT (current_database()='postgres' AND session_user='postgres' AND current_user='postgres'
 AND inet_server_addr() IS NULL AND current_setting('listen_addresses')=''
 AND current_setting('server_version_num')='180007'
 AND (SELECT count(*) FROM pg_catalog.pg_database)=3
 AND (SELECT count(*) FROM databases)=2
 AND (SELECT bool_and(rolname='postgres' AND datallowconn AND datconnlimit=-1
     AND datistemplate=(datname='template1')) FROM databases)
 AND (SELECT count(*)=1 FROM pg_catalog.pg_database WHERE datname='template0' AND NOT datallowconn AND datistemplate
      AND pg_catalog.pg_get_userbyid(datdba)='postgres')
 AND NOT EXISTS (SELECT 1 FROM missing) AND NOT EXISTS (SELECT 1 FROM extra)
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname<>'postgres' AND rolname NOT LIKE 'pg\_%' ESCAPE '\')
 AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members m JOIN pg_catalog.pg_roles r ON r.oid=m.roleid
     JOIN pg_catalog.pg_roles u ON u.oid=m.member
     WHERE (r.rolname='postgres' OR r.rolname NOT LIKE 'pg\_%' ESCAPE '\')
        OR (u.rolname='postgres' OR u.rolname NOT LIKE 'pg\_%' ESCAPE '\'))
 )::int AS fixture_default_acl_and_role_scope;
ROLLBACK;
