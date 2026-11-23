BEGIN READ ONLY;
SELECT (count(*)=2 AND bool_and(r.rolname='postgres' AND d.datallowconn
 AND d.datistemplate=(d.datname='template1') AND d.datconnlimit=-1
 AND NOT EXISTS (
   (SELECT a.grantee,a.grantor,a.privilege_type,a.is_grantable
    FROM pg_catalog.aclexplode(coalesce(d.datacl,pg_catalog.acldefault('d',d.datdba))) a
    EXCEPT
    SELECT e.grantee,e.grantor,e.privilege_type,e.is_grantable
    FROM pg_catalog.aclexplode(pg_catalog.acldefault('d',d.datdba)) e
    WHERE NOT (d.datname='template1' AND e.grantee=0 AND e.privilege_type='TEMPORARY'))
   UNION ALL
   (SELECT e.grantee,e.grantor,e.privilege_type,e.is_grantable
    FROM pg_catalog.aclexplode(pg_catalog.acldefault('d',d.datdba)) e
    WHERE NOT (d.datname='template1' AND e.grantee=0 AND e.privilege_type='TEMPORARY')
    EXCEPT
    SELECT a.grantee,a.grantor,a.privilege_type,a.is_grantable
    FROM pg_catalog.aclexplode(coalesce(d.datacl,pg_catalog.acldefault('d',d.datdba))) a)
  )))::int
FROM pg_catalog.pg_database d JOIN pg_catalog.pg_roles r ON r.oid=d.datdba
WHERE d.datname IN ('postgres','template1');
ROLLBACK;
