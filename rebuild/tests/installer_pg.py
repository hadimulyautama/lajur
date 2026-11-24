"""CI-only disposable PostgreSQL installer check; never targets Railway."""
import os
from pathlib import Path
from uuid import uuid4
import psycopg
import json
import re
from unittest.mock import patch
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
    # The catalog verifier is run on real PostgreSQL; only its local socket
    # check is substituted here because this fixture connects over TLS.
    from app import verify_pilot
    with patch.object(verify_pilot,'verify_socket',return_value=None):
        with admin.transaction():
            admin.execute('SET TRANSACTION READ ONLY')
            assert verify_pilot.verify(admin,(first,second,third))
        try:
            with admin.transaction():
                admin.execute('SET TRANSACTION READ ONLY')
                verify_pilot.verify(admin,(first,second,third+b'--changed'))
        except ValueError: pass
        else: raise AssertionError('incorrect migration accepted')
        admin.execute('GRANT UPDATE ON lajur.rekening TO lajur_pilot_a')
        try:
            with admin.transaction():
                admin.execute('SET TRANSACTION READ ONLY')
                verify_pilot.verify(admin,(first,second,third))
        except ValueError: pass
        else: raise AssertionError('excess account grant accepted')
        finally:
            admin.execute('REVOKE UPDATE ON lajur.rekening FROM lajur_pilot_a')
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

# The same installed identity and company roles serve normal web requests.
from fastapi.testclient import TestClient
from app.main import app
from app import db
host='lajur-ci.up.railway.app'
origin='https://'+host
settings={'LAJUR_PUBLIC_HOST':host,'LAJUR_CSRF_SECRET':'synthetic-'+('x'*40),
          'LAJUR_DB_HOST':'fixture.railway.internal','LAJUR_DB_NAME':'postgres',
          'LAJUR_DB_USER':'lajur_pilot_identity','LAJUR_DB_PASSWORD':passwords[0],
          'LAJUR_DB_CA':os.environ['LAJUR_CI_CA'],'LAJUR_POSTING_ENABLED':'1',
          'RAILWAY_PROJECT_ID':'5518c07b-e1c9-4876-ae5c-89ac304ca476',
          'RAILWAY_ENVIRONMENT_ID':'d88245f4-e0cc-4040-83ea-4ea6406ff50b',
          'LAJUR_DB_SERVICE_ID':'83038144-9a2f-47f7-9644-7346cea62ea6',
          'LAJUR_ROLE_PASSWORDS_JSON':json.dumps({'lajur_pilot_a':passwords[1],'lajur_pilot_b':passwords[2]})}
real_connect=psycopg.connect
def connect_fixture(**kwargs):
    kwargs['hostaddr']='127.0.0.1'
    return real_connect(**kwargs)
def sign_in(client,email,password,company):
    assert client.get('/login').status_code==200
    response=client.post('/login',data={'email':email,'password':password,'csrf':client.cookies.get('lajur_login_csrf')},headers={'Origin':origin},follow_redirects=False)
    assert response.status_code==303
    csrf=client.cookies.get('lajur_csrf')
    response=client.post('/perusahaan',data={'company':str(company),'csrf':csrf},headers={'Origin':origin},follow_redirects=False)
    assert response.status_code==303
    return csrf
with patch.dict(os.environ,settings,clear=False), patch.object(db.psycopg,'connect',side_effect=connect_fixture):
    client=TestClient(app,base_url=origin)
    assert client.get('/health').status_code==200
    csrf=sign_in(client,'admin-a@contoh.invalid',passwords[3],company_a)
    account=client.get('/akun')
    assert account.status_code==200 and all(name in account.text for name in ('Kas Kecil','Bank'))
    result=client.post('/akun/baru',data={'kode':'A990','nama':'Kas Cabang Contoh','kategori':'aset','normal':'debit','induk':'1100','company':str(company_a),'csrf':csrf},headers={'Origin':origin},follow_redirects=False)
    assert result.status_code==303
    result=client.post('/akun/A990/ubah',data={'nama':'Kas Cabang Diubah','kategori':'aset','normal':'debit','induk':'1100','aktif':'1','company':str(company_a),'csrf':csrf},headers={'Origin':origin},follow_redirects=False)
    assert result.status_code==303
    result=client.post('/draf',data={'description':'Draf Contoh','debit_account':'1110','credit_account':'5200','amount':'125000','company':str(company_a),'csrf':csrf},headers={'Origin':origin},follow_redirects=False)
    assert result.status_code==303
    draft=result.headers['location']
    detail=client.get(draft)
    assert 'Draf Contoh' in detail.text
    key=re.search(r'name="request_key" value="([0-9a-f-]+)"',detail.text)
    assert key
    payload={'revision':'1','posting_date':'2026-11-24','request_key':key.group(1),'company':str(company_a),'csrf':csrf}
    posted=client.post(draft+'/posting',data=payload,headers={'Origin':origin},follow_redirects=False)
    assert posted.status_code==303
    assert client.post(draft+'/posting',data=payload,headers={'Origin':origin},follow_redirects=False).headers['location']==posted.headers['location']
    assert client.get('/buku-besar').status_code==200
    client.post('/logout',data={'csrf':csrf},headers={'Origin':origin},follow_redirects=False)
    again=TestClient(app,base_url=origin)
    sign_in(again,'admin-a@contoh.invalid',passwords[3],company_a)
    assert 'Draf Contoh' in again.get(draft).text
    other=TestClient(app,base_url=origin)
    sign_in(other,'admin-b@contoh.invalid',passwords[4],company_b)
    assert other.get(draft).status_code==404 and 'Kas Cabang Diubah' not in other.get('/akun').text
    from kas_bank_pg import exercise
    with psycopg.connect(**base,autocommit=True) as admin:
        exercise(again, other, again.cookies.get('lajur_csrf'), company_a, company_b, origin, admin)
print('PASS installer-backed HTTP login, account, draft reopen and tenant isolation',flush=True)
print('PASS dedicated existing-db installer, migration repeat, scoped roles and synthetic accounts',flush=True)
