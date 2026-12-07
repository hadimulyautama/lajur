"""Read-only verification of a previously installed synthetic Lajur pilot.

This checks the existing cluster over the local administrative socket. It never
creates roles, schemas, credentials, or data and does not validate Railway's
volume UUID; the operator must verify that UUID before a deployment.
"""
import hashlib
import os
from pathlib import Path
import psycopg

from .pasang_pilot import verify_socket, PROJECT, ENVIRONMENT, SERVICE, MOUNT, SOCKET

ROLES=('lajur_pilot_owner','lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b')


def verify(connection, sources):
    if len(sources)!=3 or any(not isinstance(x,bytes) or not x for x in sources):
        raise ValueError('Migrasi tidak tersedia.')
    verify_socket(connection,'postgres')
    expected=[(name,hashlib.sha256(data).hexdigest()) for name,data in zip(
        ('0001_draf','0002_sesi_rekening','0003_jurnal'),sources,strict=True)]
    if connection.execute('SELECT versi,sha256 FROM lajur.migrasi ORDER BY versi').fetchall()!=expected:
        raise ValueError('Migrasi tidak sesuai.')
    roles=connection.execute("""SELECT rolname,rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,rolbypassrls,rolinherit
        FROM pg_catalog.pg_roles WHERE rolname=ANY(%s) ORDER BY rolname""",(list(ROLES),)).fetchall()
    by_name={row[0]:row[1:] for row in roles}
    if set(by_name)!=set(ROLES): raise ValueError('Role tidak sesuai.')
    for name,attrs in by_name.items():
        login,superuser,createdb,createrole,bypass,inherit=attrs
        if superuser or createdb or createrole or bypass:
            raise ValueError('Role tidak sesuai.')
        if name=='lajur_pilot_owner':
            if login: raise ValueError('Role tidak sesuai.')
        elif inherit or(name=='lajur_pilot_identity'and not login):
            raise ValueError('Role tidak sesuai.')
    if connection.execute("""SELECT count(*) FROM pg_catalog.pg_auth_members m
        JOIN pg_catalog.pg_roles r ON r.oid=m.member WHERE r.rolname=ANY(%s)""",(list(ROLES),)).fetchone()!=(0,):
        raise ValueError('Keanggotaan role tidak sesuai.')
    if connection.execute("""SELECT n.nspowner=r.oid
        FROM pg_catalog.pg_namespace n JOIN pg_catalog.pg_roles r ON r.rolname='lajur_pilot_owner'
        WHERE n.nspname='lajur'""").fetchone()!=(True,):
        raise ValueError('Pemilik skema tidak sesuai.')
    if connection.execute("""SELECT count(*)=2,count(DISTINCT p.perusahaan_id)=2,
        bool_and(r.oid=p.role_oid)
        FROM lajur.prinsipal p
        JOIN pg_catalog.pg_roles r ON r.rolname=p.role_name
        JOIN lajur.keanggotaan m ON (m.pengguna_id,m.perusahaan_id)=(p.pengguna_id,p.perusahaan_id)
        JOIN lajur.pengguna u ON u.id=m.pengguna_id JOIN lajur.perusahaan c ON c.id=m.perusahaan_id
        WHERE p.role_name IN ('lajur_pilot_a','lajur_pilot_b')""").fetchone()!=(True,True,True):
        raise ValueError('Principal tidak sesuai.')
    check=connection.execute("""SELECT count(*)=2,COALESCE(bool_and(
        has_function_privilege(r.oid,'lajur.posting_draf(uuid,integer,date,uuid)','EXECUTE')
        AND has_function_privilege(r.oid,'lajur.buat_rekening(text,text,text,text,text)','EXECUTE')
        AND has_function_privilege(r.oid,'lajur.ubah_rekening(text,text,text,text,text,boolean)','EXECUTE')
        AND has_function_privilege(r.oid,'lajur.siapkan_akun_awal()','EXECUTE')
        AND has_table_privilege(r.oid,'lajur.jurnal','SELECT')
        AND NOT has_table_privilege(r.oid,'lajur.jurnal','INSERT,UPDATE,DELETE,TRUNCATE')
        AND NOT has_table_privilege(r.oid,'lajur.baris_jurnal','INSERT,UPDATE,DELETE,TRUNCATE')
        AND NOT has_table_privilege(r.oid,'lajur.rekening','INSERT,UPDATE,DELETE,TRUNCATE')
        AND NOT has_table_privilege(r.oid,'lajur.audit_rekening','SELECT,INSERT,UPDATE,DELETE')
        AND NOT has_schema_privilege(r.oid,'lajur','CREATE')),false)
        FROM pg_catalog.pg_roles r WHERE r.rolname IN ('lajur_pilot_a','lajur_pilot_b')""").fetchone()
    if check!=(True,True): raise ValueError('Hak role tidak sesuai.')
    if connection.execute("""SELECT count(*)=4,COALESCE(bool_and(c.relrowsecurity AND c.relforcerowsecurity),false)
        FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='lajur' AND c.relname IN ('draf','rekening','jurnal','baris_jurnal')""").fetchone()!=(True,True):
        raise ValueError('Pemisahan perusahaan tidak sesuai.')
    verify_company_bridge(connection)
    return True



