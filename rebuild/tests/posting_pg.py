"""CI-only integration test against a disposable local PostgreSQL service."""
import os
from pathlib import Path
from uuid import uuid4
import json
import re
import sys
from unittest.mock import patch

import psycopg
from psycopg.types.json import Jsonb

if os.environ.get('GITHUB_ACTIONS') != 'true' or os.environ.get('LAJUR_CI_FIXTURE') != 'synthetic-only':
    raise SystemExit('CI fixture only')
CONFIG = dict(host='fixture.railway.internal', hostaddr='127.0.0.1', port=5432, dbname='lajur_ci',
              user='postgres', password=os.environ.get('LAJUR_CI_PG_PASSWORD', ''), connect_timeout=3,
              sslmode='verify-full', sslrootcert=os.environ.get('LAJUR_CI_CA', ''))
ROOT = Path(__file__).resolve().parents[1] / 'migrations'
sys.path.insert(0, str(ROOT.parent))
from app.migrasi import terapkan, terapkan_jurnal
from app.sandi import buat as buat_sandi
from app.konfigurasi import database


def denied(connection, query, args=()):
    try:
        connection.execute(query, args)
    except psycopg.Error:
        return
    raise AssertionError('operation unexpectedly permitted')



def http_staff_flow(admin, actor_a, company_a, company_b):
    """In-process HTTP; connection to PostgreSQL is real TLS verify-full."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app import db
    host = 'lajur-ci.up.railway.app'
    origin = 'https://'+host
    settings = dict(LAJUR_PUBLIC_HOST=host, LAJUR_CSRF_SECRET='ci-csrf-'+('x'*40),
                    LAJUR_DB_HOST='fixture.railway.internal', LAJUR_DB_NAME='lajur_ci',
                    LAJUR_DB_USER='lajur_ci_identity', LAJUR_DB_PASSWORD='ci-only-not-a-secret',
                    LAJUR_DB_CA=os.environ['LAJUR_CI_CA'], LAJUR_POSTING_ENABLED='1',
                    LAJUR_ROLE_PASSWORDS_JSON=json.dumps({'lajur_ci_a':'ci-only-not-a-secret',
                                                           'lajur_ci_b':'ci-only-not-a-secret',
                                                           'lajur_ci_a_b':'ci-only-not-a-secret'}))
    real_connect = psycopg.connect
    def connect_fixture(**kwargs):
        kwargs['hostaddr'] = '127.0.0.1'
        return real_connect(**kwargs)
    def sign_in(client, email, company):
        assert client.get('/login').status_code == 200
        token = client.cookies.get('lajur_login_csrf')
        response = client.post('/login', data={'email':email,'password':'ci-user-password-only','csrf':token},
                               headers={'Origin':origin},follow_redirects=False)
        assert response.status_code == 303
        csrf = client.cookies.get('lajur_csrf')
        response = client.post('/perusahaan',data={'company':str(company),'csrf':csrf},
                               headers={'Origin':origin},follow_redirects=False)
        assert response.status_code == 303
        return csrf
    with patch.dict(os.environ,settings,clear=False), patch.object(db.psycopg,'connect',side_effect=connect_fixture):
        def raw_login():
            c=TestClient(app,base_url=origin)
            assert c.get('/login').status_code == 200
            t=c.cookies.get('lajur_login_csrf')
            response=c.post('/login',data={'email':'a@fixture.invalid','password':'ci-user-password-only','csrf':t},headers={'Origin':origin},follow_redirects=False)
            assert response.status_code == 303
            return c,response.headers['location']
        # One identity: zero, one, and two eligible companies. Viewer does not expand access.
        admin.execute('UPDATE lajur.keanggotaan SET aktif=false WHERE pengguna_id=%s AND perusahaan_id=%s',(actor_a,company_a))
        zero,location=raw_login()
        assert location=='/perusahaan' and 'Belum ada perusahaan' in zero.get(location).text
        admin.execute('UPDATE lajur.keanggotaan SET aktif=true WHERE pengguna_id=%s AND perusahaan_id=%s',(actor_a,company_a))
        one,location=raw_login()
        assert location=='/draf' and 'Contoh A' in one.get(location).text and 'Ganti perusahaan' not in one.get(location).text
        admin.execute("INSERT INTO lajur.keanggotaan VALUES (%s,%s,'viewer',true)",(actor_a,company_b))
        limited,location=raw_login()
        assert location=='/draf' and 'Ganti perusahaan' not in limited.get(location).text
        admin.execute("UPDATE lajur.keanggotaan SET peran='admin' WHERE pengguna_id=%s AND perusahaan_id=%s",(actor_a,company_b))
        admin.execute("INSERT INTO lajur.prinsipal SELECT rolname,oid,%s,%s FROM pg_catalog.pg_roles WHERE rolname='lajur_ci_a_b'",(actor_a,company_b))
        multi,location=raw_login()
        chooser=multi.get(location)
        assert location=='/perusahaan' and 'Contoh A' in chooser.text and 'Contoh B' in chooser.text
        assert '/akun' not in chooser.text and '/draf' not in chooser.text
        multi_csrf=multi.cookies.get('lajur_csrf')
        assert multi.post('/perusahaan',data={'company':str(company_a),'csrf':multi_csrf},headers={'Origin':origin},follow_redirects=False).status_code==303
        page=multi.get('/draf')
        assert page.status_code==200 and 'Contoh A' in page.text and 'Ganti perusahaan' in page.text
        old_account_form=multi.get('/akun/100/ubah')
        assert old_account_form.status_code==200 and 'name="company"' in old_account_form.text and str(company_a) in old_account_form.text
        before=admin.execute("SELECT perusahaan_id,nama FROM lajur.rekening WHERE perusahaan_id IN (%s,%s) AND kode='100' ORDER BY perusahaan_id",(company_a,company_b)).fetchall()
        assert len(before)==2
        assert multi.post('/perusahaan',data={'company':str(company_b),'csrf':multi_csrf},headers={'Origin':origin},follow_redirects=False).status_code==303
        assert 'Contoh B' in multi.get('/draf').text
        stale_company=str(company_a)
        stale_account={'kode':'STALE','nama':'Stale','kategori':'aset','normal':'debit','induk':'','company':stale_company,'csrf':multi_csrf}
        stale_edit={'nama':'Stale edit','kategori':'aset','normal':'debit','induk':'','aktif':'1','company':stale_company,'csrf':multi_csrf}
        assert multi.post('/akun/awal',data={'company':stale_company,'csrf':multi_csrf},headers={'Origin':origin},follow_redirects=False).status_code==409
        assert multi.post('/akun/baru',data=stale_account,headers={'Origin':origin},follow_redirects=False).status_code==409
        assert multi.post('/akun/100/ubah',data=stale_edit,headers={'Origin':origin},follow_redirects=False).status_code==409
        stale_post={'revision':'1','posting_date':'2026-11-24','request_key':str(uuid4()),'company':stale_company,'csrf':multi_csrf}
        assert multi.post('/draf/'+str(uuid4())+'/posting',data=stale_post,headers={'Origin':origin},follow_redirects=False).status_code==409
        assert admin.execute("SELECT perusahaan_id,nama FROM lajur.rekening WHERE perusahaan_id IN (%s,%s) AND kode='100' ORDER BY perusahaan_id",(company_a,company_b)).fetchall()==before
        assert admin.execute("SELECT count(*) FROM lajur.rekening WHERE kode='STALE'").fetchone()==(0,)
        fresh_edit=dict(stale_edit,company=str(company_b),nama='Kas B Diubah')
        assert multi.post('/akun/100/ubah',data=fresh_edit,headers={'Origin':origin},follow_redirects=False).status_code==303
        assert admin.execute("SELECT nama FROM lajur.rekening WHERE perusahaan_id=%s AND kode='100'",(company_b,)).fetchone()==('Kas B Diubah',)
        assert admin.execute("SELECT nama FROM lajur.rekening WHERE perusahaan_id=%s AND kode='100'",(company_a,)).fetchone()==('Kas A',)
        stale=multi.post('/draf',data={'description':'Stale','debit_account':'100','credit_account':'500','amount':'125000','company':str(company_a),'csrf':multi_csrf},headers={'Origin':origin},follow_redirects=False)
        assert stale.status_code==409
        assert admin.execute("SELECT count(*) FROM lajur.draf WHERE keterangan='Stale'").fetchone()==(0,)
        assert multi.post('/logout',data={'csrf':multi_csrf},headers={'Origin':origin},follow_redirects=False).status_code==303
        admin.execute("DELETE FROM lajur.prinsipal WHERE role_name='lajur_ci_a_b'")
        admin.execute('DELETE FROM lajur.keanggotaan WHERE pengguna_id=%s AND perusahaan_id=%s',(actor_a,company_b))
        client=TestClient(app,base_url=origin)
        assert client.get('/health').status_code == 200
        csrf=sign_in(client,'a@fixture.invalid',company_a)
        assert client.get('/akun').status_code == 200
        assert client.get('/akun/baru').status_code == 200
        result=client.post('/akun/baru', data={'kode':'A910','nama':'Kas Web','kategori':'aset','normal':'debit','induk':'','company':str(company_a),'csrf':csrf},headers={'Origin':origin},follow_redirects=False)
        assert result.status_code == 303
        result=client.post('/akun/A910/ubah',data={'nama':'Kas Web Diubah','kategori':'aset','normal':'debit','induk':'','aktif':'1','company':str(company_a),'csrf':csrf},headers={'Origin':origin},follow_redirects=False)
        assert result.status_code == 303 and 'Kas Web Diubah' in client.get('/akun').text
        response=client.post('/draf',data={'description':'Draf web A','debit_account':'100',
                                           'credit_account':'500','amount':'125000','company':str(company_a),'csrf':csrf},
                             headers={'Origin':origin},follow_redirects=False)
        assert response.status_code == 303
        draft_url=response.headers['location']
        detail=client.get(draft_url)
        assert detail.status_code == 200 and 'Draf web A' in detail.text
        match=re.search(r'name="request_key" value="([0-9a-f-]+)"',detail.text)
        assert match is not None
        payload={'revision':'1','posting_date':'2026-11-24','request_key':match.group(1),'company':str(company_a),'csrf':csrf}
        posted=client.post(draft_url+'/posting',data=payload,headers={'Origin':origin},follow_redirects=False)
        assert posted.status_code == 303
        journal_url=posted.headers['location']
        assert client.get(journal_url).status_code == 200
        replay=client.post(draft_url+'/posting',data=payload,headers={'Origin':origin},follow_redirects=False)
        assert replay.status_code == 303 and replay.headers['location'] == journal_url
        assert client.get('/buku-besar').status_code == 200
        assert client.post('/logout',data={'csrf':csrf},headers={'Origin':origin},follow_redirects=False).status_code == 303
        again=TestClient(app,base_url=origin);sign_in(again,'a@fixture.invalid',company_a)
        assert again.get(journal_url).status_code == 200
        assert 'Sudah diposting' in again.get(draft_url).text
        other=TestClient(app,base_url=origin);other_csrf=sign_in(other,'b@fixture.invalid',company_b)
        assert 'Kas Web Diubah' not in other.get('/akun').text
        assert all(name in other.get('/akun').text for name in ('Kas Kecil','Bank'))
        assert other.get(journal_url).status_code == 404
        other_payload=dict(payload, csrf=other_csrf, company=str(company_b))
        assert other.post(draft_url+'/posting',data=other_payload,headers={'Origin':origin}).status_code == 409
        viewer=TestClient(app,base_url=origin)
        assert viewer.get('/login').status_code==200
        viewer_login=viewer.post('/login',data={'email':'v@fixture.invalid','password':'ci-user-password-only','csrf':viewer.cookies.get('lajur_login_csrf')},headers={'Origin':origin},follow_redirects=False)
        assert viewer_login.status_code==303 and viewer_login.headers['location']=='/perusahaan'
        viewer_csrf=viewer.cookies.get('lajur_csrf')
        assert viewer.post('/perusahaan',data={'company':str(company_a),'csrf':viewer_csrf},headers={'Origin':origin},follow_redirects=False).status_code==403
        assert viewer.get('/akun').status_code == 403
        assert viewer.get('/draf').status_code == 403
        viewer_payload=dict(payload, csrf=viewer_csrf)
        assert viewer.post(draft_url+'/posting',data=viewer_payload,headers={'Origin':origin}).status_code == 403
        assert again.post(draft_url+'/posting',data=dict(payload,csrf='bad'),headers={'Origin':origin}).status_code == 403
        with patch.dict(os.environ,{'LAJUR_POSTING_ENABLED':'0'}):
            assert client.post(draft_url+'/posting').status_code == 404
            assert client.get('/buku-besar').status_code == 404
            assert client.get('/akun').status_code == 404


def check_existing_database_scope():
    base = dict(LAJUR_DB_HOST='fixture.railway.internal', LAJUR_DB_NAME='postgres',
                LAJUR_DB_USER='lajur_ci_identity', LAJUR_DB_PASSWORD='fixture-only',
                LAJUR_DB_CA='/tmp/fixture-ca',
                RAILWAY_PROJECT_ID='5518c07b-e1c9-4876-ae5c-89ac304ca476',
                RAILWAY_ENVIRONMENT_ID='d88245f4-e0cc-4040-83ea-4ea6406ff50b',
                LAJUR_DB_SERVICE_ID='83038144-9a2f-47f7-9644-7346cea62ea6')
    assert database(base).nama == 'postgres'
    for field in ('RAILWAY_PROJECT_ID','RAILWAY_ENVIRONMENT_ID','LAJUR_DB_SERVICE_ID'):
        bad = dict(base); bad[field] = 'wrong'
        try: database(bad)
        except ValueError: pass
        else: raise AssertionError('wrong dedicated database scope accepted')
    bad = dict(base, LAJUR_DB_USER='postgres')
    try: database(bad)
    except ValueError: pass
    else: raise AssertionError('superuser name accepted')
    print('PASS existing dedicated database configuration scope', flush=True)


def main():
    check_existing_database_scope()
    for change in ({'host':'wrong.railway.internal'}, {'sslmode':'disable'}):
        config = dict(CONFIG); config.update(change)
        try:
            with psycopg.connect(**config): pass
        except psycopg.OperationalError: pass
        else: raise AssertionError('fixture accepted insecure database connection')
    with psycopg.connect(**CONFIG, autocommit=True) as admin:
        assert admin.pgconn.ssl_in_use
        identity = admin.execute("SELECT current_database(), current_user, current_setting('server_version_num')").fetchone()
        if identity != ('lajur_ci', 'postgres', '180007'):
            raise ValueError('fixture target mismatch')
        for role in ('lajur_ci_owner','lajur_ci_a','lajur_ci_b','lajur_ci_a_b','lajur_ci_viewer','lajur_ci_identity'):
            attrs = 'NOLOGIN' if role.endswith('owner') else "LOGIN PASSWORD 'ci-only-not-a-secret'"
            admin.execute('CREATE ROLE '+role+' '+attrs+' NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
        admin.execute('GRANT CREATE ON DATABASE lajur_ci TO lajur_ci_owner')
        admin.execute('SET ROLE lajur_ci_owner')
        first, second, third = [(ROOT/name).read_bytes() for name in ('0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql')]
        assert terapkan(admin, first, second) is True
        assert terapkan(admin, first, second) is False
        assert terapkan_jurnal(admin, first, second, third) is True
        assert terapkan_jurnal(admin, first, second, third) is False
        try: terapkan_jurnal(admin, first, second, third+b'\\n-- changed')
        except ValueError: pass
        else: raise AssertionError('modified migration unexpectedly accepted')
        company_a, company_b, actor_a, actor_b, viewer = [uuid4() for _ in range(5)]
        admin.execute('INSERT INTO lajur.perusahaan(id,nama) VALUES (%s,%s),(%s,%s)',
                      (company_a,'Contoh A',company_b,'Contoh B'))
        app_hash = buat_sandi('ci-user-password-only')
        admin.execute('INSERT INTO lajur.pengguna(id,email,sandi_hash) VALUES (%s,%s,%s),(%s,%s,%s),(%s,%s,%s)',
                      (actor_a,'a@fixture.invalid',app_hash,actor_b,'b@fixture.invalid',app_hash,viewer,'v@fixture.invalid',app_hash))
        admin.execute('INSERT INTO lajur.keanggotaan VALUES (%s,%s,%s,true),(%s,%s,%s,true),(%s,%s,%s,true)',
                      (actor_a,company_a,'admin',actor_b,company_b,'admin',viewer,company_a,'viewer'))
        for name, actor, company in (('lajur_ci_a',actor_a,company_a),('lajur_ci_b',actor_b,company_b),('lajur_ci_viewer',viewer,company_a)):
            admin.execute('INSERT INTO lajur.prinsipal SELECT rolname,oid,%s,%s FROM pg_catalog.pg_roles WHERE rolname=%s', (actor,company,name))
        admin.execute('GRANT USAGE ON SCHEMA lajur TO lajur_ci_a,lajur_ci_b,lajur_ci_a_b,lajur_ci_viewer,lajur_ci_identity')
        admin.execute('GRANT SELECT ON lajur.pengguna,lajur.perusahaan,lajur.keanggotaan,lajur.prinsipal TO lajur_ci_identity')
        admin.execute('GRANT SELECT,INSERT,UPDATE,DELETE ON lajur.sesi,lajur.percobaan_login TO lajur_ci_identity')
        admin.execute('GRANT EXECUTE ON FUNCTION lajur.konteks() TO lajur_ci_a,lajur_ci_b,lajur_ci_a_b,lajur_ci_viewer')
        admin.execute('GRANT EXECUTE ON FUNCTION lajur.buat_rekening(text,text,text,text,text), lajur.ubah_rekening(text,text,text,text,text,boolean), lajur.siapkan_akun_awal() TO lajur_ci_a,lajur_ci_b,lajur_ci_a_b,lajur_ci_viewer')
        admin.execute('GRANT EXECUTE ON FUNCTION lajur.posting_draf(uuid,integer,date,uuid) TO lajur_ci_a,lajur_ci_b,lajur_ci_viewer')
        admin.execute('GRANT SELECT ON lajur.draf,lajur.rekening,lajur.jurnal,lajur.baris_jurnal TO lajur_ci_a,lajur_ci_b,lajur_ci_a_b,lajur_ci_viewer')
        admin.execute('GRANT INSERT ON lajur.draf TO lajur_ci_a,lajur_ci_b')
        admin.execute('GRANT UPDATE(keterangan,baris,diarsipkan_pada) ON lajur.draf TO lajur_ci_a,lajur_ci_b')
        admin.execute('RESET ROLE')
        admin.execute('INSERT INTO lajur.rekening(perusahaan_id,kode,nama,kategori,saldo_normal) VALUES (%s,%s,%s,%s,%s),(%s,%s,%s,%s,%s)',
                      (company_a,'100','Kas A','aset','debit',company_a,'500','Beban A','beban','debit'))
        admin.execute('INSERT INTO lajur.periode(id,perusahaan_id,awal,akhir) VALUES (%s,%s,%s,%s),(%s,%s,%s,%s)',
                      (uuid4(),company_a,'2026-01-01','2026-12-31',uuid4(),company_b,'2026-01-01','2026-12-31'))
        print('STAGE fixture_accounts_ready', flush=True)

        creds = dict(CONFIG, user='lajur_ci_a', password='ci-only-not-a-secret')
        othercreds = dict(CONFIG, user='lajur_ci_b', password='ci-only-not-a-secret')
        viewercreds = dict(CONFIG, user='lajur_ci_viewer', password='ci-only-not-a-secret')
        with psycopg.connect(**creds, autocommit=True) as a, psycopg.connect(**othercreds, autocommit=True) as b, psycopg.connect(**viewercreds, autocommit=True) as v:
            assert b.execute('SELECT lajur.siapkan_akun_awal()').fetchone() == (25,)
            assert b.execute("SELECT kode,nama FROM lajur.rekening WHERE kode IN ('1110','1120','1130') ORDER BY kode").fetchall() == [('1110','Kas'),('1120','Kas Kecil'),('1130','Bank')]
            denied(b, 'SELECT lajur.siapkan_akun_awal()')
            a.execute("SELECT lajur.buat_rekening('A900','Kas Induk','aset','debit',NULL)")
            a.execute("SELECT lajur.buat_rekening('A901','Kas Anak','aset','debit','A900')")
            a.execute("SELECT lajur.ubah_rekening('A901','Kas Anak Diubah','aset','debit','A900',true)")
            assert a.execute("SELECT nama FROM lajur.rekening WHERE kode='A901'").fetchone() == ('Kas Anak Diubah',)
            assert b.execute("SELECT kode FROM lajur.rekening WHERE kode='A901'").fetchall() == []
            denied(b, "SELECT lajur.ubah_rekening('A901','Tidak sah','aset','debit',NULL,true)")
            denied(v, "SELECT lajur.buat_rekening('V1','Tidak sah','aset','debit',NULL)")
            denied(a, "SELECT lajur.ubah_rekening('A900','Kas','aset','debit','A901',true)")
            denied(a, "INSERT INTO lajur.rekening(perusahaan_id,kode,nama,kategori,saldo_normal) VALUES (%s,'X','X','aset','debit')", (company_a,))
            print('PASS tenant account defaults, edit, hierarchy and access controls', flush=True)
            draft, key = uuid4(), uuid4()
            lines = [{'akun':'100','debit':12500000,'kredit':0},
                     {'akun':'500','debit':0,'kredit':12500000}]
            a.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES (%s,%s,%s,%s,%s)',
                      (draft,company_a,actor_a,'Biaya pengiriman — contoh',Jsonb(lines)))
            assert a.execute('SELECT count(*) FROM lajur.jurnal').fetchone() == (0,)
            posted = a.execute('SELECT lajur.posting_draf(%s,%s,%s,%s)', (draft,1,'2026-11-24',key)).fetchone()
            assert posted == (draft,)
            assert a.execute('SELECT lajur.posting_draf(%s,%s,%s,%s)', (draft,1,'2026-11-24',key)).fetchone() == (draft,)
            assert a.execute('SELECT count(*) FROM lajur.jurnal').fetchone() == (1,)
            denied(a,'SELECT lajur.posting_draf(%s,%s,%s,%s)',(draft,1,'2026-11-25',key))
            denied(a,'UPDATE lajur.jurnal SET keterangan=%s WHERE id=%s',('ditolak',draft))
            denied(admin,'DELETE FROM lajur.baris_jurnal WHERE jurnal_id=%s',(draft,))
            assert a.execute('SELECT sum(debit),sum(kredit) FROM lajur.baris_jurnal').fetchone() == (12500000,12500000)
            assert a.execute('SELECT akun,sum(debit),sum(kredit) FROM lajur.baris_jurnal GROUP BY akun ORDER BY akun').fetchall() == [('100',12500000,0),('500',0,12500000)]
            assert b.execute('SELECT count(*) FROM lajur.jurnal').fetchone() == (0,)
            assert b.execute('SELECT count(*) FROM lajur.baris_jurnal').fetchone() == (0,)
            denied(b,'SELECT lajur.posting_draf(%s,%s,%s,%s)',(draft,1,'2026-11-24',uuid4()))
            denied(v,'SELECT lajur.posting_draf(%s,%s,%s,%s)',(draft,1,'2026-11-24',uuid4()))
            denied(a,'UPDATE lajur.draf SET keterangan=%s WHERE id=%s',('diubah',draft))
            denied(a,'INSERT INTO lajur.audit_posting(jurnal_id,perusahaan_id,pengguna_id) VALUES(%s,%s,%s)',(draft,company_a,actor_a))
            bad, badkey = uuid4(), uuid4()
            a.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(%s,%s,%s,%s,%s)',
                      (bad,company_a,actor_a,'Tidak seimbang',Jsonb([{'akun':'100','debit':500,'kredit':0},{'akun':'500','debit':0,'kredit':400}])))
            denied(a,'SELECT lajur.posting_draf(%s,%s,%s,%s)',(bad,1,'2026-11-24',badkey))
            denied(a,'SELECT lajur.posting_draf(%s,%s,%s,%s)',(bad,1,'2026-11-24',key))
            assert a.execute('SELECT count(*) FROM lajur.jurnal').fetchone() == (1,)
            closed = uuid4()
            a.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(%s,%s,%s,%s,%s)',
                      (closed,company_a,actor_a,'Periode tertutup',Jsonb(lines)))
            admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s', (company_a,))
            denied(a,'SELECT lajur.posting_draf(%s,%s,%s,%s)',(closed,1,'2026-11-24',uuid4()))
            admin.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s', (company_a,))
            assert a.execute('SELECT count(*) FROM lajur.jurnal WHERE draf_id=%s',(closed,)).fetchone() == (0,)
            admin.execute('SET ROLE lajur_ci_owner')
            admin.execute("CREATE FUNCTION lajur.fixture_audit_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic failure'; END $$")
            admin.execute('CREATE TRIGGER fixture_audit_fail BEFORE INSERT ON lajur.audit_posting FOR EACH ROW EXECUTE FUNCTION lajur.fixture_audit_fail()')
            admin.execute('RESET ROLE')
            rollback_draft = uuid4()
            a.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(%s,%s,%s,%s,%s)',
                      (rollback_draft,company_a,actor_a,'Uji batal',Jsonb(lines)))
            denied(a,'SELECT lajur.posting_draf(%s,%s,%s,%s)',(rollback_draft,1,'2026-11-24',uuid4()))
            assert a.execute('SELECT count(*) FROM lajur.jurnal WHERE draf_id=%s',(rollback_draft,)).fetchone() == (0,)
            assert admin.execute('SELECT count(*) FROM lajur.audit_posting').fetchone() == (1,)
        admin.execute('SET ROLE lajur_ci_owner')
        admin.execute('DROP TRIGGER fixture_audit_fail ON lajur.audit_posting')
        admin.execute('DROP FUNCTION lajur.fixture_audit_fail()')
        admin.execute('RESET ROLE')
        admin.execute("INSERT INTO lajur.rekening(perusahaan_id,kode,nama,kategori,saldo_normal) VALUES (%s,'100','Kas B','aset','debit')",(company_b,))
        http_staff_flow(admin, actor_a, company_a, company_b)
    print('PASS scoped posting, balanced ledger, replay, isolation and audit rollback', flush=True)
    print('PASS staff HTTP login, draft, posting, replay and tenant isolation over PostgreSQL TLS', flush=True)


if __name__ == '__main__':
    main()
