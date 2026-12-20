"""Actual supplier-advance77/typed invoice26 native delta only.
No host, activation, old business suites or application release is invoked.
"""
from __future__ import annotations
import hashlib,importlib.util,io,json,os,re,secrets,subprocess,sys,tarfile,tempfile,time
from pathlib import Path
from uuid import uuid4,UUID
ROOT=Path(__file__).resolve().parents[3]
BASE="61987679d5485f014bedbe7dcd69594394bddddf"
PARENT="4465c118b621b91039902b960084e8f17edb652b"
REPO="hadimulyautama/lajur"
BRANCH="qa/purchasing243-supplier"
PATHS=set([".github/workflows/purchasing243-supplier.yml","rebuild/qa/purchasing243/native.py","rebuild/qa/purchasing243/test_boundary.py","rebuild/qa/purchasing243/README.md","backend/migrations/pending_supplier_advance77.sql","backend/migrations/pending_supplier_advance77_adapters.sql","backend/migrations/pending_purchasing_workflow_policy77.sql","docs/reviews/purchasing243/NATIVE-SCOPE243.md","backend/migrations/pending_supplier_advance77_lot_pin.sql"])
SQL_PINS={"rebuild/migrations/0077_supplier_default_accounts.sql":"15e4c3df54089230ee17693defda0594174eb7a869be39771281361dbfc9e46f","backend/migrations/pending_purchasing_workflow_policy77.sql":"97dd711b3ff93b851b4d94b5ba047f990c4d17fc61696c90284f0b66e60b2bcb","backend/migrations/pending_supplier_advance77.sql":"75f0aac6fd3c3e51870030e5e274d1b929668a7426e2a675052094762da890b1","backend/migrations/pending_supplier_advance77_adapters.sql":"0b8ae7746551be3f5c9d3281d55e0d58210412f25a121ec71c88540fc6cce722","backend/migrations/pending_supplier_advance77_lot_pin.sql":"bac6a2aa901ff9db4716b7966c8f93a3885a50fc7241284f4cda78dbac0bb7b3"}
PINS={"rebuild/Dockerfile.pg-runtime76":"221b8fa570061e26e0ca595887e28021fc8cae4f","rebuild/qa/startup108/native_startup75.py":"458b169fbfc37a16c93a6cc24c2370f7700029df","rebuild/app/startup75.py":"55d2404e2a877013c957715951549ad0c1473534","rebuild/app/startup76.py":"3f9c9883e54d794579020b708a8248c33f1dee9b"}
def need(ok,message):
 if not ok:raise RuntimeError(message)
def run(args,*,timeout=120,env=None):
 r=subprocess.run(args,capture_output=True,text=True,timeout=timeout,env=env)
 need(r.returncode==0,"Fixture subprocess failed: "+args[0]);return r.stdout.strip()
def identity(env):
 run_id,attempt=env.get("GITHUB_RUN_ID",""),env.get("GITHUB_RUN_ATTEMPT","")
 need(run_id.isdigit()and attempt.isdigit(),"Missing run identity")
 stem="lajur-p243-"+run_id+"-"+attempt;return stem,stem+"-data",stem+":qa"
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
 print("PURCHASING243_CLEANUP="+json.dumps(dict(status="VERIFIED",removed=removed)),flush=True)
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
  with tempfile.TemporaryDirectory(prefix="p243-baseline143-")as tmp:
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
  for folder in ("rebuild/tools","rebuild/migrations","rebuild/contracts","rebuild/qa/next108","rebuild/qa/aset_tetap/adjustment108/native","rebuild/qa/startup108","rebuild/qa/purchasing243","backend","docs"):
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
  r=subprocess.run(["docker","exec","--user","postgres","-e","P243_SCOPE=OWNED_ACTIONS_SOCKET_ONLY","-e","P243_HEAD="+head,"-e","P243_RUN="+os.environ["GITHUB_RUN_ID"],"-e","P243_ATTEMPT="+os.environ["GITHUB_RUN_ATTEMPT"],"-e","P243_FIXTURE="+name,name,"python","-B","/qa108/src/rebuild/qa/purchasing243/native.py","--inside"],capture_output=True,text=True,timeout=300)
  for line in r.stdout.splitlines():
   if line.startswith(("PURCHASING243_NATIVE=","PURCHASING243_FAILURE=","PURCHASING243_CATALOGUE=")):print(line,flush=True)
  need(r.returncode==0 and "PURCHASING243_NATIVE="in r.stdout,"Supplier advance243 native delta failed")
 finally:cleanup()
