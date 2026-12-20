"""Scoped public/base143 native evidence. QA-only; never a release gate waiver."""
from __future__ import annotations
import hashlib,json,os,re,secrets,subprocess,sys,tempfile,time
from pathlib import Path
from uuid import uuid4

BASE="61987679d5485f014bedbe7dcd69594394bddddf"
REPO="hadimulyautama/lajur"
BRANCH="qa/purchasing227-native"
ROOT=Path(__file__).resolve().parents[3]
HERE="rebuild/qa/purchasing227/"
PATHS={".github/workflows/purchasing227-native.yml",HERE+"native.py",HERE+"test_boundary.py",HERE+"README.md"}
PINS={
 "rebuild/Dockerfile.pg-runtime76":"221b8fa570061e26e0ca595887e28021fc8cae4f",
 "rebuild/qa/startup108/native_startup75.py":"458b169fbfc37a16c93a6cc24c2370f7700029df",
 "rebuild/app/startup75.py":"55d2404e2a877013c957715951549ad0c1473534",
 "rebuild/app/startup76.py":"3f9c9883e54d794579020b708a8248c33f1dee9b",
}
SIGNATURES=(
 "lajur.simpan_uang_muka_pembelian70(jsonb)",
 "lajur._simpan_uang_muka_pengadaan65(text,uuid,uuid,uuid,text,jsonb,uuid,text)",
 "lajur.simpan_keuangan_pembelian65(uuid,uuid,uuid,text,jsonb,uuid,text)",
 "lajur.baca_uang_muka_pembelian70(text,jsonb)",
)
def need(ok,message):
 if not ok:raise RuntimeError(message)

def boundary(env,event):
 """Pure validation only. Tests of this function cannot execute Docker/DB."""
 pr=event.get("pull_request",{})
 need(env.get("GITHUB_ACTIONS")=="true"and env.get("RUNNER_ENVIRONMENT")=="github-hosted","Requires genuine hosted runner")
 need(env.get("GITHUB_EVENT_NAME")=="pull_request"and event.get("action")in{"opened","synchronize","reopened"},"Wrong event")
 need(env.get("GITHUB_REPOSITORY")==REPO and event.get("repository",{}).get("full_name")==REPO and event.get("repository",{}).get("private")is False,"Wrong public repository")
 need(pr.get("base",{}).get("sha")==BASE and pr.get("base",{}).get("ref")=="diag/worker-metadata100","Wrong exact base")
 need(pr.get("head",{}).get("repo",{}).get("full_name")==REPO and pr.get("head",{}).get("repo",{}).get("private")is False,"Foreign/private head")
 need(pr.get("head",{}).get("ref")==BRANCH,"Wrong QA branch")
 head=pr.get("head",{}).get("sha","")
 need(re.fullmatch("[0-9a-f]{40}",head)and head==env.get("CANDIDATE_SHA"),"Wrong head")
 need(str(env.get("GITHUB_RUN_ID","")).isdigit()and str(env.get("GITHUB_RUN_ATTEMPT","")).isdigit(),"Missing run identity")
 need(not any(k.startswith(("RAILWAY_","PG","LAJUR_"))for k in env),"Hosted/DB overrides forbidden")
 return head

def run(args,*,timeout=120,env=None):
 r=subprocess.run(args,capture_output=True,text=True,timeout=timeout,env=env)
 need(r.returncode==0,"Subprocess failed: "+args[0])
 return r.stdout.strip()

def identity(env):
 need(str(env.get("GITHUB_RUN_ID","")).isdigit()and str(env.get("GITHUB_RUN_ATTEMPT","")).isdigit(),"Invalid cleanup identity")
 stem="lajur-p227-"+env["GITHUB_RUN_ID"]+"-"+env["GITHUB_RUN_ATTEMPT"]
 return stem,stem+"-data",stem+":qa"

