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
BRANCH="qa/purchasing241-policy"
PATHS={".github/workflows/purchasing241-policy.yml","rebuild/qa/purchasing241/native.py","rebuild/qa/purchasing241/test_boundary.py","rebuild/qa/purchasing241/README.md","backend/migrations/pending_purchasing_workflow_policy77.sql","docs/reviews/purchasing241/POLICY-CONTRACT241.md"}
SQL_PINS={"backend/migrations/pending_purchasing_workflow_policy77.sql":"97dd711b3ff93b851b4d94b5ba047f990c4d17fc61696c90284f0b66e60b2bcb"}
PINS={"rebuild/Dockerfile.pg-runtime76":"221b8fa570061e26e0ca595887e28021fc8cae4f","rebuild/qa/startup108/native_startup75.py":"458b169fbfc37a16c93a6cc24c2370f7700029df","rebuild/app/startup75.py":"55d2404e2a877013c957715951549ad0c1473534","rebuild/app/startup76.py":"3f9c9883e54d794579020b708a8248c33f1dee9b"}
def need(ok,message):
 if not ok:raise RuntimeError(message)
def run(args,*,timeout=120,env=None):
 r=subprocess.run(args,capture_output=True,text=True,timeout=timeout,env=env)
 need(r.returncode==0,"Fixture subprocess failed: "+args[0]);return r.stdout.strip()
def identity(env):
 run_id,attempt=env.get("GITHUB_RUN_ID",""),env.get("GITHUB_RUN_ATTEMPT","")
 need(run_id.isdigit()and attempt.isdigit(),"Missing run identity")
 stem="lajur-p241-"+run_id+"-"+attempt;return stem,stem+"-data",stem+":qa"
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
 print("PURCHASING241_CLEANUP="+json.dumps(dict(status="VERIFIED",removed=removed)),flush=True)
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
  with tempfile.TemporaryDirectory(prefix="p241-baseline143-")as tmp:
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
  for folder in ("rebuild/tools","rebuild/migrations","rebuild/contracts","rebuild/qa/next108","rebuild/qa/aset_tetap/adjustment108/native","rebuild/qa/startup108","rebuild/qa/purchasing241","backend","docs"):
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
  r=subprocess.run(["docker","exec","--user","postgres","-e","P241_SCOPE=OWNED_ACTIONS_SOCKET_ONLY","-e","P241_HEAD="+head,"-e","P241_RUN="+os.environ["GITHUB_RUN_ID"],"-e","P241_ATTEMPT="+os.environ["GITHUB_RUN_ATTEMPT"],"-e","P241_FIXTURE="+name,name,"python","-B","/qa108/src/rebuild/qa/purchasing241/native.py","--inside"],capture_output=True,text=True,timeout=300)
  for line in r.stdout.splitlines():
   if line.startswith(("PURCHASING241_NATIVE=","PURCHASING241_FAILURE=")):print(line,flush=True)
  need(r.returncode==0 and "PURCHASING241_NATIVE="in r.stdout,"New source77 metadata delta failed")
 finally:cleanup()