def verify_company_bridge(connection):
    """Installation integrity is independent of employee business status.

    Read-only bridge accepts intact40/41 and exact compatible43. It never
    provisions or enables a principal. Transport failure is distinct from
    installation integrity.
    """
    footprint=connection.execute("""SELECT to_regclass('lajur.eksekutor_perusahaan41')IS NOT NULL,
        EXISTS(SELECT FROM pg_attribute WHERE attrelid=to_regclass('lajur.pengguna')AND attname='jenis_subjek'AND NOT attisdropped),
        to_regclass('lajur.audit_eksekutor41')IS NOT NULL,to_regclass('lajur.kesehatan_otomasi41')IS NOT NULL,
        to_regprocedure('lajur.jalankan_pengakuan41(uuid,integer,integer,uuid)')IS NOT NULL""").fetchone()
    has_modules=connection.execute("SELECT to_regclass('lajur.migrasi_modul')IS NOT NULL").fetchone()==(True,)
    marker=has_modules and connection.execute("SELECT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0041_otomasi_perusahaan')").fetchone()==(True,)
    footprint=(*footprint,marker)
    if not any(footprint):return
    if not all(footprint):raise ValueError('Instalasi otomasi belum utuh.')
    from . import otomasi_perusahaan_startup41 as contract
    if connection.execute('SELECT sha256 FROM lajur.migrasi_modul WHERE versi=%s',(contract.VERSION,)).fetchone()!=(contract.MIGRATION_SHA,):
        raise ValueError('Registry otomasi tidak sesuai.')
    from . import penawaran_startup43 as quote_contract
    from . import pemesanan_startup44 as order_contract
    from . import dp_pemesanan_startup45 as dp_contract
    from . import pengiriman_startup46 as delivery_contract
    from . import penjualan47_startup as sales_contract
    from . import biaya_lunas57_startup as settled_contract
    from . import biaya_berulang58_startup as expense_recurring_contract
    from . import biaya_berulang59_startup as expense_tax_contract
    from . import pembelian_ppn60_startup as purchase_tax_contract
    from . import rekonsiliasi_bank_gate as bank_contract
    expected_catalogue=bank_contract.expected_system_catalogue(connection)
    if expected_catalogue is None:expected_catalogue=purchase_tax_contract.expected_system_catalogue(connection)
    if expected_catalogue is None:expected_catalogue=expense_tax_contract.expected_system_catalogue(connection)
    if expected_catalogue is None:expected_catalogue=expense_recurring_contract.expected_system_catalogue(connection)
    if expected_catalogue is None:expected_catalogue=settled_contract.expected_system_catalogue(connection)
    if expected_catalogue is None:expected_catalogue=sales_contract.expected_system_catalogue(connection)
    if expected_catalogue is None:expected_catalogue=delivery_contract.expected_system_catalogue(connection)
    if expected_catalogue is None:expected_catalogue=dp_contract.expected_system_catalogue(connection)
    if expected_catalogue is None:expected_catalogue=order_contract.expected_system_catalogue(connection)
    if expected_catalogue is None:expected_catalogue=quote_contract.expected_system_catalogue(connection)
    if connection.execute(contract.CATALOG).fetchone()!=(expected_catalogue,):
        raise ValueError('Metadata atau hak otomasi tidak sesuai.')
    group=connection.execute("""SELECT oid,rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,rolbypassrls,rolreplication
        FROM pg_roles WHERE rolname='lajur_automation_executor'""").fetchone()
    if not group or any(group[1:]):raise ValueError('Grup otomasi tidak sah.')
    if connection.execute('SELECT EXISTS(SELECT FROM pg_auth_members WHERE member=%s)',(group[0],)).fetchone()!=(False,):
        raise ValueError('Grup otomasi tidak sah.')
    bad=connection.execute("""SELECT EXISTS(SELECT FROM lajur.eksekutor_perusahaan41 p
        LEFT JOIN pg_roles r ON(r.oid,r.rolname)=(p.role_oid,p.role_name)
        LEFT JOIN lajur.pengguna u ON u.id=p.pengguna_id
        WHERE r.oid IS NULL OR u.id IS NULL OR u.jenis_subjek<>'sistem'OR u.aktif OR NOT r.rolinherit
        OR r.rolsuper OR r.rolcreatedb OR r.rolcreaterole OR r.rolbypassrls OR r.rolreplication
        OR EXISTS(SELECT FROM lajur.keanggotaan WHERE pengguna_id=p.pengguna_id)
        OR EXISTS(SELECT FROM lajur.prinsipal WHERE role_oid=p.role_oid OR role_name=p.role_name)
        OR EXISTS(SELECT FROM pg_auth_members m WHERE m.member=r.oid AND(m.roleid<>%s OR m.admin_option OR m.set_option OR NOT m.inherit_option))
        OR NOT EXISTS(SELECT FROM pg_auth_members m WHERE m.member=r.oid AND m.roleid=%s)
        OR has_schema_privilege(r.oid,'lajur','CREATE')
        OR has_function_privilege(r.oid,'lajur.posting_draf(uuid,integer,date,uuid)','EXECUTE')
        OR has_function_privilege(r.oid,'lajur.simpan_biaya_dimuka40(uuid,integer,uuid,text,jsonb,uuid[],uuid)','EXECUTE')
        OR EXISTS(SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relkind IN('r','p')AND has_table_privilege(r.oid,c.oid,'INSERT,UPDATE,DELETE,TRUNCATE')))
        OR EXISTS(SELECT FROM pg_auth_members m WHERE m.roleid=%s AND NOT EXISTS(SELECT FROM lajur.eksekutor_perusahaan41 WHERE role_oid=m.member))""",(group[0],group[0],group[0])).fetchone()
    if bad!=(False,):raise ValueError('Binding atau hak eksekutor tidak sah.')


