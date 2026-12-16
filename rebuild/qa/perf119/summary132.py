"""Summary132: native-only SQL delta; public writers for oracle, rollback owned rows."""
import hashlib,json
from datetime import timedelta
from uuid import uuid4
from psycopg.types.json import Jsonb
BASELINE_SUMMARY_SHA='c89c2700b1619fa1619f7f385aeace0b6c56a2c8fd8d41774e31e5a07e86f513'
def emit(name,value):print('PERF119_'+name+'='+json.dumps(value,sort_keys=True,default=str),flush=True)
def verify(ctx,previous,candidate,*,large=False):
 check=[]
 def need(name,value):
  assert value,name
  check.append(name)
 assert hashlib.sha256(previous.SUMMARY_SQL.encode()).hexdigest()==BASELINE_SUMMARY_SHA
 assert previous.DETAIL_SQL==candidate.DETAIL_SQL
 # Prove bigint aggregation returns exact numeric even beyond signed64, independently
 # of the per-journal writer ceiling. These VALUES are not ledger mutations.
 with ctx['connect']('lajur_pilot_a')as c:
  types=c.execute("SELECT attname,atttypid::regtype::text FROM pg_attribute WHERE attrelid='lajur.baris_jurnal'::regclass AND attname IN('debit','kredit')ORDER BY attname").fetchall()
  need('current public column types are bigint',types==[('debit','bigint'),('kredit','bigint')])
  old,new,kind=c.execute("SELECT sum(d::numeric-k::numeric),sum(d)-sum(k),pg_typeof(sum(d))::text FROM(VALUES(9223372036854775807::bigint,0::bigint),(9223372036854775807::bigint,0::bigint),(0::bigint,1::bigint))v(d,k)").fetchone()
  need('independent arithmetic beyond signed64',(int(old),int(new),kind)==(18446744073709551613,18446744073709551613,'numeric'))
  c.rollback()
 if not large:
  for role,opening,debit,credit in [('lajur_pilot_a',100,40,10),('lajur_pilot_b',700,9,4)]:
   with ctx['connect'](role)as c:
    c.execute('BEGIN')
    try:
     actor,company=c.execute('SELECT *FROM lajur.konteks()').fetchone()
     c.execute("SELECT lajur.buat_rekening('1198','Owned summary132 oracle','aset','debit','1100')")
     c.execute("SELECT lajur.buat_rekening('2198','Owned credit summary132 oracle','liabilitas','kredit','2000')")
     def post(day,lines):
      ident=uuid4()
      c.execute("INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,'Owned summary132 oracle',%s)",(ident,company,actor,Jsonb(lines)))
      c.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(ident,day,ident))
     line=lambda code,d=0,k=0:dict(akun=code,debit=d,kredit=k)
     start,end=ctx['start'],ctx['end']
     post(start-timedelta(days=1),[line('1198',opening),line('2198',k=opening)])
     post(start,[line('1198',debit),line('2198',k=debit)])
     post(start+timedelta(days=1),[line('1198',1),line('1198',k=credit),line('2198',d=credit-1)])
     post(end+timedelta(days=1),[line('1198',999),line('2198',k=999)])
     # Three period legs, including repeated same-account debit/credit legs.
     selected=candidate.select(dict(awal=str(start),akhir=str(end),akun='1198',kosong='1',per_page='20'),end)
     report=candidate.read(c,selected);a=report.accounts[0]
     need('independent opening/debit/credit/count/closing '+role,(a.opening,a.debit,a.credit,a.lines,a.closing)==(opening,debit+1,credit,3,opening+debit+1-credit))
     params=dict(start=start,end=end,account='1198',empty=True,limit=20,offset=0)
     need('canonical public-writer exact SQL parity '+role,c.execute(previous.SUMMARY_SQL,params).fetchall()==c.execute(candidate.SUMMARY_SQL,params).fetchall())
     negative=candidate.read(c,candidate.select(dict(awal=str(start),akhir=str(end),akun='2198',kosong='1'),end)).accounts[0]
     need('independent credit-normal negative opening/closing '+role,(negative.normal,negative.opening,negative.debit,negative.credit,negative.lines,negative.closing)==('kredit',-opening,credit-1,debit,2,-opening+credit-1-debit))
     # Future-only transactions must not make an account appear before cutoff.
     past=dict(params,end=start-timedelta(days=2),empty=False)
     need('zero hidden before first journal '+role,c.execute(candidate.SUMMARY_SQL,past).fetchall()==[])
     empty=c.execute(candidate.SUMMARY_SQL,dict(past,empty=True)).fetchall()
     need('explicit zero shown exactly '+role,len(empty)==1 and tuple(map(int,empty[0][4:8]))==(0,0,0,0))
     # Credit-normal display and archived accounts must preserve the same totals.
     c.execute("SELECT lajur.ubah_rekening('1198','Owned archived summary132','aset','debit','1100',false)")
     archived=c.execute(candidate.SUMMARY_SQL,params).fetchall()
     need('archived posting history retained '+role,len(archived)==1 and archived[0][2]is False and int(archived[0][4])==opening)
    finally:c.rollback()
    need('oracle transaction removed '+role,c.execute("SELECT count(*)FROM lajur.rekening WHERE kode IN('1198','2198')").fetchone()[0]==0)
  emit('SUMMARY132_PREFLIGHT',dict(status='VERIFIED',checks=check,mutation_scope='Public writer oracle rolled back; no journal/table bypass'))
  return check
 plans=[];timings={'baseline':[],'candidate':[]}
 for role in('lajur_pilot_a','lajur_pilot_b'):
  with ctx['connect'](role)as c:
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
   try:
    for start in(ctx['start']-timedelta(days=1),ctx['start'],ctx['start']+timedelta(days=1)):
     for account,empty,limit,offset in[('1110',False,20,0),('',False,20,0),('',True,10,10),('3100',True,20,0)]:
      args=dict(start=start,end=ctx['end'],account=account,empty=empty,limit=limit,offset=offset)
      candidate.budget(c)
      need('large summary rows/totals parity '+role+' '+str(start)+' '+account+' '+str(empty),c.execute(previous.SUMMARY_SQL,args).fetchall()==c.execute(candidate.SUMMARY_SQL,args).fetchall())
    args=dict(start=ctx['start'],end=ctx['end'],account='1110',empty=False,limit=20,offset=0)
    def flatten(node):
     value={k:node[k]for k in('Node Type','Relation Name','Index Name','Actual Rows','Actual Loops','Shared Hit Blocks','Shared Read Blocks','Temp Read Blocks','Temp Written Blocks','Sort Method','Sort Space Used','Rows Removed by Filter','Output')if k in node}
     return[value]+[x for child in node.get('Plans',[])for x in flatten(child)]
    for order,label in enumerate(('baseline','candidate','candidate','baseline')):
     query=previous.SUMMARY_SQL if label=='baseline'else candidate.SUMMARY_SQL
     result=c.execute('EXPLAIN(ANALYZE,BUFFERS,VERBOSE,TIMING FALSE,FORMAT JSON) '+query,args).fetchone()[0][0]
     timings[label].append(result['Execution Time'])
     plans.append(dict(role=role,order=order,label=label,execution_ms=result['Execution Time'],planning_ms=result.get('Planning Time'),jit=result.get('JIT'),plan=flatten(result['Plan'])))
   finally:c.rollback()
 emit('SUMMARY132_NATIVE',dict(status='VERIFIED',checks=check,baseline_sha=BASELINE_SUMMARY_SHA,candidate_sha=hashlib.sha256(candidate.SUMMARY_SQL.encode()).hexdigest(),timings_ms=timings,plans=plans,scope='Exact83110 fixture, serial native plan timing; not HTTP/network latency'))
 return check
