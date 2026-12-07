"""Disposable real PostgreSQL + canonical session/tenant/ledger fixture. Synthetic only."""
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import UUID,uuid4
import hashlib,json,os,subprocess,sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'rebuild'))
import psycopg
from psycopg.types.json import Jsonb
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import db,web,aset_register_web as ui

PG=Path('/Applications/Postgres.app/Contents/Versions/18/bin')
CONTROL='asset_fixture_control';OWNER='asset_fixture_owner'
IDENTITY='lajur_pilot_identity';A='lajur_pilot_a';B='lajur_pilot_b';VIEWER='asset_viewer';UNBOUND='asset_unbound'
ROLES=(IDENTITY,A,B,VIEWER,UNBOUND)
TA,TB,UA,UB,UV=map(lambda n:UUID(int=n),range(501,506))
TOKENS={k:k*43 for k in 'abvn'};CSRF='s'*43


def tool(name,*args):
    return subprocess.run([str(PG/name),*map(str,args)],check=True,capture_output=True,timeout=30,
                          env={'PATH':'/usr/bin:/bin','HOME':os.environ['HOME'],'LC_ALL':'C'})


@contextmanager
def cluster():
    with TemporaryDirectory(prefix='ar-pg-',dir='/private/tmp') as tmp:
        root=Path(tmp);data=root/'d';sock=root/'s';sock.mkdir(mode=0o700)
        tool('initdb','-D',data,'-A','trust','-U',CONTROL,'--locale=C','--encoding=UTF8')
        try:
            tool('pg_ctl','-D',data,'-o',f"-k {sock} -p 55319 -c listen_addresses='' -c max_connections=20 -c shared_buffers=24MB -c max_parallel_workers=0",'-l',root/'pg.log','-w','start')
            def connect(role=CONTROL,**kw):
                assert role in (CONTROL,OWNER,*ROLES)
                c=psycopg.connect(host=str(sock),port=55319,dbname='postgres',user=role,sslmode='disable',connect_timeout=3,**kw)
                assert c.execute('SELECT inet_server_addr()').fetchone()==(None,)
                if not c.autocommit:c.rollback()
                return c
            yield connect
        finally:
            if(data/'postmaster.pid').exists():tool('pg_ctl','-D',data,'-w','-m','fast','stop')


