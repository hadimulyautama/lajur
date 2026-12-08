"""Owned networkless Docker fixture; exact59, not hosted or full CI.
Run only inside lajur-kas-bank-d7-cc2172f with /candidate mounted read-only.
"""
from pathlib import Path
from uuid import uuid4
import hashlib,json,os,secrets,subprocess,sys
import psycopg
from psycopg import sql
ROOT=Path('/candidate/rebuild');OUT=Path('/tmp/kasbank59');BIN=Path('/usr/lib/postgresql/18/bin');DATA=Path('/var/lib/postgresql/18/docker')
sys.path.insert(0,str(ROOT))
CONFIG=dict(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=True)
def run(args):subprocess.run(args,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
def connect(user='postgres'):return psycopg.connect(**dict(CONFIG,user=user))
def bootstrap():
    if os.getuid()!=0 or any(k.startswith('RAILWAY_')for k in os.environ)or not ROOT.is_dir():raise RuntimeError('Owned isolated fixture only')
    OUT.mkdir(mode=0o700,exist_ok=True)
    if (OUT/'baseline.json').exists():raise RuntimeError('Baseline already installed; inspect before continuing')
    run(['chown','postgres:postgres','/var/lib/postgresql'])
    if not (DATA/'PG_VERSION').exists():run(['gosu','postgres',str(BIN/'initdb'),'-D',str(DATA),'--auth-local=trust','--locale=en_US.utf8','--encoding=UTF8'])
    run(['gosu','postgres',str(BIN/'pg_ctl'),'-D',str(DATA),'-l',str(DATA/'fixture.log'),'-o',"-c listen_addresses='' -c shared_buffers=16MB -c max_connections=16 -c port="+str(CONFIG.get('port',5432)),'start'])
    from app.pasang_pilot import install
    sys.path.insert(0,str(ROOT/"tools"))
    from migrasi_penjualan_utuh import APPROVED_ENTRY_ACL
    paths=sorted((ROOT/'migrations').glob('*.sql'));passwords=[secrets.token_urlsafe(24)for _ in range(5)]
    with connect()as admin:
        if admin.execute("SELECT current_setting('server_version_num')").fetchone()!=('180007',):raise RuntimeError('Require exact18.7')
        if admin.execute("SELECT datcollate,datctype FROM pg_database WHERE datname=current_database()").fetchone()!=('en_US.utf8','en_US.utf8'):raise RuntimeError('Require exact golden #70 locale en_US.utf8')
        install(admin,passwords,*[p.read_bytes()for p in paths[:3]],local_socket=True)
        admin.execute('CREATE ROLE lajur_automation_executor NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
        with admin.transaction():
            admin.execute('SET LOCAL ROLE lajur_pilot_owner')
            admin.execute('CREATE TABLE lajur.migrasi_modul(versi text PRIMARY KEY,sha256 text NOT NULL)')
            for path in paths[3:]:
                if int(path.name[:4])>59:break
                admin.execute(path.read_text());admin.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(path.stem,hashlib.sha256(path.read_bytes()).hexdigest()))
                # Official Sales56 renderer adds these reviewed entry ACLs after raw SQL.
                if int(path.name[:4])==56:
                    for statement in APPROVED_ENTRY_ACL:admin.execute(statement)
        from app import biaya_berulang59_startup as contract
        checked=0
        for q,p,expected in contract.catalogue_checks():
            actual=admin.execute(q,p).fetchone()
            if actual!=(expected,):raise RuntimeError('Baseline59 catalogue check '+str(checked)+' differs')
            checked+=1
        summary=dict(database_locale=admin.execute("SELECT datcollate,datctype FROM pg_database WHERE datname=current_database()").fetchone(),status='PASS_EXACT_SCHEMA59',postgres=admin.execute('SELECT version()').fetchone()[0],registry_count=admin.execute('SELECT count(*) FROM lajur.migrasi_modul').fetchone()[0],tables=admin.execute("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relkind='r'").fetchone()[0],catalogue_checks=checked,source59_sha=contract.MIGRATION_SHA,network='none',tcp_listener=False)
        (OUT/'baseline.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary))
if __name__=='__main__':bootstrap()
