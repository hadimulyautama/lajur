"""Local HTTP browser harness, disposable synthetic database only.
Fixture proxy adapts loopback origin to canonical HTTPS guard for this process.
Production TLS/login deployment are NOT verified here. No production file patched.
"""
import socket
from fastapi import Request
from fastapi.responses import RedirectResponse,Response
import uvicorn
from register_fixture import cluster,seed,environment,app,ledger_fingerprint,TOKENS,CSRF

with cluster() as connect:
    version=seed(connect);before=ledger_fingerprint(connect)
    listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(20)
    port=listener.getsockname()[1];base=f'http://127.0.0.1:{port}'
    application=app()
    @application.middleware('http')
    async def synthetic_proxy(request:Request,call_next):
        if request.client.host not in ('127.0.0.1','::1'):return Response(status_code=403)
        headers=dict(request.scope['headers'])
        if headers.get(b'host')!=f'127.0.0.1:{port}'.encode():return Response(status_code=403)
        if request.method=='POST' and headers.get(b'origin')!=base.encode():return Response(status_code=403)
        headers[b'host']=b'asset-fixture.up.railway.app'
        if b'origin' in headers:headers[b'origin']=b'https://asset-fixture.up.railway.app'
        request.scope['headers']=list(headers.items())
        result=await call_next(request);result.headers['X-Asset-Fixture']='synthetic-only';return result
    @application.get('/__fixture__/{tenant}')
    def fixture_session(tenant:str):
        if tenant not in ('a','b'):return Response(status_code=404)
        response=RedirectResponse('/aset-tetap',status_code=303)
        response.set_cookie('lajur_session',TOKENS[tenant],httponly=True,samesite='strict')
        response.set_cookie('lajur_csrf',CSRF,samesite='strict')
        return response
    print(f'SYNTHETIC_REGISTER_BROWSER {base}/__fixture__/a PostgreSQL {version}',flush=True)
    try:
        with environment(connect):uvicorn.Server(uvicorn.Config(application,log_level='warning')).run(sockets=[listener])
    finally:
        listener.close()
        after=ledger_fingerprint(connect)
        print('CANONICAL_LEDGER_UNCHANGED',after==before,before,flush=True)
        assert after==before
