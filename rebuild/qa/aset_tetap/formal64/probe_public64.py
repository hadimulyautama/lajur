"""Owned disposable PG18.7 regression; public asset entry points, real TLS principals."""
import os,sys,json,hashlib,datetime
from pathlib import Path
from uuid import uuid4
sys.path.insert(0,"/tmp/qa-deps")
import psycopg
from psycopg.types.json import Jsonb
assert os.environ.get("SYNTHETIC_CORE_ONLY")=="1" and not any(x.startswith("RAILWAY_") for x in os.environ)
DB=sys.argv[1]; assert DB in ("lajur_aset64_p2_after_v2",)
OUT=Path("/tmp/qa-aset64")/(DB+"-regression-final.json"); assert not OUT.exists(),"Read existing receipt, no retry"
auth=json.loads(Path("/tmp/root61-auth.private.json").read_text())
report={"database":DB,"state":"STARTED","business_intents":[],"checks":[]}
def save():OUT.write_text(json.dumps(report,indent=2,default=str)+"\n")
def connect(role="lajur_pilot_a"):
 c=psycopg.connect(host="lajur-fixture61.railway.internal",hostaddr="127.0.0.1",dbname=DB,user=role,password=auth["db_passwords"][role],sslmode="verify-full",sslrootcert="/tmp/qa-final61/fixture61-ca.pem",connect_timeout=3)
 assert c.pgconn.ssl_in_use
 assert c.execute("SELECT current_database(),session_user,current_user").fetchone()==(DB,role,role)
 c.rollback();return c
def read(q,args=(),role="lajur_pilot_a"):
 with connect(role) as c:c.execute("SET TRANSACTION READ ONLY");return c.execute(q,args).fetchall()
def write(label,q,args=()):
 report["business_intents"].append({"label":label,"state":"BEFORE_CALL"});save()
 with connect() as c:
  c.execute("SET LOCAL statement_timeout='8s'");r=c.execute(q,args).fetchone();c.execute("SET CONSTRAINTS ALL IMMEDIATE")
 report["business_intents"][-1].update(state="COMMIT_OBSERVED",result=r);save();return r
def check(label,**info):report["checks"].append(dict(label=label,**info));save();print("PASS "+label,flush=True)
def snap(acq,event,action,data,source=None):
 return read("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM(SELECT lajur.snapshot_perolehan_aset62(%s,%s,%s,%s,%s)s)x",(acq,event,action,Jsonb(data),source))[0]
def money(label,acq,action,data,source=None):
 event,key=uuid4(),uuid4();s,fp=snap(acq,event,action,data,source)
 assert write(label,"SELECT lajur.simpan_perolehan_aset62(%s,%s,%s,%s,%s,%s,%s)",(acq,event,key,action,Jsonb(data),source,fp))==(event,)
 return event
