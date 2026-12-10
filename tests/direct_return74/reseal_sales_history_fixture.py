"""Reuse the exact reviewed constant-map installer, without repeating source DDL."""
from pathlib import Path
import ast,hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';o=Q/'UNBILLED74-HISTORY-FIXTURE-SEAL.json';assert not o.exists()
mp=Q/'FIXTURE74-SOURCE73-unbilled1.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_UNBILLED74_HISTORY_PIN_HOLD'
review=json.loads((Q/'UNBILLED74-HISTORY-LOT-MAP-DRAFT.json').read_text());assert review['status']=='DRAFT_HISTORY_FIXTURE_MAP_READ_ONLY_NOT_REVIEWED_NOT_APPLIED'and review['operation']==m['operation']
assert review['installed_pin_function']['body_sha256']=='1feb0d80f2f11d58630e1b187fa03505257cb02e2eb7717b6892bb3cc27a16bc'
review_record=dict(status='INDEPENDENT_QA_REVIEW_ACCEPTED_HISTORY_FIXTURE_ONLY',reviewer='/root/qa_foundation92',scope='synthetic-unbilled1-correction-delete-only',operation=m['operation'],source_body_sha256=review['source_body_sha256'],pins=review['pins'],beta_release_approved=False,final_full_package_requires_new_seal=True)
rp=Q/'PIN-UNBILLED74-HISTORY-FIXTURE-REVIEWED.json';assert not rp.exists();rp.write_text(json.dumps(review_record,indent=2)+'\n')
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
module=ast.parse((W/'tests/direct_return74/seal_sales_fixture_lot_map.py').read_text());child=ast.literal_eval(next(n.value for n in module.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='child'for t in n.targets)))
child=child.replace("out=Path('/var/lib/postgresql/return74-bootstrap/unbilled-fixture-lot-seal.json')","out=Path('/var/lib/postgresql/return74-bootstrap/unbilled-history-fixture-seal.json')")
a="c.execute(p['delta']);c.execute(replacement);";b="c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(replacement);";assert child.count(a)==1;child=child.replace(a,b)
child=child.replace('synthetic-unbilled1-preview-and-create-only','synthetic-unbilled1-correction-delete-only')
o.write_text(json.dumps(dict(status='INTENT_HISTORY_FIXTURE_ONLY_SEAL',operation=m['operation'],review_sha256=hashlib.sha256(rp.read_bytes()).hexdigest()),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(review=review)),capture_output=True,text=True,timeout=100)
o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr);assert x.returncode==0,x.stderr
r=json.loads(x.stdout);r.update(operation=m['operation'],review_sha256=hashlib.sha256(rp.read_bytes()).hexdigest());o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
m.update(status='ACTIVE_UNBILLED74_HISTORY_REVIEWED_READY',history_fixture_lot_seal=o.name);mp.write_text(json.dumps(m,indent=2)+'\n')
