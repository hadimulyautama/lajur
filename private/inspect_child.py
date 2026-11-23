"""Non-root, read-only phase for fixed QA Unix sockets; output is status only."""
import os
import pwd
import psycopg
from private_preflight import SOCKET,DATABASE,prepare


def main():
    if os.geteuid()!=pwd.getpwnam('postgres').pw_uid:raise ValueError('QA preflight unavailable')
    with psycopg.connect(host=SOCKET,port=5432,dbname='postgres',user='postgres',autocommit=True,connect_timeout=3) as admin, \
         psycopg.connect(host=SOCKET,port=5432,dbname=DATABASE,user='postgres',autocommit=True,connect_timeout=3) as target:
        plan=prepare(admin,target)
        if plan.apply_allowed is not False:raise ValueError('QA preflight unavailable')
    print('QA_PRIVATE_PREFLIGHT_PASSED')

if __name__=='__main__':
    try:main()
    except Exception:raise SystemExit('QA private preflight unavailable') from None
