"""Exact SQL guard expressions on fixed clocks; isolated PostgreSQL, no posting."""
from pathlib import Path
import json,subprocess,re
W=Path(__file__).resolve().parents[3];out=W/'docs/qa/dp-pembelian86/BUSINESS-DAY70.json';assert not out.exists()
names=['backend/migrations/0070_uang_muka_pembelian_adaptor.sql','backend/migrations/0070_uang_muka_pembelian_perintah.sql'];expressions=[]
for n in names:
 s=(W/n).read_text();m=re.search(r"day>(\(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta'\)::date)",s);assert m and 'day>CURRENT_DATE'not in s;expressions.append(m[1])
assert expressions[0]==expressions[1]
child="""import sys,json
sys.path.insert(0,'/tmp/qa-deps');import psycopg
p=json.load(sys.stdin);results=[]
cases=[('2026-12-09T16:59:59Z','2026-12-09'),('2026-12-09T17:00:00Z','2026-12-10'),('2026-12-09T23:59:59Z','2026-12-10'),('2026-12-10T00:00:00Z','2026-12-10')]
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='lajur_dp70_calibration_wib')as c:
 c.execute('SET TRANSACTION READ ONLY')
 for zone in ['UTC','Asia/Jakarta','America/New_York']:
  c.execute("SELECT set_config('TimeZone',%s,true)",(zone,))
  for moment,today in cases:
   expr=p['expression'].replace('CURRENT_TIMESTAMP','%s::timestamptz')
   actual=c.execute('SELECT '+expr,(moment,)).fetchone()[0];assert str(actual)==today
   decisions=c.execute('SELECT %s::date>'+expr+',(%s::date+1)>'+expr,(today,moment,today,moment)).fetchone();assert decisions==(False,True)
   old=c.execute("SELECT (%s::timestamptz AT TIME ZONE current_setting('TimeZone'))::date",(moment,)).fetchone()[0]
   results.append(dict(zone=zone,instant=moment,business_date=today,today_allowed=True,tomorrow_rejected=True,old_session_date=str(old)))
 assert c.execute("SELECT current_setting('transaction_read_only')").fetchone()==('on',)
assert any(x['zone']=='UTC'and x['old_session_date']!=x['business_date']for x in results)
print(json.dumps(dict(status='PASS_EXACT_SQL_WIB_BOUNDARIES_AND_SESSION_ZONE_INDEPENDENCE',cases=results,business_writes=0,sql_functions=2)))
"""
x=subprocess.run(['/usr/local/bin/docker','--context','desktop-linux','exec','-i','bcdc46355ddf8e00217f743693921426985c7c358b04f174887efdb72be5d42b','gosu','postgres','python','-B','-c',child],input=json.dumps(dict(expression=expressions[0])),capture_output=True,text=True,timeout=15)
assert x.returncode==0,x.stderr[-1200:];r=json.loads(x.stdout);r['source_paths']=names;out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(dict(status=r['status'],cases=len(r['cases']),sql_functions=2,business_writes=0)))
