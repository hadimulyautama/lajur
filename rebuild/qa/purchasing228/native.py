"""New, explicitly scoped G1 metadata proof. No release/financial approval."""
from __future__ import annotations
import hashlib,importlib.util,io,json,os,re,secrets,shutil,subprocess,sys,tarfile,tempfile,time
from pathlib import Path
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[3]
BASE="61987679d5485f014bedbe7dcd69594394bddddf"
QA_BASE="49ea9a520152126a4d88fe16194dfccf8deafcd5"
REPO="hadimulyautama/lajur"
BRANCH="qa/purchasing228-defaults"
COMMON_BLOB="9697ac38121b05b5e4fa2a04dc5788dec1168968"
HERE="rebuild/qa/purchasing228/"
PATHS={".github/workflows/purchasing228-native.yml",HERE+"native.py",HERE+"test_boundary.py",HERE+"README.md",
 "rebuild/migrations/0077_supplier_default_accounts.sql","backend/migrations/pending_purchase_defaults_reader77.sql","backend/migrations/pending_purchase_default_guards77.sql"}
spec=importlib.util.spec_from_file_location("canonical227",ROOT/"rebuild/qa/purchasing227/native.py")
common=importlib.util.module_from_spec(spec);spec.loader.exec_module(common)
need,run=common.need,common.run
SQL_PINS={"rebuild/migrations/0077_supplier_default_accounts.sql":"15e4c3df54089230ee17693defda0594174eb7a869be39771281361dbfc9e46f","backend/migrations/pending_purchase_default_guards77.sql":"73c16a24b353acc969ae3e87ac174b8fe60c4cb036e91f4d31a85d4135b9c142","backend/migrations/pending_purchase_defaults_reader77.sql":"9722b69f16b5624df42edd3c4b788aa2198222a57b40c53625cf00219eb86306"}
OLD={
 "lajur.simpan_uang_muka_pembelian70(jsonb)":"6fbe26a3cb8559aacdea3f2027faccd22ba0f5604a2423ebd7d928139495f219",
 "lajur._simpan_uang_muka_pengadaan65(text,uuid,uuid,uuid,text,jsonb,uuid,text)":"99a4b334a60f6449e66ea8a9c48f66d6382fa78a9014d2ed994378568e525bcd",
 "lajur.simpan_keuangan_pembelian65(uuid,uuid,uuid,text,jsonb,uuid,text)":"d1c9ad6081f1de52c993608b545afa0d53227b9985bbea651cf56664c37758b0"}
NEW={
 "lajur.simpan_uang_muka_pembelian70(jsonb)":"134c00d6fedd27fc56c7ab0f9f84601208b13d4b5f75c3a316e25991675880fd",
 "lajur._simpan_uang_muka_pengadaan65(text,uuid,uuid,uuid,text,jsonb,uuid,text)":"8da0d5273bf99d1503295cca5091bda78cb70d9ca5682d4eba3fa205688e008e",
 "lajur.simpan_keuangan_pembelian65(uuid,uuid,uuid,text,jsonb,uuid,text)":"292871b4c82f4f036f4769b645eddd37649196654a2eebfacbc1c3d85e136f00"}

def safe_diagnostic(value):
 text=str(value)
 if re.search(r"(?i)password|token|secret|authorization|credential|postgres(?:ql)?://|sslkey|sslcert|private key",text):
  return "[sensitive diagnostic omitted]"
 return text[:600]

def boundary(env,event):
 pr=event.get("pull_request",{})
 need(env.get("GITHUB_ACTIONS")=="true"and env.get("RUNNER_ENVIRONMENT")=="github-hosted","Genuine hosted runner required")
 need(env.get("GITHUB_EVENT_NAME")=="pull_request"and event.get("action")in{"opened","synchronize","reopened"},"Wrong event")
 for repo in (event.get("repository",{}),pr.get("head",{}).get("repo",{})):
  need(repo.get("full_name")==REPO and repo.get("private")is False,"Wrong public repository")
 need(env.get("GITHUB_REPOSITORY")==REPO,"Wrong repository")
 need(pr.get("base",{}).get("sha")==QA_BASE and pr.get("base",{}).get("ref")=="qa/purchasing227-native","Wrong exact QA base")
 need(pr.get("head",{}).get("ref")==BRANCH,"Wrong QA head")
 head=pr.get("head",{}).get("sha","")
 need(re.fullmatch("[0-9a-f]{40}",head)and head==env.get("CANDIDATE_SHA"),"Wrong source head")
 need(not any(k.startswith(("RAILWAY_","PG","LAJUR_"))for k in env),"Hosted/DB overrides forbidden")
 common.identity(env)
 return head

