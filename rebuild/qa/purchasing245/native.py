"""Actual receipt-asset77/typed invoice26 native delta only.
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
BRANCH="qa/purchasing245-asset"
PATHS=set([".github/workflows/purchasing245-asset.yml","rebuild/qa/purchasing245/native.py","rebuild/qa/purchasing245/test_boundary.py","rebuild/qa/purchasing245/README.md","backend/migrations/pending_purchasing_workflow_policy77.sql","backend/migrations/pending_asset_unbilled_basis77.sql","backend/migrations/pending_asset_unbilled77.sql","backend/migrations/pending_asset_unbilled77_adapters.sql","docs/reviews/purchasing245/NATIVE-SCOPE245.md","backend/migrations/pending_purchase_default_guards77.sql","backend/migrations/pending_purchase_defaults_reader77.sql"])
SQL_PINS={"rebuild/migrations/0077_supplier_default_accounts.sql":"15e4c3df54089230ee17693defda0594174eb7a869be39771281361dbfc9e46f","backend/migrations/pending_purchase_default_guards77.sql":"73c16a24b353acc969ae3e87ac174b8fe60c4cb036e91f4d31a85d4135b9c142","backend/migrations/pending_purchase_defaults_reader77.sql":"9722b69f16b5624df42edd3c4b788aa2198222a57b40c53625cf00219eb86306","backend/migrations/pending_purchasing_workflow_policy77.sql":"97dd711b3ff93b851b4d94b5ba047f990c4d17fc61696c90284f0b66e60b2bcb","backend/migrations/pending_asset_unbilled_basis77.sql":"d59f2af980aa99704e2fda4ef1dbce8247fe309f1e6173e163eb446813e56378","backend/migrations/pending_asset_unbilled77.sql":"f7466105c0cdc9d31ace0551ec45682530f11872bc9144c52c70c94182223ec8","backend/migrations/pending_asset_unbilled77_adapters.sql":"579171dc57e15b9e304f89c3e2ebc6e2e5afea92ab78bb76e3fa4666d72240b6"}
PINS={"rebuild/Dockerfile.pg-runtime76":"221b8fa570061e26e0ca595887e28021fc8cae4f","rebuild/qa/startup108/native_startup75.py":"458b169fbfc37a16c93a6cc24c2370f7700029df","rebuild/app/startup75.py":"55d2404e2a877013c957715951549ad0c1473534","rebuild/app/startup76.py":"3f9c9883e54d794579020b708a8248c33f1dee9b"}
def need(ok,message):
 if not ok:raise RuntimeError(message)
def run(args,*,timeout=120,env=None):
 r=subprocess.run(args,capture_output=True,text=True,timeout=timeout,env=env)
 need(r.returncode==0,"Fixture subprocess failed: "+args[0]);return r.stdout.strip()
def identity(env):
 run_id,attempt=env.get("GITHUB_RUN_ID",""),env.get("GITHUB_RUN_ATTEMPT","")
 need(run_id.isdigit()and attempt.isdigit(),"Missing run identity")
 stem="lajur-p245-"+run_id+"-"+attempt;return stem,stem+"-data",stem+":qa"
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
 print("PURCHASING245_CLEANUP="+json.dumps(dict(status="VERIFIED",removed=removed)),flush=True)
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
  with tempfile.TemporaryDirectory(prefix="p245-baseline143-")as tmp:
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
  for folder in ("rebuild/tools","rebuild/migrations","rebuild/contracts","rebuild/qa/next108","rebuild/qa/aset_tetap/adjustment108/native","rebuild/qa/startup108","rebuild/qa/purchasing245","backend","docs"):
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
  r=subprocess.run(["docker","exec","--user","postgres","-e","P245_SCOPE=OWNED_ACTIONS_SOCKET_ONLY","-e","P245_HEAD="+head,"-e","P245_RUN="+os.environ["GITHUB_RUN_ID"],"-e","P245_ATTEMPT="+os.environ["GITHUB_RUN_ATTEMPT"],"-e","P245_FIXTURE="+name,name,"python","-B","/qa108/src/rebuild/qa/purchasing245/native.py","--inside"],capture_output=True,text=True,timeout=300)
  for line in r.stdout.splitlines():
   if line.startswith(("PURCHASING245_NATIVE=","PURCHASING245_FAILURE=","PURCHASING245_CATALOGUE=")):print(line,flush=True)
  need(r.returncode==0 and "PURCHASING245_NATIVE="in r.stdout,"Supplier advance245 native delta failed")
 finally:cleanup()
def inside():
 need(os.geteuid()!=0 and os.environ.get("P245_SCOPE")=="OWNED_ACTIONS_SOCKET_ONLY","Wrong owned scope")
 head=os.environ.get("P245_HEAD","");run_id=os.environ.get("P245_RUN","");attempt=os.environ.get("P245_ATTEMPT","")
 need(re.fullmatch("[0-9a-f]{40}",head)and run_id.isdigit()and attempt.isdigit(),"Wrong source identity")
 need(os.environ.get("P245_FIXTURE")=="lajur-p245-"+run_id+"-"+attempt and not any(k.startswith("RAILWAY_")for k in os.environ),"Foreign fixture")
 sys.path[:0]=["/app","/qa108/src/rebuild/tools","/qa108/src/rebuild","/qa108/src/rebuild/qa/startup108"]
 import native_startup75 as setup
 from app import startup75,startup76,migration_ownership_core as core
 from psycopg.types.json import Jsonb
 import concurrent.futures,threading
 checks=[];phase="baseline"
 def check(name,value):need(value,name);checks.append(dict(name=name,status="PASS"))
 def actor(role="lajur_pilot_a"):
  c=setup.admin();c.execute("SET SESSION AUTHORIZATION "+role);return c
 def count_journals():
  with setup.admin()as c:return c.execute("SELECT count(*)FROM lajur.jurnal").fetchone()[0]
 def balances(cutoff=None):
  with setup.admin()as c:return dict(c.execute("SELECT b.akun,sum(b.debit-b.kredit)::bigint FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id)WHERE b.perusahaan_id=%s AND(%s::date IS NULL OR j.tanggal<=%s::date)GROUP BY b.akun",(company,cutoff,cutoff)).fetchall())
 def denied(call,codes,part=None):
  try:call()
  except Exception as e:
   need(getattr(e,"sqlstate",None)in codes and(part is None or part in str(e)),"Wrong denial "+str(getattr(e,"sqlstate",None))+": "+str(e)[:300]);return
  raise RuntimeError("Expected source denial")
 def doc_and_receipt(label,day):
  doc,line,unit,receipt=[str(uuid4())for _ in range(4)]
  raw=dict(pemasok=supplier,tanggal=day,berlaku_sampai="",nomor_pemasok="",termin="",referensi=label,pesan="",item=[dict(id=line,produk="",nama="QA245 equipment",jenis="Peralatan",merek="",model="",spesifikasi="",deskripsi="",jumlah="1",satuan="pcs",harga="6")])
  handover=dict(tanggal=day,tanggal_penguasaan=day,nomor_bukti=label+"-BAST",referensi="QA245 actual controlled receipt",penguasaan="terverifikasi",unit=[dict(id=unit,item=line,jumlah="1",serial=label,lokasi="Area sintetis QA245")])
  with actor()as c:
   c.execute("SELECT lajur.simpan_dokumen_pembelian65(%s,%s,%s,0,'buat','pembelian',%s,NULL,'')",(doc,uuid4(),uuid4(),Jsonb(raw)))
   c.execute("SELECT lajur.simpan_penerimaan_pembelian65(%s,%s,%s,1,0,'catat',%s)",(doc,receipt,uuid4(),Jsonb(handover)))
  return dict(doc=doc,line=line,unit=unit,receipt=receipt,day=day,label=label)
 def root_args(f):
  return(f["doc"],f["receipt"],1,1,f["day"],"tanpa_ppn_biaya_bunga","P245_GRNI",Jsonb([dict(line_id=f["line"],asset_account="P245_ASSET")]),1,"QA245 approved estimate "+f["label"])
 def preview_root(f):
  with actor()as c:return c.execute("SELECT encode(sha256(convert_to(lajur.pratinjau_serah_terima_aset77(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)::text,'UTF8')),'hex')",root_args(f)).fetchone()[0]
 def recognize(f,key,fp):
  with actor()as c:return str(c.execute("SELECT lajur.simpan_serah_terima_aset77(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",(key,*root_args(f),fp)).fetchone()[0])
 def read_root(f,cutoff,role="lajur_pilot_a"):
  with actor(role)as c:return c.execute("SELECT lajur.baca_serah_terima_aset77(%s,%s)",(f["doc"],cutoff)).fetchone()[0]
 def prepare_finance(f,action,data,event=None):
  event=event or str(uuid4())
  with actor()as c:fp=c.execute("SELECT encode(sha256(convert_to(lajur.pratinjau_keuangan_pembelian65(%s,%s,%s,%s,NULL)::text,'UTF8')),'hex')",(f["doc"],event,action,Jsonb(data))).fetchone()[0]
  return event,str(uuid4()),fp
 def finance(f,action,data,prepared=None):
  event,key,fp=prepared or prepare_finance(f,action,data)
  with actor()as c:result=str(c.execute("SELECT lajur.simpan_keuangan_pembelian65(%s,%s,%s,%s,%s,NULL,%s)",(f["doc"],event,key,action,Jsonb(data),fp)).fetchone()[0])
  need(result==event,"Wrong canonical65 receipt");return event,key,fp
 def invoice_data(f,price,reference):
  return dict(tanggal=today,tanggal_tagihan=today,nomor_tagihan=reference,penerimaan=f["receipt"],scope_pajak="tanpa_ppn_biaya_bunga",biaya="0",bunga="0",akun_utang="P245_AP",akun_dp="P245_DP",item=[dict(id=f["line"],harga=price,akun_aset="P245_ASSET")],bukti=reference)
 try:
  with tempfile.TemporaryDirectory(prefix="p245-")as tmp:
   rootdir=Path(tmp);rootdir.chmod(0o700);core.GLOBAL_OWNER=rootdir/"owner.json";setup.seed()
   startup75.execute75(core,Path("/app/approved75"),rootdir/"s75",str(uuid4()),head)
   startup76.execute76(core,Path("/app/approved76"),rootdir/"s76",str(uuid4()),head)
   with setup.admin()as c:
    need(c.execute("SHOW server_version_num").fetchone()==("180007",),"Wrong PostgreSQL")
    original_pin=c.execute("SELECT lajur._pin_instalasi_lot72()").fetchone()[0]
    with c.transaction():
     for path,digest in SQL_PINS.items():
      raw=(ROOT/path).read_bytes();need(hashlib.sha256(raw).hexdigest()==digest,"Candidate SQL drift");c.execute(raw.decode());c.execute("RESET ROLE")
    c.execute("SELECT lajur._kontrak_lot72()")
    need(c.execute("SELECT lajur._pin_instalasi_lot72()").fetchone()[0]==original_pin,"Unrelated lot pins changed")
   check("unbilled adapter compiles on actual76 without weakening existing lot guard",True)
   phase="fixture-masters"
   with actor()as c:
    company=c.execute("SELECT perusahaan_id FROM lajur.konteks()").fetchone()[0]
    today,yesterday=c.execute("SELECT CURRENT_DATE::text,(CURRENT_DATE-1)::text").fetchone()
    for code,name,kind,normal in[("P245_DP","QA advance","aset","debit"),("P245_AP","QA actual invoice payable","liabilitas","kredit"),("P245_ASSET","QA equipment","aset","debit"),("P245_GRNI","QA receipt accrual","liabilitas","kredit")]:
     c.execute("SELECT lajur.buat_rekening(%s,%s,%s,%s,NULL)",(code,name,kind,normal))
    c.execute("SELECT lajur.simpan_akun_pembelian_default77(%s,0,'P245_DP','P245_AP','QA245 explicit synthetic defaults')",(uuid4(),))
    supplier=str(uuid4())
    c.execute("SELECT lajur.simpan_kontak(%s,0,%s,%s,'','','','',%s,'',true)",(supplier,["pemasok"],"QA245 actual supplier",Jsonb(dict(akun_utang="P245_AP"))))
   with setup.admin()as c:foreign_before=c.execute("SELECT count(*)FROM lajur.jurnal WHERE perusahaan_id<>%s",(company,)).fetchone()[0]
   main=doc_and_receipt("QA245-MAIN",today)
   phase="genuine-paid-advance-prerequisite"
   dp=finance(main,"dp",dict(tanggal=today,jumlah="200",akun_kas="1110",akun_dp="P245_DP",bukti="QA245 actual paid advance"))[0]
   phase="concurrent-receipt-recognition"
   fp=preview_root(main);keys=[str(uuid4()),str(uuid4())];barrier=threading.Barrier(2);before=count_journals()
   def race(i):
    barrier.wait(timeout=5)
    try:result=recognize(main,keys[i],fp);need(result==main["receipt"],"Wrong receipt");return dict(index=i,status="posted")
    except Exception as e:
     need(getattr(e,"sqlstate",None)in{"P0003","40001"},"Unexpected recognition race "+str(getattr(e,"sqlstate",None))+": "+str(e)[:250])
     return dict(index=i,status="held",sqlstate=getattr(e,"sqlstate",None))
   with concurrent.futures.ThreadPoolExecutor(max_workers=2)as ex:race_results=list(ex.map(race,[0,1]))
   check("two connections recognize one receipt once with one canonical unit journal",sorted(x["status"]for x in race_results)==["held","posted"]and count_journals()==before+1)
   winner=keys[next(x["index"]for x in race_results if x["status"]=="posted")]
   b=balances();root=read_root(main,today)
   with setup.admin()as c:
    assets=c.execute("SELECT id FROM lajur.aset_register WHERE perusahaan_id=%s",(company,)).fetchall()
    invoices=c.execute("SELECT count(*)FROM lajur.invoice_pembelian_aset65 WHERE perusahaan_id=%s",(company,)).fetchone()[0]
    po=c.execute("SELECT count(*)FROM lajur.dokumen_pembelian65 WHERE perusahaan_id=%s AND jenis='pesanan'",(company,)).fetchone()[0]
    nullable=c.execute("SELECT bool_and(nomor_tagihan IS NULL AND tanggal_tagihan IS NULL)FROM lajur.perolehan_nonstok_kandidat WHERE perusahaan_id=%s",(company,)).fetchone()[0]
   asset_before=assets[0][0]if len(assets)==1 else None
   check("real handover recognizes asset600 and GRNI600 before any invoice without fake PO",b.get("1110")==800 and b.get("P245_DP")==200 and b.get("P245_ASSET")==600 and b.get("P245_GRNI")==-600 and b.get("P245_AP",0)==0 and len(assets)==1 and invoices==0 and po==0 and nullable and root["unbilled_minor"]==600)
   before=count_journals();need(recognize(main,winner,fp)==main["receipt"],"Wrong recognition replay")
   check("identical receipt replay adds no asset or journal",count_journals()==before)
   phase="actual-invoice-adoption"
   data=invoice_data(main,"6","QA245-REAL-INVOICE");prepared=prepare_finance(main,"akui",data)
   changed=dict(data,item=[dict(id=main["line"],harga="6.5",akun_aset="P245_ASSET")])
   before=count_journals();denied(lambda:finance(main,"akui",changed,prepared),{"P0003"},"berubah")
   check("stale invoice preview rejects before any accrual reversal or new posting",count_journals()==before and read_root(main,today)["unbilled_minor"]==600)
   adopted=finance(main,"akui",data,prepared);b=balances()
   with setup.admin()as c:assets_after=c.execute("SELECT id FROM lajur.aset_register WHERE perusahaan_id=%s",(company,)).fetchall()
   check("real invoice adopts existing asset identity and replaces GRNI600 with AP600 atomically",assets_after==[(asset_before,)]and b.get("P245_ASSET")==600 and b.get("P245_GRNI")==0 and b.get("P245_AP")==-600 and b.get("1110")==800 and read_root(main,today)["unbilled_minor"]==0)
   before=count_journals();finance(main,"akui",data,adopted)
   check("same invoice replay does not reverse receipt or recognize asset again",count_journals()==before)
   phase="one-paid-DP-and-existing-instalments"
   before_cash=balances().get("1110")
   finance(main,"alokasi",dict(tanggal=today,jumlah="200",dp_sumber=dp,bukti="QA245 existing DP allocation"))
   check("existing paid advance is allocated once without another cash draw",balances().get("P245_DP")==0 and balances().get("P245_AP")==-400 and balances().get("1110")==before_cash)
   denied(lambda:finance(main,"alokasi",dict(tanggal=today,jumlah="1",dp_sumber=dp,bukti="QA245 overallocated source")),{"P0003"})
   finance(main,"bayar",dict(tanggal=today,jumlah="100",akun_kas="1110",bukti="QA245 first instalment"))
   finance(main,"bayar",dict(tanggal=today,jumlah="300",akun_kas="1110",bukti="QA245 final instalment"))
   b=balances()
   check("primary A12 native receipt-before-invoice ends cash400 asset600 DP0 AP0 GRNI0",b.get("1110")==400 and b.get("P245_ASSET")==600 and b.get("P245_DP")==0 and b.get("P245_AP")==0 and b.get("P245_GRNI")==0)
   primary_oracle=dict(cash=400,asset=600,advance=0,payable=0,unbilled=0,assets=1,paid_advance=200,instalments=[100,300],invoice=600,receipt_basis=600)
   phase="historical-cutoff-and-price-variance"
   aux=doc_and_receipt("QA245-HISTORY",yesterday)
   auxfp=preview_root(aux);auxkey=str(uuid4());recognize(aux,auxkey,auxfp)
   prior=balances(yesterday)
   check("genuine backdated receipt in an open period contributes asset600 GRNI600 at its own date",prior.get("P245_ASSET")==600 and prior.get("P245_GRNI")==-600 and read_root(aux,yesterday)["unbilled_minor"]==600)
   finance(aux,"akui",invoice_data(aux,"6.5","QA245-HISTORY-REAL-INVOICE"))
   prior_after=balances(yesterday);now=balances()
   check("adoption and actual price variance preserve the earlier cutoff and original journal",prior_after==prior and read_root(aux,yesterday)["unbilled_minor"]==600 and read_root(aux,today)["unbilled_minor"]==0 and now.get("P245_ASSET")==1250 and now.get("P245_GRNI")==0 and now.get("P245_AP")==-650 and now.get("1110")==400)
   phase="policy-and-tenant-boundaries"
   future=doc_and_receipt("QA245-FUTURE-REQUIRED",today)
   future_fp=preview_root(future);future_key=str(uuid4())
   with actor()as c:c.execute("SELECT lajur.simpan_kebijakan_pembelian77(%s,0,true,'QA245 require real PO for future posting')",(uuid4(),))
   before=count_journals()
   denied(lambda:recognize(future,future_key,future_fp),{"P0003"},"Pemesanan asli")
   check("Required rejects a fresh receipt posting with an older Optional preview",count_journals()==before)
   recognize(main,winner,fp);finance(main,"akui",data,adopted)
   check("old committed receipt and invoice replay survive future Required without duplication",count_journals()==before)
   denied(lambda:read_root(main,today,"lajur_pilot_b"),{"P0002"})
   with setup.admin()as c:
    raw=c.execute("SELECT has_table_privilege('lajur_pilot_a','lajur.pengakuan_serah_terima77','SELECT,INSERT,UPDATE,DELETE')").fetchone()[0]
    automation=c.execute("SELECT has_function_privilege('lajur_automation_executor','lajur.simpan_serah_terima_aset77(uuid,uuid,uuid,integer,integer,date,text,text,jsonb,integer,text,text)','EXECUTE')").fetchone()[0]
    identity=c.execute("SELECT has_function_privilege('lajur_pilot_identity','lajur.simpan_serah_terima_aset77(uuid,uuid,uuid,integer,integer,date,text,text,jsonb,integer,text,text)','EXECUTE')").fetchone()[0]
    invalid=c.execute("SELECT count(*)FROM(SELECT perusahaan_id,jurnal_id FROM lajur.baris_jurnal GROUP BY perusahaan_id,jurnal_id HAVING sum(debit-kredit)<>0)s").fetchone()[0]
    deps=c.execute("SELECT count(*)FROM lajur.entry_susut_kandidat WHERE perusahaan_id=%s",(company,)).fetchone()[0]
    plans=c.execute("SELECT count(*)FROM lajur.rencana_susut_aset_kandidat WHERE perusahaan_id=%s",(company,)).fetchone()[0]
    nassets=c.execute("SELECT count(*)FROM lajur.aset_register WHERE perusahaan_id=%s",(company,)).fetchone()[0]
    foreign_after=c.execute("SELECT count(*)FROM lajur.jurnal WHERE perusahaan_id<>%s",(company,)).fetchone()[0]
    ctx=c.execute("SELECT(SELECT count(*)FROM lajur.konteks_adopsi_serah77)+(SELECT count(*)FROM lajur.konteks_pembelian_anak65)").fetchone()[0]
    peers=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname=current_database()AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
   check("tenant and privilege boundaries preserve raw identity and automation isolation",not raw and not automation and not identity and foreign_before==foreign_after)
   check("two real assets have zero automatic depreciation and balanced journals",deps==0 and plans==0 and nassets==2 and invalid==0)
   check("all failed attempts leave no context, connection or owner fixture claim",ctx==0 and peers==0 and not core.GLOBAL_OWNER.exists())
   print("PURCHASING245_NATIVE="+json.dumps(dict(status="VERIFIED_NATIVE_UNBILLED_ASSET_ADOPTION_ONLY_NOT_APP_RELEASE",qa_head=head,baseline=BASE,postgres=180007,schema_installed=76,unregistered77=True,checks=checks,race=race_results,primary_oracle=primary_oracle,auxiliary_oracle=dict(cash=400,assets=1250,payable=650,unbilled=0,assets_count=2,receipt_estimate=600,actual_invoice=650),application_24_verified=0,full_ci=False,beta_changed=False,release_ready=False,pending=["final 24 app routes/host/Beranda","closed-source-period and closed-target-period delta, correction/return and activated-depreciation adoption","final77 combined seal/install/reader/worker/recovery"]),sort_keys=True),flush=True)
 except BaseException as e:
  message=str(e)
  if re.search(r"(?i)password|token|secret|authorization|credential|postgres(?:ql)?://|sslkey|sslcert|private key",message):message="[sensitive diagnostic omitted]"
  print("PURCHASING245_FAILURE="+json.dumps(dict(phase=phase,error_class=type(e).__name__,sqlstate=getattr(e,"sqlstate",None),message=message[:900],passed=checks,release_ready=False)),flush=True);raise
if __name__=="__main__":
 if sys.argv[1:]==["--inside"]:inside()
 elif sys.argv[1:]==["--cleanup"]:cleanup()
 elif not sys.argv[1:]:host()
 else:raise SystemExit("Wrong scope")
