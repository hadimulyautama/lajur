"""New direct-asset canonical path and typed read-only procurement sources.
No product host, activation, old business suites or release is invoked.
"""
from __future__ import annotations
import hashlib,importlib.util,io,json,os,re,secrets,subprocess,sys,tarfile,tempfile,time
from pathlib import Path
from uuid import uuid4,UUID
ROOT=Path(__file__).resolve().parents[3]
BASE="61987679d5485f014bedbe7dcd69594394bddddf"
PARENT="4465c118b621b91039902b960084e8f17edb652b"
REPO="hadimulyautama/lajur"
BRANCH="qa/purchasing240-contract"
PATHS={".github/workflows/purchasing240-contract.yml","rebuild/qa/purchasing240/native.py","rebuild/qa/purchasing240/test_boundary.py","rebuild/qa/purchasing240/README.md","backend/migrations/pending_purchase_default_guards77.sql","backend/migrations/pending_purchasing_source_bridge77.sql","rebuild/app/purchasing_bridge240.py","rebuild/tests/test_purchasing_bridge240.py","docs/reviews/purchasing240/CANONICAL-CONTRACT240.md"}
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
 stem="lajur-p240-"+run_id+"-"+attempt;return stem,stem+"-data",stem+":qa"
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
 print("PURCHASING240_CLEANUP="+json.dumps(dict(status="VERIFIED",removed=removed)),flush=True)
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
 for path,pin in {"backend/migrations/pending_purchasing_source_bridge77.sql":"75a53b34b3b1e6a1102ce12679dec1d8cd95515a0314b955ff1923b0ed4f2d0c","rebuild/app/purchasing_bridge240.py":"e5e1f3f45a85e2076b8f50fce69faed02d0d73cbdf061a9e8ad62070132f29c8"}.items():need(hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==pin,"New contract source changed")
 name,volume,image=identity(os.environ)
 for kind,target in (("container",name),("volume",volume),("image",image)):
  need(subprocess.run(["docker",kind,"inspect",target],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode!=0,"Prior resources require reconciliation")
 try:
  with tempfile.TemporaryDirectory(prefix="p240-baseline143-")as tmp:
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
  for folder in ("rebuild/tools","rebuild/migrations","rebuild/contracts","rebuild/qa/next108","rebuild/qa/aset_tetap/adjustment108/native","rebuild/qa/startup108","rebuild/qa/purchasing240","backend","docs"):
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
  r=subprocess.run(["docker","exec","--user","postgres","-e","P240_SCOPE=OWNED_ACTIONS_SOCKET_ONLY","-e","P240_HEAD="+head,"-e","P240_RUN="+os.environ["GITHUB_RUN_ID"],"-e","P240_ATTEMPT="+os.environ["GITHUB_RUN_ATTEMPT"],"-e","P240_FIXTURE="+name,name,"python","-B","/qa108/src/rebuild/qa/purchasing240/native.py","--inside"],capture_output=True,text=True,timeout=300)
  for line in r.stdout.splitlines():
   if line.startswith(("PURCHASING240_NATIVE=","PURCHASING240_FAILURE=")):print(line,flush=True)
  need(r.returncode==0 and "PURCHASING240_NATIVE="in r.stdout,"New source77 metadata delta failed")
 finally:cleanup()
def inside():
 need(os.geteuid()!=0 and os.environ.get("P240_SCOPE")=="OWNED_ACTIONS_SOCKET_ONLY","Wrong owned scope")
 head=os.environ.get("P240_HEAD","");run_id=os.environ.get("P240_RUN","");attempt=os.environ.get("P240_ATTEMPT","")
 need(re.fullmatch("[0-9a-f]{40}",head)and run_id.isdigit()and attempt.isdigit(),"Wrong fixture head")
 need(os.environ.get("P240_FIXTURE")=="lajur-p240-"+run_id+"-"+attempt and not any(k.startswith("RAILWAY_")for k in os.environ),"Foreign fixture")
 sys.path[:0]=["/app","/qa108/src/rebuild/tools","/qa108/src/rebuild","/qa108/src/rebuild/qa/startup108"]
 import native_startup75 as setup
 from app import startup75,startup76,migration_ownership_core as core
 from psycopg import sql,AsyncConnection
 from psycopg.types.json import Jsonb
 import asyncio
 checks=[];phase="baseline"
 def check(name,value):need(value,name);checks.append(dict(name=name,status="PASS"))
 def actor():
  c=setup.admin();c.execute("SET SESSION AUTHORIZATION lajur_pilot_a");return c
 def journal_count():
  with setup.admin()as c:return c.execute("SELECT count(*)FROM lajur.jurnal").fetchone()[0]
 def finance(action,data):
  event,key=str(uuid4()),str(uuid4())
  with actor()as c:
   fp=c.execute("SELECT encode(sha256(convert_to(lajur.pratinjau_keuangan_pembelian65(%s,%s,%s,%s,NULL)::text,'UTF8')),'hex')",(doc,event,action,Jsonb(data))).fetchone()[0]
   c.execute("SELECT lajur.simpan_keuangan_pembelian65(%s,%s,%s,%s,%s,NULL,%s)",(doc,event,key,action,Jsonb(data),fp))
  return event,key,fp
 def read(kind,event,revision=1):
  with actor()as c:return c.execute("SELECT lajur.baca_sumber_pengadaan77(%s,%s,%s,%s)",(kind,doc,event,revision)).fetchone()[0]

 try:
  with tempfile.TemporaryDirectory(prefix="p240-")as tmp:
   root=Path(tmp);root.chmod(0o700);core.GLOBAL_OWNER=root/"owner.json";setup.seed()
   startup75.execute75(core,Path("/app/approved75"),root/"s75",str(uuid4()),head);startup76.execute76(core,Path("/app/approved76"),root/"s76",str(uuid4()),head)
   with setup.admin()as c:
    need(c.execute("SHOW server_version_num").fetchone()==("180007",),"Wrong PostgreSQL")
    with c.transaction():
     c.execute("SET LOCAL ROLE lajur_pilot_owner")
     for path,digest in SQL_PINS.items():
      raw=(ROOT/path).read_bytes();need(hashlib.sha256(raw).hexdigest()==digest,"Source drift");c.execute(raw.decode())
     c.execute((ROOT/"backend/migrations/pending_purchasing_source_bridge77.sql").read_text())
     c.execute("RESET ROLE")
   phase="direct-asset-document"
   with actor()as c:
    company=c.execute("SELECT perusahaan_id FROM lajur.konteks()").fetchone()[0]
    day=c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date::text").fetchone()[0]
    for code,name,kind,normal in[("P240_DP","QA supplier advance","aset","debit"),("P240_AP","QA supplier payable","liabilitas","kredit"),("P240_ASSET","QA equipment","aset","debit"),("P240_GRNI","QA unbilled liability","liabilitas","kredit")]:
     c.execute("SELECT lajur.buat_rekening(%s,%s,%s,%s,NULL)",(code,name,kind,normal))
    c.execute("SELECT lajur.simpan_akun_pembelian_default77(%s,0,'P240_DP','P240_AP','QA explicit mapping')",(uuid4(),))
    supplier,doc,line,unit=[str(uuid4())for _ in range(4)]
    c.execute("SELECT lajur.simpan_kontak(%s,0,%s,%s,'','','','',%s,'',true)",(supplier,["pemasok"],"QA240 actual supplier",Jsonb(dict(akun_utang="P240_AP"))))
    raw=dict(pemasok=supplier,tanggal=day,berlaku_sampai="",nomor_pemasok="",termin="",referensi="QA240 direct asset purchase",pesan="",item=[dict(id=line,produk="",nama="QA240 equipment",jenis="Peralatan",merek="",model="",spesifikasi="",deskripsi="",jumlah="1",satuan="pcs",harga="6")])
    c.execute("SELECT lajur.simpan_dokumen_pembelian65(%s,%s,%s,0,'buat','pembelian',%s,NULL,'')",(doc,uuid4(),uuid4(),Jsonb(raw)))
   phase="real-paid-DP-without-PO"
   dp,key,fp=finance("dp",dict(tanggal=day,jumlah="200",akun_kas="1110",akun_dp="P240_DP",bukti="QA240 actual supplier payment"))
   advance=read("advance",dp)
   check("direct65 source is an actually paid200 deposit with no PO",advance["kind"]=="paid_advance65"and advance["posted"]is True and advance["remaining_minor"]=="200"and advance["real_order_id"]is None)
   before=journal_count()
   with actor()as c:
    replay=c.execute("SELECT lajur.simpan_keuangan_pembelian65(%s,%s,%s,'dp',%s,NULL,%s)",(doc,dp,key,Jsonb(dict(tanggal=day,jumlah="200",akun_kas="1110",akun_dp="P240_DP",bukti="QA240 actual supplier payment")),fp)).fetchone()[0]
   check("same direct-asset paid-DP nonce posts once",str(replay)==dp and journal_count()==before)
   phase="real-handover-before-invoice"
   receipt=str(uuid4())
   handover=dict(tanggal=day,tanggal_penguasaan=day,nomor_bukti="QA240-BAST",referensi="QA240 real controlled receipt",penguasaan="terverifikasi",unit=[dict(id=unit,item=line,jumlah="1",serial="QA240-ONE",lokasi="Area sintetis QA240")])
   with actor()as c:c.execute("SELECT lajur.simpan_penerimaan_pembelian65(%s,%s,%s,1,0,'catat',%s)",(doc,receipt,uuid4(),Jsonb(handover)))
   receipt_facts=read("handover",receipt)
   expected_asset=str(__import__("uuid").UUID(hashlib.md5(("lajur/pembelian65/asset/"+str(company)+"/"+doc+"/"+unit).encode()).hexdigest()))
   check("real receipt preserves65 asset identity without inventing an invoice",receipt_facts["invoice_present"]is False and receipt_facts["units"][0]["asset_id"]==expected_asset and receipt_facts["units"][0]["recognized"]is False)
   check("tax and valuation absent from source remain explicit unresolved bindings",receipt_facts["tax_scope"]=="requires_explicit_binding"and receipt_facts["valuation_port_required"]is True and receipt_facts["activates_depreciation"]is False)
   with setup.admin()as c:
    no_po=c.execute("SELECT count(*)FROM lajur.dokumen_pembelian65 WHERE perusahaan_id=%s AND jenis='pesanan'",(company,)).fetchone()[0]
    assets_before=c.execute("SELECT count(*)FROM lajur.aset_register WHERE perusahaan_id=%s",(company,)).fetchone()[0]
   check("no synthetic PO or fake capitalisation used to cover receipt-only gap",no_po==0 and assets_before==0)
   phase="real-invoice-and-existing-canonical-adoption-boundary"
   inv,_,_=finance("akui",dict(tanggal=day,tanggal_tagihan=day,nomor_tagihan="QA240-REAL-INVOICE",penerimaan=receipt,scope_pajak="tanpa_ppn_biaya_bunga",biaya="0",bunga="0",akun_utang="P240_AP",akun_dp="P240_DP",item=[dict(id=line,harga="6",akun_aset="P240_ASSET")],bukti="QA240 actual invoice acknowledgement"))
   invoice=read("invoice",inv)
   check("real65 invoice resolves a typed actual event without a fake69 version",invoice["kind"]=="invoice_asset65"and invoice["event_id"]==inv and invoice["posted"]is True and invoice["remaining_minor"]=="600"and invoice["order_id"]is None)
   import importlib.util
   path=ROOT/"rebuild/app/purchasing_bridge240.py";spec=importlib.util.spec_from_file_location("bridge240",path);model=importlib.util.module_from_spec(spec);sys.modules[spec.name]=model;spec.loader.exec_module(model)
   from datetime import date
   def envelope(x):
    return dict(ref=model.Ref(x["company_id"],x["kind"],x["document_id"],x["event_id"],x["revision"]),allowed_kinds={x["kind"]},supplier=x["supplier_id"],currency=x["currency"],date=date.fromisoformat(x["date"]),current=x["current"],posted=x["posted"],remaining_minor=int(x["remaining_minor"]),accounts_valid=x["accounts_valid"],**({"advance_account":x["advance_account"]}if"advance_account"in x else{"payable_account":x["payable_account"]}))
   plan=model.allocate_paid_advance(envelope(advance),envelope(invoice),200,date.fromisoformat(day),date.fromisoformat(day),period_open=True)
   check("new contract plans only DrAP200 CrDP200 from the real no-PO source pair",[(x.account,x.debit,x.credit)for x in plan.legs]==[("P240_AP",200,0),("P240_DP",0,200)]and not plan.creates_order and not plan.creates_invoice and plan.cash_change_minor==0)
   phase="canonical65-allocation-and27-instalments"
   finance("alokasi",dict(tanggal=day,jumlah="200",dp_sumber=dp,bukti="QA240 actual allocation"))
   check("canonical65 allocation consumes paidDP once and leaves AP400",read("advance",dp)["remaining_minor"]=="0"and read("invoice",inv)["remaining_minor"]=="400")
   finance("bayar",dict(tanggal=day,jumlah="100",akun_kas="1110",bukti="QA240 first instalment"))
   check("canonical27 first instalment leaves AP300",read("invoice",inv)["remaining_minor"]=="300")
   finance("bayar",dict(tanggal=day,jumlah="300",akun_kas="1110",bukti="QA240 final instalment"))
   check("canonical27 final instalment settles AP",read("invoice",inv)["remaining_minor"]=="0")
   phase="source-isolation"
   denied=False
   with setup.admin()as c:
    c.execute("SET SESSION AUTHORIZATION lajur_pilot_b")
    try:c.execute("SELECT lajur.baca_sumber_pengadaan77('advance',%s,%s,1)",(doc,dp))
    except Exception as e:need(getattr(e,"sqlstate",None)=="P0002","Wrong tenant denial");denied=True
   check("public source producer rejects a foreign company",denied)
   with actor()as c:
    try:c.execute("SELECT lajur.baca_sumber_pengadaan77('invoice',%s,%s,2)",(doc,inv))
    except Exception as e:need(getattr(e,"sqlstate",None)=="P0003","Wrong stale-version denial")
    else:raise RuntimeError("Stale invoice version was accepted")
   check("typed invoice event/revision drift is held",True)
   with setup.admin()as c:
    balances=dict(c.execute("SELECT akun,sum(debit-kredit)::bigint FROM lajur.baris_jurnal WHERE perusahaan_id=%s GROUP BY akun",(company,)).fetchall())
    assets=c.execute("SELECT id FROM lajur.aset_register WHERE perusahaan_id=%s",(company,)).fetchall()
    depreciation=c.execute("SELECT count(*)FROM lajur.entry_susut_kandidat WHERE perusahaan_id=%s",(company,)).fetchone()[0]
    invalid=c.execute("SELECT count(*)FROM(SELECT perusahaan_id,jurnal_id FROM lajur.baris_jurnal GROUP BY perusahaan_id,jurnal_id HAVING sum(debit-kredit)<>0)x").fetchone()[0]
    peers=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname=current_database()AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
   check("independent final balances cash400 asset600 DP0 AP0 and one canonical asset",balances.get("1110")==400 and balances.get("P240_ASSET")==600 and balances.get("P240_DP")==0 and balances.get("P240_AP")==0 and assets==[(UUID(expected_asset),)]and invalid==0)
   check("depreciation stays unstarted and connections released",depreciation==0 and peers==0 and not core.GLOBAL_OWNER.exists())
   print("PURCHASING240_NATIVE="+json.dumps(dict(status="VERIFIED_ONE_DIRECT_ASSET_DP_RECEIPT_REAL_INVOICE_ALLOCATION_INSTALMENTS_AND_SOURCE_CONTRACT_ONLY",checks=checks,qa_head=head,baseline=BASE,postgres=180007,schema_installed=76,pending77_unregistered=True,release_ready=False,beta_changed=False,full_ci=False,pending=["receipt-only asset recognition/adoption ports are not implemented","supplier-only goods advance and typed direct-goods invoice allocation are not implemented","24 journeys, host/Beranda, installer and recovery remain open"]),sort_keys=True),flush=True)
 except BaseException as e:
  message=str(e)
  if re.search(r"(?i)password|token|secret|authorization|credential|postgres(?:ql)?://|sslkey|sslcert|private key",message):message="[sensitive diagnostic omitted]"
  print("PURCHASING240_FAILURE="+json.dumps(dict(phase=phase,error_class=type(e).__name__,sqlstate=getattr(e,"sqlstate",None),message=message[:700],passed=checks,release_ready=False)),flush=True);raise
if __name__=="__main__":
 if sys.argv[1:]==["--inside"]:inside()
 elif sys.argv[1:]==["--cleanup"]:cleanup()
 elif not sys.argv[1:]:host()
 else:raise SystemExit("Unsupported action")
