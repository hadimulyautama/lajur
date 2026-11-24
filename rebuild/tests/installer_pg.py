"""CI-only disposable PostgreSQL installer check; never targets Railway."""
import os
from pathlib import Path
from uuid import uuid4
import psycopg
from app import pasang_pilot
from app.migrasi import terapkan_jurnal

if os.environ.get('GITHUB_ACTIONS') != 'true' or os.environ.get('LAJUR_CI_FIXTURE') != 'synthetic-only':
    raise SystemExit('CI fixture only')
root = Path(__file__).resolve().parents[1] / 'migrations'
first, second, third = [(root / name).read_bytes() for name in ('0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql')]
base = dict(host='fixture.railway.internal',hostaddr='127.0.0.1',port=5432,dbname='postgres',
            user='postgres',password=os.environ['LAJUR_CI_PG_PASSWORD'],sslmode='verify-full',
            sslrootcert=os.environ['LAJUR_CI_CA'],connect_timeout=3)
passwords=['synthetic-only-identity-111', 'synthetic-only-role-a-222', 'synthetic-only-role-b-333',
           'synthetic-only-login-a-444', 'synthetic-only-login-b-555']
with psycopg.connect(**base,autocommit=True) as admin:
    # Wrong existing database must remain untouched.
    try:
        with psycopg.connect(**dict(base,dbname='lajur_ci'),autocommit=True) as wrong:
            pasang_pilot.install(wrong,passwords,first,second,third)
    except ValueError: pass
    else: raise AssertionError('wrong database accepted')
    pasang_pilot.install(admin,passwords,first,second,third)
    admin.execute('SET ROLE lajur_pilot_owner')
    assert terapkan_jurnal(admin,first,second,third) is False
    admin.execute('RESET ROLE')
    try: pasang_pilot.install(admin,passwords,first,second,third)
    except ValueError: pass
    else: raise AssertionError('occupied target accepted')
    attrs=admin.execute("SELECT rolname,rolsuper,rolcreatedb,rolcreaterole,rolbypassrls FROM pg_catalog.pg_roles WHERE rolname LIKE 'lajur_pilot_%' ORDER BY rolname").fetchall()
    assert len(attrs)==4 and all(x[1:]==(False,False,False,False) for x in attrs)
with (psycopg.connect(**dict(base,user='lajur_pilot_a',password=passwords[1]),autocommit=True) as a,
      psycopg.connect(**dict(base,user='lajur_pilot_b',password=passwords[2]),autocommit=True) as b):
    actor_a, company_a = a.execute('SELECT pengguna_id,perusahaan_id FROM lajur.konteks()').fetchone()
    actor_b, company_b = b.execute('SELECT pengguna_id,perusahaan_id FROM lajur.konteks()').fetchone()
    assert actor_a != actor_b and company_a != company_b
    assert a.execute('SELECT lajur.siapkan_akun_awal()').fetchone()==(25,)
    assert b.execute('SELECT count(*) FROM lajur.rekening').fetchone()==(0,)
    try: a.execute("INSERT INTO lajur.jurnal(id) VALUES (%s)",(uuid4(),))
    except psycopg.Error: pass
    else: raise AssertionError('direct journal write accepted')
print('PASS dedicated existing-db installer, migration repeat, scoped roles and synthetic accounts',flush=True)
