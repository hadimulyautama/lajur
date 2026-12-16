"""Native delta for change-stamped metadata reuse; no hosted operations."""
import hashlib,io,json,math,runpy,secrets,shutil,subprocess,time,unittest
from pathlib import Path
def run(ctx):
 from app import catalogue_epoch120 as reuse,catalogue_reads118,read_snapshot95,startup76,migration_ownership_core as core,next110_startup
 from psycopg import sql
 unit=runpy.run_path('/qa108/src/rebuild/tests/test_catalogue_epoch120.py')
 result=unittest.TextTestRunner(stream=io.StringIO()).run(unittest.defaultTestLoader.loadTestsFromTestCase(unit['Checks']))
 assert result.wasSuccessful(),str([(t.id(),e)for t,e in result.failures+result.errors])
 checks=[]
 def check(name,ok):
  assert ok,name
  checks.append(name)
 stats={}
 class Meter:
  def __init__(self,raw):self.raw=raw;self.info=raw.info
  def __getattr__(self,k):return getattr(self.raw,k)
  def __enter__(self):self.raw.__enter__();return self
  def __exit__(self,*a):return self.raw.__exit__(*a)
  def execute(self,q,p=None,**kw):
   stats[str(q)]=stats.get(str(q),0)+1
   return self.raw.execute(q,p,**kw)
 def ready(role):
  stats.clear()
  with ctx['connect'](role)as raw:
   raw.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
   with read_snapshot95.ReadSnapshot(Meter(raw))as c:
    valid=next110_startup.ready(c)
    bound=c.execute('SELECT pengguna_id,perusahaan_id FROM lajur.konteks()').fetchone()
  return valid,dict(stats),bound
 with ctx['setup'].admin()as c:
  c.execute('CREATE TABLE public.qa_epoch120_marker(i integer)')
  c.execute('INSERT INTO public.qa_epoch120_marker VALUES(0)')
  c.commit()
  before=startup76.facts(core,c,time.monotonic()+90)
 reuse.clear()
 first,one,actor=ready(ctx['role'])
 second,two,actor2=ready(ctx['role'])
 third,three,_=ready(ctx['role'])
 print('PERF119_CACHE_NATIVE_COUNTS='+json.dumps(dict(first=one.get(catalogue_reads118.QUERY,0),second=two.get(catalogue_reads118.QUERY,0),third=three.get(catalogue_reads118.QUERY,0),stamp=len(reuse._ENTRIES),verdicts=[first,second,third],raw_first_calls=len(one))),flush=True)
 check('full initial validation then repeat request metadata hash reuse with fresh context',first and second and third and actor==actor2 and one.get(catalogue_reads118.QUERY,0)>0 and two.get(catalogue_reads118.QUERY,0)==three.get(catalogue_reads118.QUERY,0)==0)
 other,other_stats,other_actor=ready('lajur_pilot_b')
 check('second tenant keeps its own context and performs separate first validation',other and other_actor!=actor and other_stats.get(catalogue_reads118.QUERY,0)>0)
 with ctx['setup'].admin()as c:
  c.execute('UPDATE public.qa_epoch120_marker SET i=i+1');c.commit()
 after_dml,after_stats,_=ready(ctx['role'])
 check('any committed database write forces complete validation',after_dml and after_stats.get(catalogue_reads118.QUERY,0)>0)
 with ctx['setup'].admin()as c:
  c.execute('BEGIN');c.execute('UPDATE public.qa_epoch120_marker SET i=i+1')
  inflight,inflight_stats,_=ready(ctx['role'])
  c.rollback()
 check('inflight writer never uses cross-request hash',inflight and inflight_stats.get(catalogue_reads118.QUERY,0)>0)
 # Only alter an owned synthetic schema function cost; never a production role,
 # ACL, clock, migration seal or financial writer implementation.
 registry=next(q for q,p,e in next110_startup.catalogue_checks()if q.startswith('SELECT lajur.registri_')and p is None)
 name=registry.removeprefix('SELECT lajur.').removesuffix('()')
 with ctx['setup'].admin()as c:
  cost=c.execute("SELECT p.procost FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname=%s AND p.pronargs=0",(name,)).fetchone()[0]
  c.execute(sql.SQL('ALTER FUNCTION lajur.{}()COST {}').format(sql.Identifier(name),sql.Literal(float(cost)+1)));c.commit()
 try:
  try:drift=ready(ctx['role'])[0]
  except (ValueError,RuntimeError):drift=False
  check('DDL drift invalidates prior success and current canonical validator rejects it',drift is False)
 finally:
  with ctx['setup'].admin()as c:
   c.execute(sql.SQL('ALTER FUNCTION lajur.{}()COST {}').format(sql.Identifier(name),sql.Literal(float(cost))));c.commit()
 restored,restore_stats,_=ready(ctx['role'])
 check('compatible rollback revalidates completely before reuse',restored and restore_stats.get(catalogue_reads118.QUERY,0)>0)
 with ctx['setup'].admin()as c:startup76.same_facts(before,startup76.facts(core,c,time.monotonic()+90))
 print('PERF119_FOCUSED_RESULT='+json.dumps(dict(status='VERIFIED_NATIVE_CHANGE_STAMP_CACHE_NOT_RELEASED',unit_tests=result.testsRun,checks=checks,canonical_facts_unchanged=True,beta_changed=False,full_ci=False,limits=['Owned PG18.7 .5CPU/500MB, two principals, current76 canonical validators','SQL/native only, public HTTP benchmark follows if this seam passes','Every write invalidates conservatively; cache never stores access decisions or business data']),sort_keys=True),flush=True)
