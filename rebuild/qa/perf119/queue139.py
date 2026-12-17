"""Exact FIFO139 source pair; genuine module import per isolated QA phase."""
import hashlib,importlib.util,json,os,subprocess,sys
from pathlib import Path
BASE='b4c667f6341bf185325cbe3134070b9b0ca9aa3e8d5aeb01816680a0c16b1a9c'
NEW='f65be09ea2dc5b47960f428cf2c242145c173851785aa993f0b87b88b57d384a'
ROOT=Path('/qa108/src')
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def preflight():
 assert digest(ROOT/'rebuild/app/identity_pool118.py')==NEW
 assert digest(ROOT/'rebuild/qa/perf119/baseline/identity_pool127.py')==BASE
 assert digest(ROOT/'rebuild/app/next110_registry.sql')=='1a6fdbb5b84aba51e4a6a311d560a4142b35756fb81c3f130f6a6c4a41bb06f3'
 assert not(ROOT/'rebuild/tools/next110_registry76_installer.sql').exists()
 return dict(base='de47b740961d0a3d24329bf6a5f2ce073f7ec408',old=BASE,new=NEW,
  scope='Only FIFO pool source; held128 query excluded, all limits/auth queries/workflow preserved',
  unit_proof='Exact private PR129 targeted tests; not repeated in this native job',
  identity_observation_reused=49879854065)

def load_variant(label):
 assert label in('baseline','candidate')
 assert 'app.web'not in sys.modules and'app.identity_pool118'not in sys.modules
 if label=='baseline':
  import app
  path=ROOT/'rebuild/qa/perf119/baseline/identity_pool127.py'
  assert digest(path)==BASE
  spec=importlib.util.spec_from_file_location('app.identity_pool118',path)
  module=importlib.util.module_from_spec(spec)
  sys.modules['app.identity_pool118']=module;app.identity_pool118=module
  spec.loader.exec_module(module)
 from app import identity_pool118 as pool
 assert digest(Path(pool.__file__))==(BASE if label=='baseline'else NEW)
 assert(pool._LIMIT,pool._WAIT_SECONDS,pool._MAX_AGE,pool._IDLE_SECONDS)==(2,3.,60.,15.)
 assert pool._ACTIVE==0 and not pool._IDLE
 print('PERF119_QUEUE139_VARIANT='+json.dumps(dict(label=label,source_sha256=digest(Path(pool.__file__)),
  mode='Fresh isolated Python process; exact original127 or reviewed FIFO module before normal app imports',
  control_limits_unchanged=True)),flush=True)

def read_driver():
 assert Path('/qa124/state.json').is_file()
 phases=[]
 for order,(concurrency,label)in enumerate([(n,k)for n in(5,25)for k in('baseline','candidate','candidate','baseline')]):
  p=subprocess.run([sys.executable,'-B',str(ROOT/'rebuild/qa/perf119/capacity124.py'),
      '--phase',label,str(concurrency),str(order)],capture_output=True,text=True,timeout=90)
  found=[]
  for line in p.stdout.splitlines():
   if line.startswith('PERF119_'):
    print(line,flush=True)
    if line.startswith('PERF119_QUEUE139_PHASE_RESULT='):
     found.append(json.loads(line.split('=',1)[1]))
  if p.returncode or len(found)!=1:raise RuntimeError('Owned queue139 phase failed '+str(order))
  phases.append(dict(order=order,label=label,concurrency=concurrency,result=found[0]))
 print('PERF119_FOCUSED_RESULT='+json.dumps(dict(status='QUEUE139_DIAGNOSTIC_COMPLETE_REVIEW_METRICS_NOT_AUTOMATIC_RELEASE',
  phases=phases,base='de47b740961d0a3d24329bf6a5f2ce073f7ec408',old=BASE,new=NEW,
  workload='83110 canonical journals/two companies; same4routes and ABBA5/25',
  resource_limits=dict(cpu=.5,memory_bytes=500000000,network='none'),
  limits=['Perphase process isolation is identical for bothvariants; do not compare absolute latency with previous137 singleprocess measurements',
          'ASGI full content only; not physical browser/public TLS/Rustnetwork or production capacity',
          'Shared fixture CPU includes app, PostgreSQL and client; parallel requests are not people',
          'FIFO alone is not asserted to fix independent Book SQL57014 or every overload error'],
  beta_changed=False,full_ci=False),sort_keys=True),flush=True)
