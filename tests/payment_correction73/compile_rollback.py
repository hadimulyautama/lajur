"""Compile candidate core only on exact isolated72; always ROLLBACK, no grants."""
import hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OLD=ROOT.parent/'lajur-pemasok-lot-des9'
sys.path.insert(0,str(OLD/'tests/supplier_money71'))
from lot72_client import Client
from native_client import DOCKER
c=Client();assert c.manifest['module'][1]=='12cb15cffbc9618109742d7a35491b84011f7e48bbb08a735bb84839a73aa0fc'
assert c.manifest['container']=='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
source='\n'.join((ROOT/'backend/migrations'/n).read_text()for n in ['0073_payment_correction_core.sql','0073_payment_correction_write.sql','0073_payment_correction_read.sql','0073_payment_correction_bridge.sql','0073_payment_correction_numbers.sql','0073_payment_correction_facade.sql']);sha=hashlib.sha256(source.encode()).hexdigest()
out=ROOT/'docs/qa/payment_correction73'/('COMPILE-ROLLBACK-'+sha[:12]+'.json');out.parent.mkdir(parents=True,exist_ok=True);assert not out.exists()
def image():return c.sql("SELECT jsonb_build_object('journal_count',(SELECT count(*)FROM lajur.jurnal),'lines',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'schema73_absent',to_regclass('lajur.koreksi_pembayaran73')IS NULL);")
r=dict(status='INTENT_COMPILE_ROLLBACK_ONLY',source_sha256=sha,database=c.manifest['database'],module=c.manifest['module'],before=image(),grants=0,financial_writes=0,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save()
q=subprocess.run(DOCKER+['exec','-i','-u','postgres',c.manifest['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',c.manifest['database']],input='BEGIN;\n'+source+"\nSELECT jsonb_build_object('candidate_functions',count(*))FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname LIKE '%73';\nROLLBACK;\n",capture_output=True,text=True,timeout=30)
r.update(exit=q.returncode,stdout=q.stdout,stderr=q.stderr,after=image());save()
assert r['before']==r['after'];assert q.returncode==0,q.stderr
r.update(status='PASS_CORE_COMPILE_ROLLBACK_NO_FINANCIAL_WRITE');save();print(json.dumps(dict(status=r['status'],source_sha256=sha,database=r['database'],before_after_identical=True)))
