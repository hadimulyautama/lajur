"""Small delta only: new SQL semantics and independent canonical balance oracle."""
import io,json,runpy,unittest
def run(ctx):
 import ledger125
 from app import buku_besar as d
 unit=runpy.run_path('/qa108/src/rebuild/tests/test_buku_besar.py')
 suite=unittest.defaultTestLoader.loadTestsFromTestCase(unit['Contract'])
 stream=io.StringIO();result=unittest.TextTestRunner(stream=stream).run(suite)
 assert result.wasSuccessful(),stream.getvalue()
 checks=ledger125.parity(ctx,d.DETAIL_SQL)
 print('PERF119_FOCUSED_RESULT='+json.dumps(dict(status='VERIFIED_LEDGER125_SQL_DELTA_NOT_BURST_PROOF',unit_tests=result.testsRun,native_cases=checks,default_candidate_sql_sha256=__import__('hashlib').sha256(d.DETAIL_SQL.encode()).hexdigest(),beta_changed=False,full_ci=False),sort_keys=True),flush=True)