def inside():
 need(os.geteuid()!=0 and os.environ.get("P241_SCOPE")=="OWNED_ACTIONS_SOCKET_ONLY","Wrong owned scope")
 head=os.environ.get("P241_HEAD","");run_id=os.environ.get("P241_RUN","");attempt=os.environ.get("P241_ATTEMPT","")
 need(re.fullmatch("[0-9a-f]{40}",head)and run_id.isdigit()and attempt.isdigit(),"Wrong fixture head")
 need(os.environ.get("P241_FIXTURE")=="lajur-p241-"+run_id+"-"+attempt and not any(k.startswith("RAILWAY_")for k in os.environ),"Foreign fixture")
 sys.path[:0]=["/app","/qa108/src/rebuild/tools","/qa108/src/rebuild","/qa108/src/rebuild/qa/startup108"]
 import native_startup75 as setup
 from app import startup75,startup76,migration_ownership_core as core
 from psycopg import sql,AsyncConnection
 from psycopg.types.json import Jsonb
 import asyncio
 checks=[];phase="baseline"
 def check(name,value):need(value,name);checks.append(dict(name=name,status="PASS"))
 def actor(role="lajur_pilot_a"):
  c=setup.admin();c.execute("SET SESSION AUTHORIZATION "+role);return c
 def journal_count():
  with setup.admin()as c:return c.execute("SELECT count(*)FROM lajur.jurnal").fetchone()[0]
 def make_document(kind,price="6",connection=None):
  doc,line=str(uuid4()),str(uuid4())
  raw=dict(pemasok=supplier,tanggal=day,berlaku_sampai="",nomor_pemasok="",termin="",referensi="QA241 actual purchase policy",pesan="",item=[dict(id=line,produk="",nama="QA241 equipment",jenis="Peralatan",merek="",model="",spesifikasi="",deskripsi="",jumlah="1",satuan="pcs",harga=price)])
  args=(doc,uuid4(),uuid4(),kind,Jsonb(raw));statement="SELECT lajur.simpan_dokumen_pembelian65(%s,%s,%s,0,'buat',%s,%s,NULL,'')"
  if connection is None:
   with actor()as c:c.execute(statement,args)
  else:connection.execute(statement,args)
  return doc,line
 def save_policy(key,base,required,reason,connection=None):
  statement="SELECT lajur.simpan_kebijakan_pembelian77(%s,%s,%s,%s)"
  if connection is None:
   with actor()as c:return c.execute(statement,(key,base,required,reason)).fetchone()[0]
  return connection.execute(statement,(key,base,required,reason)).fetchone()[0]
 def read_policy(role="lajur_pilot_a"):
  with actor(role)as c:return c.execute("SELECT lajur.baca_kebijakan_pembelian77()").fetchone()[0]
 def finance(doc,action,data,event=None,key=None,fp=None):
  event,key=event or str(uuid4()),key or str(uuid4())
  with actor()as c:
   if fp is None:fp=c.execute("SELECT encode(sha256(convert_to(lajur.pratinjau_keuangan_pembelian65(%s,%s,%s,%s,NULL)::text,'UTF8')),'hex')",(doc,event,action,Jsonb(data))).fetchone()[0]
   c.execute("SELECT lajur.simpan_keuangan_pembelian65(%s,%s,%s,%s,%s,NULL,%s)",(doc,event,key,action,Jsonb(data),fp))
  return event,key,fp
 def receive_and_invoice(doc,line,price):
  receipt=str(uuid4());unit=str(uuid4())
  raw=dict(tanggal=day,tanggal_penguasaan=day,nomor_bukti="QA241-BAST-"+receipt[:8],referensi="QA241 actual controlled receipt",penguasaan="terverifikasi",unit=[dict(id=unit,item=line,jumlah="1",serial="QA241-"+unit[:8],lokasi="Area sintetis QA241")])
  with actor()as c:c.execute("SELECT lajur.simpan_penerimaan_pembelian65(%s,%s,%s,1,0,'catat',%s)",(doc,receipt,uuid4(),Jsonb(raw)))
  finance(doc,"akui",dict(tanggal=day,tanggal_tagihan=day,nomor_tagihan="QA241-INV-"+receipt[:8],penerimaan=receipt,scope_pajak="tanpa_ppn_biaya_bunga",biaya="0",bunga="0",akun_utang="P241_AP",akun_dp="P241_DP",item=[dict(id=line,harga=price,akun_aset="P241_ASSET")],bukti="QA241 actual invoice "+receipt[:8]))

 try:
  with tempfile.TemporaryDirectory(prefix="p241-")as tmp:
   root=Path(tmp);root.chmod(0o700);core.GLOBAL_OWNER=root/"owner.json";setup.seed()
   startup75.execute75(core,Path("/app/approved75"),root/"s75",str(uuid4()),head);startup76.execute76(core,Path("/app/approved76"),root/"s76",str(uuid4()),head)
   with setup.admin()as c:
    need(c.execute("SHOW server_version_num").fetchone()==("180007",),"Wrong PostgreSQL")
   phase="preexisting-direct-draft"
   with actor()as c:
    company=c.execute("SELECT perusahaan_id FROM lajur.konteks()").fetchone()[0]
    day=c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date::text").fetchone()[0]
    for code,name,kind,normal in[("P241_DP","QA supplier advance","aset","debit"),("P241_AP","QA supplier payable","liabilitas","kredit"),("P241_ASSET","QA equipment","aset","debit"),("P241_INV","QA inventory","aset","debit"),("P241_HPP","QA COGS","beban","debit")]:
     c.execute("SELECT lajur.buat_rekening(%s,%s,%s,%s,NULL)",(code,name,kind,normal))
    supplier=str(uuid4())
    c.execute("SELECT lajur.simpan_kontak(%s,0,%s,%s,'','','','',%s,'',true)",(supplier,["pemasok"],"QA241 supplier",Jsonb(dict(akun_utang="P241_AP"))))
    warehouse,product=str(uuid4()),str(uuid4())
    c.execute("SELECT lajur.simpan_gudang(%s,0,'P241','QA241 warehouse','Area sintetis QA241','',true)",(warehouse,))
    c.execute("SELECT lajur.simpan_produk(%s,0,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",(product,"P241-MATERIAL","QA241 inventory source","barang","Bahan baku","","pcs",False,True,None,1,None,None,True,Jsonb([])))
    c.execute("SELECT lajur.simpan_profil_persediaan(%s,0,'P241_INV','P241_HPP',true)",(product,))

   old_direct,old_line=make_document("pembelian");before=journal_count()
   phase="candidate-policy-install"
   with setup.admin()as c:
    with c.transaction():
     for path,digest in SQL_PINS.items():
      raw=(ROOT/path).read_bytes();need(hashlib.sha256(raw).hexdigest()==digest,"Source drift");c.execute(raw.decode())
     c.execute("RESET ROLE")
    legacy=c.execute("SELECT revisi_kebijakan,wajib_pesanan,warisan FROM lajur.kebijakan_dokumen_pembelian77 WHERE(perusahaan_id,jenis,dokumen_id)=(%s,'document65',%s)",(company,old_direct)).fetchone()
   p=read_policy();check("default optional and legacy identity binding preserve actual facts",p["revision"]==0 and p["order_required"]is False and legacy==(0,False,True)and journal_count()==before)
   key1,key2,key3=[str(uuid4())for _ in range(3)]
   r=save_policy(key1,0,True,"QA require a real PO")
   check("admin requires PO without needing a G1 DP profile",r["revision"]==1 and r["order_required"]is True and journal_count()==before)
   phase="required-new-document-and-posting"
   try:make_document("pembelian")
   except Exception as e:need(getattr(e,"sqlstate",None)=="P0003"and"mewajibkan Pemesanan"in str(e),"Wrong direct-document denial; "+str(e)[:220])
   else:raise RuntimeError("Required policy accepted a direct document")
   check("canonical writer rejects a new direct purchase",journal_count()==before)
   dp_data=dict(tanggal=day,jumlah="200",akun_kas="1110",akun_dp="P241_DP",bukti="QA241 real deposit")
   dp,key=str(uuid4()),str(uuid4())
   try:finance(old_direct,"dp",dp_data,event=dp,key=key)
   except Exception as e:need(getattr(e,"sqlstate",None)=="P0003"and"Posting pembelian baru memerlukan Pemesanan asli yang masih disetujui"in str(e),"Wrong new-posting denial; "+str(e)[:220])
   else:raise RuntimeError("Old draft bypassed current required policy")
   check("old unposted draft cannot bypass the new posting requirement",journal_count()==before)
   stock_id=str(uuid4());stock_items=[dict(produk=product,satuan="pcs",jumlah="1",nilai=100)]
   with actor()as c:
    stock_fp=c.execute("SELECT encode(sha256(convert_to(lajur.snapshot_pembelian_barang(%s,%s,%s,%s,%s,NULL,'QA241-STOCK-REAL','P241_AP','QA241 real direct stock',%s)::text,'UTF8')),'hex')",(stock_id,warehouse,supplier,day,day,Jsonb(stock_items))).fetchone()[0]
   try:
    with actor()as c:c.execute("SELECT lajur.simpan_pembelian_barang(%s,%s,%s,%s,%s,%s,%s,NULL,'QA241-STOCK-REAL','P241_AP','QA241 real direct stock',%s)",(stock_id,uuid4(),stock_fp,warehouse,supplier,day,day,Jsonb(stock_items)))
   except Exception as e:
    need(getattr(e,"sqlstate",None)=="P0003"and"mewajibkan Pemesanan"in str(e),"Expected real stock policy denial; state="+str(getattr(e,"sqlstate",None))+" "+str(e)[:220])
   else:raise RuntimeError("Required stock purchase was accepted")
   check("canonical public stock writer rejects direct purchase without a fake PO",journal_count()==before)
   phase="optional-direct-and-existing-posted-replay"
   save_policy(key2,1,False,"QA allow direct purchase")
   dp,dp_key,dp_fp=finance(old_direct,"dp",dp_data,event=dp,key=key)
   receive_and_invoice(old_direct,old_line,"6")
   posted_before=journal_count()
   save_policy(key3,2,True,"QA require PO for new posting")
   finance(old_direct,"dp",dp_data,event=dp,key=dp_key,fp=dp_fp)
   check("posted request replays after policy change without another journal",journal_count()==posted_before)
   finance(old_direct,"alokasi",dict(tanggal=day,jumlah="200",dp_sumber=dp,bukti="QA241 existing DP settlement"))
   finance(old_direct,"bayar",dict(tanggal=day,jumlah="100",akun_kas="1110",bukti="QA241 existing invoice payment"))
   with setup.admin()as c:
    invoice_amount,allocated=c.execute("SELECT coalesce(sum(e.jumlah)FILTER(WHERE e.jenis='akui'),0),coalesce(sum(e.jumlah)FILTER(WHERE e.jenis='alokasi'),0)FROM lajur.peristiwa_pembelian_aset65 e WHERE(e.perusahaan_id,e.dokumen_id)=(%s,%s)AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(e.perusahaan_id,e.id))",(company,old_direct)).fetchone()
    paid=c.execute("SELECT coalesce(sum(p.jumlah),0)FROM lajur.pembayaran_pembelian p WHERE(p.perusahaan_id,p.tagihan_id,p.jenis)=(%s,%s,'bayar')AND NOT EXISTS(SELECT FROM lajur.pembayaran_pembelian b WHERE(b.perusahaan_id,b.asal_id)=(p.perusahaan_id,p.id))",(company,old_direct)).fetchone()[0]
   check("existing invoice allocations and payment retain separate authority",(invoice_amount,allocated,paid)==(600,200,100)and invoice_amount-allocated-paid==300)
   phase="required-real-PO-positive"
   ordered,ordered_line=make_document("pesanan","2");receive_and_invoice(ordered,ordered_line,"2")
   check("genuine approved PO proceeds through receipt and acquisition",journal_count()>posted_before)
   phase="concurrent-settings-and-create"
   import concurrent.futures
   with actor()as c:
    c.execute("BEGIN");save_policy(str(uuid4()),3,False,"QA concurrent optional",connection=c)
    worker=actor();worker_pid=worker.info.backend_pid
    with concurrent.futures.ThreadPoolExecutor(max_workers=1)as pool:
     future=pool.submit(make_document,"pembelian","1",worker);waited=False;deadline=time.monotonic()+4
     while time.monotonic()<deadline:
      with setup.admin()as observer:waited=observer.execute("SELECT wait_event_type='Lock'FROM pg_stat_activity WHERE pid=%s",(worker_pid,)).fetchone()==(True,)
      if waited or future.done():break
      time.sleep(.02)
     c.commit();concurrent_doc,_=future.result(timeout=8);worker.commit();worker.close()
    check("new source waits on the settings head rather than a phantom policy",waited)
   with setup.admin()as c:bound=c.execute("SELECT revisi_kebijakan,wajib_pesanan FROM lajur.kebijakan_dokumen_pembelian77 WHERE(perusahaan_id,jenis,dokumen_id)=(%s,'document65',%s)",(company,concurrent_doc)).fetchone()
   check("post-wait source binds the committed policy",bound==(4,False))
   phase="repeatable-read-stale-guard"
   with actor()as stale,actor()as stale_settings:
    for connection in(stale,stale_settings):
     connection.execute("BEGIN ISOLATION LEVEL REPEATABLE READ")
     need(connection.execute("SELECT lajur.baca_kebijakan_pembelian77()").fetchone()[0]["revision"]==4,"Wrong RR baseline")
    save_policy(str(uuid4()),4,True,"QA change while RR readers exist")
    try:make_document("pembelian","1",stale)
    except Exception as e:need(getattr(e,"sqlstate",None)=="25001"and"Simpan memerlukan satu permintaan dalam transaksi READ COMMITTED baru"in str(e),"Wrong canonical stale-source rejection: "+str(getattr(e,"sqlstate",None))+" "+str(e)[:200])
    else:raise RuntimeError("Stale RR bypassed required policy")
    stale.rollback()
    try:save_policy(str(uuid4()),4,False,"QA stale RR policy editor",connection=stale_settings)
    except Exception as e:need(getattr(e,"sqlstate",None)=="40001","Stale policy editor did not serialize: "+str(getattr(e,"sqlstate",None))+" "+str(e)[:200])
    else:raise RuntimeError("Stale RR policy editor overwrote current policy")
    stale_settings.rollback()
   check("canonical READ COMMITTED guard rejects stale RR source creation",read_policy()["revision"]==5 and read_policy()["order_required"]is True)
   check("mutable policy head serializes stale RR settings writers",read_policy()["revision"]==5)
   phase="receipt-and-audit"
   old_replay=save_policy(key2,1,False,"QA allow direct purchase")
   check("old settings replay returns its commit plus current policy",old_replay["committed_revision"]==2 and old_replay["revision"]==5 and old_replay["order_required"]is True and old_replay["replayed"]is True)
   with actor()as c:
    known=c.execute("SELECT lajur.baca_permintaan_kebijakan_pembelian77(%s)",(key2,)).fetchone()[0]
    absent=c.execute("SELECT lajur.baca_permintaan_kebijakan_pembelian77(%s)",(uuid4(),)).fetchone()[0]
   check("lookup distinguishes committed receipt from nonterminal absence",known["status"]=="committed"and known["receipt"]["revision"]==5 and absent=={"status":"not_found"})
   try:save_policy(str(uuid4()),4,False,"QA stale policy editor")
   except Exception as e:need(getattr(e,"sqlstate",None)=="40001","Stale CAS not held")
   else:raise RuntimeError("Stale policy editor accepted")
   b=read_policy("lajur_pilot_b")
   check("derived company policy does not leak A into B",b["company_id"]!=str(company)and b["revision"]==0 and b["order_required"]is False)
   with setup.admin()as c:
    audit=c.execute("SELECT count(*),count(DISTINCT permintaan_id)FROM lajur.riwayat_kebijakan_pembelian77 WHERE perusahaan_id=%s",(company,)).fetchone()
    balances=dict(c.execute("SELECT akun,sum(debit-kredit)::bigint FROM lajur.baris_jurnal WHERE perusahaan_id=%s GROUP BY akun",(company,)).fetchall())
    invalid=c.execute("SELECT count(*)FROM(SELECT perusahaan_id,jurnal_id FROM lajur.baris_jurnal GROUP BY perusahaan_id,jurnal_id HAVING sum(debit-kredit)<>0)x").fetchone()[0]
    raw=c.execute("SELECT has_table_privilege('lajur_pilot_a','lajur.kebijakan_pembelian77','SELECT,INSERT,UPDATE,DELETE')").fetchone()[0]
    identity=c.execute("SELECT has_function_privilege('lajur_pilot_identity','lajur.simpan_kebijakan_pembelian77(uuid,integer,boolean,text)','EXECUTE')").fetchone()[0]
    automation=c.execute("SELECT has_function_privilege('lajur_automation_executor','lajur.simpan_kebijakan_pembelian77(uuid,integer,boolean,text)','EXECUTE')").fetchone()[0]
    peers=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname=current_database()AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
   check("five audit revisions once; no raw identity or automation privilege",audit==(5,5)and not raw and not identity and not automation)
   check("independent balances cash700 asset800 DP0 AP500 remain balanced",balances.get("1110")==700 and balances.get("P241_ASSET")==800 and balances.get("P241_DP")==0 and balances.get("P241_AP")==-500 and invalid==0)
   check("policy fixture connections and owner claims are released",peers==0 and not core.GLOBAL_OWNER.exists())
   print("PURCHASING241_NATIVE="+json.dumps(dict(status="VERIFIED_POLICY_CORE_ONLY_NOT_APPLICATION_RELEASE",checks=checks,qa_head=head,baseline=BASE,postgres=180007,schema_installed=76,policy77_unregistered=True,release_ready=False,beta_changed=False,full_ci=False,pending=["unmounted Settings UI and API/host adapter","legacy standalone acquisition and final actual HTTP/browser need final gate","24 routes, unbilled/adoption ports, installer77 and recovery remain pending"]),sort_keys=True),flush=True)
 except BaseException as e:
  message=str(e)
  if re.search(r"(?i)password|token|secret|authorization|credential|postgres(?:ql)?://|sslkey|sslcert|private key",message):message="[sensitive diagnostic omitted]"
  print("PURCHASING241_FAILURE="+json.dumps(dict(phase=phase,error_class=type(e).__name__,sqlstate=getattr(e,"sqlstate",None),message=message[:700],passed=checks,release_ready=False)),flush=True);raise
if __name__=="__main__":
 if sys.argv[1:]==["--inside"]:inside()
 elif sys.argv[1:]==["--cleanup"]:cleanup()
 elif not sys.argv[1:]:host()
 else:raise SystemExit("Unsupported action")
