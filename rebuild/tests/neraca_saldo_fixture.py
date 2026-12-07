"""Opt-in scoped PostgreSQL/HTTP regression using a new private socket and no real data."""
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import UUID
import os
import subprocess

from fastapi import FastAPI
from fastapi.testclient import TestClient
import psycopg
from app import db, neraca_saldo as report, neraca_saldo_web as ui, web

PG = Path("/Applications/Postgres.app/Contents/Versions/18/bin")
HERE = Path(__file__).resolve().parent
DBROLES = ("lajur_pilot_identity","lajur_pilot_a","lajur_pilot_b","ns69_unbound","ns69_viewer")
IDENTITY,A,B,UNBOUND,VIEWER = DBROLES
OWNER = "ns69_fixture_owner"
TA,TB,UA,UB,UV = map(lambda n:UUID(int=n),range(101,106))
TOKENS = {k:k*43 for k in "abvn"}
QUERY = "awal=2026-01-01&akhir=2026-01-31"

def tool(name,*args):
    subprocess.run([str(PG/name),*map(str,args)],check=True,capture_output=True,timeout=25,
                   env={"PATH":"/usr/bin:/bin","HOME":os.environ["HOME"],"LC_ALL":"C"})

@contextmanager
def cluster():
    with TemporaryDirectory(prefix="ns-pg-",dir="/private/tmp") as tmp:
        root=Path(tmp)
        data,sock=root/"d",root/"s"
        sock.mkdir(mode=0o700)
        port=55436  # Private socket directory; no TCP listener.
        tool("initdb","-D",data,"-A","trust","-U",OWNER,"--locale=C","--encoding=UTF8")
        options=f"-k {sock} -p {port} -c listen_addresses='' -c max_connections=14 -c shared_buffers=24MB -c max_parallel_workers=0"
        try:
            tool("pg_ctl","-D",data,"-o",options,"-l",root/"pg.log","-w","start")
            def connect(role,**kw):
                assert role in (OWNER,*DBROLES)
                return psycopg.connect(host=str(sock),port=port,dbname="postgres",user=role,sslmode="disable",connect_timeout=3,**kw)
            yield connect
        finally:
            if (data/"postmaster.pid").exists():
                tool("pg_ctl","-D",data,"-w","-m","fast","stop")

