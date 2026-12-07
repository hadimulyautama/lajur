"""Actual integrated main.py lifespan; only a disposable synthetic cluster is reachable."""
import os
# This script owns this subprocess environment only; never loads production env files.
for key in tuple(os.environ):
    if key.startswith(('LAJUR_','PG','DATABASE_')):os.environ.pop(key)
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
import csv,io,json,hashlib
import psycopg
from fastapi.testclient import TestClient
import neraca_saldo_fixture as fixture
from app import db,web,neraca_saldo_web as ui
from app.main import app
from app import biaya_berulang58_runner as expenses,jurnal_berulang_runner as recurring,biaya_dimuka_runner as prepaid

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'evidence/ns71'

def main():
    checks=[];blocked=[];direct=psycopg.connect
    assert all(not runner.enabled() for runner in (expenses,recurring,prepaid))
    assert [f.__name__ for f in app.router.on_startup]==['start_recurring_expenses','start_recurring','start_prepaid']
    assert sum(r.path==ui.BASE for r in app.routes)==1
    assert sum(r.path==ui.BASE+'.csv' for r in app.routes)==1
    with fixture.cluster() as connect:
        fixture.seed(connect)
        with connect(fixture.OWNER,autocommit=True) as c:
            before=fixture.census(c)
            host=c.info.host;port=c.info.port
            assert host.startswith("/private/tmp/ns-pg-") and c.execute('SELECT inet_server_addr()').fetchone()==(None,)
        def guarded(*args,**kwargs):
            if args or kwargs.get('host')!=host or kwargs.get('port')!=port or kwargs.get('dbname')!='postgres' or kwargs.get('user') not in (fixture.OWNER,*fixture.DBROLES):
                blocked.append({'args_present':bool(args),'target_allowed':False})
                raise AssertionError('Non-fixture database connection denied')
            return direct(**kwargs)
        with ExitStack() as stack:
            stack.enter_context(patch.object(psycopg,'connect',side_effect=guarded))
            stack.enter_context(patch.object(db,'identitas',side_effect=lambda:connect(fixture.IDENTITY)))
            stack.enter_context(patch.object(db,'perusahaan',side_effect=connect))
            stack.enter_context(patch.object(web,'_settings',return_value=('testserver','synthetic-only')))
            stack.enter_context(patch.object(web,'_posting_enabled',return_value=True))
            # No monkey patch of routers, list middleware, page/sidebar, lifecycle or runners.
            for cycle in (1,2):
                with TestClient(app) as client:
                    for name in ('expense_recurring','recurring','prepaid'):
                        assert getattr(app.state,name+'_stop','missing') is None
                        assert getattr(app.state,name+'_task','missing') is None
                    query=fixture.QUERY+'&nol=1&per_page=10&company='+str(fixture.TA)
                    r=client.get(ui.BASE+'?'+query,headers={'Cookie':'lajur_session='+fixture.TOKENS['a']})
                    assert r.status_code==200 and 'Kas A' in r.text and 'Kas B' not in r.text
                    assert '<a href="/laporan/neraca-saldo">Neraca Saldo</a>' in r.text
                    assert 'data-list-size="10"' in r.text and 'dari 6 akun' in r.text
                    assert 'Total seluruh akun' in r.text and r.headers['cache-control']=='no-store'
                    r=client.get(ui.BASE+'.csv?'+fixture.QUERY+'&nol=1',headers={'Cookie':'lajur_session='+fixture.TOKENS['a']})
                    assert r.status_code==200
                    rows=list(csv.reader(io.StringIO(r.text.lstrip('\ufeff'))))
                    assert len(rows)==8 and rows[-1][2:]==['12.00','12.00','12.40','12.40','13.80','13.80']
                checks.append(f'cycle {cycle}: actual startup + read-only HTML/CSV + actual sidebar/middleware + shutdown passed; three schedulers naturally disabled')
            assert not blocked,blocked
            with connect(fixture.OWNER,autocommit=True) as c:
                assert fixture.census(c)==before
                assert c.execute('SELECT inet_server_addr()').fetchone()==(None,)
            checks.append('only new private Unix socket database reachable; 10 journals/22 lines/10 posting audit rows unchanged')
    results={'checks':checks,'actual_startup_handlers':[f.__name__ for f in app.router.on_startup],
        'fixture_host_deleted_after_run':host,'blocked_connection_attempts':blocked,
        'scope':'Exact Beta70 source + integrated NS; synthetic database only, no hosted startup gate/active-worker proof',
        'shared_integrated_hashes':{name:hashlib.sha256((ROOT/'rebuild/app'/name).read_bytes()).hexdigest() for name in ('main.py','web.py','list_paging.py')}}
    (OUT/'startup-results.json').write_text(json.dumps(results,indent=2))
    print('\n'.join('PASS '+x for x in checks))

if __name__=='__main__':main()
