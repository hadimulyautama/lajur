"""Resume the known rejected request once, after independent fixture pin review.
Reuse the original probe assertions; no DDL or previous successful writes repeat.
"""
from pathlib import Path
import ast,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';o=Q/'UNBILLED74-NATIVE-CREATE-SEALED-RESUME.json';assert not o.exists()
mp=Q/'FIXTURE74-SOURCE73-unbilled1.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_UNBILLED74_REVIEWED_FIXTURE_MAP_READY_NO_RETURN'
seal=json.loads((Q/'UNBILLED74-FIXTURE-LOT-SEAL.json').read_text());assert seal['status']=='PASS_INDEPENDENT_REVIEWED_CONSTANT_LOT_MAP_FIXTURE_ONLY'and seal['operation']==m['operation']
readback=json.loads((Q/'UNBILLED74-FAILED-CREATE-READBACK.json').read_text());assert readback['status']=='PASS_DEFINITE_DEFERRED_REJECTION_ALL_BUSINESS_ROWS_ROLLED_BACK'and readback['operation']==m['operation']
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
module=ast.parse((W/'tests/direct_return74/sales_create_entry_probe.py').read_text());child=ast.literal_eval(next(n.value for n in module.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='child'for t in n.targets)))
child=child.replace("out=root/'unbilled-native-create.json'","out=root/'unbilled-native-create-sealed-resume.json'")
a=child.index('command=dict(source=');b=child.index("\nr['command']=command;save()",a)
child=child[:a]+"failed=json.loads((root/'unbilled-native-create.json').read_text());assert failed['status']=='FAIL_STOP_READBACK_TYPED_CREATE'and failed['error_type']=='CheckViolation'and 'Pin sumber lot'in failed['error'];command=failed['command']"+child[b:]
a=child.index('  with c.transaction(force_rollback=True):');b=child.index(" with actor()as c:",a)
child=child[:a]+"  assert c.execute('SELECT count(*)FROM lajur.peristiwa_penjualan47 WHERE permintaan_id=%s OR akar_id=%s',(command['key'],command['akar'])).fetchone()==(0,)\n  r['checks'].append('known-deferred-rejection-readback-no-event-before-resume');save()\n"+child[b:]
a="assert preview['kind']=='preview';command['fp']=preview['data']['fingerprint'];"
b="assert preview['kind']=='preview'and preview['data']['fingerprint']==command['fp'];command['fp']=preview['data']['fingerprint'];"
assert child.count(a)==1;child=child.replace(a,b)
child=child.replace("status='PASS_TYPED_NATIVE_RETURN_CREATE_AND_ACK_REPLAY_SQL_ONLY'", "status='PASS_TYPED_NATIVE_RETURN_CREATE_AFTER_REVIEWED_SEAL_SQL_ONLY'")
o.write_text(json.dumps(dict(status='INTENT_KNOWN_REJECTION_RESUME_NO_DDL',operation=m['operation'],request=readback['request_id']),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(pins=seal['pins'])),capture_output=True,text=True,timeout=100)
o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
if x.returncode:
 read=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/unbilled-native-create-sealed-resume.json'],capture_output=True,text=True,timeout=15);r=json.loads(read.stdout)if read.returncode==0 else dict(status='FAIL_STOP_READBACK_UNAVAILABLE',exit=x.returncode,error=x.stderr[-2400:])
else:r=json.loads(x.stdout)
r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ('before','after','command','preview','remaining')}))
if r['status']=='PASS_TYPED_NATIVE_RETURN_CREATE_AFTER_REVIEWED_SEAL_SQL_ONLY':
 m.update(status='ACTIVE_UNBILLED74_NATIVE_CREATE_QA',create_receipt=o.name);mp.write_text(json.dumps(m,indent=2)+'\n')
raise SystemExit(x.returncode)