def cleanup():
 name,volume,image=identity(os.environ)
 removed=[]
 for kind,target in (("container",name),("volume",volume),("image",image)):
  r=subprocess.run(["docker",kind,"inspect",target],capture_output=True,text=True)
  if r.returncode:continue
  data=json.loads(r.stdout)[0]
  labels=data.get("Labels",{})if kind=="volume"else data.get("Config",{}).get("Labels",{})
  need(labels.get("lajur.qa.owner")==name,"Refuse foreign cleanup")
  if kind=="container":
   run(["docker","rm","-f",target])
  elif kind=="volume":
   run(["docker","volume","rm",target])
  else:
   run(["docker","image","rm",target])
  removed.append(kind)
 for kind,target in (("container",name),("volume",volume),("image",image)):
  need(subprocess.run(["docker",kind,"inspect",target],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode!=0,"Owned resource remains")
 print("PURCHASING227_CLEANUP="+json.dumps(dict(status="VERIFIED",removed=removed)),flush=True)

def host():
 event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
 head=boundary(os.environ,event)
 need(run(["git","rev-parse","HEAD"])==head and run(["git","rev-parse","HEAD^"])==BASE,"Wrong checkout ancestry")
 need(not run(["git","status","--porcelain","--untracked-files=no"]),"Dirty tracked checkout")
 changed=set(run(["git","diff","--name-only",BASE,head]).splitlines())
 need(changed==PATHS,"Only four new QA files allowed")
 for p,blob in PINS.items():
  need(run(["git","rev-parse",BASE+":"+p])==blob and run(["git","rev-parse",head+":"+p])==blob,"Baseline installer/source changed")
 name,volume,image=identity(os.environ)
 # No attach to an existing resource, even if it has a matching name.
 for kind,target in (("container",name),("volume",volume),("image",image)):
  need(subprocess.run(["docker",kind,"inspect",target],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode!=0,"Prior resource needs reconciliation")
 phase="build"
 try:
  run(["docker","build","--platform","linux/amd64","--label","lajur.qa.owner="+name,"-f","rebuild/Dockerfile.pg-runtime76","-t",image,"."],timeout=900)
  phase="fixture"
  run(["docker","volume","create","--label","lajur.qa.owner="+name,volume])
  secret=secrets.token_urlsafe(40)
  child=dict(os.environ,POSTGRES_PASSWORD=secret)
  run(["docker","run","-d","--name",name,"--label","lajur.qa.owner="+name,"--network","none","--cpus",".5","--memory","500m","--memory-swap","500m","--mount","type=volume,src="+volume+",dst=/var/lib/postgresql","-e","POSTGRES_PASSWORD","-e","POSTGRES_INITDB_ARGS=--auth-local=peer","--entrypoint","/usr/local/bin/docker-entrypoint.sh",image,"postgres","-c","listen_addresses=","-c","unix_socket_permissions=0770"],env=child)
  del child,secret
  for _ in range(60):
   r=subprocess.run(["docker","exec","--user","postgres",name,"pg_isready","-h","/var/run/postgresql"],capture_output=True)
   if r.returncode==0:break
   time.sleep(.5)
  else:raise RuntimeError("Owned database did not become ready")
  for folder in ("rebuild","backend","docs"):
   run(["docker","exec","--user","root",name,"mkdir","-p","/qa108/src"])
   run(["docker","cp",str(ROOT/folder),name+":/qa108/src/"+folder])
  run(["docker","exec","--user","root",name,"chmod","-R","a+rX","/qa108/src"])
  phase="native"
  out=run(["docker","exec","--user","postgres",
   "-e","P227_OWNED_FIXTURE="+name,"-e","P227_HEAD="+head,"-e","P227_RUN="+os.environ["GITHUB_RUN_ID"],
   name,"python","-B","/qa108/src/rebuild/qa/purchasing227/native.py","--inside"],timeout=300)
  need("PURCHASING227_NATIVE="in out,"Missing native receipt")
  print(out,flush=True)
 except BaseException as e:
  print("PURCHASING227_FAILURE="+json.dumps(dict(phase=phase,error_class=type(e).__name__,native_verified=False,release_ready=False)),flush=True)
  raise
 finally:
  cleanup()

def inside():
 """Only official baseline seed/immutable installers, then read catalog metadata."""
 need(os.geteuid()!=0 and os.environ.get("P227_OWNED_FIXTURE","").startswith("lajur-p227-"),"Wrong inside principal")
 need(re.fullmatch("[0-9a-f]{40}",os.environ.get("P227_HEAD","")),"Missing fixture head")
 need(not any(k.startswith("RAILWAY_")for k in os.environ),"No hosted environment")
 sys.path[:0]=["/app","/qa108/src/rebuild/tools","/qa108/src/rebuild","/qa108/src/rebuild/qa/startup108"]
 import native_startup75 as setup
 from app import startup75, startup76, migration_ownership_core as core, next110_startup
 with tempfile.TemporaryDirectory(prefix="purchasing227-")as tmp:
  root=Path(tmp);root.chmod(0o700);core.GLOBAL_OWNER=root/"owner.json"
  # seed() is the unchanged approved canonical74 + two-tenant fixture.
  # No old native_* main/inside test suites are invoked.
  setup.seed()
  startup75.execute75(core,Path("/app/approved75"),root/"source",str(uuid4()),os.environ["P227_HEAD"])
  receipt=startup76.execute76(core,Path("/app/approved76"),root/"target",str(uuid4()),os.environ["P227_HEAD"])
  need(receipt["status"]=="COMMITTED_VERIFIED"and not core.GLOBAL_OWNER.exists(),"Unverified immutable installer outcome")
  entries=[]
  with setup.admin()as c:
   need(c.execute("SHOW server_version_num").fetchone()==("180007",),"Wrong PostgreSQL")
   need(c.execute("SHOW listen_addresses").fetchone()==("",),"TCP listener forbidden")
   need(next110_startup.ready(c),"Baseline76 readiness false")
   facts_before=startup76.facts(core,c,time.monotonic()+90)
   for signature in SIGNATURES:
    row=c.execute("""SELECT pg_get_functiondef(p.oid),pg_get_userbyid(p.proowner),
      p.proacl::text,p.prosecdef,p.provolatile,p.proconfig,p.prokind,
      pg_get_function_identity_arguments(p.oid)
      FROM pg_proc p WHERE p.oid=to_regprocedure(%s)""",(signature,)).fetchone()
    need(row is not None,"Required canonical signature absent")
    ddl,owner,acl,security_definer,volatility,config,kind,args=row
    need(owner=="lajur_pilot_owner"and kind=="f","Unexpected function authority")
    entries.append(dict(signature=signature,definition=ddl,definition_sha256=hashlib.sha256(ddl.encode()).hexdigest(),owner=owner,acl=acl,security_definer=security_definer,volatility=volatility,config=config,identity_arguments=args))
   startup76.same_facts(facts_before,startup76.facts(core,c,time.monotonic()+90))
   peers=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname=current_database()AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
   need(peers==0,"Fixture connection leaked")
  result=dict(status="VERIFIED_BASE143_NATIVE_CATALOG_ONLY",base=BASE,qa_head=os.environ["P227_HEAD"],run_id=os.environ["P227_RUN"],schema=76,postgres=180007,entries=entries,canonical_facts_unchanged=True,connections_after=0,full_ci=False,beta_changed=False,release_ready=False,
   pending=["Candidate77 financial hooks/reader/seal not applied","24 purchase financial journeys not run","Beranda/Purchasing combined HTTP/browser not run","Paid-DP without PO and pre-invoice handover contracts not implemented"])
  encoded=json.dumps(result,sort_keys=True)
  need(len(encoded.encode())<900000,"Evidence exceeds bounded code-only log output")
  print("PURCHASING227_NATIVE="+encoded,flush=True)

if __name__=="__main__":
 if sys.argv[1:]==["--inside"]:inside()
 elif sys.argv[1:]==["--cleanup"]:cleanup()
 elif not sys.argv[1:]:host()
 else:raise SystemExit("Unsupported action")
