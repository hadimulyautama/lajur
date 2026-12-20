"""New registered source77 composition metadata and transactional recovery only.
No product host, activation, old business suites or release is invoked.
"""
from __future__ import annotations
import hashlib,importlib.util,io,json,os,re,secrets,subprocess,sys,tarfile,tempfile,time
from pathlib import Path
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[3]
BASE="61987679d5485f014bedbe7dcd69594394bddddf"
PARENT="4465c118b621b91039902b960084e8f17edb652b"
REPO="hadimulyautama/lajur"
BRANCH="qa/purchasing238-source"
PATHS={".github/workflows/purchasing238-source.yml","rebuild/qa/purchasing238/native.py","rebuild/qa/purchasing238/test_boundary.py","rebuild/qa/purchasing238/README.md","backend/migrations/pending_purchase_default_guards77.sql","rebuild/tools/purchasing77_source.py","rebuild/contracts/purchasing237_catalogue.json"}
SQL_PINS={"rebuild/migrations/0077_supplier_default_accounts.sql":"15e4c3df54089230ee17693defda0594174eb7a869be39771281361dbfc9e46f","backend/migrations/pending_purchase_default_guards77.sql":"73c16a24b353acc969ae3e87ac174b8fe60c4cb036e91f4d31a85d4135b9c142","backend/migrations/pending_purchase_defaults_reader77.sql":"9722b69f16b5624df42edd3c4b788aa2198222a57b40c53625cf00219eb86306"}
PINS={"rebuild/Dockerfile.pg-runtime76":"221b8fa570061e26e0ca595887e28021fc8cae4f","rebuild/qa/startup108/native_startup75.py":"458b169fbfc37a16c93a6cc24c2370f7700029df","rebuild/app/startup75.py":"55d2404e2a877013c957715951549ad0c1473534","rebuild/app/startup76.py":"3f9c9883e54d794579020b708a8248c33f1dee9b"}
def need(ok,message):
 if not ok:raise RuntimeError(message)
def run(args,*,timeout=120,env=None):
 r=subprocess.run(args,capture_output=True,text=True,timeout=timeout,env=env)
 need(r.returncode==0,"Fixture subprocess failed: "+args[0]);return r.stdout.strip()
def identity(env):
 run_id,attempt=env.get("GITHUB_RUN_ID",""),env.get("GITHUB_RUN_ATTEMPT","")
 need(run_id.isdigit()and attempt.isdigit(),"Missing run identity")
 stem="lajur-p238-"+run_id+"-"+attempt;return stem,stem+"-data",stem+":qa"
def boundary(env,event):
 pr=event.get("pull_request",{})
 need(env.get("GITHUB_ACTIONS")=="true"and env.get("RUNNER_ENVIRONMENT")=="github-hosted","Genuine public hosted runner required")
 need(env.get("GITHUB_EVENT_NAME")=="pull_request"and event.get("action")in{"opened","synchronize","reopened"},"Wrong event")
 need(env.get("GITHUB_REPOSITORY")==REPO,"Wrong repository")
 for repo in (event.get("repository",{}),pr.get("head",{}).get("repo",{})):
  need(repo.get("full_name")==REPO and repo.get("private")is False,"Wrong public repository")
 need(pr.get("base",{}).get("sha")==PARENT and pr.get("base",{}).get("ref")=="review/purchasing236-product","Wrong reviewed G1 parent")
 need(pr.get("head",{}).get("ref")==BRANCH,"Wrong scoped head")
 head=pr.get("head",{}).get("sha","")
 need(re.fullmatch("[0-9a-f]{40}",head)and head==env.get("CANDIDATE_SHA"),"Wrong source head")
 need(not any(k.startswith(("RAILWAY_","PG","LAJUR_"))for k in env),"Hosted/DB override forbidden")
 identity(env);return head
