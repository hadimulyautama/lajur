"""Worker100: Actions-only metadata preflight profiler; no hosted credentials/data."""
from __future__ import annotations
import asyncio, hashlib, importlib, json, os, re, secrets, shutil, subprocess, sys, tempfile, time
from pathlib import Path

BASE = "4a68bf6886c7cce4097dd91e615b50ed23d32c46"
IMAGE = "postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86"
HOST = "worker100.railway.internal"
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

def digest(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()

def command(args, timeout=60):
    p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError("fixture_command_failed")
    return p.stdout

def scope():
    assert os.environ.get("GITHUB_ACTIONS") == "true"
    assert os.environ.get("GITHUB_REPOSITORY") == "hadimulyautama/lajur"
    assert os.environ.get("GITHUB_EVENT_NAME") == "pull_request"
    public = Path(os.environ["PROFILE_OUT"]).resolve()
    assert public.parent == Path(os.environ["RUNNER_TEMP"]).resolve() and public.name == "worker100-public"
    assert not public.exists()
    assert os.environ.get("WORKER_PROFILE_SCOPE") == "SYNTHETIC_METADATA_ONLY"
    assert not any(k.startswith(("LAJUR_", "RAILWAY_")) for k in os.environ)
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    pr = event["pull_request"]
    assert pr["base"]["sha"] == BASE
    assert pr["head"]["repo"]["full_name"] == "hadimulyautama/lajur"
    cid = os.environ["PG_CONTAINER"]
    assert re.fullmatch("[0-9a-f]{64}", cid)
    info = json.loads(command(["docker", "inspect", cid]))[0]
    assert info["Config"]["Image"] == IMAGE
    assert info["HostConfig"]["NanoCpus"] == 500000000
    assert info["HostConfig"]["Memory"] == 500000000
    return cid

def fixture_tls(cid, private):
    ca = private / "ca.pem"
    key = private / "server.key"
    command(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
             "-subj", "/CN=" + HOST, "-addext", "basicConstraints=critical,CA:TRUE",
             "-addext", "extendedKeyUsage=serverAuth", "-addext", "subjectAltName=DNS:" + HOST,
             "-keyout", str(key), "-out", str(ca)])
    command(["docker", "cp", str(ca), cid + ":/tmp/worker100.crt"])
    command(["docker", "cp", str(key), cid + ":/tmp/worker100.key"])
    command(["docker", "exec", "--user", "0", cid, "sh", "-ec",
             "chown postgres:postgres /tmp/worker100.key /tmp/worker100.crt; chmod 600 /tmp/worker100.key"])
    import psycopg
    with psycopg.connect(host="127.0.0.1", port=5432, user="postgres", dbname="postgres",
                         password=os.environ["FIXTURE_ADMIN_PASSWORD"], autocommit=True) as c:
        c.execute("ALTER SYSTEM SET ssl_cert_file = '/tmp/worker100.crt'")
        c.execute("ALTER SYSTEM SET ssl_key_file = '/tmp/worker100.key'")
        c.execute("ALTER SYSTEM SET ssl = on")
        c.execute("SELECT pg_reload_conf()")
    for attempt in range(12):
        try:
            with psycopg.connect(**parameters(ca, "postgres", os.environ["FIXTURE_ADMIN_PASSWORD"])) as probe:
                assert probe.pgconn.ssl_in_use
            break
        except psycopg.OperationalError:
            if attempt == 11:
                raise
            time.sleep(.25)
    return ca

def parameters(ca, role, password):
    return dict(host=HOST, hostaddr="127.0.0.1", port=5432, user=role, password=password,
                dbname="postgres", sslmode="verify-full", sslrootcert=str(ca), connect_timeout=3)

