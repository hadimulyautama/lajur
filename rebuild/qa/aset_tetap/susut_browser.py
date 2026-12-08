"""Loopback actual UI plan smoke; disposable DB and synthetic sources only."""
import socket,json,signal
import uvicorn
from fastapi import Request
from fastapi.responses import Response,RedirectResponse
from susut_fixture import *

with cluster()as connect:
    version=seed_susut(connect);order,asset,event=recognized(connect)
    with connect(A)as c:
        register_before=c.execute('SELECT to_jsonb(a)FROM lajur.aset_register a WHERE id=%s',(asset,)).fetchone()[0]
    ledger_before=ledger_fingerprint(connect)
    listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(20);port=listener.getsockname()[1];base=f'http://127.0.0.1:{port}'
    application=app_susut()
    @application.middleware('http')
    async def local_proxy(request:Request,call_next):
        if request.client.host not in('127.0.0.1','::1'):return Response(status_code=403)
        headers=dict(request.scope['headers'])
        if headers.get(b'host')!=f'127.0.0.1:{port}'.encode():return Response(status_code=403)
        if request.method=='POST'and headers.get(b'origin')!=base.encode():return Response(status_code=403)
        headers[b'host']=b'asset-fixture.up.railway.app'
        if b'origin'in headers:headers[b'origin']=b'https://asset-fixture.up.railway.app'
        request.scope['headers']=list(headers.items());result=await call_next(request);result.headers['X-Asset-Fixture']='synthetic-only';return result
    @application.get('/__fixture__/a')
    def login():
        r=RedirectResponse('/aset-tetap/'+str(asset),303);r.set_cookie('lajur_session',TOKENS['a'],httponly=True,samesite='strict');r.set_cookie('lajur_csrf',CSRF,samesite='strict');return r
    print('SYNTHETIC_MANUAL_BOOK_UI',base+'/__fixture__/a',version,flush=True)
    print('SEEDED_SQL_NOT_UI',json.dumps(dict(order=str(order),asset=str(asset),recognized=str(event),ready='2026-02-20')),flush=True)
    try:
        with environment_susut(connect):uvicorn.Server(uvicorn.Config(application,log_level='warning')).run(sockets=[listener])
    finally:
        listener.close()
        with connect(A)as c:
            state=aset_susut.facts(c,asset);register_after=c.execute('SELECT to_jsonb(a)FROM lajur.aset_register a WHERE id=%s',(asset,)).fetchone()[0]
        assert state['plan']and len(state['audit'])==2
        estimate=aset_susut.preview(state);assert estimate['berhenti']=='2026-05-01'and len(estimate['baris'])==2
        assert state['plan']['konfigurasi']['residu']=='100'
        assert register_after==register_before
        assert ledger_fingerprint(connect)==ledger_before
        print('UI_ORACLE',json.dumps(dict(plan=state['plan'],audit_count=len(state['audit']),estimate=estimate),default=str),flush=True)
        print('REGISTER_AND_HISTORICAL_GL_UNCHANGED true',flush=True)
        print('NO_ENTRY_TABLE_NO_GL_POSTING_START_AND_PERMANENT_STOP_UI_PASS true',flush=True)
