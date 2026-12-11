"""Archive unique schema QA and remove only this completed owned fixture."""
from pathlib import Path
import json,subprocess,hashlib,tarfile,os
R=Path(__file__).resolve().parents[2];Q=R/'docs/qa/direct_return74';mp=Q/'FIXTURE74-SOURCE73-replay1.json';m=json.loads(mp.read_text());d=['/usr/local/bin/docker','--context','desktop-linux'];cid=m['container'];out=Q/'REPLAY74-SCHEMA-CLEANUP.json';assert not out.exists();p=json.loads((Q/'REPLAY74-SCHEMA-REHEARSAL-v2.json').read_text());n=json.loads((Q/'REPLAY74-ATTRIBUTE-NEGATIVE.json').read_text());assert p['status']=='PASS_SCHEMA_ONLY_AND_ROLLBACK_NO_FINANCIAL_WRITES'and p['rollback_unchanged']and n['status']=='PASS_INITIAL_ATTRIBUTE_DRIFT_REJECTED_ROLLBACK_EXACT'
meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0];labels=meta['Config']['Labels'];assert labels['lajur.owner']=='root'and labels['lajur.operation']==m['operation']and labels['lajur.fixture']=='synthetic'and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
sql="SELECT jsonb_build_object('registry',lajur.registri_koreksi_pembayaran73(),'helper_absent',to_regprocedure('lajur._replay_pelunasan74(text,uuid,uuid,uuid,jsonb,text)')IS NULL,'other_clients',(SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()),'prepared',(SELECT count(*)FROM pg_prepared_xacts));";check=json.loads(subprocess.check_output(d+['exec','-u','postgres',cid,'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres','-c',sql]));assert check==dict(registry=p['before']['registry'],helper_absent=True,other_clients=0,prepared=0)
a=R.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives/shared-core74-replay-schema1-proof.tar';assert not a.exists();files=[f for f in sorted(Q.iterdir())if f.is_file()and(f.name.startswith('REPLAY74-')or f.name in['PAYMENT73-FUNCTIONS.json',mp.name])];pins={f.name:hashlib.sha256(f.read_bytes()).hexdigest()for f in files}
r=dict(status='INTENT_ARCHIVE_AND_OWNED_FIXTURE_CLEANUP',container=cid,operation=m['operation'],check=check,archive=str(a),files=pins,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save()
with a.open('xb')as stream:
 os.chmod(a,0o600)
 with tarfile.open(fileobj=stream,mode='w')as t:
  for f in files:t.add(f,arcname=f.name,recursive=False)
with tarfile.open(a)as t:
 for f in t:assert f.isfile()and hashlib.sha256(t.extractfile(f).read()).hexdigest()==pins[f.name]
r.update(status='PROOF_ARCHIVE_VERIFIED',archive_sha256=hashlib.sha256(a.read_bytes()).hexdigest(),archive_bytes=a.stat().st_size);save()
subprocess.run(d+['stop','--time','10',cid],check=True,capture_output=True,timeout=20);subprocess.run(d+['rm',cid],check=True,capture_output=True);assert subprocess.run(d+['inspect',cid],capture_output=True).returncode!=0
r.update(status='PASS_FINISHED_REPLAY_SCHEMA_FIXTURE_REMOVED',removed=True);save();m.update(status='CLOSED_AFTER_SCHEMA_REPLAY_ROLLBACK_QA',removed=True,cleanup_receipt=str(out));mp.write_text(json.dumps(m,indent=2)+'\n');print(json.dumps({k:r[k]for k in ['status','container','archive_sha256','archive_bytes']}))
