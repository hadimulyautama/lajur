"""Resume the ONE definitely rejected API intent after the formatter fix.
No fresh key, no old successful transaction replayed as a new write.
"""
from pathlib import Path
import ast,hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-api1.json').read_text());assert m['status']=='ACTIVE_API74_REFERENCE_FIXED_READY_FOR_RESUME';o=Q/'API74-LIFECYCLE-RESUME1.json';assert not o.exists()
prior=json.loads((Q/'API74-LIFECYCLE.json').read_text());rb=json.loads((Q/'API74-FAILED-CREATE-READBACK.json').read_text());assert prior['status']=='STOP_RECONCILE_API_LIFECYCLE_NO_RETRY'and prior['current']=='create'and rb['event_count']==0 and rb['all_business_rows_unchanged']is True;intent,=prior['intents'];command=intent['command'];assert command['fingerprint']==prior['steps']['create_preview']['fingerprint']
seal=json.loads((Q/'API74-REFERENCE-FIXTURE-SEAL.json').read_text());assert seal['status']=='PASS_INDEPENDENT_REVIEWED_CONSTANT_LOT_MAP_FIXTURE_ONLY'and seal['constant_body_sha256']=='e4296d7bdfecad245097d762ed660ed99ccf9a61404be1399627e41ed5f4c8f3'
module=ast.parse((W/'tests/direct_return74/qa_api_lifecycle.py').read_text());child=ast.literal_eval(next(n.value for n in module.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='child'for t in n.targets)))
child=child.replace("out=root/'api-lifecycle.json'","out=root/'api-lifecycle-resume1.json'")
a=child.index(' command=dict(company_id=');b=child.index(" r['command']=command;save()",a)
child=child[:a]+" command=copy.deepcopy(p['command']);r['resumes_known_rejected_request']=command['request_id']\n"+child[b:]
child=child.replace("assert facts()==before;command['fingerprint']=pre['fingerprint'];ack=", "assert facts()==before;assert command['fingerprint']==pre['fingerprint'],'Snapshot changed; stop before resume';ack=")
needle=" after_create=facts();assert len(after_create['journals'])";assert needle in child
child=child.replace(needle,""" with actor()as c:
  c.execute('BEGIN READ ONLY');ref,reason=c.execute("SELECT h.referensi,e.snapshot#>>'{isian,alasan}'FROM lajur.retur_penjualan47 h JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(h.perusahaan_id,h.peristiwa_id)WHERE e.permintaan_id=%s",(command['request_id'],)).fetchone();assert ref=='Barang kembali Pemeriksaan penerima'and reason==command['reason'];c.execute('ROLLBACK')
 r['multiline_reason_preserved_and_reference_single_line']=True;save()
"""+needle)
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
source=json.loads((Q/'UNBILLED74-SOURCE-JOURNEY-v3.json').read_text());payload=dict(command=command,company=command['company_id'],shipment=command['source']['document_id'],product=source['ids']['product'])
o.write_text(json.dumps(dict(status='INTENT_RESUME_ONE_DEFINITE_REJECTED_API_REQUEST',operation=m['operation'],request=command['request_id'],source_child_sha256=hashlib.sha256(child.encode()).hexdigest()),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(payload),capture_output=True,text=True,timeout=120);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
read=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/api-lifecycle-resume1.json'],capture_output=True,text=True,timeout=10);r=json.loads(read.stdout);r.update(operation=m['operation'],source_child_sha256=hashlib.sha256(child.encode()).hexdigest());o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k in ['status','current','error_type','error','full_ci','beta_touched','http_browser_tested','limits','multiline_reason_preserved_and_reference_single_line']}));raise SystemExit(x.returncode)
