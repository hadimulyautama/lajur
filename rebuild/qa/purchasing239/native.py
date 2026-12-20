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
BRANCH="qa/purchasing239-readiness"
PATHS={".github/workflows/purchasing239-readiness.yml","rebuild/qa/purchasing239/native.py","rebuild/qa/purchasing239/test_boundary.py","rebuild/qa/purchasing239/README.md","backend/migrations/pending_purchase_default_guards77.sql","rebuild/tools/purchasing77_source.py","rebuild/contracts/purchasing237_catalogue.json","rebuild/app/purchasing77_startup.py","rebuild/app/next110_startup.py","rebuild/app/purchasing77_reference.json","rebuild/app/purchasing77_registry.sql"}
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
 stem="lajur-p239-"+run_id+"-"+attempt;return stem,stem+"-data",stem+":qa"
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
 print("PURCHASING239_CLEANUP="+json.dumps(dict(status="VERIFIED",removed=removed)),flush=True)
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
  with tempfile.TemporaryDirectory(prefix="p239-baseline143-")as tmp:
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
  for folder in ("rebuild/tools","rebuild/migrations","rebuild/contracts","rebuild/qa/next108","rebuild/qa/aset_tetap/adjustment108/native","rebuild/qa/startup108","rebuild/qa/purchasing239","backend","docs"):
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
  # Overlay only the four reviewed metadata files, never the host or installer.
  for p in ("purchasing77_startup.py","next110_startup.py","purchasing77_reference.json","purchasing77_registry.sql"):
   run(["docker","cp",str(ROOT/"rebuild/app"/p),name+":/app/app/"+p])
  r=subprocess.run(["docker","exec","--user","postgres","-e","P239_SCOPE=OWNED_ACTIONS_SOCKET_ONLY","-e","P239_HEAD="+head,"-e","P239_RUN="+os.environ["GITHUB_RUN_ID"],"-e","P239_ATTEMPT="+os.environ["GITHUB_RUN_ATTEMPT"],"-e","P239_FIXTURE="+name,name,"python","-B","/qa108/src/rebuild/qa/purchasing239/native.py","--inside"],capture_output=True,text=True,timeout=300)
  for line in r.stdout.splitlines():
   if line.startswith(("PURCHASING239_NATIVE=","PURCHASING239_FAILURE=")):print(line,flush=True)
  need(r.returncode==0 and "PURCHASING239_NATIVE="in r.stdout,"New source77 metadata delta failed")
 finally:cleanup()
