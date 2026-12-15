"""Reviewed single-file startup delta alongside historical unchanged business proof.
No DB, network, status mutation, test skipping or arbitrary hash exceptions.
Historical receipts retain their own identity/scope; this is not exact file reuse.
"""
import ast,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
TARGET='rebuild/app/pajak_pasangan_startup.py'
BEFORE='a4e12925c1ddef2572cbe837142203053d9581a778473ea572f0faf083b37f45'
AFTER='da132761b24382131b4a1dca22b9763e73cc8aea8e9c63e6360e77ce6f173f24'
PROOF_SHA='28fc1827713895b2737a60622320f1d40b087bb3767837b8f877553fe379fbb9'
CHANGED=['async_ready','expected_system_catalogue','feature_ready','ready']
def digest(raw):return hashlib.sha256(raw).hexdigest()
def nodes(raw):
 return {getattr(n,'name','node_'+str(i)):ast.dump(n,include_attributes=False)for i,n in enumerate(ast.parse(raw).body)}
def verify_startup_delta(path,historical_sha):
 if path!=TARGET or historical_sha!=BEFORE:return False
 try:
  current=ROOT/TARGET;baseline=Path(__file__).with_name('pajak_pasangan75_before110.py.txt');packet=Path(__file__).with_name('STARTUP-DELTA110.json')
  if any(p.is_symlink()for p in(current,baseline,packet)):return False
  a,b,payload=baseline.read_bytes(),current.read_bytes(),packet.read_bytes()
  if digest(a)!=BEFORE or digest(b)!=AFTER or digest(payload)!=PROOF_SHA:return False
  old,new=nodes(a),nodes(b)
  if sorted(k for k in set(old)|set(new)if old.get(k)!=new.get(k))!=CHANGED:return False
  proof=json.loads(payload)
  if proof['before_sha256']!=BEFORE or proof['after_sha256']!=AFTER or proof['source_path']!=TARGET or proof['changed_functions']!=CHANGED:return False
  if proof['private_grants_added']or proof['canonical_writer_changed']or proof['beta_changed']or proof['full_ci']:return False
  native=proof['baseline75_and_successor76'];consumer=proof['installed76_consumers_worker']
  if(native['candidate'],native['run'],native['job'])!=('c73b06fc7775fdfd6dadb28522bc133e23a0b8a4',49135260021,151147432502):return False
  if(consumer['candidate'],consumer['run'],consumer['job'])!=('0101c4d435e5f103f627cb4e2f737c689676d202',49133443814,151141675908):return False
  for evidence,count in[(native,14),(consumer,11)]:
   result=evidence['result']
   if result['beta_changed']or result['full_ci']or result['release_ready']or len(result['checks'])!=count or any(c['status']!='PASS'for c in result['checks']):return False
  names=[c['name']for c in native['result']['checks']]
  if not all(any(n.startswith(role+' intact75 startup')for n in names)for role in['staff_A','staff_B','identity']):return False
  scan=consumer['result']['worker_scan']
  if any(scan[k]!=0 for k in['selected','committed','failed','errors','health_errors'])or scan['timed_out']or scan['scanned_roles']!=2 or scan['health_updates']!=2:return False
  unit=proof['disabled_no_query']
  if unit['local_delta_checks']!=6 or not unit['passed']or unit['official_targeted_units_job']!=151141675857 or unit['official_targeted_units_status']!='success':return False
  return True
 except(OSError,ValueError,TypeError,KeyError,SyntaxError):return False
