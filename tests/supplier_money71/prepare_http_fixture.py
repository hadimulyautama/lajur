"""Restore exact sealed synthetic DB into existing functional QA container.
No hosted connection, ACL broadening or existing target database modification.
"""
import json,subprocess,hashlib,time,os
from pathlib import Path
from native_client import ROOT,DOCKER
SOURCE='186805c9d82a';TARGET='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
def run(args,body=None,timeout=45):
 r=subprocess.run(DOCKER+args,input=body,capture_output=True,timeout=timeout)
 if r.returncode:raise RuntimeError('Fixture operation failed: '+r.stderr.decode()[-1800:])
 return r.stdout

def main():
 folder=ROOT/'docs/qa/paket-pemasok-lot71';m=json.loads((folder/'NATIVE-FIXTURE-SETUP.json').read_text());out=folder/'HTTP-FIXTURE-RESTORE.json'
 if out.exists():raise RuntimeError('Read existing restore receipt before repeating')
 assert m['module'][1]=='bcf0c53f266d476552f73780597610da6ecec0a29e2392bcecb34356578f924a'and m['container']==SOURCE
 db='lajur_supplier71_http_'+m['module'][1][:12]
 def sql(cid,dbname,q):return run(['exec','-u','postgres',cid,'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',dbname,'-c',q]).decode().strip()
 proof="SELECT jsonb_build_object('module',lajur.registri_uang_pemasok71(),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'journals',(SELECT count(*)FROM lajur.jurnal),'lines',(SELECT count(*)FROM lajur.baris_jurnal),'journal_sha',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.jurnal x),'line_sha',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x));"
 before=json.loads(sql(SOURCE,m['database'],proof));assert before['module']==m['module'][1]and before['tables']==205 and before['journals']==72
 assert run(['inspect','--format','{{.HostConfig.NetworkMode}}',TARGET]).strip()==b'none'
 roles="SELECT jsonb_agg(jsonb_build_array(rolname,oid)ORDER BY rolname)FROM pg_roles WHERE rolname IN('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity','lajur_pilot_owner');"
 assert sql(SOURCE,'postgres',roles)==sql(TARGET,'postgres',roles),'Audit role OIDs must remain exact'
 assert sql(TARGET,'postgres',"SELECT count(*)FROM pg_database WHERE datname='"+db+"';")=='0'
 archive=Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime/pemasok71-private-archives')/(db+'.dump');assert not archive.exists()
 state=dict(status='INTENT_SYNTHETIC_DUMP_RESTORE',source_container=SOURCE,target_container=TARGET,source_database=m['database'],database=db,module=m['module'],before=before,source_unchanged=True,financial_writes=False,role_oids_equal=True)
 def save():out.write_text(json.dumps(state,indent=2)+'\n')
 save();started=time.monotonic();data=run(['exec','-u','postgres',SOURCE,'pg_dump','-Fc','-d',m['database']]);archive.write_bytes(data);archive.chmod(0o600);run(['exec','-i','-u','postgres',TARGET,'pg_restore','--list'],data)
 state.update(archive_sha256=hashlib.sha256(data).hexdigest(),archive_bytes=len(data),dump_seconds=time.monotonic()-started,archive_path=str(archive),phase='DUMPED_PRIVATE');save()
 run(['exec','-u','postgres',TARGET,'createdb','--template=template0',db]);state['phase']='TARGET_CREATED';save();started=time.monotonic()
 run(['exec','-i','-u','postgres',TARGET,'pg_restore','--exit-on-error','-d',db],data,timeout=60);state.update(phase='RESTORE_OBSERVED',restore_seconds=time.monotonic()-started);save()
 after=json.loads(sql(TARGET,db,proof));assert after==before,after;assert json.loads(sql(SOURCE,m['database'],proof))==before
 state.update(status='PASS_SYNTHETIC_BACKUP_RESTORE_EXACT_JOURNALS',after=after,phase='VERIFIED',note='Existing functional fixture only; not Beta backup/rollout proof. Browser/startup pending.');save();print(json.dumps({k:v for k,v in state.items()if k not in('before','after','archive_path')}))
if __name__=='__main__':main()