def install(ca):
    import psycopg
    from app.pasang_pilot import install as pilot
    from migrasi_penjualan_utuh import APPROVED_ENTRY_ACL
    from purchasing69_source import predecessor
    passwords = [secrets.token_urlsafe(28) for _ in range(5)]
    migrations = ROOT / "migrations"
    cfg = parameters(ca, "postgres", os.environ["FIXTURE_ADMIN_PASSWORD"])
    with psycopg.connect(**cfg, autocommit=True) as c:
        assert c.pgconn.ssl_in_use
        assert c.execute("SHOW server_version_num").fetchone() == ("180007",)
        pilot(c, passwords, *[(migrations / n).read_bytes() for n in
              ["0001_draf.sql", "0002_sesi_rekening.sql", "0003_jurnal.sql"]])
        c.execute("CREATE ROLE lajur_automation_executor NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS")
        with c.transaction():
            c.execute("SET LOCAL ROLE lajur_pilot_owner")
            c.execute("CREATE TABLE lajur.migrasi_modul(versi text PRIMARY KEY,sha256 text NOT NULL)")
        paths, rows = predecessor()
        for path, (version, sha) in zip(paths, rows, strict=True):
            assert digest(path.read_bytes()) == sha
            with c.transaction():
                c.execute("SET LOCAL ROLE lajur_pilot_owner")
                c.execute(path.read_text())
                c.execute("INSERT INTO lajur.migrasi_modul VALUES(%s,%s)", (version, sha))
                if version.startswith("0056_"):
                    for sql in APPROVED_ENTRY_ACL:
                        c.execute(sql)
        for name in ["purchasing69_source", "purchasing70_source", "purchasing71_source",
                     "physical72_source", "payment_correction73_source", "financial74_source"]:
            mod = importlib.import_module(name)
            raw, marker, _, before = mod.assembled(purpose="fixture") if name == "financial74_source" else mod.assembled()
            assert c.execute("SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi").fetchall() == [tuple(x) for x in before]
            with c.transaction():
                c.execute("SET LOCAL ROLE lajur_pilot_owner")
                c.execute(raw)
                c.execute("INSERT INTO lajur.migrasi_modul VALUES(%s,%s)", marker)
        count = c.execute("SELECT count(*) FROM lajur.jurnal").fetchone()[0]
        assert count == 0
        jit = c.execute("SHOW jit").fetchone()[0]
        available = c.execute("SELECT pg_jit_available()").fetchone()[0]
    return passwords[0], {"version_num":180007, "jit":jit, "jit_provider_available":available,
                          "journal_count":count, "tls_verify_full":True, "pg_cpu":0.5, "pg_memory_bytes":500000000}

class Cursor:
    def __init__(self, raw, row):
        self.raw, self.row = raw, row
    async def fetchall(self):
        return await self.raw.fetchall()
    async def fetchone(self):
        start = time.perf_counter()
        try:
            return await self.raw.fetchone()
        finally:
            self.row["fetch_ms"] = round((time.perf_counter() - start) * 1000, 3)

class Connection:
    def __init__(self, raw, rows):
        self.raw, self.rows = raw, rows
    def __getattr__(self, name):
        return getattr(self.raw, name)
    async def execute(self, query, params=None):
        row = {"sql_sha256":digest(query), "bytes":len(query), "execute_ms":None}
        self.rows.append(row)
        start = time.perf_counter()
        try:
            cursor = await self.raw.execute(query, params)
        finally:
            row["execute_ms"] = round((time.perf_counter() - start) * 1000, 3)
        return Cursor(cursor, row)