def inside():
 need(os.geteuid()!=0 and os.environ.get("P243_SCOPE")=="OWNED_ACTIONS_SOCKET_ONLY","Wrong owned scope")
 head=os.environ.get("P243_HEAD","");run_id=os.environ.get("P243_RUN","");attempt=os.environ.get("P243_ATTEMPT","")
 need(re.fullmatch("[0-9a-f]{40}",head)and run_id.isdigit()and attempt.isdigit(),"Wrong source identity")
 need(os.environ.get("P243_FIXTURE")=="lajur-p243-"+run_id+"-"+attempt and not any(k.startswith("RAILWAY_")for k in os.environ),"Foreign fixture")
 sys.path[:0]=["/app","/qa108/src/rebuild/tools","/qa108/src/rebuild","/qa108/src/rebuild/qa/startup108"]
 import native_startup75 as setup
 from app import startup75,startup76,migration_ownership_core as core
 from psycopg.types.json import Jsonb
 import concurrent.futures,threading
 checks=[];phase="baseline"
 def check(name,value):
  need(value,name);checks.append(dict(name=name,status="PASS"))
 def actor(role="lajur_pilot_a"):
  c=setup.admin();c.execute("SET SESSION AUTHORIZATION "+role);return c
 def journal_count():
  with setup.admin()as c:return c.execute("SELECT count(*)FROM lajur.jurnal").fetchone()[0]
 def balances():
  with setup.admin()as c:return dict(c.execute("SELECT akun,sum(debit-kredit)::bigint FROM lajur.baris_jurnal WHERE perusahaan_id=%s GROUP BY akun",(company,)).fetchall())
 def prepare(action,data,source=None,event=None):
  event=event or str(uuid4())
  with actor()as c:
   fp=c.execute("SELECT encode(sha256(convert_to(lajur.pratinjau_dp_pemasok77(%s,%s,%s,%s)::text,'UTF8')),'hex')",(event,action,Jsonb(data),source)).fetchone()[0]
  return event,str(uuid4()),fp
 def post(action,data,source=None,prepared=None):
  event,key,fp=prepared or prepare(action,data,source)
  with actor()as c:
   result=c.execute("SELECT lajur.simpan_dp_pemasok77(%s,%s,%s,%s,%s,%s)",(event,key,action,Jsonb(data),source,fp)).fetchone()[0]
  need(str(result)==event,"Wrong canonical receipt")
  return event,key,fp
 def denied(call,codes,part=None):
  try:call()
  except Exception as e:
   state=getattr(e,"sqlstate",None)
   need(state in codes and(part is None or part in str(e)),"Wrong denial "+str(state)+": "+str(e)[:280])
   return
  raise RuntimeError("Expected canonical denial")
 def pool(root,role="lajur_pilot_a",cutoff=None):
  with actor(role)as c:return c.execute("SELECT lajur.baca_dp_pemasok77(%s,%s)",(root,cutoff)).fetchone()[0]
 def advance(amount,revision,label):
  return dict(pemasok=supplier,tanggal=day,jumlah=str(amount),akun_kas="1110",bukti=label,default_revision=revision)
 def invoice(total,quantity,label):
  doc=str(uuid4());items=[dict(produk=product,satuan="pcs",jumlah=quantity,nilai=total)]
  args=(doc,warehouse,supplier,day,day,label,Jsonb(items))
  with actor()as c:
   fp=c.execute("SELECT encode(sha256(convert_to(lajur.snapshot_pembelian_barang(%s,%s,%s,%s,%s,NULL,%s,'P243_AP','QA243 actual invoice',%s)::text,'UTF8')),'hex')",args).fetchone()[0]
   c.execute("SELECT lajur.simpan_pembelian_barang(%s,%s,%s,%s,%s,%s,%s,NULL,%s,'P243_AP','QA243 actual invoice',%s)",(doc,uuid4(),fp,warehouse,supplier,day,day,label,Jsonb(items)))
  with setup.admin()as c:version=c.execute("SELECT versi FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(%s,%s)",(company,doc)).fetchone()[0]
  return doc,version
 def allocation(root,doc,version,amount,label):
  return dict(dp_sumber=root,tagihan26=doc,tagihan_versi=version,tanggal=day,jumlah=str(amount),bukti=label)
 def pay(doc,amount,label):
  pid=str(uuid4());key=str(uuid4())
  with actor()as c:
   fp=c.execute("SELECT encode(sha256(convert_to(lajur.snapshot_pembayaran_pembelian(%s,%s,%s,'1110',%s,%s)::text,'UTF8')),'hex')",(pid,doc,day,amount,label)).fetchone()[0]
   c.execute("SELECT lajur.simpan_pembayaran_pembelian(%s,%s,%s,%s,%s,'1110',%s,%s)",(pid,doc,key,fp,day,amount,label))
  return pid
 try:
  with tempfile.TemporaryDirectory(prefix="p243-")as tmp:
   rootdir=Path(tmp);rootdir.chmod(0o700);core.GLOBAL_OWNER=rootdir/"owner.json";setup.seed()
   startup75.execute75(core,Path("/app/approved75"),rootdir/"s75",str(uuid4()),head)
   startup76.execute76(core,Path("/app/approved76"),rootdir/"s76",str(uuid4()),head)
   with setup.admin()as c:need(c.execute("SHOW server_version_num").fetchone()==("180007",),"Wrong native PostgreSQL")
   if "backend/migrations/pending_supplier_advance77_lot_pin.sql"not in SQL_PINS:
    phase="closed-lot72-source-probe"
    catalogue={}
    with setup.admin()as c:
     before_pin=c.execute("SELECT lajur._pin_instalasi_lot72()").fetchone()[0]
     c.execute("SELECT lajur._kontrak_lot72()")
     before_functions=c.execute("SELECT p.oid::regprocedure::text,encode(sha256(convert_to(p.prosrc,'UTF8')),'hex'),md5(p.prosrc),pg_get_userbyid(p.proowner),p.prosecdef,p.provolatile,p.proconfig,p.proacl::text FROM pg_proc p WHERE p.oid IN('lajur.cek_identitas_stok26(uuid,uuid[],boolean)'::regprocedure,'lajur.cek_kunci_transfer(uuid,uuid[])'::regprocedure)ORDER BY 1").fetchall()
     c.execute("BEGIN")
     for path,digest in SQL_PINS.items():
      source=(ROOT/path).read_bytes();need(hashlib.sha256(source).hexdigest()==digest,"Probe SQL source drift");c.execute(source.decode());c.execute("RESET ROLE")
     after_pin=c.execute("SELECT lajur._pin_bersama_lot72()").fetchone()[0]
     after_map={"_shared":after_pin}
     for module in("opening","purchase","receiving","transfer","conversion","sale","shipment","sales_return","purchase_return"):
      after_map[module]=c.execute("SELECT lajur._pin_sumber_lot72(%s)",(module,)).fetchone()[0]
     need(after_pin=="8b18a311f8c6f449e9a5eb46942a72c731375826a0e5d9a329cf391ee37014ed","Shared probe differs from exact prior candidate")
     changed_keys=sorted(k for k in before_pin if before_pin[k]!=after_map[k])
     need(changed_keys==["_shared","purchase","purchase_return"],"Unexpected source footprint drift "+str(changed_keys))
     after_functions=c.execute("SELECT p.oid::regprocedure::text,encode(sha256(convert_to(p.prosrc,'UTF8')),'hex'),md5(p.prosrc),pg_get_userbyid(p.proowner),p.prosecdef,p.provolatile,p.proconfig,p.proacl::text FROM pg_proc p WHERE p.oid IN('lajur.cek_identitas_stok26(uuid,uuid[],boolean)'::regprocedure,'lajur.cek_kunci_transfer(uuid,uuid[])'::regprocedure)ORDER BY 1").fetchall()
     need(all(b[0]==a[0]and b[3:]==a[3:]for b,a in zip(before_functions,after_functions)),"Metadata probe changed unrelated function attributes")
     need(re.fullmatch("[0-9a-f]{64}",after_pin)and after_pin!=before_pin["_shared"],"Missing controlled catalogue delta")
     c.rollback()
     restored=c.execute("SELECT lajur._pin_instalasi_lot72()").fetchone()[0]
     c.execute("SELECT lajur._kontrak_lot72()")
     need(restored==before_pin and c.execute("SELECT to_regclass('lajur.transaksi_dp_pemasok77')").fetchone()==(None,),"Probe rollback incomplete")
    catalogue=dict(status="VERIFIED_ROLLED_BACK_SOURCE_CAPTURE_NOT_TRANSACTION_QA",qa_head=head,baseline=BASE,sql_pins=SQL_PINS,before_pin=before_pin,after_shared=after_pin,after_pin=after_map,changed_keys=changed_keys,before_functions=before_functions,after_functions=after_functions,rollback_verified=True,release_ready=False)
    print("PURCHASING243_CATALOGUE="+json.dumps(catalogue,sort_keys=True),flush=True)
    raise RuntimeError("HOLD: reviewed static successor72 pin required; no guard bypassed and no transaction cases rerun")
   phase="canonical-fixture-masters"
   with actor()as c:
    company=c.execute("SELECT perusahaan_id FROM lajur.konteks()").fetchone()[0]
    day=c.execute("SELECT(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date::text").fetchone()[0]
    for code,name,kind,normal in[("P243_DP","QA supplier advance","aset","debit"),("P243_DP2","QA changed advance default","aset","debit"),("P243_AP","QA supplier payable","liabilitas","kredit"),("P243_INV","QA inventory","aset","debit"),("P243_HPP","QA COGS","beban","debit")]:
     c.execute("SELECT lajur.buat_rekening(%s,%s,%s,%s,NULL)",(code,name,kind,normal))
    supplier,warehouse,product=[str(uuid4())for _ in range(3)]
    c.execute("SELECT lajur.simpan_kontak(%s,0,%s,%s,'','','','',%s,'',true)",(supplier,["pemasok"],"QA243 supplier",Jsonb(dict(akun_utang="P243_AP"))))
    c.execute("SELECT lajur.simpan_gudang(%s,0,'P243','QA243 warehouse','Area sintetis QA243','',true)",(warehouse,))
    c.execute("SELECT lajur.simpan_produk(%s,0,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",(product,"P243-MATERIAL","QA243 inventory","barang","Bahan baku","","pcs",False,True,None,1,None,None,True,Jsonb([])))
    c.execute("SELECT lajur.simpan_profil_persediaan(%s,0,'P243_INV','P243_HPP',true)",(product,))
   with setup.admin()as c:foreign_before=c.execute("SELECT count(*)FROM lajur.jurnal WHERE perusahaan_id<>%s",(company,)).fetchone()[0]
   phase="compile-new-native-adapter"
   with setup.admin()as c:
    with c.transaction():
     for path,digest in SQL_PINS.items():
      source=(ROOT/path).read_bytes();need(hashlib.sha256(source).hexdigest()==digest,"Candidate SQL drift");c.execute(source.decode());c.execute("RESET ROLE")
   check("new77 actual supplier-source adapter compiles on exact native76",True)
   phase="successor72-pin-remains-fail-closed"
   with setup.admin()as c:
    c.execute("BEGIN")
    definition,source=c.execute("SELECT pg_get_functiondef(oid),prosrc FROM pg_proc WHERE oid='lajur.cek_kunci_transfer(uuid,uuid[])'::regprocedure").fetchone()
    marker="AS $function$"+source+"$function$"
    need(definition.count(marker)==1,"Unknown synthetic guard definition")
    c.execute(definition.replace(marker,"AS $function$"+source+"\n-- QA243 deliberate source drift, never used for financial posting\n$function$"))
    denied(lambda:c.execute("SELECT lajur._kontrak_lot72()"),{"55000"},"Metadata")
    c.rollback()
   with setup.admin()as c:c.execute("SELECT lajur._kontrak_lot72()")
   check("reviewed successor72 rejects unexpected source drift and rollback restores the unchanged guard",True)
   with actor()as c:c.execute("SELECT lajur.simpan_akun_pembelian_default77(%s,0,'P243_DP','P243_AP','QA243 explicit synthetic mapping')",(uuid4(),))
   phase="real-cash-advance-without-order"
   data=advance(200,1,"QA243-bank-payment")
   prepared=post("dp",data);dp=prepared[0]
   b=balances();p=pool(dp)
   check("actual no-PO advance posts one canonical37 cash payment",p["paid_minor"]==200 and p["remaining_minor"]==200 and b.get("1110")==800 and b.get("P243_DP")==200)
   with setup.admin()as c:
    po=c.execute("SELECT count(*)FROM lajur.dokumen_pembelian65 WHERE perusahaan_id=%s",(company,)).fetchone()[0]
    number=c.execute("SELECT mesin FROM lajur.nomor_jurnal37 WHERE(perusahaan_id,jurnal_id)=(%s,%s)",(company,dp)).fetchone()
    claim=c.execute("SELECT jalur,hasil_id FROM lajur.request_aset_kandidat WHERE(perusahaan_id,permintaan_id)=(%s,%s)",(company,prepared[1])).fetchone()
   check("genuine supplier source uses shared62 receipt and typed journal37 identity without fake PO",po==0 and number==("UDP",)and claim==("nonstok",UUID(dp)))
   phase="real-invoice26"
   inv,version=invoice(600,"10","QA243-REAL-INVOICE")
   stale_default=advance(1,1,"QA243-stale-default")
   stale_default_preview=prepare("dp",stale_default)
   with actor()as c:
    c.execute("SELECT lajur.simpan_akun_pembelian_default77(%s,1,'P243_DP2','P243_AP','QA243 new mapping after real payment')",(uuid4(),))
   before=journal_count()
   denied(lambda:post("dp",stale_default,prepared=stale_default_preview),{"40001"},"Default akun berubah")
   check("fresh posting with stale default preview is held without cash or receipt",journal_count()==before)
   stale_policy=advance(1,2,"QA243-stale-policy")
   stale_policy_preview=prepare("dp",stale_policy)
   with actor()as c:
    c.execute("SELECT lajur.simpan_kebijakan_pembelian77(%s,0,true,'QA243 require PO for future posting')",(uuid4(),))
   before=journal_count();post("dp",data,prepared=prepared)
   check("posted advance replay survives changed defaults and Required without duplicate cash",journal_count()==before and balances().get("1110")==800)
   denied(lambda:post("dp",stale_policy,prepared=stale_policy_preview),{"P0003"},"mewajibkan Pemesanan")
   check("Required rejects only new no-PO advance posting",journal_count()==before)
   phase="typed26-allocation-and-cap"
   alloc_data=allocation(dp,inv,version,200,"QA243-ALLOCATE-REAL-INVOICE")
   allocated=post("alokasi",alloc_data);b=balances()
   check("typed allocation consumes frozen historical DP once with no new cash",pool(dp)["remaining_minor"]==0 and b.get("1110")==800 and b.get("P243_DP")==0 and b.get("P243_AP")==-400)
   before=journal_count();post("alokasi",alloc_data,prepared=allocated)
   denied(lambda:prepare("alokasi",allocation(dp,inv,version,1,"QA243-EXCESS")),{"P0003"},"melebihi")
   check("allocation replay and exhausted-source denial create no journal",journal_count()==before)
   denied(lambda:prepare("balik",dict(bukti="QA243-refund-still-allocated"),dp),{"P0003"},"teralokasi")
   check("paid source cannot be refunded while allocated",journal_count()==before)
   phase="invoice-dependency"
   def delete_allocated_invoice():
    rid=str(uuid4())
    with actor()as c:
     fp=c.execute("SELECT encode(sha256(convert_to(lajur.snapshot_hapus_pembelian_barang(%s,%s,'QA243-delete-allocated')::text,'UTF8')),'hex')",(rid,inv)).fetchone()[0]
     c.execute("SELECT lajur.simpan_hapus_pembelian_barang(%s,%s,%s,%s,'QA243-delete-allocated')",(rid,inv,uuid4(),fp))
   denied(delete_allocated_invoice,{"P0003"},"alokasi")
   check("actual invoice26 deletion cannot discard a live allocation",journal_count()==before)
   phase="canonical27-instalments"
   denied(lambda:pay(inv,401,"QA243-overpay-after-DP"),{"P0003"},"melebihi")
   pay(inv,100,"QA243-first-instalment");pay(inv,300,"QA243-final-instalment")
   b=balances()
   check("canonical27 respects DP cap and two instalments settle the genuine invoice",b.get("1110")==400 and b.get("P243_INV")==600 and b.get("P243_AP")==0 and b.get("P243_DP")==0 and b.get("P243_DP2",0)==0)
   main_oracle=dict(cash=400,inventory=600,payable=0,advance=0,category="Barang",route="Direct",paidDP=200,instalments=[100,300])
   phase="foreign-company-and-ACL"
   denied(lambda:pool(dp,"lajur_pilot_b"),{"P0002"})
   with setup.admin()as c:
    raw=c.execute("SELECT has_table_privilege('lajur_pilot_a','lajur.transaksi_dp_pemasok77','SELECT,INSERT,UPDATE,DELETE')").fetchone()[0]
    identity=c.execute("SELECT has_function_privilege('lajur_pilot_identity','lajur.simpan_dp_pemasok77(uuid,uuid,text,jsonb,uuid,text)','EXECUTE')").fetchone()[0]
    automation=c.execute("SELECT has_function_privilege('lajur_automation_executor','lajur.simpan_dp_pemasok77(uuid,uuid,text,jsonb,uuid,text)','EXECUTE')").fetchone()[0]
   check("source stays company-scoped without raw identity or automation privilege",not raw and not identity and not automation)
   phase="race-on-one-real-invoice-cap"
   with actor()as c:c.execute("SELECT lajur.simpan_kebijakan_pembelian77(%s,1,false,'QA243 restore Optional in synthetic fixture')",(uuid4(),))
   inv2,ver2=invoice(300,"5","QA243-RACE-REAL-INVOICE")
   dp2=post("dp",advance(200,2,"QA243-race-source-A"))[0]
   dp3=post("dp",advance(200,2,"QA243-race-source-B"))[0]
   commands=[allocation(d,inv2,ver2,200,"QA243-race-"+str(n))for n,d in enumerate((dp2,dp3))]
   prepareds=[prepare("alokasi",d)for d in commands];barrier=threading.Barrier(2)
   def race(i):
    barrier.wait(timeout=5)
    try:post("alokasi",commands[i],prepared=prepareds[i]);return dict(index=i,status="posted")
    except Exception as e:
     need(getattr(e,"sqlstate",None)in{"P0003","40001"},"Unexpected race error "+str(getattr(e,"sqlstate",None))+": "+str(e)[:250])
     return dict(index=i,status="held",sqlstate=getattr(e,"sqlstate",None))
   before=journal_count()
   with concurrent.futures.ThreadPoolExecutor(max_workers=2)as ex:race_results=list(ex.map(race,[0,1]))
   check("two real connections cannot allocate400 against one remaining300 invoice",sorted(x["status"]for x in race_results)==["held","posted"]and journal_count()==before+1)
   loser=(dp2,dp3)[next(x["index"]for x in race_results if x["status"]=="held")]
   phase="canonical-unallocated-refund"
   before=journal_count();refunded=post("balik",dict(bukti="QA243 genuine unused advance refund"),loser)
   check("unused advance reverses once through canonical37 while retaining original",pool(loser)["reversed"]is True and pool(loser)["remaining_minor"]==0 and journal_count()==before+1)
   before=journal_count();post("balik",dict(bukti="QA243 genuine unused advance refund"),loser,prepared=refunded)
   check("refund nonce replay does not credit cash twice",journal_count()==before)
   pay(inv2,100,"QA243 race invoice final settlement")
   phase="independent-final-ledger"
   b=balances()
   with setup.admin()as c:
    invalid=c.execute("SELECT count(*)FROM(SELECT perusahaan_id,jurnal_id FROM lajur.baris_jurnal GROUP BY perusahaan_id,jurnal_id HAVING sum(debit-kredit)<>0)s").fetchone()[0]
    b_rows=c.execute("SELECT count(*)FROM lajur.jurnal WHERE perusahaan_id<>%s",(company,)).fetchone()[0]
    claims=c.execute("SELECT count(*)FROM lajur.transaksi_dp_pemasok77 e LEFT JOIN lajur.request_aset_kandidat r ON(r.perusahaan_id,r.permintaan_id,r.hasil_id)=(e.perusahaan_id,e.permintaan_id,e.id)WHERE r.hasil_id IS NULL").fetchone()[0]
    peers=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname=current_database()AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
   check("independent auxiliary fixture ends cash100 inventory900 DP0 AP0 balanced",b.get("1110")==100 and b.get("P243_INV")==900 and b.get("P243_DP")==0 and b.get("P243_DP2")==0 and b.get("P243_AP")==0 and invalid==0)
   check("failed races leave no orphan receipt, foreign posting or connection",claims==0 and b_rows==foreign_before and peers==0 and not core.GLOBAL_OWNER.exists())
   print("PURCHASING243_NATIVE="+json.dumps(dict(status="VERIFIED_NATIVE_DIRECT_GOODS_ADVANCE_TYPED26_ONLY_NOT_APP_RELEASE",checks=checks,qa_head=head,baseline=BASE,postgres=180007,schema_installed=76,unregistered77=True,main_oracle=main_oracle,race=race_results,application_24_verified=0,full_ci=False,beta_changed=False,release_ready=False,pending=["application/host/Beranda and final24 routes","source37/report/cutoff/return completeness and final77 seal/recovery","asset before-invoice recognition/adoption still separate"]),sort_keys=True),flush=True)
 except BaseException as e:
  message=str(e)
  if re.search(r"(?i)password|token|secret|authorization|credential|postgres(?:ql)?://|sslkey|sslcert|private key",message):message="[sensitive diagnostic omitted]"
  print("PURCHASING243_FAILURE="+json.dumps(dict(phase=phase,error_class=type(e).__name__,sqlstate=getattr(e,"sqlstate",None),message=message[:800],passed=checks,release_ready=False)),flush=True);raise
if __name__=="__main__":
 if sys.argv[1:]==["--inside"]:inside()
 elif sys.argv[1:]==["--cleanup"]:cleanup()
 elif not sys.argv[1:]:host()
 else:raise SystemExit("Wrong scope")