def seed(connect):
    with connect(OWNER,autocommit=True) as c:
        assert c.execute("SELECT current_user,inet_server_addr(),current_setting('server_version_num')").fetchone()==(OWNER,None,"180007")
        for role in DBROLES:
            c.execute(f"CREATE ROLE {role} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS")
        c.execute("CREATE ROLE lajur_automation_executor NOLOGIN")
        for ddl in sorted((HERE/"neraca_saldo-fixture-ddl").glob("*.sql")):
            c.execute(ddl.read_text())
        c.execute("REVOKE CONNECT ON DATABASE postgres FROM PUBLIC")
        c.execute("GRANT CONNECT ON DATABASE postgres TO "+",".join(DBROLES))
        c.execute("GRANT USAGE ON SCHEMA lajur TO "+",".join(DBROLES))
        c.execute("GRANT SELECT ON lajur.sesi,lajur.pengguna,lajur.perusahaan,lajur.keanggotaan,lajur.prinsipal TO lajur_pilot_identity")
        c.execute("GRANT SELECT ON lajur.rekening,lajur.jurnal,lajur.baris_jurnal TO lajur_pilot_a,lajur_pilot_b,ns69_unbound")
        c.execute("GRANT EXECUTE ON FUNCTION lajur.konteks() TO lajur_pilot_a,lajur_pilot_b,ns69_unbound")
        c.execute("INSERT INTO lajur.perusahaan(id,nama) VALUES (%s,'Perusahaan A'),(%s,'Perusahaan B')",(TA,TB))
        for k,actor,tenant,kind,role in [("a",UA,TA,"admin",A),("b",UB,TB,"admin",B),("v",UV,TA,"viewer",VIEWER)]:
            c.execute("INSERT INTO lajur.pengguna(id,email,sandi_hash) VALUES (%s,%s,'fixture')",(actor,k+"@example.test"))
            c.execute("INSERT INTO lajur.keanggotaan VALUES (%s,%s,%s,true)",(actor,tenant,kind))
            c.execute("INSERT INTO lajur.prinsipal SELECT rolname,oid,%s,%s FROM pg_roles WHERE rolname=%s",(actor,tenant,role))
            c.execute("INSERT INTO lajur.sesi VALUES (%s,%s,%s,'test',now()+interval '1 hour')",(web._hash(TOKENS[k]),actor,tenant))
        c.execute("INSERT INTO lajur.sesi VALUES (%s,%s,NULL,'test',now()+interval '1 hour')",(web._hash(TOKENS["n"]),UA))
        for tenant,label in ((TA," A"),(TB," B")):
            for code,name,kind,normal,active in [("110","Kas","aset","debit",True),("120","Piutang","aset","debit",True),("310","Ekuitas","ekuitas","kredit",True),("410","Pendapatan","pendapatan","kredit",True),("510","Beban","beban","debit",False),("599","Akun tanpa saldo","beban","debit",True)]:
                c.execute("INSERT INTO lajur.rekening(perusahaan_id,kode,nama,kategori,saldo_normal,aktif) VALUES (%s,%s,%s,%s,%s,%s)",(tenant,code,name+label,kind,normal,active))
        # Owner constructs fabricated canonical facts. No runtime writes are
        # granted; only the draft hooks are disabled during fixture seeding.
        c.execute("ALTER TABLE lajur.draf DISABLE TRIGGER USER")
        for n,tenant,actor,d,legs in [
            (11,TA,UA,"2025-12-31",[("110",1000,0),("120",200,0),("310",0,1200)]),
            (12,TA,UA,"2026-01-01",[("120",300,0),("410",0,300)]),
            (13,TA,UA,"2026-01-02",[("110",100,0),("120",0,100)]),
            (14,TA,UA,"2026-01-03",[("410",300,0),("120",0,300)]),
            (15,TA,UA,"2026-01-03",[("120",240,0),("410",0,240)]),
            (16,TA,UA,"2026-01-30",[("510",60,0),("110",0,60)]),
            (17,TA,UA,"2026-01-31",[("410",240,0),("510",0,60),("310",0,180)]),
            (18,TA,UA,"2026-02-01",[("510",99,0),("110",0,99)]),
            (21,TB,UB,"2025-12-31",[("110",777,0),("310",0,777)]),
            (22,TB,UB,"2026-01-31",[("120",33,0),("410",0,33)])]:
            key=UUID(int=n)
            c.execute("INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES (%s,%s,%s,'synthetic','[]')",(key,tenant,actor))
            c.execute("INSERT INTO lajur.jurnal(id,perusahaan_id,draf_id,revisi_draf,permintaan_id,tanggal,keterangan,diposting_oleh) VALUES (%s,%s,%s,1,%s,%s,'synthetic',%s)",(key,tenant,key,key,date.fromisoformat(d),actor))
            for i,(code,debit,credit) in enumerate(legs,1):
                c.execute("INSERT INTO lajur.baris_jurnal VALUES (%s,%s,%s,%s,%s,%s)",(key,tenant,i,code,debit,credit))
            c.execute("INSERT INTO lajur.audit_posting(jurnal_id,perusahaan_id,pengguna_id) VALUES (%s,%s,%s)",(key,tenant,actor))
        c.execute("INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES (%s,%s,%s,'unposted',%s::jsonb)",(UUID(int=88),TA,UA,'[{"akun":"110","debit":88888,"kredit":0}]'))
        c.execute("ALTER TABLE lajur.draf ENABLE TRIGGER USER")
        c.execute("ANALYZE")

def fetch(client,k=None,query=QUERY):
    headers={"Cookie":"lajur_session="+TOKENS[k]} if k else {}
    return client.get(ui.BASE+"?"+query,headers=headers)

def census(c):
    return c.execute("SELECT count(*),(SELECT count(*) FROM lajur.baris_jurnal),(SELECT count(*) FROM lajur.audit_posting) FROM lajur.jurnal").fetchone()
