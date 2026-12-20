"""One new G1 goods financial route on an owned public/base143 PG18.7 fixture.
No old metadata suite, private fixture transport, app host or release is invoked.
"""
from __future__ import annotations
import hashlib,importlib.util,io,json,os,re,secrets,subprocess,sys,tarfile,tempfile,time
from pathlib import Path
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[3]
BASE="61987679d5485f014bedbe7dcd69594394bddddf"
PARENT="9ea44c8ea5f72fce00c42836fe018bc34e250e91"
REPO="hadimulyautama/lajur"
BRANCH="qa/purchasing233-financial"
PATHS={".github/workflows/purchasing233-financial.yml","rebuild/qa/purchasing233/native.py","rebuild/qa/purchasing233/test_boundary.py","rebuild/qa/purchasing233/README.md"}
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
 stem="lajur-p233-"+run_id+"-"+attempt;return stem,stem+"-data",stem+":qa"
def boundary(env,event):
 pr=event.get("pull_request",{})
 need(env.get("GITHUB_ACTIONS")=="true"and env.get("RUNNER_ENVIRONMENT")=="github-hosted","Genuine public hosted runner required")
 need(env.get("GITHUB_EVENT_NAME")=="pull_request"and event.get("action")in{"opened","synchronize","reopened"},"Wrong event")
 need(env.get("GITHUB_REPOSITORY")==REPO,"Wrong repository")
 for repo in (event.get("repository",{}),pr.get("head",{}).get("repo",{})):
  need(repo.get("full_name")==REPO and repo.get("private")is False,"Wrong public repository")
 need(pr.get("base",{}).get("sha")==PARENT and pr.get("base",{}).get("ref")=="qa/purchasing228-defaults","Wrong reviewed G1 parent")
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
 print("PURCHASING233_CLEANUP="+json.dumps(dict(status="VERIFIED",removed=removed)),flush=True)