def fixture():
 tenant=read("SELECT perusahaan_id FROM lajur.konteks()")[0][0]
 report["company"]=str(tenant)
 accounts=read("SELECT akun_aset,akun_dp,akun_utang,akun_beban,akun_akumulasi FROM lajur.profil_akun_aset62 WHERE akun_beban IS NOT NULL ORDER BY revisi DESC LIMIT 1")[0]
 supplier=read("SELECT id FROM lajur.kontak WHERE aktif AND 'pemasok'=ANY(tipe) ORDER BY id LIMIT 1")[0][0]
 today=read("SELECT (clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date")[0][0]; assert today.year==2026 and today.month==12 and today.day<20
 arrived=today-datetime.timedelta(days=3);control=today-datetime.timedelta(days=2)
 asset,acq,evidence,recognition=uuid4(),uuid4(),uuid4(),uuid4()
 report["ids"]={k:str(v)for k,v in dict(asset=asset,acquisition=acq,evidence=evidence).items()}
 write("create-asset","SELECT lajur.simpan_aset_register62(%s,0,%s,'tambah',%s)",(asset,uuid4(),Jsonb(dict(nomor="",nama="Fixture dependensi aset",kategori="Mesin",catatan="Owned synthetic P2 regression",mode="dengan"))))
 profile=dict(zip(("akun_aset","akun_dp","akun_utang","akun_beban","akun_akumulasi"),accounts));profile["referensi"]="P2 synthetic explicit account profile"
 write("profile","SELECT lajur.simpan_profil_akun_aset62(%s,%s,0,%s)",(asset,uuid4(),Jsonb(profile)))
 write("acquisition","SELECT lajur.buat_perolehan_aset62(%s,%s,%s,%s,'langsung',NULL,%s,'IDR')",(acq,uuid4(),asset,supplier,"Fixture "+str(acq)))
 write("arrival","SELECT lajur.simpan_aset_register62(%s,1,%s,'catat_tiba',%s)",(asset,uuid4(),Jsonb(dict(tanggal=str(arrived)))))
 write("ready","SELECT lajur.simpan_aset_register62(%s,2,%s,'catat_siap',%s)",(asset,uuid4(),Jsonb(dict(tanggal=str(control)))))
 proof=dict(jenis="bast",nomor="P2-"+str(evidence),digest=hashlib.sha256(str(evidence).encode()).hexdigest(),tanggal_serah_terima=str(control),tanggal_diterima=str(control),referensi="Synthetic control proof",mengganti="")
 write("evidence","SELECT lajur.simpan_penerimaan_aset62(%s,%s,%s,%s,0,'catat',%s)",(acq,evidence,uuid4(),uuid4(),Jsonb(proof)))
 write("control","SELECT lajur.simpan_penerimaan_aset62(%s,%s,%s,%s,1,'terima',%s)",(acq,evidence,uuid4(),uuid4(),Jsonb(dict(penguasaan="terverifikasi",tanggal_penguasaan=str(control),referensi_review="Synthetic principal only"))))
 data=dict(tanggal=str(control),jumlah="10000000000",nomor_tagihan="P2-"+str(acq),tanggal_tagihan=str(control),bukti="P2-recognize-"+str(acq),scope_pajak="tanpa_ppn_biaya_bunga",bunga="0",biaya="0",penerimaan_id=str(evidence))
 recognition=money("recognition",acq,"akui",data);report["ids"]["recognition"]=str(recognition)
 return dict(asset=asset,acq=acq,recognition=recognition,today=today,control=control,invoice=data)

sys.path[:0]=["/tmp/qa-aset64","/candidate/rebuild/tools"]
import time
from concurrent.futures import ThreadPoolExecutor
from app import aset_startup64
import aset63_maintenance as operator
core=operator.load_engine()[0]
def full():
 with psycopg.connect(host="/var/run/postgresql",dbname=DB,user="postgres")as c:
  c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
  return core.snapshot(c,time.monotonic()+30)
def denied(label,q,args,role="lajur_pilot_a",isolation=None):
 before=full();error=None
 try:
  with connect(role)as c:
   if isolation:c.execute("SET TRANSACTION ISOLATION LEVEL "+isolation)
   c.execute(q,args).fetchone()
 except psycopg.Error as e:error=(e.sqlstate,e.diag.message_primary)
 assert error and error[0]in("P0003","22023","P0002","42501"),(label,error)
 assert full()==before,label+" rejection changed facts or sequences"
 check(label,sqlstate=error[0],message=error[1])
def activate_args(f):
 data=dict(pengakuan_id=str(f["recognition"]),mulai=str(f["today"]),metode="garis_lurus",umur_bulan="96",residu="400000000",prorata="bulan_penuh",kebijakan="buku_eksplisit",alasan="Synthetic P2 activation")
 return (f["asset"],uuid4(),uuid4(),"mulai",Jsonb(data))
