"""Sanitized runner for a disposable canonical PostgreSQL fixture."""
import runpy
import subprocess
import psycopg
try:
    runpy.run_path('/app/qa/canonical_pg_fixture.py',run_name='__main__')
except psycopg.Error as error:
    state=error.sqlstate if isinstance(error.sqlstate,str) and len(error.sqlstate)==5 and error.sqlstate.isalnum() else 'NONE'
    raise SystemExit('CANONICAL_FIXTURE_POSTGRES_SQLSTATE='+state) from None
except subprocess.CalledProcessError as error:
    raise SystemExit('CANONICAL_FIXTURE_PROCESS_STATUS='+str(error.returncode)) from None
except Exception as error:
    name=type(error).__name__
    if name not in {'AssertionError','RuntimeError','ValueError','PermissionError','FileNotFoundError','ImportError','ModuleNotFoundError'}:name='OTHER'
    raise SystemExit('CANONICAL_FIXTURE_FAILURE='+name) from None
