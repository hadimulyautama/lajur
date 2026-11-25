"""Write switch only. Installed correction history is always honored by readers."""
import os
from . import dokumen_biaya_campuran_gate as mixed, dokumen_biaya_parsial_gate as partial, dokumen_biaya_langsung_gate as direct

TABLES=('lajur.koreksi_dokumen_biaya','lajur.reservasi_koreksi_dokumen_biaya')
WRITER='lajur.ubah_dokumen_biaya(uuid,integer,uuid,text,jsonb,text)'

def enabled():return os.environ.get('LAJUR_KOREKSI_DOKUMEN_ENABLED')=='1'
def installed(conn):return conn.execute("SELECT to_regclass('lajur.koreksi_dokumen_biaya') IS NOT NULL").fetchone()==(True,)

def ready(conn):
    row=conn.execute("""WITH tabs AS (
        SELECT oid,relowner,relrowsecurity,relforcerowsecurity FROM pg_class
        WHERE oid IN (SELECT to_regclass(x) FROM unnest(%s::text[]) x) AND relkind='r'
    ), fn AS (SELECT oid,proowner,prosecdef,proconfig FROM pg_proc WHERE oid=to_regprocedure(%s)), roles AS (
        SELECT oid,rolname FROM pg_roles WHERE rolname IN ('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity')
    ) SELECT (SELECT count(*)=2 AND bool_and(relowner='lajur_pilot_owner'::regrole AND relrowsecurity AND relforcerowsecurity) FROM tabs)
      AND (SELECT count(*)=1 AND bool_and(proowner='lajur_pilot_owner'::regrole AND prosecdef AND proconfig=ARRAY['search_path=pg_catalog']) FROM fn)
      AND (SELECT count(*)=6 AND bool_and(has_table_privilege(r.oid,t.oid,'SELECT')=(r.rolname<>'lajur_pilot_identity')
          AND NOT has_table_privilege(r.oid,t.oid,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
          AND NOT has_any_column_privilege(r.oid,t.oid,'INSERT,UPDATE,REFERENCES,SELECT WITH GRANT OPTION')) FROM tabs t CROSS JOIN roles r)
      AND (SELECT count(*)=3 AND bool_and(has_function_privilege(r.oid,f.oid,'EXECUTE')=(r.rolname<>'lajur_pilot_identity')
          AND NOT has_function_privilege(r.oid,f.oid,'EXECUTE WITH GRANT OPTION')) FROM fn f CROSS JOIN roles r)
      AND EXISTS(SELECT FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.periode_dokumen_biaya_terbuka(uuid)')
          AND p.proowner='lajur_pilot_owner'::regrole AND p.prosecdef AND p.proconfig=ARRAY['search_path=pg_catalog'])
      AND (SELECT count(*)=3 AND bool_and(has_function_privilege(r.oid,'lajur.periode_dokumen_biaya_terbuka(uuid)','EXECUTE')=(r.rolname<>'lajur_pilot_identity')
          AND NOT has_function_privilege(r.oid,'lajur.periode_dokumen_biaya_terbuka(uuid)','EXECUTE WITH GRANT OPTION')) FROM roles r)
      AND (SELECT count(*)=2 AND bool_and(p.prosecdef AND p.proowner='lajur_pilot_owner'::regrole
          AND p.proconfig=ARRAY['search_path=pg_catalog']) FROM pg_proc p WHERE p.oid IN (
          to_regprocedure('lajur.bayar_item_biaya(uuid,smallint,uuid,date,text,bigint)'),to_regprocedure('lajur.posting_draf(uuid,integer,date,uuid)')))
      AND (SELECT count(*)=6 AND bool_and(has_function_privilege(r.oid,p.oid,'EXECUTE')=(r.rolname<>'lajur_pilot_identity')
          AND NOT has_function_privilege(r.oid,p.oid,'EXECUTE WITH GRANT OPTION')) FROM roles r CROSS JOIN pg_proc p
          WHERE p.oid IN (to_regprocedure('lajur.bayar_item_biaya(uuid,smallint,uuid,date,text,bigint)'),to_regprocedure('lajur.posting_draf(uuid,integer,date,uuid)')))
      AND (SELECT count(*)=2 FROM tabs x JOIN pg_trigger t ON t.tgrelid=x.oid
          WHERE NOT t.tgisinternal AND t.tgtype=58 AND t.tgenabled IN ('A','O') AND t.tgfoid=to_regprocedure('lajur.larang_ubah_buku()'))
      AND (SELECT count(*)=4 FROM (VALUES
          ('lajur.audit_draf_dokumen_biaya'::regclass,'audit_draf_biaya_reservasi_koreksi'),
          ('lajur.posting_dokumen_biaya'::regclass,'posting_biaya_reservasi_koreksi'),
          ('lajur.pembayaran_item_biaya'::regclass,'pembayaran_biaya_reservasi_koreksi'),
          ('lajur.koreksi_pembayaran_item'::regclass,'koreksi_pembayaran_biaya_reservasi_koreksi')) x(tab,name)
          JOIN pg_trigger t ON (t.tgrelid,t.tgname)=(x.tab,x.name)
          WHERE t.tgfoid=to_regprocedure('lajur.jaga_reservasi_koreksi_dokumen_biaya()') AND t.tgtype=7 AND t.tgenabled IN ('A','O'))
    """,(list(TABLES),WRITER)).fetchone()
    return row==(True,) and (not mixed.installed(conn) or mixed.ready(conn)) and (not partial.installed(conn) or partial.ready(conn)) and (not direct.installed(conn) or direct.ready(conn))