PLAN="SELECT lajur.simpan_rencana_susut62(%s,%s,%s,%s,%s)"
STORE="SELECT lajur.simpan_perolehan_aset62(%s,%s,%s,%s,%s,%s,%s)"
def reversal_args(f):
 event,key=uuid4(),uuid4();data=dict(bukti="P2-reverse-"+str(uuid4()))
 _,fp=snap(f["acq"],event,"balik",data,f["recognition"])
 return(f["acq"],event,key,"balik",Jsonb(data),f["recognition"],fp)
def no_entries(f):
 return read("SELECT count(*)FROM lajur.entry_susut_kandidat WHERE aset_id=%s",(f["asset"],))==[(0,)]
def wait_advisory(pid):
 deadline=time.monotonic()+4
 while time.monotonic()<deadline:
  with psycopg.connect(host="/var/run/postgresql",dbname=DB,user="postgres")as o:
   state=o.execute("SELECT wait_event_type,wait_event FROM pg_stat_activity WHERE pid=%s",(pid,)).fetchone()
  if state==("Lock","advisory"):return
  time.sleep(.03)
 raise AssertionError("Expected second operation waiting on real advisory lock")
def race(label,first_q,first_args,second_q,second_args):
 a=connect();b=connect();bpid=b.info.backend_pid
 def second():
  try:r=b.execute(second_q,second_args).fetchone();b.commit();return("COMMITTED",r)
  except psycopg.Error as e:b.rollback();return(e.sqlstate,e.diag.message_primary)
 try:
  a.execute(first_q,first_args).fetchone()
  with ThreadPoolExecutor(max_workers=1)as pool:
   pending=pool.submit(second);wait_advisory(bpid);a.commit();result=pending.result(timeout=8)
  assert result[0]=="P0003",result
  check(label,second=result[0],message=result[1])
 finally:a.close();b.close()
def journal_hash(jid):
 return read("SELECT md5(to_jsonb(j)::text),(SELECT md5(string_agg(to_jsonb(b)::text,''ORDER BY urutan))FROM lajur.baris_jurnal b WHERE b.jurnal_id=j.id)FROM lajur.jurnal j WHERE id=%s",(jid,))[0]
def balance(f):return read("SELECT lajur.saldo_perolehan_aset62(%s)",(f["acq"],))[0][0]
def assert_plan(f,n):
 assert read("SELECT count(*)FROM lajur.rencana_susut_aset_kandidat WHERE aset_id=%s",(f["asset"],))==[(n,)]
 assert read("SELECT count(*)FROM lajur.jadwal_susut63 WHERE aset_id=%s",(f["asset"],))==[(n,)]
