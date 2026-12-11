"""Apply the independently reviewed constant map to API1 only, not Beta."""
from pathlib import Path
import ast,hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';mp=Q/'FIXTURE74-SOURCE73-api1.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_API74_PRIVATE_DDL_PIN_HOLD';o=Q/'API74-FIXTURE-SEAL.json';assert not o.exists()
review=json.loads((Q/'API74-LOT-MAP-DRAFT.json').read_text());assert review['status']=='DRAFT_API1_MAP_REHEARSED_NOT_REVIEWED_NOT_APPLIED'and review['operation']==m['operation']and review['installed_pin_function']['body_sha256']=='97383a97800a9daaef5d9161495599eba70c20340f8c08f8e6b213e58d8a9c24'
raw=(Q/'API74-LOT-CATALOGUE-DELTA.sql').read_text();assert hashlib.sha256(raw.encode()).hexdigest()==review['fixture_delta_sha256']=='9c2ae4ac8a611f0adc1382438ac24f8f7eb6437c985c3717e6efbaf442efa8b7'
assert review['pins']['sales_return']=='2bd0ae3b5c7ca3163311264605f196e5c2ff49a97b627de3ca2565471ce64855'and review['pins']['_shared']=='74ee55905412784cbe1d5003307fc971ee8f292190971e00dca59fa73a43d5a8'
record=dict(status='INDEPENDENT_STATIC_REVIEW_ACCEPTED_API1_ONLY',reviewer='/root/qa_retur74_api_delta',operation=m['operation'],fixture_delta_sha256=review['fixture_delta_sha256'],pins=review['pins'],scope='new API1 synthetic adapter QA; not Beta/full-package',beta_release_approved=False)
(Q/'PIN-API74-FIXTURE-REVIEWED.json').write_text(json.dumps(record,indent=2)+'\n')
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
module=ast.parse((W/'tests/direct_return74/seal_sales_fixture_lot_map.py').read_text());child=ast.literal_eval(next(n.value for n in module.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='child'for t in n.targets)))
child=child.replace("out=Path('/var/lib/postgresql/return74-bootstrap/unbilled-fixture-lot-seal.json')","out=Path('/var/lib/postgresql/return74-bootstrap/api-fixture-lot-seal.json')").replace('synthetic-unbilled1-preview-and-create-only','synthetic-api1-adapter-qa-only')
o.write_text(json.dumps(dict(status='INTENT_API1_REVIEWED_FIXTURE_SEAL',operation=m['operation']),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(delta=raw,review=review)),capture_output=True,text=True,timeout=100);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
read=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/api-fixture-lot-seal.json'],capture_output=True,text=True,timeout=10);r=json.loads(read.stdout);r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
if r['status']=='PASS_INDEPENDENT_REVIEWED_CONSTANT_LOT_MAP_FIXTURE_ONLY':m.update(status='ACTIVE_API74_REVIEWED_READY_FOR_NEW_QA',fixture_seal=o.name);mp.write_text(json.dumps(m,indent=2)+'\n')
raise SystemExit(x.returncode)