def inside():
 need(os.geteuid()!=0 and os.environ.get("P239_SCOPE")=="OWNED_ACTIONS_SOCKET_ONLY","Wrong owned scope")
 head=os.environ.get("P239_HEAD","");run_id=os.environ.get("P239_RUN","");attempt=os.environ.get("P239_ATTEMPT","")
 need(re.fullmatch("[0-9a-f]{40}",head)and run_id.isdigit()and attempt.isdigit(),"Wrong fixture head")
 need(os.environ.get("P239_FIXTURE")=="lajur-p239-"+run_id+"-"+attempt and not any(k.startswith("RAILWAY_")for k in os.environ),"Foreign fixture")
 sys.path[:0]=["/app","/qa108/src/rebuild/tools","/qa108/src/rebuild","/qa108/src/rebuild/qa/startup108"]
 import native_startup75 as setup
 from app import startup75,startup76,migration_ownership_core as core,next110_startup as source,purchasing77_startup as extension,financial_startup74 as financial
 from psycopg import sql,AsyncConnection
 from psycopg.types.json import Jsonb
 import asyncio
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
 def actor():
  c=setup.admin();c.execute("SET SESSION AUTHORIZATION lajur_pilot_a");return c
 def execute(command,preview,apply):
  with actor()as c:p=c.execute("SELECT lajur."+preview+"(%s)",(Jsonb(command),)).fetchone()[0]
  command["fingerprint"]=p["fingerprint"]
  with actor()as c:ack=c.execute("SELECT lajur."+apply+"(%s)",(Jsonb(command),)).fetchone()[0]
  return ack,p
 def read(kind,**kw):
  q=dict(company_id=str(company),id=None,order_id=None,document_kind=None,account_kind=None,q="",page=1,per_page=20)|kw
  with actor()as c:return c.execute("SELECT lajur.baca_uang_muka_pembelian70(%s,%s)",(kind,Jsonb(q))).fetchone()[0]
 def journal_facts():
  with setup.admin()as c:return c.execute("SELECT count(*),coalesce(sum(b.debit-b.kredit),0)FROM lajur.jurnal j LEFT JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)").fetchone()
 try:
  with tempfile.TemporaryDirectory(prefix="p239-")as tmp:
   root=Path(tmp);root.chmod(0o700);core.GLOBAL_OWNER=root/"owner.json";setup.seed()
   startup75.execute75(core,Path("/app/approved75"),root/"s75",str(uuid4()),head);startup76.execute76(core,Path("/app/approved76"),root/"s76",str(uuid4()),head)
   with setup.admin()as c:
    need(c.execute("SHOW server_version_num").fetchone()==("180007",),"Wrong PostgreSQL")
    need(source.pinned()and extension.pinned()and source.ready(c),"Exact source76 plus closed77 source contracts required")
    before=functions(c)
    journal_before=journal_facts()
    def role_state():
     result={}
     for role in roles:
      with setup.admin()as x:
       x.execute(sql.SQL("SET SESSION AUTHORIZATION {}").format(sql.Identifier(role)))
       try:result[role]=dict(ready=source.ready(x))
       except Exception as e:
        need(getattr(e,"sqlstate",None)in{"42501"},"Unexpected metadata access failure")
        result[role]=dict(sqlstate=e.sqlstate)
     return result
    baseline_roles=role_state()
    phase="registered77"
    import purchasing77_source as composer
    plan=composer.compose();composer.verify(plan)
    with c.transaction():
     c.execute(plan.source_sql);c.execute("RESET ROLE")
    check("actual metadata entry chain accepts only the sealed registered77",source.ready(c)and financial.ready(c)and extension.ready(c)and extension.feature_ready(c))
    check("public-principal metadata capabilities retain baseline parity",role_state()==baseline_roles)
    system_expected=source.expected_system_catalogue(c)
    system_query=next(q for q,p,e in extension.catalogue_checks()if hashlib.sha256(q.encode()).hexdigest()==source.prior.SYSTEM_QUERY_SHA)
    check("System catalogue expectation follows the same registered77 chain",financial.expected_system_catalogue(c)==system_expected and c.execute(system_query).fetchone()==(system_expected,))
    async def async_metadata():
     async with await AsyncConnection.connect("host=/var/run/postgresql dbname=postgres user=postgres",autocommit=True)as ac:
      return await source.async_ready(ac),await financial.async_ready(ac)
    check("real async PostgreSQL metadata entry chains agree",asyncio.run(async_metadata())==(True,True))
    with c.transaction(force_rollback=True):
     c.execute("SET LOCAL ROLE lajur_pilot_owner")
     c.execute("GRANT EXECUTE ON FUNCTION lajur.akun_pembelian_default77()TO lajur_pilot_identity");c.execute("RESET ROLE")
     check("all readiness chains reject a forbidden identity grant",not source.ready(c)and not financial.ready(c)and not extension.feature_ready(c))
    with c.transaction(force_rollback=True):
     c.execute("SET LOCAL ROLE lajur_pilot_owner")
     c.execute("UPDATE lajur.migrasi_modul SET sha256=repeat('0',64)WHERE versi=%s",(plan.module,));c.execute("RESET ROLE")
     check("all readiness chains reject a changed77 marker",not source.ready(c)and not financial.ready(c)and not extension.feature_ready(c))
    check("negative fixtures restore77 readiness without touching existing journals",source.ready(c)and journal_facts()==journal_before)
   phase="master"
   with actor()as c:
    company=c.execute("SELECT perusahaan_id FROM lajur.konteks()").fetchone()[0]
    day=c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date::text").fetchone()[0]
    for code,name,kind,normal in [("P239_DP","QA paid supplier deposit","aset","debit"),("P239_DP2","QA alternate deposit","aset","debit"),("P239_AP","QA supplier payable","liabilitas","kredit"),("P239_GRNI","QA goods received unbilled","liabilitas","kredit"),("P239_INV","QA inventory","aset","debit"),("P239_HPP","QA COGS","beban","debit")]:
     c.execute("SELECT lajur.buat_rekening(%s,%s,%s,%s,NULL)",(code,name,kind,normal))
    c.execute("SELECT lajur.simpan_akun_pembelian_default77(%s,0,'P239_DP','P239_AP','QA explicit mapping')",(uuid4(),))
    supplier,warehouse,product,line,order=[str(uuid4())for _ in range(5)]
    c.execute("SELECT lajur.simpan_kontak(%s,0,%s,%s,'','','','',%s,'',true)",(supplier,["pemasok"],"QA synthetic supplier",Jsonb(dict(akun_utang="P239_AP"))))
    c.execute("SELECT lajur.simpan_gudang(%s,0,'P239','QA warehouse','Area sintetis QA239','',true)",(warehouse,))
    c.execute("SELECT lajur.simpan_produk(%s,0,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",(product,"P239-BAHAN","QA source material","barang","Bahan baku","","pcs",False,True,None,1,None,None,True,Jsonb([])))
    c.execute("SELECT lajur.simpan_profil_persediaan(%s,0,'P239_INV','P239_HPP',true)",(product,))
   phase="order"
   raw=dict(tujuan="stok",pemasok=supplier,tanggal=day,berlaku_sampai="",nomor_pemasok="",termin="",referensi="QA239 paid DP source",pesan="",item=[dict(id=line,produk=product,nama="QA source material",jenis="",merek="",model="",spesifikasi="",deskripsi="",jumlah="10",satuan="pcs",harga="1",produk_revisi="1",mode_pajak="tanpa_pajak",pajak_id="",versi_pajak="")])
   with actor()as c:
    fp=c.execute("SELECT encode(sha256(convert_to(lajur.pratinjau_dokumen_pengadaan67(%s,0,'pesanan',%s,NULL)::text,'UTF8')),'hex')",(order,Jsonb(raw))).fetchone()[0]
    raw["_pratinjau"]=fp;c.execute("SELECT lajur.simpan_dokumen_pembelian65(%s,%s,%s,0,'buat','pesanan',%s,NULL,'')",(order,uuid4(),uuid4(),Jsonb(raw)))
   order_view=read("order",order_id=order)
   check("public Order reader carries reviewed company defaults",order_view["purchase_defaults"]["advance_account"]["value"]=="P239_DP"and order_view["source"]["revision"]==1)
   phase="advance"
   dp,event,key=[str(uuid4())for _ in range(3)]
   p=dict(company_id=str(company),request_id=key,event_id=event,document_id=dp,revision=0,kind="advance",action="create",source=dict(order=order_view["source"],advance=None,invoice=None),reason="",fingerprint=None,input=dict(date=day,amount_minor="200",cash_account="1110",advance_account="P239_DP",reference="QA actually paid deposit"))
   ack,preview=execute(p,"pratinjau_uang_muka_pembelian70","simpan_uang_muka_pembelian70")
   detail=read("detail",id=dp)
   check("canonical financial writer posts paid DP once",detail["summary"]["remaining_minor"]=="200"and preview["cash_change_minor"]=="-200")
   phase="registered77-financial"
   with setup.admin()as c:
    balances=dict(c.execute("SELECT b.akun,sum(b.debit-b.kredit)::bigint FROM lajur.baris_jurnal b WHERE b.perusahaan_id=%s GROUP BY b.akun",(company,)).fetchall())
    invalid=c.execute("SELECT count(*)FROM(SELECT perusahaan_id,jurnal_id FROM lajur.baris_jurnal GROUP BY perusahaan_id,jurnal_id HAVING sum(debit-kredit)<>0)x").fetchone()[0]
    check("registered77 paid-DP delta preserves cash800 DP200 and journal balance",balances.get("1110")==800 and balances.get("P239_DP")==200 and invalid==0)
    check("registered77 readiness remains valid after actual canonical posting",source.ready(c)and financial.ready(c))
    peers=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname=current_database()AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
    check("all registered77 test connections and leases released",peers==0 and not core.GLOBAL_OWNER.exists())
   print("PURCHASING239_NATIVE="+json.dumps(dict(status="VERIFIED_REGISTERED77_METADATA_DISPATCH_AND_ONE_PAID_DP_ONLY",checks=checks,qa_head=head,baseline=BASE,registry_sha256=plan.registry_sha256,rendered_sha256=plan.rendered_sha256,principal_baseline=baseline_roles,system_expected=system_expected,postgres=180007,fixture_schema=77,release_ready=False,beta_changed=False,full_ci=False,pending=["No app/API/TLS/browser","No sealed77 installer, startup image or recovery-forward release proof","24 full Goods/Asset routes and Beranda mounting remain pending"]),sort_keys=True),flush=True)
 except BaseException as e:
  message=str(e)
  if re.search(r"(?i)password|token|secret|authorization|credential|postgres(?:ql)?://|sslkey|sslcert|private key",message):message="[sensitive diagnostic omitted]"
  print("PURCHASING239_FAILURE="+json.dumps(dict(phase=phase,error_class=type(e).__name__,sqlstate=getattr(e,"sqlstate",None),message=message[:700],passed=checks,release_ready=False)),flush=True);raise
if __name__=="__main__":
 if sys.argv[1:]==["--inside"]:inside()
 elif sys.argv[1:]==["--cleanup"]:cleanup()
 elif not sys.argv[1:]:host()
 else:raise SystemExit("Unsupported action")
