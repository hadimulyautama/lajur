"""Local HTTP browser harness, disposable synthetic database only.
Fixture proxy adapts loopback origin to canonical HTTPS guard for this process.
Production TLS/login deployment are NOT verified here. No production file patched.
"""
import socket
from fastapi import Request
from fastapi.responses import RedirectResponse,Response
import uvicorn
from nonstok_fixture import *
import json,sys

if '--penawaran'in sys.argv:
    from penawaran_fixture import *

with cluster() as connect:
    quote_mode='--penawaran'in sys.argv
    full_mode='--full71-ui'in sys.argv
    if full_mode:
        assert quote_mode and '--acceptance-ui'not in sys.argv and '--seed-quote'not in sys.argv
        from full71_probe import install_full,install_candidate
        install_full(connect);order,asset=install_candidate(connect,accepted=False);version='18.7 FULL #71 schema0060'
    else:version=seed_penawaran(connect)if quote_mode else seed_nonstok(connect)
    if quote_mode and not full_mode:
        asset_only(connect)
        if '--seed-quote'in sys.argv:
            q=uuid4();quote_store(connect,q,'tambah',quote_data(connect))
            quote_store(connect,q,'setujui',dict(alasan='Synthetic source verified'),1)
            order=uuid4();quote_store(connect,q,'pesan',dict(perolehan=str(order),tanggal='2026-01-10',referensi='PO-SYNTHETIC-SMOKE',alasan='Seed read-only link smoke'),2)
            print('SEEDED_QUOTE_SQL_NOT_UI',q,order,flush=True)
    if '--seed-oracle'in sys.argv:
        ident,asset=acquisition(connect,arrived=True)
        dp=post_event(connect,ident,'dp',event_data('dp'))[0]
        post_event(connect,ident,'akui',event_data('akui'))
        post_event(connect,ident,'alokasi',event_data('alokasi',dp_sumber=str(dp)))
        post_event(connect,ident,'bayar',event_data('bayar'))
        post_event(connect,ident,'bayar',event_data('bayar',jumlah='5000000000',tanggal='2026-03-05'))
        b=browser_oracle(connect)[0][1]
        assert(b['dp'],b['utang'],b['aset'],b['kas_keluar'])==(0,0,10000000000,10000000000)
        print('SEEDED_ORACLE_SQL_NOT_UI',ident,flush=True)
    def historical():
        with connect()as c:return c.execute('SELECT to_jsonb(j),to_jsonb(b)FROM lajur.jurnal j JOIN lajur.baris_jurnal b ON b.jurnal_id=j.id WHERE j.id IN(%s,%s)ORDER BY j.id,b.urutan',(UUID(int=801),UUID(int=802))).fetchall()
    before=historical()
    nonposting_before=ledger_fingerprint(connect)
    listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(20)
    port=listener.getsockname()[1];base=f'http://127.0.0.1:{port}'
    application=app_penawaran()if quote_mode else app_nonstok()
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
        response=RedirectResponse('/pembelian-aset',status_code=303)
        response.set_cookie('lajur_session',TOKENS[tenant],httponly=True,samesite='strict')
        response.set_cookie('lajur_csrf',CSRF,samesite='strict')
        return response
    print(f'SYNTHETIC_NONSTOCK_BROWSER {base}/__fixture__/a PostgreSQL {version}',flush=True)
    try:
        with(environment_penawaran(connect)if quote_mode else environment_nonstok(connect)):uvicorn.Server(uvicorn.Config(application,log_level='warning')).run(sockets=[listener])
    finally:
        listener.close()
        after=historical()
        print('BROWSER_ORACLE',json.dumps(browser_oracle(connect),default=str),flush=True)
        print('HISTORICAL_JOURNALS_UNCHANGED',after==before,flush=True)
        if quote_mode and '--acceptance-ui'not in sys.argv:
            unchanged=ledger_fingerprint(connect)==nonposting_before
            print('NONPOSTING_LEDGER_UNCHANGED',unchanged,flush=True)
            assert unchanged
        if full_mode:
            with connect(A)as c:
                assert c.execute('SELECT tanggal_mulai FROM lajur.aset_register WHERE id=%s',(asset,)).fetchone()[0]is None
                assert c.execute('SELECT count(*)FROM lajur.audit_penerimaan_aset_kandidat WHERE perolehan_id=%s',(order,)).fetchone()[0]==3
            print('FULL71_UI_PROOF_AUDIT3_NO_START true',flush=True)
        if '--acceptance-ui'in sys.argv:
            rows=browser_oracle(connect);assert len(rows)==1
            b=rows[0][1];assert(b['dp'],b['aset'],b['utang'],b['kas_keluar'])==(2000000000,10000000000,10000000000,2000000000)
            assert rows[0][2]is None
            print('ACCEPTANCE_UI_ORACLE true',flush=True)
        assert after==before
