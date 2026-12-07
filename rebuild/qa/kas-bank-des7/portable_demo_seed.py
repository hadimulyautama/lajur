"""Optional SOURCE-ONLY demo preparation on an EMPTY synthetic journal fixture.
Explicit canonical seed precedes matching. Never run against an occupied ledger.
"""
import sys,json
from pathlib import Path
from uuid import uuid5,NAMESPACE_URL
sys.path.insert(0,str(Path(__file__).parent))
import psycopg
from psycopg.types.json import Jsonb
from candidate_gate import ready

def main(*,port=5434,output=Path('/tmp/recovery59')):
 if(output/'portable-demo-seed-intent.json').exists():raise RuntimeError('Seed intent exists; inspect before retry')
 def conn(user):return psycopg.connect(host='/var/run/postgresql',port=port,dbname='sales56_fixture',user=user)
 with conn('lajur_pilot_identity')as c:c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');assert ready(c)
 with conn('postgres')as c:assert c.execute('SELECT count(*)FROM lajur.jurnal').fetchone()==(0,),'Refuse occupied ledger'
 output.mkdir(exist_ok=True);(output/'portable-demo-seed-intent.json').write_text(json.dumps(dict(scope='empty source-only fixture; explicit canonical seed before matching',port=port)))
 rows=[]
 for role,n in [('lajur_pilot_a',2000000),('lajur_pilot_b',3000000)]:
  root=uuid5(NAMESPACE_URL,'kas-bank-portable-source/'+role);key=uuid5(NAMESPACE_URL,'kas-bank-portable-source-request/'+role)
  with conn(role)as c:
   c.execute('SELECT lajur.siapkan_akun_awal()')
   p=dict(tanggal='2026-12-07',nomor='KB-PORTABLE-'+role[-1].upper(),referensi='Sumber jurnal sintetis sebelum pencocokan',baris=[dict(akun='1130',deskripsi='Saldo sintetis',debit=n,kredit=0),dict(akun='3100',deskripsi='Lawan sintetis',debit=0,kredit=n)])
   c.execute("SELECT lajur.simpan_jurnal_manual35(%s,0,%s,'buat',%s)",(root,key,Jsonb(p)));journal=c.execute('SELECT jurnal_id FROM lajur.jurnal_manual WHERE akar_id=%s',(root,)).fetchone()[0];rows.append(dict(role=role,journal=str(journal),minor=n))
 report=dict(status='PASS_EXPLICIT_SYNTHETIC_SOURCE_PREPARATION',canonical_journals=rows,matching_created_journal=False)
 (output/'portable-demo-seed-result.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
if __name__=='__main__':main()