def seed(connect):
    with connect(autocommit=True) as c:
        version=c.execute('SHOW server_version').fetchone()[0]
        for role in ROLES:c.execute(f'CREATE ROLE {role} LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE')
        c.execute(f'CREATE ROLE {OWNER} NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE')
        c.execute(f'GRANT CREATE ON DATABASE postgres TO {OWNER}')
        c.execute(f'SET ROLE {OWNER}')
        for file in ('0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql'):
            c.execute((ROOT/'rebuild/migrations'/file).read_text())
        c.execute((Path(__file__).parent/'candidate/aset_request.sql').read_text())
        c.execute((Path(__file__).parent/'candidate/aset_register.sql').read_text())
        c.execute('RESET ROLE')
        # Fixture-only human-kind column; actual #70 already has jenis_subjek via41.
        c.execute("ALTER TABLE lajur.pengguna ADD COLUMN jenis_subjek text NOT NULL DEFAULT 'manusia'")
        c.execute('GRANT USAGE ON SCHEMA lajur TO '+','.join(ROLES))
        c.execute('GRANT SELECT ON lajur.sesi,lajur.pengguna,lajur.perusahaan,lajur.keanggotaan,lajur.prinsipal TO '+IDENTITY)
        for role in (A,B,VIEWER,UNBOUND):
            c.execute(f'GRANT EXECUTE ON FUNCTION lajur.konteks() TO {role}')
            c.execute(f'GRANT SELECT ON lajur.aset_register,lajur.audit_aset_register TO {role}')
            c.execute(f'GRANT SELECT ON lajur.request_aset_kandidat TO {role}')
            c.execute(f'GRANT EXECUTE ON FUNCTION lajur.simpan_aset_register(uuid,integer,uuid,text,jsonb) TO {role}')
        c.execute("INSERT INTO lajur.perusahaan(id,nama)VALUES(%s,'Perusahaan Contoh A'),(%s,'Perusahaan Contoh B')",(TA,TB))
        for key,actor,tenant,kind,role in [('a',UA,TA,'admin',A),('b',UB,TB,'admin',B),('v',UV,TA,'viewer',VIEWER)]:
            c.execute("INSERT INTO lajur.pengguna(id,email,sandi_hash)VALUES(%s,%s,'fixture')",(actor,key+'@example.test'))
            c.execute('INSERT INTO lajur.keanggotaan VALUES(%s,%s,%s,true)',(actor,tenant,kind))
            c.execute('INSERT INTO lajur.prinsipal SELECT rolname,oid,%s,%s FROM pg_roles WHERE rolname=%s',(actor,tenant,role))
            c.execute("INSERT INTO lajur.sesi VALUES(%s,%s,%s,%s,now()+interval '1 hour')",(web._hash(TOKENS[key]),actor,tenant,web._hash(CSRF)))
        c.execute("INSERT INTO lajur.sesi VALUES(%s,%s,NULL,%s,now()+interval '1 hour')",(web._hash(TOKENS['n']),UA,web._hash(CSRF)))
        # Two historical canonical synthetic journals, never edited by asset candidate.
        for tenant,actor,n in ((TA,UA,801),(TB,UB,802)):
            for code,name,kind,normal in [('110','Kas','aset','debit'),('310','Ekuitas','ekuitas','kredit')]:
                c.execute('INSERT INTO lajur.rekening(perusahaan_id,kode,nama,kategori,saldo_normal)VALUES(%s,%s,%s,%s,%s)',(tenant,code,name,kind,normal))
            c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(uuid4(),tenant,date(2026,1,1),date(2026,12,31)))
        # Use canonical posting only while seeding, then revoke all write privileges.
        for role in (A,B):
            c.execute(f'GRANT SELECT,INSERT ON lajur.draf TO {role}')
            c.execute(f'GRANT SELECT ON lajur.rekening,lajur.periode,lajur.jurnal,lajur.baris_jurnal,lajur.audit_posting TO {role}')
            c.execute(f'GRANT EXECUTE ON FUNCTION lajur.posting_draf(uuid,integer,date,uuid) TO {role}')
    for tenant,actor,role,n in ((TA,UA,A,801),(TB,UB,B,802)):
        with connect(role) as c:
            ident=UUID(int=n)
            lines=[dict(akun='110',debit=n,kredit=0),dict(akun='310',debit=0,kredit=n)]
            c.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,%s,%s)',(ident,tenant,actor,'Synthetic historical ledger',Jsonb(lines)))
            c.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(ident,date(2026,1,1),uuid4()))
    with connect(autocommit=True) as c:
        for role in (A,B):
            c.execute(f'REVOKE INSERT ON lajur.draf FROM {role}')
            c.execute(f'REVOKE EXECUTE ON FUNCTION lajur.posting_draf(uuid,integer,date,uuid) FROM {role}')
        assert c.execute('SELECT rolcanlogin,rolsuper,rolbypassrls FROM pg_roles WHERE rolname=%s',(OWNER,)).fetchone()==(False,False,False)
    return version


def ledger_fingerprint(connect):
    with connect() as c:
        values={t:c.execute('SELECT to_jsonb(x) FROM lajur.'+t+' x ORDER BY to_jsonb(x)::text').fetchall()
                for t in ('draf','jurnal','baris_jurnal','audit_posting','rekening','periode')}
    return hashlib.sha256(json.dumps(values,sort_keys=True,default=str).encode()).hexdigest()


@contextmanager
def environment(connect):
    def company(role):
        if role not in ROLES:raise AssertionError('fixture role outside allowlist')
        return connect(role)
    with patch.object(db,'identitas',side_effect=lambda:connect(IDENTITY)),patch.object(db,'perusahaan',side_effect=company),patch.dict(os.environ,{'LAJUR_ASET_REGISTER_ENABLED':'1','LAJUR_ASET_REGISTER_WRITE_ENABLED':'1','LAJUR_PUBLIC_HOST':'asset-fixture.up.railway.app','LAJUR_CSRF_SECRET':'synthetic-only-fixture-secret-32chars'}):
        yield


def app():
    result=FastAPI();result.include_router(ui.router)
    return result


def headers(key='a'):
    return {'Cookie':'lajur_session='+TOKENS[key]+'; lajur_csrf='+CSRF,'Origin':'https://asset-fixture.up.railway.app'}


def form(action='tambah',*,company=TA,rev=0,key=None,**change):
    v=dict(csrf=CSRF,company=str(company),permintaan=str(key or uuid4()),revisi=str(rev))
    if action in ('tambah','ubah_info'):v.update(nomor='AST-SYNTHETIC',nama='Mesin Sintetis',kategori='Mesin',catatan='Data sintetis',mode='dengan')
    else:v['tanggal']='10-02-2026'
    v.update(change);return v