def host():
 head=boundary(os.environ,json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text()))
 need(run(["git","rev-parse","HEAD"])==head and run(["git","rev-parse","HEAD^"])==QA_BASE,"Wrong ancestry")
 need(set(run(["git","diff","--name-only",QA_BASE,head]).splitlines())==PATHS,"Only seven reviewed new files allowed")
 need(run(["git","rev-parse",head+":rebuild/qa/purchasing227/native.py"])==COMMON_BLOB,"Reviewed common changed")
 for p,blob in common.PINS.items():need(run(["git","rev-parse",head+":"+p])==blob,"Sealed baseline source changed")
 for p,digest in SQL_PINS.items():need(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==digest,"Candidate SQL changed")
 name,volume,image=common.identity(os.environ)
 for kind,target in (("container",name),("volume",volume),("image",image)):
  need(subprocess.run(["docker",kind,"inspect",target],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode!=0,"Prior resources need reconciliation")
 runtime={}
 for executable in ("google-chrome","node"):
  binary=shutil.which(executable)
  if binary:
   version=subprocess.run([binary,"--version"],capture_output=True,text=True,timeout=10)
   runtime[executable]={"available":version.returncode==0,"version":version.stdout.strip()[:160]}
  else:runtime[executable]={"available":False}
 runtime["rustc"]={"path_present":shutil.which("rustc")is not None,"version_not_invoked":True}
 print("PURCHASING228_RUNTIME="+json.dumps(runtime,sort_keys=True),flush=True)
 phase="baseline-image"
 try:
  with tempfile.TemporaryDirectory(prefix="p228-baseline143-")as tmp:
   # Build actual baseline143, not a product tree with unsealed candidate77.
   raw=subprocess.check_output(["git","archive","--format=tar",BASE])
   with tarfile.open(fileobj=io.BytesIO(raw))as archive:archive.extractall(tmp,filter="data")
   run(["docker","build","--platform","linux/amd64","--label","lajur.qa.owner="+name,"-f",tmp+"/rebuild/Dockerfile.pg-runtime76","-t",image,tmp],timeout=900)
  phase="fixture"
  run(["docker","volume","create","--label","lajur.qa.owner="+name,volume])
  child=dict(os.environ,POSTGRES_PASSWORD=secrets.token_urlsafe(40))
  run(["docker","run","-d","--name",name,"--label","lajur.qa.owner="+name,"--network","none","--cpus",".5","--memory","500m","--memory-swap","500m","--mount","type=volume,src="+volume+",dst=/var/lib/postgresql","-e","POSTGRES_PASSWORD","-e","POSTGRES_INITDB_ARGS=--auth-local=peer","--entrypoint","/usr/local/bin/docker-entrypoint.sh",image,"postgres","-c","listen_addresses=","-c","unix_socket_permissions=0770"],env=child)
  del child
  for _ in range(60):
   if subprocess.run(["docker","exec","--user","postgres",name,"pg_isready","-h","/var/run/postgresql"],capture_output=True).returncode==0:break
   time.sleep(.5)
  else:raise RuntimeError("Fixture not ready")
  for folder in ("rebuild","backend","docs"):
   run(["docker","exec","--user","root",name,"mkdir","-p","/qa108/src"])
   run(["docker","cp",str(ROOT/folder),name+":/qa108/src/"+folder])
  run(["docker","exec","--user","root",name,"chmod","-R","a+rX","/qa108/src"])
  phase="new-G1-native"
  r=subprocess.run(["docker","exec","--user","postgres","-e","P228_HEAD="+head,"-e","P228_SCOPE=OWNED_ACTIONS_SOCKET_ONLY","-e","P228_RUN="+os.environ["GITHUB_RUN_ID"],"-e","P228_ATTEMPT="+os.environ["GITHUB_RUN_ATTEMPT"],"-e","P228_FIXTURE="+name,name,"python","-B","/qa108/src/rebuild/qa/purchasing228/native.py","--inside"],capture_output=True,text=True,timeout=300)
  # Sanitized checks/failure receipts only; never raw SQL exceptions or env.
  for line in r.stdout.splitlines():
   if line.startswith(("PURCHASING228_NATIVE=","PURCHASING228_FAILURE=")):print(line,flush=True)
  if r.returncode:
   diagnostics={"scope":"owned synthetic fixture only"}
   state=subprocess.run(["docker","inspect","--format","{{json .State}}",name],capture_output=True,text=True)
   if state.returncode==0:
    observed=json.loads(state.stdout);diagnostics["state"]={k:observed.get(k)for k in ["Status","OOMKilled","ExitCode"]}
   events=subprocess.run(["docker","exec","--user","postgres",name,"cat","/sys/fs/cgroup/memory.events"],capture_output=True,text=True)
   diagnostics["memory_events"]=events.stdout[:800]if events.returncode==0 else "unavailable"
   log=subprocess.run(["docker","logs","--tail","100",name],capture_output=True,text=True)
   lines=(log.stdout+"\n"+log.stderr).splitlines()
   diagnostics["server_errors"]=[safe_diagnostic(x)for x in lines if re.search(r"(?:LOG|ERROR|FATAL|PANIC):",x)and re.search(r"terminated by signal|out of memory|reinitializ|database system (?:was|is)|crash recovery|unexpected EOF|remaining connection slots|too many clients",x,flags=re.I)][-25:]
   print("PURCHASING228_DIAGNOSTIC="+json.dumps(diagnostics,sort_keys=True),flush=True)
  need(r.returncode==0 and "PURCHASING228_NATIVE="in r.stdout,"Native G1 delta failed")
 except BaseException as e:
  print("PURCHASING228_FAILURE="+json.dumps(dict(phase=phase,error_class=type(e).__name__,release_ready=False)),flush=True);raise
 finally:common.cleanup()

def inside_boundary(env,euid):
 need(euid!=0 and env.get("P228_SCOPE")=="OWNED_ACTIONS_SOCKET_ONLY","Wrong fixture scope")
 need(re.fullmatch("[0-9a-f]{40}",env.get("P228_HEAD","")),"Wrong fixture head")
 run_id,attempt=env.get("P228_RUN",""),env.get("P228_ATTEMPT","")
 need(run_id.isdigit()and attempt.isdigit()and env.get("P228_FIXTURE")=="lajur-p227-"+run_id+"-"+attempt,"Wrong fixture identity")
 need(not any(k.startswith("RAILWAY_")for k in env),"No hosted scope")
def inside():
 inside_boundary(os.environ,os.geteuid())
 sys.path[:0]=["/app","/qa108/src/rebuild/tools","/qa108/src/rebuild","/qa108/src/rebuild/qa/startup108"]
 import native_startup75 as setup
 from app import startup75,startup76,migration_ownership_core as core,next110_startup
 from psycopg import sql
 from psycopg.types.json import Jsonb
 from concurrent.futures import ThreadPoolExecutor
 checks=[]
 def check(name,ok):
  need(ok,name);checks.append(dict(name=name,status="PASS"))
 def actor(role):
  c=setup.admin();c.execute(sql.SQL("SET SESSION AUTHORIZATION {}").format(sql.Identifier(role)));return c
 def reject(c,query,args,state):
  try:
   with c.transaction():c.execute(query,args)
  except Exception as e:need(getattr(e,"sqlstate",None)==state,"Unexpected SQLSTATE");return
  raise RuntimeError("Expected denial absent")
 phase="baseline"
 try:
  with tempfile.TemporaryDirectory(prefix="p228-")as tmp:
   root=Path(tmp);root.chmod(0o700);core.GLOBAL_OWNER=root/"owner.json"
   auth=setup.seed()
   startup75.execute75(core,Path("/app/approved75"),root/"source",str(uuid4()),os.environ["P228_HEAD"])
   startup76.execute76(core,Path("/app/approved76"),root/"target",str(uuid4()),os.environ["P228_HEAD"])
   with setup.admin()as c:
    check("genuine baseline PG18.7 schema76 is ready",c.execute("SHOW server_version_num").fetchone()==("180007",)and next110_startup.ready(c))
    ledger_before=c.execute("SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal)FROM lajur.jurnal").fetchone()
    old={}
    for signature,digest in OLD.items():
     ddl=c.execute("SELECT pg_get_functiondef(to_regprocedure(%s))",(signature,)).fetchone()[0]
     need(hashlib.sha256(ddl.encode()).hexdigest()==digest,"Baseline native function drift");old[signature]=ddl
   phase="candidate-compile"
   for p,digest in SQL_PINS.items():
    need(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==digest,"Unreviewed SQL bytes")
   with setup.admin()as c:
    with c.transaction():
     c.execute("SET LOCAL ROLE lajur_pilot_owner")
     for p in SQL_PINS:c.execute((ROOT/p).read_text())
    for signature,digest in NEW.items():
     ddl=c.execute("SELECT pg_get_functiondef(to_regprocedure(%s))",(signature,)).fetchone()[0]
     check("compiled exact guard "+signature,hashlib.sha256(ddl.encode()).hexdigest()==digest)
   phase="metadata-defaults"
   with actor("lajur_pilot_a")as a,actor("lajur_pilot_b")as b:
    ca=a.execute("SELECT perusahaan_id FROM lajur.konteks()").fetchone()[0]
    cb=b.execute("SELECT perusahaan_id FROM lajur.konteks()").fetchone()[0]
    reject(a,"SELECT lajur.akun_pembelian_default77()",(),"55000")
    check("unconfigured default is explicit, no inferred account",True)
    # Isolated fixture account facts only, not real COA or financial transactions.
    phase="fixture-account-facts"
    with setup.admin()as c:
     for index,company in enumerate((ca,cb),1):
      phase="fixture-account-facts-"+str(index)
      # Four fixture-only facts: use sequential calls so driver pipeline teardown
      # cannot mask a server error or leave the synthetic seed unfinished.
      for values in [(company,"11991","QA paid supplier deposit A","aset","debit",True),(company,"11992","QA paid supplier deposit B","aset","debit",True),(company,"11993","QA inactive deposit","aset","debit",False),(company,"21991","QA supplier payable","liabilitas","kredit",True)]:
       c.execute("INSERT INTO lajur.rekening(perusahaan_id,kode,nama,kategori,saldo_normal,aktif)VALUES(%s,%s,%s,%s,%s,%s)",values)
    setter="SELECT lajur.simpan_akun_pembelian_default77(%s,%s,%s,%s,%s)"
    for dp in ("1100","1200","11993"):
     phase={"1100":"invalid-cash-default","1200":"invalid-receivable-default","11993":"inactive-deposit-default"}[dp]
     reject(a,setter,(uuid4(),0,dp,"21991","QA invalid mapping"),"22023")
    check("cash receivable and inactive mapping rejected",True)
    phase="metadata-persist-replay"
    key=uuid4();args=(key,0,"11991","21991","QA explicit fixture mapping")
    first=a.execute(setter,args).fetchone()[0]
    again=a.execute(setter,args).fetchone()[0]
    check("metadata request replay exact once",first==again and first["revision"]==1)
    reject(a,setter,(key,0,"11992","21991",args[-1]),"P0003")
    reject(b,"SELECT lajur.akun_pembelian_default77()",(),"55000")
    check("changed replay and tenant B cannot inherit A mapping",True)
    with a.transaction():
     a.execute("SET TRANSACTION READ ONLY")
     p=a.execute("SELECT lajur.akun_pembelian_default77()").fetchone()[0]
     a.execute("SELECT lajur.verifikasi_default_pembelian77(%s,'advance_account',NULL,false)",(Jsonb(dict(advance_account="11991")),))
    check("read-only preview uses valid company profile without write lock",str(p["company_id"])==str(ca)and p["advance_account"]=="11991")
    reject(a,"SELECT lajur.verifikasi_default_pembelian77(%s,'advance_account',NULL,false)",(Jsonb(dict(advance_account="11992")),),"40001")
    reject(a,"SELECT *FROM lajur.profil_akun_pembelian77",(),"42501")
    check("stale account fails and raw table is not granted",True)
    a.execute(setter,(uuid4(),1,"11992","21991","QA mapping version two"))
    check("original receipt survives later mapping change",a.execute(setter,args).fetchone()[0]==first)
    # Verify the shared/exclusive profile lock by observing a genuine waiter.
    holder=actor("lajur_pilot_a");holder.autocommit=False
    try:
     holder.execute("SELECT lajur.kunci_akun_pembelian_default77(2)")
     def update():
      with actor("lajur_pilot_a")as w:
       pid=w.info.backend_pid
       shared["pid"]=pid
       return w.execute(setter,(uuid4(),2,"11991","21991","QA locked writer")).fetchone()[0]
     shared={}
     with ThreadPoolExecutor(max_workers=1)as pool:
      f=pool.submit(update);waiting=False
      for _ in range(100):
       if "pid"in shared:
        with setup.admin()as c:waiting=c.execute("SELECT wait_event_type='Lock'FROM pg_stat_activity WHERE pid=%s",(shared["pid"],)).fetchone()==(True,)
       if waiting or f.done():break
       time.sleep(.01)
      holder.commit()
      result=f.result(timeout=5)
      check("metadata setter waits behind current posting profile lease",waiting and result["revision"]==3)
    finally:holder.close()
    def compete(dp):
     with actor("lajur_pilot_a")as w:
      try:return ("ok",w.execute(setter,(uuid4(),3,dp,"21991","QA concurrent mapping")).fetchone()[0]["revision"])
      except Exception as e:return ("denied",getattr(e,"sqlstate",None))
    with ThreadPoolExecutor(max_workers=2)as pool:outcomes=list(pool.map(compete,["11991","11992"]))
    check("concurrent stale metadata writers cannot both commit",sorted(outcomes)==[("denied","40001"),("ok",4)])
   phase="facts-and-roles"
   with setup.admin()as c:
    ledger_after=c.execute("SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal)FROM lajur.jurnal").fetchone()
    check("G1 metadata changes never post a journal",ledger_after==ledger_before)
    roles=[r for r in auth if r not in {"lajur_pilot_identity","lajur_pilot_a","lajur_pilot_b","web_login_a","web_login_b"}]
    compatibility=[dict(role=r,profile_execute=c.execute("SELECT has_function_privilege(%s,'lajur.akun_pembelian_default77()','EXECUTE')",(r,)).fetchone()[0])for r in roles]
    peers=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname=current_database()AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
    check("all G1 test connections released",peers==0)
   print("PURCHASING228_NATIVE="+json.dumps(dict(status="VERIFIED_G1_PILOT_METADATA_ONLY",checks=checks,qa_head=os.environ["P228_HEAD"],baseline=BASE,postgres=180007,schema_installed=76,pending_candidate=77,company_principal_compatibility=compatibility,release_ready=False,beta_changed=False,full_ci=False,
    pending=["Current company principal ACL and exact successor registry/seal/startup not activated","24 financial journeys and known financial nonce replay not run","Reader Order DTO and combined HTTP/browser not run","Application recovery-forward and full Returns one-click not proved"]),sort_keys=True),flush=True)
 except BaseException as e:
  print("PURCHASING228_FAILURE="+json.dumps(dict(phase=phase,error_class=type(e).__name__,sqlstate=getattr(e,"sqlstate",None),message=safe_diagnostic(e),passed=checks,release_ready=False)),flush=True);raise

if __name__=="__main__":
 if sys.argv[1:]==["--inside"]:inside()
 elif sys.argv[1:]==["--cleanup"]:common.cleanup()
 elif not sys.argv[1:]:host()
 else:raise SystemExit("Unsupported action")
