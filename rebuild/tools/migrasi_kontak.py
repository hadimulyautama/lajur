"""Generate the exact psql migration, or execute it via Railway's scoped SSH CLI."""
import argparse
import base64
import hashlib
import shlex
import subprocess
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
PROJECT = '5518c07b-e1c9-4876-ae5c-89ac304ca476'
ENV = 'd88245f4-e0cc-4040-83ea-4ea6406ff50b'
SERVICE = '83038144-9a2f-47f7-9644-7346cea62ea6'
MOUNT = '/var/lib/postgresql'
CORE = ('0001_draf','0002_sesi_rekening','0003_jurnal')


def core_guard():
    sources=ROOT/'migrations'
    rows=','.join("('%s','%s')"%(name,hashlib.sha256((sources/(name+'.sql')).read_bytes()).hexdigest())
                  for name in CORE)
    return f"""\\set ON_ERROR_STOP on
BEGIN;
SET LOCAL lock_timeout='5s';
SET LOCAL statement_timeout='30s';
SET LOCAL search_path=pg_catalog;
SELECT pg_advisory_xact_lock(714602983772);
DO $check$
BEGIN
    IF (SELECT current_database() <> 'postgres' OR session_user <> 'postgres'
       OR inet_server_addr() IS NOT NULL OR current_setting('server_version_num') <> '180007'
       OR current_setting('data_directory') <> '/var/lib/postgresql/18/docker'
       OR (SELECT nspowner FROM pg_namespace WHERE nspname='lajur') IS DISTINCT FROM 'lajur_pilot_owner'::regrole
       OR EXISTS (WITH expected(versi,sha256) AS (VALUES {rows})
           SELECT * FROM ((TABLE expected EXCEPT SELECT versi,sha256 FROM lajur.migrasi)
           UNION ALL (SELECT versi,sha256 FROM lajur.migrasi EXCEPT TABLE expected)) mismatch)
       OR (SELECT count(*) FROM pg_roles WHERE rolname IN ('lajur_pilot_a','lajur_pilot_b')
           AND rolcanlogin AND NOT rolsuper AND NOT rolbypassrls AND NOT rolcreaterole
           AND NOT rolcreatedb AND NOT rolreplication AND NOT rolinherit)<>2)
    THEN RAISE EXCEPTION 'Target atau migrasi inti tidak sesuai'; END IF;
END $check$;
SET LOCAL ROLE lajur_pilot_owner;
"""


def migration():
    sources=ROOT/'migrations'
    source=(sources/'0004_kontak.sql').read_bytes()
    digest=hashlib.sha256(source).hexdigest()
    return core_guard()+f"""CREATE TABLE IF NOT EXISTS lajur.migrasi_modul (versi text PRIMARY KEY, sha256 text NOT NULL);
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0004_kontak') AS apply_kontak \\gset
\\if :apply_kontak
{source.decode()}
INSERT INTO lajur.migrasi_modul VALUES ('0004_kontak','{digest}');
\\endif
DO $check$
BEGIN
    IF (SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0004_kontak') IS DISTINCT FROM '{digest}'
       OR (SELECT count(*) FROM pg_class WHERE oid IN ('lajur.kontak'::regclass,'lajur.grup_kontak'::regclass,
           'lajur.audit_kontak'::regclass) AND relowner=current_user::regrole AND relrowsecurity AND relforcerowsecurity)<>3
       OR NOT (SELECT bool_and(has_function_privilege(oid,'lajur.simpan_kontak(uuid,integer,text[],text,text,text,text,text,jsonb,text,boolean)','EXECUTE')
           AND has_table_privilege(oid,'lajur.kontak','SELECT') AND has_table_privilege(oid,'lajur.grup_kontak','SELECT')
           AND NOT has_table_privilege(oid,'lajur.kontak','INSERT,UPDATE,DELETE,TRUNCATE')
           AND NOT has_table_privilege(oid,'lajur.grup_kontak','INSERT,UPDATE,DELETE,TRUNCATE')
           AND NOT has_table_privilege(oid,'lajur.audit_kontak','SELECT,INSERT,UPDATE,DELETE,TRUNCATE'))
           FROM pg_roles WHERE rolname IN ('lajur_pilot_a','lajur_pilot_b'))
       OR has_function_privilege('lajur_pilot_identity','lajur.simpan_kontak(uuid,integer,text[],text,text,text,text,text,jsonb,text,boolean)','EXECUTE')
    THEN RAISE EXCEPTION 'Versi atau hak akses kontak tidak sesuai'; END IF;
END $check$;
COMMIT;
"""


def main(render=migration):
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--sql',action='store_true',help='Render only, suitable for inspection or CI')
    group.add_argument('--apply',type=UUID,metavar='ACTIVE_DB_DEPLOYMENT_UUID')
    args=parser.parse_args()
    sql=render()
    if args.sql:
        print(sql,end='')
        return
    # Bind the live instance again inside the selected container. Volume UUID is
    # read back by the operator before calling this tool; Railway injects its name/mount.
    checked={'RAILWAY_PROJECT_ID':PROJECT,'RAILWAY_ENVIRONMENT_ID':ENV,'RAILWAY_SERVICE_ID':SERVICE,
             'RAILWAY_DEPLOYMENT_ID':str(args.apply),'RAILWAY_VOLUME_NAME':'lajur-postgres-beta-volume',
             'RAILWAY_VOLUME_MOUNT_PATH':MOUNT}
    guards=' && '.join(f'test "${{{key}:-}}" = {shlex.quote(value)}' for key,value in checked.items())
    encoded=base64.b64encode(sql.encode()).decode()
    script=(guards+' && mountpoint -q /var/lib/postgresql && '
            +f"printf %s {encoded} | base64 -d | gosu postgres env -i /usr/lib/postgresql/18/bin/psql "
             "-X -w -q -h /var/run/postgresql -p 5432 -U postgres -d postgres")
    subprocess.run(['railway','ssh','--project',PROJECT,'--environment',ENV,'--service',SERVICE,
                    'sh -ec '+shlex.quote(script)],check=True,timeout=90)


if __name__=='__main__':
    main()