try:
 for role in("lajur_pilot_a","lajur_pilot_b"):
  with connect(role)as c:assert aset_startup64.ready(c)
 baseline=full()
 baseline_stock=read("SELECT count(*),md5(coalesce(string_agg(to_jsonb(e)::text,''ORDER BY to_jsonb(e)::text),''))FROM lajur.peristiwa_stok e")
 # No plan: original accounting path remains valid and receipt replays exactly.
 f=fixture();origin=journal_hash(f["recognition"]);args=reversal_args(f);write("valid-reversal",STORE,args)
 assert balance(f)["aset"]==0 and balance(f)["utang"]==0 and no_entries(f)
 before=full();write("valid-reversal-replay",STORE,args);assert full()==before
 assert journal_hash(f["recognition"])==origin
 check("unactivated-recognition-reversal-and-replay-preserve-original")
 # Preview made before activation must not authorize the later save.
 f=fixture();origin=journal_hash(f["recognition"]);args=reversal_args(f);plan=activate_args(f)
 write("activate-before-first",PLAN,plan);assert_plan(f,1);assert no_entries(f)
 denied("stale-preview-save-after-activation",STORE,args)
 denied("preview-reversal-after-activation","SELECT lajur.snapshot_perolehan_aset62(%s,%s,'balik',%s,%s)",(f["acq"],uuid4(),Jsonb(dict(bukti="Blocked P2 preview")),f["recognition"]))
 assert journal_hash(f["recognition"])==origin and balance(f)["aset"]==10000000000
 denied("other-tenant-cannot-preview-A","SELECT lajur.snapshot_perolehan_aset62(%s,%s,'balik',%s,%s)",(f["acq"],uuid4(),Jsonb(dict(bukti="Cross tenant denial")),f["recognition"]),role="lajur_pilot_b")
 denied("new-activation-RR-is-rejected-transitively",PLAN,activate_args(f),isolation="REPEATABLE READ")
 before=full()
 with connect()as c:c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ");assert c.execute(PLAN,plan).fetchone()==(plan[1],)
 assert full()==before;check("known-activation-RR-replay-without-new-facts")
 denied("activation-key-conflicting-payload",PLAN,plan[:4]+(Jsonb(dict(plan[4].obj)|dict(alasan="different")),))
 # Permanent stop does not remove the plan dependency.
 stop=dict(efektif=str(f["today"]),kejadian="penghentian_permanen",referensi="P2 stop",alasan="Synthetic stop before first book",prorata="batas_jadwal")
 write("stop-before-first",PLAN,(f["asset"],uuid4(),uuid4(),"hentikan",Jsonb(stop)))
 denied("stopped-plan-still-blocks-recognition-reversal",STORE,args)
 assert_plan(f,1);assert no_entries(f)
 # Reversal of cash facts must remain available; source recognition is untouched.
 from app.pembelian_bayar import choices
 with connect()as c:cash=choices(c)["items"][0]["value"]
 dp=money("DP-on-planned-asset",f["acq"],"dp",dict(tanggal=str(f["today"]),jumlah="2000000000",akun_kas=cash,bukti="P2-DP-"+str(uuid4())))
 money("reverse-DP-planned-asset",f["acq"],"balik",dict(bukti="P2-DP-reverse-"+str(uuid4())),dp)
 pay=money("pay-on-planned-asset",f["acq"],"bayar",dict(tanggal=str(f["today"]),jumlah="3000000000",akun_kas=cash,bukti="P2-pay-"+str(uuid4())))
 money("reverse-pay-planned-asset",f["acq"],"balik",dict(bukti="P2-pay-reverse-"+str(uuid4())),pay)
 assert balance(f)["utang"]==10000000000 and balance(f)["kas_keluar"]==0 and balance(f)["dp"]==0
 check("DP-and-payment-reversal-remain-available-on-planned-asset")
 # Real lock interleavings, no private function calls or test advisory-lock substitutes.
 f=fixture();args=reversal_args(f);plan=activate_args(f)
 race("activation-wins-reversal-held",PLAN,plan,STORE,args)
 assert_plan(f,1);assert no_entries(f);assert balance(f)["aset"]==10000000000
 f=fixture();args=reversal_args(f);plan=activate_args(f)
 race("reversal-wins-activation-held",STORE,args,PLAN,plan)
 assert_plan(f,0);assert no_entries(f);assert balance(f)["aset"]==0
 # Access regression: app role cannot call private core despite fix.
 denied("private-financial-writer-remains-denied","SELECT lajur.simpan_nonstok_kandidat(NULL,NULL,NULL,NULL,NULL,NULL,NULL)",(),role="lajur_pilot_a")
 after=full()
 assert baseline_stock==read("SELECT count(*),md5(coalesce(string_agg(to_jsonb(e)::text,''ORDER BY to_jsonb(e)::text),''))FROM lajur.peristiwa_stok e")
 report.update(state="PASS_PUBLIC_TLS64_DEPENDENCY_AND_REAL_LOCK_RACES",old_source_journals_immutable=True,stock_unchanged=True,full_ci=False,pending=["after-first depreciation on separate historical clone","actual app HTTP/browser integration","backup restore and rollout operator"])
except BaseException as e:report.update(state="STOP_RECONCILE_NO_RETRY",error_type=type(e).__name__,error=str(e));raise
finally:save()
print(json.dumps({"state":report["state"],"checks":len(report["checks"]),"committed_business_steps":len(report["business_intents"])}))