def cleanup():
 name,volume,image=identity(os.environ);removed=[]
 for kind,target in (("container",name),("volume",volume),("image",image)):
  r=subprocess.run(["docker",kind,"inspect",target],capture_output=True,text=True)
  if r.returncode:continue
  value=json.loads(r.stdout)[0];labels=value.get("Labels",{})if kind=="volume"else value.get("Config",{}).get("Labels",{})
  need(labels.get("lajur.qa.owner")==name,"Refuse foreign cleanup")
  run(["docker","rm","-f",target]if kind=="container"else["docker",kind,"rm",target]);removed.append(kind)
 for kind,target in (("container",name),("volume",volume),("image",image)):
  need(subprocess.run(["docker",kind,"inspect",target],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode!=0,"Owned resource remains")
 print("PURCHASING238_CLEANUP="+json.dumps(dict(status="VERIFIED",removed=removed)),flush=True)
def safe_result(v):
 """Closed metadata-only evidence; preserve equality checks before serialization."""
 if v is None or type(v)in(bool,int):return v
 if type(v)is str and re.fullmatch("[0-9a-f]{32,128}",v):return v
 if isinstance(v,(list,tuple))and len(v)<256:return[safe_result(x)for x in v]
 if type(v)is dict and set(v)=={"kind","data"}and v["kind"]=="metadata":
  data=v["data"]
  if type(data)is dict and 0<len(data)<256 and all(type(k)is str and re.fullmatch("[0-9]{4}_[a-z0-9_]{1,80}",k)and type(x)is str and re.fullmatch("[0-9a-f]{64}",x)for k,x in data.items()):
   return {"kind":"metadata","data":dict(sorted(data.items()))}
 raise RuntimeError("Metadata result type is not approved for diagnostic output")
def host():
 head=boundary(os.environ,json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text()))
 need(run(["git","rev-parse","HEAD"])==head and run(["git","rev-parse","HEAD^"])==PARENT,"Wrong ancestry")
 need(set(run(["git","diff","--name-only",PARENT,head]).splitlines())==PATHS,"Only reviewed source77 compiler and synthetic QA input paths")
 for p,blob in PINS.items():need(run(["git","rev-parse",head+":"+p])==blob,"Baseline installer changed")
 for p,digest in SQL_PINS.items():need(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==digest,"G1 product SQL changed")
 name,volume,image=identity(os.environ)
 for kind,target in (("container",name),("volume",volume),("image",image)):
  need(subprocess.run(["docker",kind,"inspect",target],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode!=0,"Prior resources require reconciliation")
 try:
  with tempfile.TemporaryDirectory(prefix="p238-baseline143-")as tmp:
   raw=subprocess.check_output(["git","archive","--format=tar",BASE])
   with tarfile.open(fileobj=io.BytesIO(raw))as a:a.extractall(tmp,filter="data")
   run(["docker","build","--platform","linux/amd64","--label","lajur.qa.owner="+name,"-f",tmp+"/rebuild/Dockerfile.pg-runtime76","-t",image,tmp],timeout=900)
  run(["docker","volume","create","--label","lajur.qa.owner="+name,volume])
  child=dict(os.environ,POSTGRES_PASSWORD=secrets.token_urlsafe(40))
  run(["docker","run","-d","--name",name,"--label","lajur.qa.owner="+name,"--network","none","--cpus",".5","--memory","500m","--memory-swap","500m","--mount","type=volume,src="+volume+",dst=/var/lib/postgresql","-e","POSTGRES_PASSWORD","-e","POSTGRES_INITDB_ARGS=--auth-local=peer","--entrypoint","/usr/local/bin/docker-entrypoint.sh",image,"postgres","-c","listen_addresses=","-c","unix_socket_permissions=0770"],env=child);del child
  for _ in range(60):
   if subprocess.run(["docker","exec","--user","postgres",name,"pg_isready","-h","/var/run/postgresql"],capture_output=True).returncode==0:break
   time.sleep(.5)
  else:raise RuntimeError("Owned fixture not ready")
  # Preserve the approved immutable factory. No product host diff or host/UI test.
  # Only source/compiler inputs and this QA driver are supplied to the fixture.
  for folder in ("rebuild/tools","rebuild/migrations","rebuild/contracts","rebuild/qa/next108","rebuild/qa/aset_tetap/adjustment108/native","rebuild/qa/startup108","rebuild/qa/purchasing238","backend","docs"):
   parent=str(Path(folder).parent)
   run(["docker","exec","--user","root",name,"mkdir","-p","/qa108/src/"+parent])
   run(["docker","cp",str(ROOT/folder),name+":/qa108/src/"+folder])
  # Source builders require application metadata references, never the host file.
  target="/qa108/src/rebuild/app"
  run(["docker","exec","--user","root",name,"mkdir","-p",target])
  for p in sorted((ROOT/"rebuild/app").iterdir()):
   if p.is_file()and p.name!="web.py":
    run(["docker","cp",str(p),name+":"+target+"/"+p.name])
  run(["docker","exec","--user","root",name,"chmod","-R","a+rX","/qa108/src"])
  r=subprocess.run(["docker","exec","--user","postgres","-e","P238_SCOPE=OWNED_ACTIONS_SOCKET_ONLY","-e","P238_HEAD="+head,"-e","P238_RUN="+os.environ["GITHUB_RUN_ID"],"-e","P238_ATTEMPT="+os.environ["GITHUB_RUN_ATTEMPT"],"-e","P238_FIXTURE="+name,name,"python","-B","/qa108/src/rebuild/qa/purchasing238/native.py","--inside"],capture_output=True,text=True,timeout=300)
  for line in r.stdout.splitlines():
   if line.startswith(("PURCHASING238_NATIVE=","PURCHASING238_FAILURE=")):print(line,flush=True)
  need(r.returncode==0 and "PURCHASING238_NATIVE="in r.stdout,"New source77 metadata delta failed")
 finally:cleanup()
def inside():
 need(os.geteuid()!=0 and os.environ.get("P238_SCOPE")=="OWNED_ACTIONS_SOCKET_ONLY","Wrong owned scope")
 head=os.environ.get("P238_HEAD","");run_id=os.environ.get("P238_RUN","");attempt=os.environ.get("P238_ATTEMPT","")
 need(re.fullmatch("[0-9a-f]{40}",head)and run_id.isdigit()and attempt.isdigit(),"Wrong fixture head")
 need(os.environ.get("P238_FIXTURE")=="lajur-p238-"+run_id+"-"+attempt and not any(k.startswith("RAILWAY_")for k in os.environ),"Foreign fixture")
 sys.path[:0]=["/app","/qa108/src/rebuild/tools","/qa108/src/rebuild","/qa108/src/rebuild/qa/startup108"]
 import native_startup75 as setup
 from app import startup75,startup76,migration_ownership_core as core,next110_startup as source
 checks=[];phase="baseline"
 signatures=[
 "lajur.simpan_uang_muka_pembelian70(jsonb)",
 "lajur._simpan_uang_muka_pengadaan65(text,uuid,uuid,uuid,text,jsonb,uuid,text)",
 "lajur.simpan_keuangan_pembelian65(uuid,uuid,uuid,text,jsonb,uuid,text)",
 "lajur.baca_uang_muka_pembelian70(text,jsonb)",
 "lajur._baca_uang_muka_inti76_77(text,jsonb)",
 "lajur._validasi_dp_pembelian77(uuid,text)",
 "lajur._validasi_akun_pembelian77(uuid,text,text)",
 "lajur.akun_pembelian_default77()",
 "lajur.kunci_akun_pembelian_default77(integer)",
 "lajur.simpan_akun_pembelian_default77(uuid,integer,text,text,text)",
 "lajur.verifikasi_default_pembelian77(jsonb,text,text,boolean)",
 "lajur.proyeksi_default_pembelian77()"]
 private=signatures[4:7]+signatures[10:12]
 roles=["lajur_pilot_a","lajur_pilot_b","lajur_pilot_identity","lajur_automation_executor"]
 def check(name,value):need(value,name);checks.append(dict(name=name,status="PASS"))
 def startup(c):
  entries=[]
  for q,p,e in source.catalogue_checks():
   row=c.execute(q,p).fetchone()
   entries.append(dict(query_sha256=hashlib.sha256(q.encode()).hexdigest(),params_sha256=hashlib.sha256(json.dumps(p,sort_keys=True).encode()).hexdigest(),expected=safe_result(e),value=safe_result(row),matches=source.prior.prior._matches(row,e)))
  return entries
 def functions(c):
  result={}
  for sig in signatures:
   row=c.execute("SELECT p.oid::bigint,pg_get_userbyid(p.proowner),p.proacl::text,p.prosecdef,p.provolatile,p.proparallel,p.proconfig,pg_get_function_identity_arguments(p.oid),pg_get_function_result(p.oid),md5(p.prosrc),pg_get_functiondef(p.oid)FROM pg_proc p WHERE p.oid=to_regprocedure(%s)",(sig,)).fetchone()
   if row is None:result[sig]=None;continue
   oid,owner,acl,security,volatile,parallel,config,args,returns,body,ddl=row
   grants={role:c.execute("SELECT has_function_privilege(%s,%s,'EXECUTE')",(role,sig)).fetchone()[0]for role in roles}
   public=c.execute("SELECT EXISTS(SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a WHERE p.oid=to_regprocedure(%s)AND a.grantee=0 AND a.privilege_type='EXECUTE')",(sig,)).fetchone()[0]
   result[sig]=dict(oid=oid,owner=owner,acl=acl,security_definer=security,volatility=volatile,parallel=parallel,config=config,arguments=args,returns=returns,body_md5=body,definition_sha256=hashlib.sha256(ddl.encode()).hexdigest(),execute=grants,public_execute=public)
  return result
 try:
  with tempfile.TemporaryDirectory(prefix="p238-")as tmp:
   root=Path(tmp);root.chmod(0o700);core.GLOBAL_OWNER=root/"owner.json";setup.seed()
   startup75.execute75(core,Path("/app/approved75"),root/"s75",str(uuid4()),head);startup76.execute76(core,Path("/app/approved76"),root/"s76",str(uuid4()),head)
   with setup.admin()as c:
    need(c.execute("SHOW server_version_num").fetchone()==("180007",),"Wrong PostgreSQL")
    before=startup(c);old=functions(c)
    registry=c.execute("SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi").fetchall()
    ledger=c.execute("SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal)FROM lajur.jurnal").fetchone()
    check("sealed source76 precondition",all(x["matches"]for x in before)and source.ready(c))
    phase="source77-compose"
    import purchasing77_source as composer
    plan=composer.compose();composer.verify(plan)
    proof=json.loads((ROOT/"rebuild/contracts/purchasing237_catalogue.json").read_text())
    check("descriptor binds exact predecessor73 and target74 markers",sorted(map(tuple,plan.source_rows))==registry and len(plan.target_rows)==74 and not plan.promotable and not plan.native_verified)
    with c.transaction(force_rollback=True):
     c.execute(plan.source_sql);c.execute("RESET ROLE")
     after=startup(c);new=functions(c)
     normalized={sig:{k:v for k,v in x.items()if k!="oid"}for sig,x in new.items()}
     check("registered source retains all12 independently proved G1 definitions owner and ACL",normalized==proof["function_candidate"])
     marker=c.execute("SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi").fetchall()
     check("only exact77 descriptor marker added with legacy rows unchanged",marker==sorted(map(tuple,plan.target_rows)))
     compat=c.execute("SELECT lajur.registri_ppn_pasangan75(),lajur.registri_inti_keuangan74()").fetchone()
     check("reviewed75 and74 bridges keep original tokens on the closed74-marker set",compat==("8c13fc2bf552e9daf54c79d2bd7653fe604ea1a73db35cfcd1c03f3043686442","71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206"))
     catalogue=c.execute(plan.catalogue_query).fetchone()
     check("expanded closed catalogue yields a64hex source fingerprint",type(catalogue)is tuple and len(catalogue)==1 and type(catalogue[0])is str and re.fullmatch("[0-9a-f]{64}",catalogue[0])is not None)
     with c.transaction(force_rollback=True):
      c.execute("SET LOCAL ROLE lajur_pilot_owner")
      c.execute("GRANT EXECUTE ON FUNCTION lajur.akun_pembelian_default77()TO lajur_pilot_identity")
      c.execute("RESET ROLE")
      check("expanded fingerprint detects a forbidden identity grant",c.execute(plan.catalogue_query).fetchone()!=catalogue)
     check("nested ACL rollback restores expanded fingerprint",c.execute(plan.catalogue_query).fetchone()==catalogue)
     with c.transaction(force_rollback=True):
      c.execute("SET LOCAL ROLE lajur_pilot_owner")
      c.execute("UPDATE lajur.migrasi_modul SET sha256=repeat('0',64)WHERE versi=%s",(plan.module,))
      c.execute("RESET ROLE")
      check("bridge refuses a drifted77 marker",c.execute("SELECT lajur.registri_ppn_pasangan75(),lajur.registri_inti_keuangan74()").fetchone()==(None,None))
     check("source composition preserves posted ledger and old76 stays closed",ledger==c.execute("SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal)FROM lajur.jurnal").fetchone()and not source.ready(c))
    phase="source77-rollback"
    check("transaction recovery restores original76 catalogue and function identities",source.ready(c)and functions(c)==old and c.execute("SELECT to_regclass('lajur.profil_akun_pembelian77')").fetchone()==(None,))
    check("registry and ledger unchanged after source77 rollback",registry==c.execute("SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi").fetchall()and ledger==c.execute("SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal)FROM lajur.jurnal").fetchone())
    peers=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname=current_database()AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
    check("no lease or client connection remains",peers==0 and not core.GLOBAL_OWNER.exists())
   print("PURCHASING238_NATIVE="+json.dumps(dict(status="VERIFIED_SOURCE77_BRIDGES_CATALOGUE_AND_TRANSACTION_RECOVERY_ONLY",checks=checks,qa_head=head,baseline=BASE,sql_pins=SQL_PINS,descriptor=plan.descriptor,registry_sha256=plan.registry_sha256,rendered_sha256=plan.rendered_sha256,registry75_body_md5=plan.registry75_body_md5,catalogue_query_sha256=hashlib.sha256(plan.catalogue_query.encode()).hexdigest(),controlled_names=plan.controlled_names,catalogue_fingerprint=catalogue[0],candidate_catalogue=after,function_candidate=normalized,postgres=180007,schema_installed=76,transactional_candidate=77,release_ready=False,beta_changed=False,full_ci=False,pending=["No sealed77 application readiness or migration-driver proof","No business15/7/24 replay; reuse only matching input evidence","No app/API/TLS/browser or registered77 recovery-forward release claim"]),sort_keys=True),flush=True)
 except BaseException as e:
  message=str(e)
  if re.search(r"(?i)password|token|secret|authorization|credential|postgres(?:ql)?://|sslkey|sslcert|private key",message):message="[sensitive diagnostic omitted]"
  print("PURCHASING238_FAILURE="+json.dumps(dict(phase=phase,error_class=type(e).__name__,sqlstate=getattr(e,"sqlstate",None),message=message[:700],passed=checks,release_ready=False)),flush=True);raise
if __name__=="__main__":
 if sys.argv[1:]==["--inside"]:inside()
 elif sys.argv[1:]==["--cleanup"]:cleanup()
 elif not sys.argv[1:]:host()
 else:raise SystemExit("Unsupported action")
