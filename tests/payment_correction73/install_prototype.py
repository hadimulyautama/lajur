"""Install only into the named disposable clone. This is NOT a release installer."""
import hashlib,json,subprocess
from client import Client,ROOT,DOCKER
c=Client();m=c.manifest
names=['0073_payment_correction_core.sql','0073_payment_correction_write.sql','0073_payment_correction_bridge.sql','0073_payment_correction_numbers.sql','0073_payment_correction_read.sql','0073_payment_correction_facade.sql']
source='\n'.join((ROOT/'backend/migrations'/n).read_text()for n in names);sha=hashlib.sha256(source.encode()).hexdigest()
out=ROOT/'docs/qa/payment_correction73'/('PROTOTYPE-v2-INSTALL.json'if m['database'].endswith('_v2')else'PROTOTYPE-INSTALL.json');assert not out.exists(),'Reconcile existing install before retrying'
r=dict(status='INTENT_PROTOTYPE_ONLY',database=m['database'],source_sha256=sha,before=c.image(),beta_touched=False,release_installer=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save();sql='BEGIN;\n'+source+'\nCOMMIT;\n'
q=subprocess.run(DOCKER+['exec','-i','-u','postgres',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',m['database']],input=sql,text=True,capture_output=True,timeout=30)
r.update(exit=q.returncode,stderr=q.stderr,after=c.image());save();assert q.returncode==0,q.stderr;assert r['before']==r['after']
acl=c.sql("SELECT jsonb_build_object('public_preview',has_function_privilege('lajur.pratinjau_koreksi_pembayaran73(jsonb)','EXECUTE'),'public_apply',has_function_privilege('lajur.simpan_koreksi_pembayaran73(jsonb)','EXECUTE'),'private_plan',has_function_privilege('lajur._rencana_koreksi73(uuid,uuid,jsonb,uuid)','EXECUTE'),'private_write',has_function_privilege('lajur._simpan_koreksi73(jsonb)','EXECUTE'),'audit_write',has_table_privilege('lajur.koreksi_pembayaran73','INSERT'));")
assert acl==dict(public_preview=False,public_apply=False,private_plan=False,private_write=False,audit_write=False)
r.update(status='PASS_PROTOTYPE_ONLY_NO_FINANCIAL_WRITE',acl=acl);save();print(json.dumps(dict(status=r['status'],database=m['database'],source_sha256=sha,financial_state_unchanged=True)))
