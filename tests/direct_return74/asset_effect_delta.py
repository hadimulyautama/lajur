"""Apply one reviewed exact effect-body delta to the same inactive owned fixture.
No financial source-row writes, GRANTs, runtime catalogue seals or hosted operations.
"""
from pathlib import Path
import hashlib,json,subprocess,argparse
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';p=argparse.ArgumentParser();p.add_argument('--before',required=True);p.add_argument('--attempt',type=int,required=True);a=p.parse_args();before=(Q/a.before).resolve();assert before.parent==Q.resolve()and before.name.endswith('.sql')
after=W/'backend/migrations/0074_purchase_return_asset_apply.sql';m=json.loads((Q/'FIXTURE74-SOURCE73-asset1.json').read_text());assert m['status']=='ACTIVE_INACTIVE_ASSET74_EFFECT_SQL_QA_ONLY';o=Q/f'ASSET74-EFFECT-DELTA-v{a.attempt}.json';assert not o.exists()
def payload(p):return json.loads(p.read_text().split('$payload_return74$')[1])
b={r['signature']:r for r in payload(before)};changes=[]
for r in payload(after):
 old=b[r['signature']]['new']
 if r['new']==old:continue
 assert b[r['signature']]['semantic_attributes']==r['semantic_attributes'];r=dict(r,old=old,old_sha256=hashlib.sha256(old.encode()).hexdigest());changes.append(r)
assert changes;parts=after.read_text().split('$payload_return74$');assert len(parts)==3;parts[2]=parts[2].split('CREATE CONSTRAINT TRIGGER bukti_retur_aset74')[0]
raw='BEGIN;\n'+parts[0]+'$payload_return74$'+json.dumps(changes,ensure_ascii=False)+'$payload_return74$'+parts[2]+'\nCOMMIT;'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
snapshot="SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x;"
def run(s):return subprocess.run(d+['exec','-i','-u','postgres',m['container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=s,text=True,capture_output=True,timeout=45)
baseline=run('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert baseline.returncode==0
r=dict(status='INTENT_READ_ONLY_BODY_DELTA',before_file=before.name,before_sha256=hashlib.sha256(before.read_bytes()).hexdigest(),after_sha256=hashlib.sha256(after.read_bytes()).hexdigest(),sql_sha256=hashlib.sha256(raw.encode()).hexdigest(),changed_functions=[c['signature']for c in changes],beta_touched=False,full_ci=False,financial_writes=False);o.write_text(json.dumps(r,indent=2)+'\n')
x=run(raw);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr);observed=run('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert observed.returncode==0;r.update(exit=x.returncode,journal_unchanged=baseline.stdout==observed.stdout,status='PASS_READ_ONLY_BODY_DELTA'if x.returncode==0 else'FAIL_STOP_RECONCILE_READ_DELTA');o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));assert r['journal_unchanged']
if x.returncode:print(x.stderr[:1800]);raise SystemExit(x.returncode)
