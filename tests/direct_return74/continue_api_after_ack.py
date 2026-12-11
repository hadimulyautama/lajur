"""Continue AFTER acknowledged Create; fix QA stock probe to genuine role.
No new Create, no key regeneration, no retry of an uncertain operation.
"""
from pathlib import Path
import ast,hashlib,json,subprocess
from decimal import Decimal
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';o=Q/'API74-LIFECYCLE-CONTINUE2.json';assert not o.exists();m=json.loads((Q/'FIXTURE74-SOURCE73-api1.json').read_text());assert m['status']=='ACTIVE_API74_REFERENCE_FIXED_READY_FOR_RESUME'
prior=json.loads((Q/'API74-LIFECYCLE-RESUME1.json').read_text());assert list(prior['steps'])==['create_preview','create']and prior['intents'][0]['status']=='COMMIT_ACK_OBSERVED'and prior['current']is None and prior['multiline_reason_preserved_and_reference_single_line']is True
proof=json.loads((Q/'API74-CREATE-ACK-GENUINE-ROLE-READBACK.json').read_text());assert proof['event'][0]==prior['steps']['create']['event_id']and Decimal(proof['stock'][0])==Decimal(2)and Decimal(proof['stock'][1])==Decimal(26000)
(Q/'API74-CREATE-ACK-GENUINE-NUMERIC-ASSERT.json').write_text(json.dumps(dict(status='PASS_RECORDED_GENUINE_ROLE_STOCK_NUMERIC_COMPARISON',source_receipt='API74-CREATE-ACK-GENUINE-ROLE-READBACK.json',source_sha256=hashlib.sha256((Q/'API74-CREATE-ACK-GENUINE-ROLE-READBACK.json').read_bytes()).hexdigest(),quantity='2',value_minor='26000',owner_context_not_a_business_stock_probe=True,new_db_calls=0),indent=2)+'\n')
module=ast.parse((W/'tests/direct_return74/qa_api_lifecycle.py').read_text());child=ast.literal_eval(next(n.value for n in module.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='child'for t in n.targets)))
child=child.replace("out=root/'api-lifecycle.json'","out=root/'api-lifecycle-continue2.json'")
a="  source=c.execute('SELECT coalesce(sum(perubahan_jumlah),0)::text,coalesce(sum(perubahan_nilai),0)::text FROM lajur.peristiwa_stok WHERE(perusahaan_id,produk_id)=(%s,%s)',(p['company'],p['product'])).fetchone()";assert child.count(a)==1
b="""  with actor()as stock_context:
   stock_context.execute('BEGIN READ ONLY');assert stock_context.execute('SELECT session_user=current_user,k.perusahaan_id::text FROM lajur.konteks()k').fetchone()==(True,p['company'])
   source=stock_context.execute('SELECT coalesce(sum(perubahan_jumlah),0)::text,coalesce(sum(perubahan_nilai),0)::text FROM lajur.peristiwa_stok WHERE(perusahaan_id,produk_id)=(%s,%s)',(p['company'],p['product'])).fetchone();stock_context.execute('ROLLBACK')"""
child=child.replace(a,b)
a=child.index(' before=facts();');b=child.index(" assert api('status_create'",a)
child=child[:a]+""" before=p['before'];r['before']=before;command=p['command'];ack=p['ack'];r['reused_create_ack']=ack;r['genuine_role_stock_probe']=True;save()
 after_create=facts();assert len(after_create['journals'])==len(before['journals'])+1 and all(after_create['journals'][k]==v for k,v in before['journals'].items())
 assert Decimal(after_create['stock'][0])==Decimal(before['stock'][0])+2 and Decimal(after_create['stock'][1])==Decimal(before['stock'][1])+26000
"""+child[b:]
child=child.replace("final['stock']==before['stock']", "all(Decimal(a)==Decimal(b)for a,b in zip(final['stock'],before['stock']))")
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
cmd=prior['intents'][0]['command'];source=json.loads((Q/'UNBILLED74-SOURCE-JOURNEY-v3.json').read_text());payload=dict(company=cmd['company_id'],product=source['ids']['product'],command=cmd,ack=prior['steps']['create'],before=prior['before'])
o.write_text(json.dumps(dict(status='INTENT_CONTINUE_AFTER_CREATE_ACK_NO_RESUBMIT',operation=m['operation'],request=cmd['request_id'],source_child_sha256=hashlib.sha256(child.encode()).hexdigest()),indent=2)+'\n');x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(payload),capture_output=True,text=True,timeout=120);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
read=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/api-lifecycle-continue2.json'],capture_output=True,text=True,timeout=10);r=json.loads(read.stdout);r.update(operation=m['operation'],source_child_sha256=hashlib.sha256(child.encode()).hexdigest());o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k in ['status','current','error_type','error','full_ci','beta_touched','http_browser_tested','limits','genuine_role_stock_probe']}));raise SystemExit(x.returncode)
