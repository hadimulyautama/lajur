"""New synchronous metadata cohort delta, owned PG18.7/schema76 only.
No journal math, browser or unchanged epoch120 boundary suite is repeated.
"""
import hashlib,json,os,re,sys,threading,time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
def run(ctx):
 from app import catalogue_reads118 as m,catalogue_epoch120 as reuse,jurnal_umum_gate as gate,next110_startup as current
 from app.read_snapshot95 import ReadSnapshot
 from app.health_catalogue import _key
 # Same enabled existing modules, all background jobs and fixture flags off.
 text='\n'.join(p.read_text()for p in Path('/qa108/src/rebuild/app').glob('*.py'))
 for key in set(re.findall(r"""['"](LAJUR_[A-Z0-9_]+)['"]""",text)):
  if key.endswith(('_ENABLED','_POSTING')):os.environ[key]='0'if any(v in key for v in('RUNNER','ISOLATED','CANDIDATE','FIXTURE'))else'1'
 raw_values=[]
 for role in('lajur_pilot_a','lajur_pilot_b'):
  with ctx['connect'](role)as raw:
   raw.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
   result=raw.execute(current.REGISTRY_SQL).fetchone()
   assert result==(current.REGISTRY_SHA,)
   raw_values.append(dict(role=role,pinned_raw_hash=True))
 guard=threading.Lock();events=Counter();projection_markers=Counter();scalar_markers=Counter();last_markers={};real_stamp=reuse._stamp
 fields=('host','port','dbname','user','database','session_user','current_user','postmaster_start','snapshot','wal','readonly','isolation','xid_unassigned','primary','no_temp','search_path','quote_identifiers','standard_strings','client_encoding','datestyle','extra_float_digits','schemas','config_load','server_version','no_writer','timezone','intervalstyle','bytea','numeric_locale','monetary_locale')
 def observe_stamp(cat,row):
  result=real_stamp(cat,row)
  with guard:
   events['stamp_eligible'if result is not None else'stamp_ineligible']+=1
   if result is not None:
    role=cat.connection.role;previous=last_markers.get(role)
    if previous is not None and previous!=result:
     for i,(a,b)in enumerate(zip(previous,result)):
      if a!=b:events['marker_change_'+fields[i]]+=1
    last_markers[role]=result
   if result is None and type(row)is tuple and len(row)==26:
    for i,label in((6,'not_readonly'),(8,'assigned_xid'),(9,'recovery'),(10,'temporary_schema'),(20,'active_writer')):
     if row[i]is not True:events[label]+=1
    parts=row[4].split(':')if isinstance(row[4],str)else[]
    if len(parts)!=3 or parts[0]!=parts[1]or parts[2]:events['nonempty_snapshot']+=1
  return result
 real_lookup=reuse.lookup
 def lookup(cat,keys):
  marker,cached=real_lookup(cat,keys)
  cat.connection.marker=hashlib.sha256(repr(marker).encode()).hexdigest()if marker is not None else None
  return marker,cached
 class Conn:
  def __init__(self,raw,role):self.raw,self.role,self.marker=raw,role,None
  def __getattr__(self,k):return getattr(self.raw,k)
  def __enter__(self):self.raw.__enter__();return self
  def __exit__(self,*a):return self.raw.__exit__(*a)
  def execute(self,q,p=None,**kw):
   if q==m.QUERY:
    with guard:
     events['projection_'+self.role]+=1
     projection_markers[self.role+':'+str(self.marker)]+=1
   if q==current.REGISTRY_SQL:
    with guard:
     events['scalar_'+self.role]+=1
     scalar_markers[self.role+':'+str(self.marker)]+=1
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
     assert before==after and result is True and cat.rows.get(_key(current.REGISTRY_SQL,None))==(current.REGISTRY_SHA,)
     return dict(role=role,ready=result,owned=owned,rows=size,ms=round(1000*(time.perf_counter()-start),3))
  with ThreadPoolExecutor(max_workers=5)as pool:return list(pool.map(one,['lajur_pilot_a']*4+['lajur_pilot_b']))
 reuse.clear()
 with patch.object(reuse,'_stamp',side_effect=observe_stamp),patch.object(reuse,'lookup',side_effect=lookup):results=cohort()
 assert all(r['ready']and r['rows']>0 for r in results)
 assert len(reuse._ENTRIES)<=reuse._LIMIT
 summary=dict(events=events,projection_per_exact_marker=projection_markers,scalar_per_exact_marker=scalar_markers,raw_hash_parity=raw_values,requests=results,cache_entries=len(reuse._ENTRIES),all_principals_unchanged=True,scope='owned socket native metadata only; not HTTP/TLS or scale proof')
 print('PERF119_METADATA128_SCALAR='+json.dumps(summary,sort_keys=True),flush=True)
 # Real role contexts and successful live markers decide whether synchronization
 # can help. Never weaken ineligible stamp guards to make a test pass.
 assert events['stamp_eligible']>0,'No eligible real markers; investigate reason counters'
 assert all(v==1 for v in projection_markers.values()),'Real eligible cold cohort repeated a full projection on the same exact role/snapshot/WAL marker'
 assert sum(projection_markers.values())<5,'No actual projection reduction in cold cohort'
 assert all(v==1 for v in scalar_markers.values())and 0<sum(scalar_markers.values())<5,'Pinned scalar was not safely coalesced/reused'
 reuse.clear()
 # Only the seven new scalar delta units; unchanged cohort/epoch proofs reused.
 import subprocess
 result=subprocess.run([sys.executable,'-B','/qa108/src/rebuild/tests/test_catalogue_scalar128.py'],text=True,capture_output=True)
 assert result.returncode==0,'New cohort unit delta failed'
 print('PERF119_FOCUSED_RESULT='+json.dumps(dict(status='VERIFIED128_NATIVE_PINNED_SCALAR_ONLY',new_units=7,native_requests=5,full_projection_calls=sum(projection_markers.values()),scalar_calls=sum(scalar_markers.values()),raw_hash_parity=raw_values,marker_changes=dict(events),beta_changed=False,full_ci=False,unchanged_epoch_boundary_proofs_reused=True)),flush=True)
