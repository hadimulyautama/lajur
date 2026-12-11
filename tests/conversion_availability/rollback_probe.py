"""Transactional rollback of additive read facade on owned fixture only."""
from pathlib import Path
import subprocess,json,hashlib
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/conversion-availability';D=['/usr/local/bin/docker','--context','desktop-linux'];m=json.loads((W/'docs/qa/direct_return74/FIXTURE74-SOURCE73-availability-des11.json').read_text());o=Q/'ROLLBACK.json';assert not o.exists()
child=r'''import sys,json
sys.path.insert(0,'/tmp/qa-deps');import psycopg
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)as c:
 before=c.execute('SELECT lajur.registri_lot_fisik72(),lajur.registri_inti_keuangan74(),lajur.registri_kesiapan_konversi()').fetchone()
 c.execute('BEGIN')
 try:
  c.execute('DROP FUNCTION lajur.registri_kesiapan_konversi()');c.execute('DROP FUNCTION lajur.baca_kesiapan_konversi(text,jsonb)')
  assert c.execute("SELECT to_regprocedure('lajur.baca_kesiapan_konversi(text,jsonb)')IS NULL").fetchone()==(True,)
  assert c.execute('SELECT lajur.registri_lot_fisik72(),lajur.registri_inti_keuangan74()').fetchone()==before[:2]
 finally:c.execute('ROLLBACK')
 assert c.execute('SELECT lajur.registri_lot_fisik72(),lajur.registri_inti_keuangan74(),lajur.registri_kesiapan_konversi()').fetchone()==before
print(json.dumps(dict(status='PASS_ADDITIVE_READER_ROLLBACK_REHEARSAL',canonical_registries_unchanged=True,read_extension_restored=True,business_writes=0,beta_touched=False)))
'''
p=subprocess.run(D+['exec','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],capture_output=True,text=True,timeout=25);r=json.loads(p.stdout)if p.returncode==0 else dict(status='FAIL_STOP',error=p.stderr[-1800:]);r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));raise SystemExit(p.returncode)