def host():
 head=boundary(os.environ,json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text()))
 need(run(["git","rev-parse","HEAD"])==head and run(["git","rev-parse","HEAD^"])==PARENT,"Wrong ancestry")
 need(set(run(["git","diff","--name-only",PARENT,head]).splitlines())==PATHS,"Only four reviewed new QA files allowed")
 for p,blob in PINS.items():need(run(["git","rev-parse",head+":"+p])==blob,"Baseline installer changed")
 for p,digest in SQL_PINS.items():need(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==digest,"G1 product SQL changed")
 name,volume,image=identity(os.environ)
 for kind,target in (("container",name),("volume",volume),("image",image)):
  need(subprocess.run(["docker",kind,"inspect",target],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode!=0,"Prior resources require reconciliation")
 try:
  with tempfile.TemporaryDirectory(prefix="p233-baseline143-")as tmp:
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
  for folder in ("rebuild/tools","rebuild/migrations","rebuild/contracts","rebuild/qa/next108","rebuild/qa/aset_tetap/adjustment108/native","rebuild/qa/startup108","rebuild/qa/purchasing233","backend","docs"):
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
  r=subprocess.run(["docker","exec","--user","postgres","-e","P233_SCOPE=OWNED_ACTIONS_SOCKET_ONLY","-e","P233_HEAD="+head,"-e","P233_RUN="+os.environ["GITHUB_RUN_ID"],"-e","P233_ATTEMPT="+os.environ["GITHUB_RUN_ATTEMPT"],"-e","P233_FIXTURE="+name,name,"python","-B","/qa108/src/rebuild/qa/purchasing233/native.py","--inside"],capture_output=True,text=True,timeout=300)
  for line in r.stdout.splitlines():
   if line.startswith(("PURCHASING233_NATIVE=","PURCHASING233_FAILURE=")):print(line,flush=True)
  need(r.returncode==0 and "PURCHASING233_NATIVE="in r.stdout,"New financial delta failed")
 finally:cleanup()
def inside():
 need(os.geteuid()!=0 and os.environ.get("P233_SCOPE")=="OWNED_ACTIONS_SOCKET_ONLY","Wrong owned scope")
 head=os.environ.get("P233_HEAD","");run_id=os.environ.get("P233_RUN","");attempt=os.environ.get("P233_ATTEMPT","")
 need(re.fullmatch("[0-9a-f]{40}",head)and run_id.isdigit()and attempt.isdigit(),"Wrong fixture head")
 need(os.environ.get("P233_FIXTURE")=="lajur-p233-"+run_id+"-"+attempt and not any(k.startswith("RAILWAY_")for k in os.environ),"Foreign fixture")
 sys.path[:0]=["/app","/qa108/src/rebuild/tools","/qa108/src/rebuild","/qa108/src/rebuild/qa/startup108"]
 import native_startup75 as setup
 from app import startup75,startup76,migration_ownership_core as core
 from psycopg import sql
 from psycopg.types.json import Jsonb
 checks=[];phase="baseline"
 def check(name,value):need(value,name);checks.append(dict(name=name,status="PASS"))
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
  with tempfile.TemporaryDirectory(prefix="p233-")as tmp:
   root=Path(tmp);root.chmod(0o700);core.GLOBAL_OWNER=root/"owner.json";setup.seed()
   startup75.execute75(core,Path("/app/approved75"),root/"s75",str(uuid4()),head);startup76.execute76(core,Path("/app/approved76"),root/"s76",str(uuid4()),head)
   with setup.admin()as c:
    need(c.execute("SHOW server_version_num").fetchone()==("180007",),"Wrong PostgreSQL")
    with c.transaction():
     c.execute("SET LOCAL ROLE lajur_pilot_owner")
     for p,h in SQL_PINS.items():
      need(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h,"SQL drift");c.execute((ROOT/p).read_text())
   phase="master"
   with actor()as c:
    company=c.execute("SELECT perusahaan_id FROM lajur.konteks()").fetchone()[0]
    day=c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date::text").fetchone()[0]
    for code,name,kind,normal in [("P233_DP","QA paid supplier deposit","aset","debit"),("P233_DP2","QA alternate deposit","aset","debit"),("P233_AP","QA supplier payable","liabilitas","kredit"),("P233_GRNI","QA goods received unbilled","liabilitas","kredit"),("P233_INV","QA inventory","aset","debit"),("P233_HPP","QA COGS","beban","debit")]:
     c.execute("SELECT lajur.buat_rekening(%s,%s,%s,%s,NULL)",(code,name,kind,normal))
    c.execute("SELECT lajur.simpan_akun_pembelian_default77(%s,0,'P233_DP','P233_AP','QA explicit mapping')",(uuid4(),))
    supplier,warehouse,product,line,order=[str(uuid4())for _ in range(5)]
    c.execute("SELECT lajur.simpan_kontak(%s,0,%s,%s,'','','','',%s,'',true)",(supplier,["pemasok"],"QA synthetic supplier",Jsonb(dict(akun_utang="P233_AP"))))
    c.execute("SELECT lajur.simpan_gudang(%s,0,'P233','QA warehouse','Area sintetis QA233','',true)",(warehouse,))
    c.execute("SELECT lajur.simpan_produk(%s,0,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",(product,"P233-BAHAN","QA source material","barang","Bahan baku","","pcs",False,True,None,1,None,None,True,Jsonb([])))
    c.execute("SELECT lajur.simpan_profil_persediaan(%s,0,'P233_INV','P233_HPP',true)",(product,))
   phase="order"
   raw=dict(tujuan="stok",pemasok=supplier,tanggal=day,berlaku_sampai="",nomor_pemasok="",termin="",referensi="QA233 paid DP source",pesan="",item=[dict(id=line,produk=product,nama="QA source material",jenis="",merek="",model="",spesifikasi="",deskripsi="",jumlah="10",satuan="pcs",harga="1",produk_revisi="1",mode_pajak="tanpa_pajak",pajak_id="",versi_pajak="")])
   with actor()as c:
    fp=c.execute("SELECT encode(sha256(convert_to(lajur.pratinjau_dokumen_pengadaan67(%s,0,'pesanan',%s,NULL)::text,'UTF8')),'hex')",(order,Jsonb(raw))).fetchone()[0]
    raw["_pratinjau"]=fp;c.execute("SELECT lajur.simpan_dokumen_pembelian65(%s,%s,%s,0,'buat','pesanan',%s,NULL,'')",(order,uuid4(),uuid4(),Jsonb(raw)))
   source=read("order",order_id=order)
   check("public Order reader carries reviewed company defaults",source["purchase_defaults"]["advance_account"]["value"]=="P233_DP"and source["source"]["revision"]==1)
   phase="advance"
   dp,event,key=[str(uuid4())for _ in range(3)]
   p=dict(company_id=str(company),request_id=key,event_id=event,document_id=dp,revision=0,kind="advance",action="create",source=dict(order=source["source"],advance=None,invoice=None),reason="",fingerprint=None,input=dict(date=day,amount_minor="200",cash_account="1110",advance_account="P233_DP",reference="QA actually paid deposit"))
   ack,preview=execute(p,"pratinjau_uang_muka_pembelian70","simpan_uang_muka_pembelian70")
   detail=read("detail",id=dp)
   check("canonical financial writer posts paid DP once",detail["summary"]["remaining_minor"]=="200"and preview["cash_change_minor"]=="-200")
   before=journal_facts()
   with actor()as c:
    c.execute("SELECT lajur.simpan_akun_pembelian_default77(%s,1,'P233_DP2','P233_AP','QA changed future default')",(uuid4(),))
    replay=c.execute("SELECT lajur.simpan_uang_muka_pembelian70(%s)",(Jsonb(p),)).fetchone()[0]
   check("known financial nonce replays before changed default lookup",replay["document_id"]==dp and replay["replayed"]is True and journal_facts()==before)
   phase="stale-account"
   stale=json.loads(json.dumps(p));stale.update(document_id=str(uuid4()),event_id=str(uuid4()),request_id=str(uuid4()),fingerprint=None);stale["input"]["amount_minor"]="50"
   with actor()as c:stale["fingerprint"]=c.execute("SELECT lajur.pratinjau_uang_muka_pembelian70(%s)",(Jsonb(stale),)).fetchone()[0]["fingerprint"]
   try:
    with actor()as c:c.execute("SELECT lajur.simpan_uang_muka_pembelian70(%s)",(Jsonb(stale),))
   except Exception as e:need(getattr(e,"sqlstate",None)=="40001","Unexpected stale financial-account denial")
   else:raise RuntimeError("Stale financial account accepted")
   check("new stale financial command is denied without a journal",journal_facts()==before)
   phase="tenant"
   denied=False
   with setup.admin()as c:
    c.execute("SET SESSION AUTHORIZATION lajur_pilot_b")
    own_company=c.execute("SELECT perusahaan_id FROM lajur.konteks()").fetchone()[0]
    foreign_query=dict(company_id=str(own_company),id=dp,order_id=None,document_kind=None,account_kind=None,q="",page=1,per_page=20)
    try:c.execute("SELECT lajur.baca_uang_muka_pembelian70('detail',%s)",(Jsonb(foreign_query),))
    except Exception as e:need(getattr(e,"sqlstate",None)=="P0002","Unexpected foreign detail denial");denied=True
   check("tenant B public detail cannot read A paid deposit",denied)
   with setup.admin()as c:
    balances=dict(c.execute("SELECT b.akun,sum(b.debit-b.kredit)::bigint FROM lajur.baris_jurnal b WHERE b.perusahaan_id=%s GROUP BY b.akun",(company,)).fetchall())
    invalid=c.execute("SELECT count(*)FROM(SELECT perusahaan_id,jurnal_id FROM lajur.baris_jurnal GROUP BY perusahaan_id,jurnal_id HAVING sum(debit-kredit)<>0)x").fetchone()[0]
    peers=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname=current_database()AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
   check("independent opening1000 minus cash200 equals cash800 and DP200",balances.get("1110")==800 and balances.get("P233_DP")==200 and invalid==0)
   check("all new financial fixture connections released",peers==0)
   print("PURCHASING233_NATIVE="+json.dumps(dict(status="VERIFIED_ONE_GOODS_PAID_DP_AND_NONCE_DELTA",checks=checks,qa_head=head,postgres=180007,schema_installed=76,pending_candidate=77,release_ready=False,beta_changed=False,full_ci=False,pending=["24 full Goods/Asset routes not run","No invoice/allocation/payment/return positive claim in this delta","No successor77 seal, actual API/TLS/browser or recovery claim"]),sort_keys=True),flush=True)
 except BaseException as e:
  message=str(e)
  if re.search(r"(?i)password|token|secret|authorization|credential|postgres(?:ql)?://|sslkey|sslcert|private key",message):message="[sensitive diagnostic omitted]"
  print("PURCHASING233_FAILURE="+json.dumps(dict(phase=phase,error_class=type(e).__name__,sqlstate=getattr(e,"sqlstate",None),message=message[:700],passed=checks,release_ready=False)),flush=True);raise
if __name__=="__main__":
 if sys.argv[1:]==["--inside"]:inside()
 elif sys.argv[1:]==["--cleanup"]:cleanup()
 elif not sys.argv[1:]:host()
 else:raise SystemExit("Unsupported action")