async def one(ca, password, module, mode):
    import psycopg
    rows = []
    start = time.perf_counter()
    cfg = parameters(ca, "lajur_pilot_identity", password)
    cfg["options"] = "-c statement_timeout=4000 -c lock_timeout=1000 -c idle_in_transaction_session_timeout=5000"
    result = {"worker":module, "mode":mode, "queries":rows}
    c = None
    try:
        c = await psycopg.AsyncConnection.connect(**cfg)
        result["connect_ms"] = round((time.perf_counter() - start) * 1000, 3)
        assert c.pgconn.ssl_in_use
        await c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        if mode == "local_jit_off":
            await c.execute("SET LOCAL jit=off")
        gate = importlib.import_module("app." + module).spec().ready
        started = time.perf_counter()
        ready = await asyncio.wait_for(gate(Connection(c, rows)), timeout=20)
        result["ready_ms"] = round((time.perf_counter() - started) * 1000, 3)
        result["status"] = "READY" if ready else "CONTRACT_MISMATCH"
    except TimeoutError:
        result["status"] = "TIMEOUT_20_SECONDS"
    except psycopg.Error as e:
        result["status"] = "DATABASE_ERROR"
        result["sqlstate"] = e.sqlstate
    finally:
        if c is not None:
            await c.close()
        result["total_ms"] = round((time.perf_counter() - start) * 1000, 3)
        result["query_count"] = len(rows)
    return result

async def shared_cohort(ca, password, *, full_tick=False):
    import psycopg
    from app import jadwal_runner as engine
    rows = [];opened=[]
    modules = ["biaya_berulang58_runner", "biaya_dimuka_runner", "aset_susut62_runner", "jurnal_berulang_runner"]
    async def connect(role=None):
        if role is not None:
            raise ValueError("Fixture has no provisioned System transport; never use a staff fallback")
        cfg=parameters(ca,"lajur_pilot_identity",password)
        cfg["options"]="-c statement_timeout=4000 -c lock_timeout=1000 -c idle_in_transaction_session_timeout=5000"
        started=time.perf_counter();c=await psycopg.AsyncConnection.connect(**cfg)
        assert c.pgconn.ssl_in_use
        opened.append(round((time.perf_counter()-started)*1000,3))
        return Connection(c,rows)
    async def check(module):
        started=time.perf_counter();spec=importlib.import_module("app."+module).spec()
        if full_tick:
            value=await engine.tick(engine.State(),asyncio.Event(),spec,connect=connect)
            return {"worker":module,"tick":value,"status":"READY" if not(value["timed_out"] or value["errors"] or value["failed"] or value.get("not_ready") or value.get("health_errors")) else "TICK_FAILED","total_ms":round((time.perf_counter()-started)*1000,3)}
        value=await asyncio.wait_for(engine.metadata_ready(spec.ready,connect),20)
        return {"worker":module,"status":"READY" if value else "CONTRACT_MISMATCH","total_ms":round((time.perf_counter()-started)*1000,3)}
    workers=await asyncio.gather(*(check(module) for module in modules))
    return {"mode":"full_tick" if full_tick else "shared_snapshot","workers":workers,"physical_queries":rows,"physical_query_count":len(rows),"connection_ms":opened,"connection_count":len(opened)}

async def cohorts(ca, password):
    modules = ["biaya_berulang58_runner", "biaya_dimuka_runner", "aset_susut62_runner", "jurnal_berulang_runner"]
    out=[]
    for index,mode in enumerate(["default","shared_snapshot","shared_snapshot","default"]):
        if mode=="default":
            values=await asyncio.gather(*(one(ca,password,module,mode) for module in modules))
            block={"mode":mode,"workers":values,"physical_query_count":sum(v["query_count"] for v in values)}
        else:
            block=await shared_cohort(ca,password)
            assert block["connection_count"]==1
            assert all(v["status"]=="READY" for v in block["workers"])
        block["block"]=index+1;out.append(block)
    return out

async def negative_catalogue(ca,password):
    import psycopg
    from psycopg import sql
    from app import financial_startup74 as schema
    with psycopg.connect(**parameters(ca,"postgres",os.environ["FIXTURE_ADMIN_PASSWORD"]),autocommit=True) as c:
        table=c.execute("SELECT c.relname FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur' AND c.relkind='r' AND c.relname=ANY(%s) ORDER BY c.relname LIMIT 1",(sorted(schema.TABLES),)).fetchone()[0]
        c.execute(sql.SQL("ALTER TABLE lajur.{} ADD COLUMN worker100_guard_probe integer").format(sql.Identifier(table)))
    block=await shared_cohort(ca,password)
    assert all(v["status"]=="CONTRACT_MISMATCH" for v in block["workers"])
    return {"changed_fixture_catalogue_rejected_by_all_four":True,"result":block,"fixture_ddl_only":True}

