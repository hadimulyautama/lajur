"""Resume only the definitely-rolled-back recognition; source documents are never replayed."""
from pathlib import Path
import ast,json,subprocess,hashlib
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION'
failed=json.loads((Q/'ASSET74-HISTORY-SOURCE.json').read_text());proof=json.loads((Q/'ASSET74-HISTORY-SOURCE-ROLLBACK-PROOF.json').read_text());seal=json.loads((Q/'INTEGRATED74-FINAL-APPLY.json').read_text())
assert failed['error_type']=='AmbiguousColumn'and failed['current']=='recognition'and proof['status']=='PASS_FAILED_RECOGNITION_NO_EVENT_CLAIM_UNIT_INVOICE_OR_JOURNAL'and proof['journals']==6
assert seal['status']=='PASS_OWNED_FINAL_DELTA_APPLY'and seal['operation']==m['operation']
previous=json.loads((Q/'ASSET74-HISTORY-SOURCE-RESUME.json').read_text());assert previous['error_type']=='ProgrammingError'and previous['error'].startswith("cannot adapt type 'dict'")
o=Q/'ASSET74-HISTORY-SOURCE-RESUME-v2.json';assert not o.exists(),'Reconcile prior receipt, never replay'
module=ast.parse((W/'tests/direct_return74/asset65_history_source.py').read_text());child=ast.literal_eval(next(n.value for n in module.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='child'for t in n.targets)))
start=child.index("ids={n:str(uuid.uuid4())");end=child.index('def save():',start)
child=child[:start]+"payload=json.load(sys.stdin);r=payload['failed'];ids=r['ids'];r.update(status='INTENT_RESUME_DEFINITE_ROLLBACK_RECOGNITION',current=None,prior_error=r.pop('error',None));r.pop('error_type',None)\n"+child[end:]
child=child.replace("out=root/'asset65-history-source.json'","out=root/'asset65-history-source-resume-v2.json'")
start=child.index(" identity=call('identity'");end=child.index(" assets=call('units'",start)
child=child[:start]+r""" identity=r['steps']['identity'];before=r['steps']['before']
 assert before['journals']==6 and identity['company']==payload['company']
 assert c.execute('SELECT count(*)FROM lajur.peristiwa_pembelian_aset65 WHERE id=%s',(ids['recognition'],)).fetchone()==(0,)
 intent=next(x for x in reversed(r['intents'])if x['label']=='recognition');assert intent['state']=='BEFORE_ONE_CALL'
 args=[Jsonb(x)if isinstance(x,dict)else x for x in intent['args']];assert len(args)==5 and isinstance(args[3],Jsonb)
 call('recognition',intent['query'],tuple(args),True)
"""+child[end:]
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
o.write_text(json.dumps(dict(status='INTENT_RESUME_ONLY_FAILED_ASSET65_RECOGNITION',operation=m['operation'],container=m['container']),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(failed=failed,company=failed['company'])),text=True,capture_output=True,timeout=115);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
z=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/asset65-history-source-resume-v2.json'],capture_output=True,text=True,timeout=10);r=json.loads(z.stdout)if z.returncode==0 else dict(status='STOP_READBACK_REQUIRED',error=x.stderr[-1500:]);r.update(operation=m['operation'],container=m['container'],exit=x.returncode);o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['steps','intents','assets']}));raise SystemExit(x.returncode)
