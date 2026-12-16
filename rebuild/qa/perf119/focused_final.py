"""New synchronous metadata cohort delta, owned PG18.7/schema76 only.
No journal math, browser or unchanged epoch120 boundary suite is repeated.
"""
import json,os,re,sys,threading,time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
def run(ctx):
 from app import catalogue_reads118 as m,catalogue_epoch120 as reuse,jurnal_umum_gate as gate
 from app.read_snapshot95 import ReadSnapshot
 from app.health_catalogue import _key
 # Same enabled existing modules, all background jobs and fixture flags off.
 text='\n'.join(p.read_text()for p in Path('/qa108/src/rebuild/app').glob('*.py'))
 for key in set(re.findall(r"""['"](LAJUR_[A-Z0-9_]+)['"]""",text)):
  if key.endswith(('_ENABLED','_POSTING')):os.environ[key]='0'if any(v in key for v in('RUNNER','ISOLATED','CANDIDATE','FIXTURE'))else'1'
 guard=threading.Lock();events=Counter();real_stamp=reuse._stamp
 def observe_stamp(cat,row):
  result=real_stamp(cat,row)
  with guard:
   events['stamp_eligible'if result is not None else'stamp_ineligible']+=1
   if result is None and type(row)is tuple and len(row)==26:
    for i,label in((6,'not_readonly'),(8,'assigned_xid'),(9,'recovery'),(10,'temporary_schema'),(20,'active_writer')):
     if row[i]is not True:events[label]+=1
    parts=row[4].split(':')if isinstance(row[4],str)else[]
    if len(parts)!=3 or parts[0]!=parts[1]or parts[2]:events['nonempty_snapshot']+=1
  return result
 class Conn:
  def __init__(self,raw,role):self.raw,self.role=raw,role
  def __getattr__(self,k):return getattr(self.raw,k)
  def __enter__(self):self.raw.__enter__();return self
  def __exit__(self,*a):return self.raw.__exit__(*a)
  def execute(self,q,p=None,**kw):
   if q==m.QUERY:
    with guard:events['projection_'+self.role]+=1
   return self.raw.execute(q,p,**kw)
 def cohort():
  barrier=threading.Barrier(5)
  def one(role):
   start=time.perf_counter()
   with ctx['connect'](role)as raw:
    raw.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
    before=raw.execute('SELECT *FROM lajur.konteks()').fetchone()
    barrier.wait(timeout=20)
    with ReadSnapshot(Conn(raw,role))as cat:
     result=gate.ready(cat);owned=id(cat.rows);size=len(cat.rows)
     after=raw.execute('SELECT *FROM lajur.konteks()').fetchone()
     assert before==after and result is True
     return dict(role=role,ready=result,owned=owned,rows=size,ms=round(1000*(time.perf_counter()-start),3))
  with ThreadPoolExecutor(max_workers=5)as pool:return list(pool.map(one,['lajur_pilot_a']*4+['lajur_pilot_b']))
 reuse.clear()
 with patch.object(reuse,'_stamp',side_effect=observe_stamp):results=cohort()
 assert all(r['ready']and r['rows']>0 for r in results)
 assert len(reuse._ENTRIES)<=reuse._LIMIT
 summary=dict(events=events,requests=results,cache_entries=len(reuse._ENTRIES),all_principals_unchanged=True,scope='owned socket native metadata only; not HTTP/TLS or scale proof')
 print('PERF119_METADATA127_COHORT='+json.dumps(summary,sort_keys=True),flush=True)
 # Real role contexts and successful live markers decide whether synchronization
 # can help. Never weaken ineligible stamp guards to make a test pass.
 assert events['stamp_eligible']>0,'No eligible real markers; investigate reason counters'
 assert events['projection_lajur_pilot_a']==1 and events['projection_lajur_pilot_b']==1,'Real cold cohort did not coalesce to one full projection per role'
 reuse.clear()
 # Only the five new delta units; unchanged epoch120 proofs reused.
 import subprocess
 result=subprocess.run([sys.executable,'-B','/qa108/src/rebuild/tests/test_catalogue_cohort127.py'],text=True,capture_output=True)
 assert result.returncode==0,'New cohort unit delta failed'
 print('PERF119_FOCUSED_RESULT='+json.dumps(dict(status='VERIFIED127_NATIVE_METADATA_COHORT_ONLY',new_units=5,native_requests=5,full_projection_calls=2,beta_changed=False,full_ci=False,unchanged_epoch_boundary_proofs_reused=True)),flush=True)