def explain(ca, password, cohorts):
    import psycopg
    from app import financial_startup74 as schema
    candidates = [q for block in cohorts for w in block["workers"] for q in w["queries"] if q["bytes"] > 2000]
    if not candidates:
        return {"available":False}
    slow = max(candidates, key=lambda q:q["execute_ms"])
    statements = {digest(q):(q,p) for q,p,e in schema.catalogue_checks()}
    if slow["sql_sha256"] not in statements:
        return {"available":False, "slow_sql_sha256":slow["sql_sha256"]}
    query, params = statements[slow["sql_sha256"]]
    plans = []
    for mode in ["on", "off"]:
        try:
            with psycopg.connect(**parameters(ca, "lajur_pilot_identity", password)) as c:
                c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
                c.execute("SET LOCAL statement_timeout='12000ms'")
                c.execute("SET LOCAL jit=" + mode)
                plan = c.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + query, params).fetchone()[0][0]
                plans.append({"jit":mode, "plan":plan})
        except psycopg.Error as e:
            plans.append({"jit":mode, "sqlstate":e.sqlstate})
    return {"available":True, "sql_sha256":slow["sql_sha256"], "plans":plans}

def main():
    cid = scope()
    destination = Path(os.environ["PROFILE_OUT"])
    destination.mkdir(parents=True, exist_ok=False)
    private = Path(tempfile.mkdtemp(prefix="worker100-private-", dir=os.environ["RUNNER_TEMP"]))
    report = {"source_base":BASE, "scope":"Synthetic schema74 metadata only, not production data or posting",
              "production_claim":False, "business_writes":0}
    try:
        ca = fixture_tls(cid, private)
        password, config = install(ca)
        report["configuration"] = config
        if sys.argv[1:] == ["--catalogue-guard-only"]:
            report["reused_comparison"] = {"run":48935296283,"source":"931a2330b6dd860204ac1c25f774b633ca1bf43a","artifact_sha256":"891fe946d861be09cc2ad42d295dbe284d11e77479a7e6dcb2c2c931a6547a28","scope":"ABBA and empty tick passed; only fixture negative DDL failed"}
        else:
            assert len(sys.argv)==1
            report["cohorts"] = asyncio.run(cohorts(ca, password))
            report["full_tick_smoke"] = asyncio.run(shared_cohort(ca,password,full_tick=True))
            assert all(v["status"]=="READY" for v in report["full_tick_smoke"]["workers"])
        report["negative_catalogue"] = asyncio.run(negative_catalogue(ca,password))
        report["prior_explain"] = "Reuse initial JIT investigation run48933222725: JIT off did not help; no JIT change in candidate"
        report["status"] = "PROFILE_COMPLETE"
        import psycopg
        with psycopg.connect(**parameters(ca, "postgres", os.environ["FIXTURE_ADMIN_PASSWORD"])) as c:
            assert c.execute("SELECT count(*) FROM lajur.jurnal").fetchone() == (0,)
        report["integrity"] = {"journals_before":0, "journals_after":0, "contract_mismatch":any(
            w["status"]=="CONTRACT_MISMATCH" for b in report.get("cohorts",[]) for w in b["workers"])}
        assert not report["integrity"]["contract_mismatch"]
    except BaseException as e:
        report["status"] = "PROFILE_FAILED"
        report["error_type"] = type(e).__name__
        raise
    finally:
        shutil.rmtree(private)
        report["cleanup"] = {"private_files_removed":not private.exists(),
                             "database_service_cleanup":"Owned service stopped in final workflow step; GitHub removes service/volume"}
        (destination / "profile.json").write_text(json.dumps(report, indent=2, default=str) + "\n")

if __name__ == "__main__":
    main()
