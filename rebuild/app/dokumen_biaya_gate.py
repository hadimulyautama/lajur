"""Feature gate for a complete, tenant-isolated multi-item document schema."""
from . import role_login_gate
import os
from . import dokumen_biaya_parsial_gate as partial

TABLES = ('nomor_dokumen_biaya','draf_dokumen_biaya','audit_draf_dokumen_biaya',
          'posting_dokumen_biaya','item_dokumen_biaya','pembayaran_item_biaya')
READABLE = ('draf_dokumen_biaya','posting_dokumen_biaya','item_dokumen_biaya','pembayaran_item_biaya')
WRITERS = ('simpan_draf_dokumen_biaya(uuid,integer,uuid,text,date,text,jsonb)',
           'posting_multibaris_biaya(uuid,integer,uuid)','bayar_item_biaya(uuid,smallint,uuid,date,text,bigint)')


def configured():
    return os.environ.get('LAJUR_DOKUMEN_BIAYA_ENABLED') == '1'


def enabled():
    return configured() and all(os.environ.get(k)=='1' for k in (
        'LAJUR_POSTING_ENABLED','LAJUR_KONTAK_ENABLED','LAJUR_PAJAK_ENABLED','LAJUR_BIAYA_TERUTANG_ENABLED'))


def ready(conn):
    anchored=partial.installed(conn)
    readable=tuple(x for x in READABLE if not anchored or x not in ('item_dokumen_biaya','pembayaran_item_biaya'))
    row = role_login_gate.catalog_row(conn, """
      WITH tabel AS (
        SELECT oid,relname,relowner,relrowsecurity,relforcerowsecurity FROM pg_class
        WHERE oid IN (SELECT to_regclass(x) FROM unnest(%s::text[]) x) AND relkind='r'
      ), writer AS (
        SELECT oid,proowner,prosecdef,proconfig FROM pg_proc
        WHERE oid IN (SELECT to_regprocedure(x) FROM unnest(%s::text[]) x)
      ), roles AS (
        SELECT oid,rolname,rolcanlogin,rolsuper,rolbypassrls,rolcreaterole,rolcreatedb,rolinherit
        FROM pg_roles WHERE rolname IN ('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity')
      )
      SELECT (SELECT count(*)=6 AND bool_and(relowner='lajur_pilot_owner'::regrole
                  AND relrowsecurity AND relforcerowsecurity) FROM tabel),
             (SELECT count(*)=3 AND bool_and(proowner='lajur_pilot_owner'::regrole AND prosecdef
               AND proconfig=ARRAY['search_path=pg_catalog']) FROM writer),
             (SELECT count(*)=3 AND bool_and(__LOGIN_REQUIREMENT__ AND NOT r.rolsuper AND NOT r.rolbypassrls
               AND NOT r.rolcreaterole AND NOT r.rolcreatedb AND NOT r.rolinherit
               AND NOT has_schema_privilege(r.oid,'lajur','CREATE')
               AND NOT EXISTS (SELECT FROM pg_auth_members m WHERE m.member=r.oid)
               AND NOT EXISTS (SELECT FROM writer w WHERE
                   has_function_privilege(r.oid,w.oid,'EXECUTE')<>(r.rolname<>'lajur_pilot_identity')
                   OR has_function_privilege(r.oid,w.oid,'EXECUTE WITH GRANT OPTION'))
               AND NOT EXISTS (SELECT FROM tabel t WHERE
                   has_any_column_privilege(r.oid,t.oid,'SELECT') <>
                     (r.rolname<>'lajur_pilot_identity' AND t.relname=ANY(%s::text[]))
                   OR has_table_privilege(r.oid,t.oid,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
                   OR has_any_column_privilege(r.oid,t.oid,'INSERT,UPDATE,REFERENCES,SELECT WITH GRANT OPTION')))
             FROM roles r)
    """, (['lajur.'+x for x in TABLES],['lajur.'+x for x in WRITERS],list(readable)))
    return row == (True,True,True) and (not anchored or partial.ready(conn))
