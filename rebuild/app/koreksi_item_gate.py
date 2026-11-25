"""Separate release flag for posting reversals; reads always honor installed corrections."""
import os


def enabled():
    return os.environ.get('LAJUR_KOREKSI_ITEM_ENABLED') == '1'


def installed(conn):
    return conn.execute("SELECT to_regclass('lajur.koreksi_pembayaran_item') IS NOT NULL").fetchone() == (True,)


def ready(conn):
    row = conn.execute("""
        WITH obj AS (
          SELECT c.oid,f.oid AS func,c.relrowsecurity AND c.relforcerowsecurity
             AND c.relowner='lajur_pilot_owner'::regrole AND f.proowner=c.relowner AND f.prosecdef
             AND f.proconfig=ARRAY['search_path=pg_catalog'] AS guards
          FROM pg_catalog.pg_class c CROSS JOIN pg_catalog.pg_proc f
          WHERE c.oid=to_regclass('lajur.koreksi_pembayaran_item') AND f.oid=to_regprocedure(
               'lajur.balik_pembayaran_item_biaya(uuid,uuid,uuid,date,text)')
        )
        SELECT guards AND (SELECT count(*)=3 AND bool_and(
           has_function_privilege(r.oid,obj.func,'EXECUTE')=(r.rolname<>'lajur_pilot_identity')
           AND NOT has_function_privilege(r.oid,obj.func,'EXECUTE WITH GRANT OPTION')
           AND has_any_column_privilege(r.oid,obj.oid,'SELECT')=(r.rolname<>'lajur_pilot_identity')
           AND NOT has_table_privilege(r.oid,obj.oid,'INSERT,UPDATE,DELETE,TRUNCATE')
           AND NOT has_any_column_privilege(r.oid,obj.oid,'INSERT,UPDATE,REFERENCES,SELECT WITH GRANT OPTION'))
           FROM pg_catalog.pg_roles r WHERE r.rolname IN ('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity'))
        FROM obj
    """).fetchone()
    return row == (True,)
