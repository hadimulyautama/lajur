"""Sanitized failure boundary for the synthetic build fixture."""
import runpy
import subprocess
import psycopg

try:
    runpy.run_path('/app/qa/independent_pg_fixture.py', run_name='__main__')
except psycopg.Error as exc:
    state = exc.sqlstate if isinstance(exc.sqlstate, str) and len(exc.sqlstate) == 5 and exc.sqlstate.isalnum() else 'NONE'
    raise SystemExit('FIXTURE_POSTGRES_SQLSTATE=' + state) from None
except subprocess.CalledProcessError as exc:
    raise SystemExit('FIXTURE_PROCESS_STATUS=' + str(exc.returncode)) from None
except Exception as exc:
    name = type(exc).__name__
    allowed = {'AssertionError','RuntimeError','ValueError','PermissionError','FileNotFoundError','ImportError','ModuleNotFoundError'}
    raise SystemExit('FIXTURE_FAILURE=' + (name if name in allowed else 'OTHER')) from None
