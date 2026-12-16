"""Only changed126 ledger query and completeness rules; no broad suite."""
import io,json,runpy,unittest,hashlib
def run(ctx):
 import ledger125
 from app import buku_besar as d
 unit=runpy.run_path('/qa108/src/rebuild/tests/test_buku_besar.py')
 suite=unittest.TestSuite(unit['Contract'](name)for name in('test_repeated_same_account_lines_are_not_collapsed','test_second_page_carry_is_server_derived','test_truncated_or_gapped_page_is_rejected','test_account_fanout_rejected_and_one_account_bound','test_sql_period_order_rows_and_hide_zero_contract'))
 stream=io.StringIO();result=unittest.TextTestRunner(stream=stream).run(suite)
 assert result.wasSuccessful(),stream.getvalue()
 checks=ledger125.parity(ctx,d.DETAIL_SQL)
 print('PERF119_FOCUSED_RESULT='+json.dumps(dict(status='VERIFIED126_NATIVE_SQL_AND_COMPLETENESS_NOT_LOAD_ACCEPTANCE',delta_unit_tests=result.testsRun,native_cases=checks,sql_sha256=hashlib.sha256(d.DETAIL_SQL.encode()).hexdigest(),beta_changed=False,full_ci=False)),flush=True)
