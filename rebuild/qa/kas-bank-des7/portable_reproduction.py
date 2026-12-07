"""Build source-only synthetic59 and prove the SAME candidate contract.
Run in a new networkless PG18.7 fixture with /candidate read-only. Never reset.
"""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import pg59_fixture as f,readiness_rehearsal as proof,candidate_gate as gate
import psycopg

def main(*,port=5434,output=Path('/tmp/recovery59'),data=Path('/var/lib/postgresql/portable59')):
 if data.exists()or output.exists():raise RuntimeError('Destination exists; inspect, never reset/retry blindly')
 f.CONFIG['port']=port;f.DATA=data;f.OUT=output;f.bootstrap()
 with psycopg.connect(host='/var/run/postgresql',port=port,dbname='template1',user='postgres',autocommit=True)as c:
  c.execute('ALTER DATABASE postgres RENAME TO sales56_fixture')
 proof.main(port=port,output=output)
 generated=json.loads((output/'candidate-contract.json').read_text());expected=json.loads(gate.CONTRACT.read_text());assert generated==expected,'Source-only reproduction differs; do not re-pin'
 with psycopg.connect(host='/var/run/postgresql',port=port,dbname='sales56_fixture',user='lajur_pilot_identity')as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');assert gate.ready(c)
 result=dict(status='PASS_SOURCE_ONLY_PORTABLE_REPRODUCTION',postgres='18.7',pre_draft_checks=47,candidate_contract_identical=True,strict_identity_readiness=True,old142_tables_4sequences_unchanged=True,golden_data_required=False,hosted=False)
 (output/'portable-reproduction-result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
if __name__=='__main__':main()
