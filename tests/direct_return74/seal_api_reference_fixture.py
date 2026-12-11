"""Apply the independently reviewed constant map to API1 only, not Beta."""
from pathlib import Path
import ast,hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';mp=Q/'FIXTURE74-SOURCE73-api1.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_API74_REVIEWED_READY_FOR_NEW_QA';o=Q/'API74-REFERENCE-FIXTURE-SEAL.json';assert not o.exists()
review=json.loads((Q/'API74-REFERENCE-MAP-DRAFT.json').read_text());assert review['status']=='DRAFT_REFERENCE_FIX_API1_REHEARSED_NOT_REVIEWED_NOT_APPLIED'and review['operation']==m['operation']and review['installed_pin_function']['body_sha256']=='d8d149821f104353203f95a976b798e93c8bda6687bb3f20b5e33725b7c074c9'
raw=(Q/'API74-REFERENCE-DELTA.sql').read_text();assert hashlib.sha256(raw.encode()).hexdigest()==review['fixture_delta_sha256']=='38404fa85001749ccdb0c6d81406f4df6779dca8adc1a0c8cfeca4655c932a17'
assert review['pins']['sales_return']=='d4077a4bfb76602fee8be3c9f5e0669624352cb957fc4649df25da1ea2336400'and review['pins']['_shared']=='6e36465a66eabfde073d82d3819f0c723412480e0c4045a7e0468a38b872a0bb'
record=dict(status='INDEPENDENT_STATIC_REVIEW_ACCEPTED_API1_ONLY',reviewer='/root/qa_retur74_api_delta',operation=m['operation'],fixture_delta_sha256=review['fixture_delta_sha256'],pins=review['pins'],scope='new API1 synthetic adapter QA; not Beta/full-package',beta_release_approved=False)
(Q/'PIN-API74-REFERENCE-FIXTURE-REVIEWED.json').write_text(json.dumps(record,indent=2)+'\n')
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
module=ast.parse((W/'tests/direct_return74/seal_sales_fixture_lot_map.py').read_text());child=ast.literal_eval(next(n.value for n in module.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='child'for t in n.targets)))
child=child.replace("out=Path('/var/lib/postgresql/return74-bootstrap/unbilled-fixture-lot-seal.json')","out=Path('/var/lib/postgresql/return74-bootstrap/api-reference-fixture-lot-seal.json')").replace('synthetic-unbilled1-preview-and-create-only','synthetic-api1-adapter-qa-only')
o.write_text(json.dumps(dict(status='INTENT_API1_REVIEWED_FIXTURE_SEAL',operation=m['operation']),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(delta=raw,review=review)),capture_output=True,text=True,timeout=100);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
read=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/api-reference-fixture-lot-seal.json'],capture_output=True,text=True,timeout=10);r=json.loads(read.stdout);r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
if r['status']=='PASS_INDEPENDENT_REVIEWED_CONSTANT_LOT_MAP_FIXTURE_ONLY':m.update(status='ACTIVE_API74_REFERENCE_FIXED_READY_FOR_RESUME',fixture_seal=o.name);mp.write_text(json.dumps(m,indent=2)+'\n')
raise SystemExit(x.returncode)