def main():
    required={'RAILWAY_PROJECT_ID':PROJECT,'RAILWAY_ENVIRONMENT_ID':ENVIRONMENT,
              'RAILWAY_SERVICE_ID':SERVICE,'RAILWAY_VOLUME_MOUNT_PATH':MOUNT,
              'RAILWAY_VOLUME_NAME':'lajur-postgres-beta-volume','LAJUR_PILOT_ACTION':'verify-existing'}
    if any(os.environ.get(k)!=v for k,v in required.items()) or not os.environ.get('RAILWAY_DEPLOYMENT_ID'):
        raise ValueError('Scope Railway tidak sesuai.')
    sources=[(Path('/app/migrations')/name).read_bytes() for name in ('0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql')]
    with psycopg.connect(host=SOCKET,port=5432,dbname='postgres',user='postgres') as connection:
        with connection.transaction():
            connection.execute('SET TRANSACTION READ ONLY')
            connection.execute("SET LOCAL statement_timeout='15s'")
            connection.execute("SET LOCAL lock_timeout='2s'")
            verify(connection,sources)
    print('STAGE existing_installation_verified',flush=True)


if __name__=='__main__':
    try: main()
    except Exception: raise SystemExit('Pemeriksaan pilot ditahan; periksa target dan konfigurasi.') from None
