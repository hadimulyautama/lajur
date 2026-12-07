"""Actual UI smoke: synthetic recognized source, manual plan/review/post/stop."""
import socket,json,sys
import uvicorn
from fastapi import Request
from fastapi.responses import Response,RedirectResponse
from susut_posting_fixture import *
with cluster()as connect:
    version=seed_posting(connect);order,asset,event=recognized(connect)
    def journals():
        with connect()as c:return c.execute('SELECT j.id,to_jsonb(j),to_jsonb(b)FROM lajur.jurnal j JOIN lajur.baris_jurnal b ON b.jurnal_id=j.id ORDER BY j.id,b.urutan').fetchall()
    before=journals();original_ids={r[0]for r in before}
    with connect(A)as c:register_before=c.execute('SELECT to_jsonb(a)FROM lajur.aset_register a WHERE id=%s',(asset,)).fetchone()[0]
    listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(20);port=listener.getsockname()[1];base=f'http://127.0.0.1:{port}';application=app_posting()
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
    print('SYNTHETIC_POSTING_UI',base+'/__fixture__/a',version,flush=True)
    print('SEEDED_SQL_NOT_UI',json.dumps(dict(order=str(order),asset=str(asset),recognized=str(event),ready='2026-02-20',plan=None,review=None,entry_count=0)),flush=True)
    if '--seed-status-smoke'in sys.argv:
        plan_store(connect,asset,start_data(event));review_store(connect,asset);book_post(connect,asset);plan_store(connect,asset,stop_data(efektif='2026-04-01'),'hentikan')
        print('SEEDED_ALL_ACTIONS_SQL_READONLY_LABEL_SMOKE',flush=True)
    try:
        with environment_posting(connect):uvicorn.Server(uvicorn.Config(application,log_level='warning')).run(sockets=[listener])
    finally:
        listener.close()
        with connect(A)as c:
            r=posting.reconciliation(c,asset);reg=c.execute('SELECT to_jsonb(a)FROM lajur.aset_register a WHERE id=%s',(asset,)).fetchone()[0]
            reviews=c.execute('SELECT count(*)FROM lajur.review_susut_posting_kandidat WHERE aset_id=%s',(asset,)).fetchone()[0]
        assert r['clean']and len(r['journals'])==1 and r['actual']['total']==3333333300 and r['nilai_buku_aktual']==6666666700
        assert r['estimate']['berhenti']=='2026-04-01'and reviews==1 and len(r['state']['audit'])==2
        assert reg==register_before and [row for row in journals()if row[0]in original_ids]==before
        print('POSTING_UI_ORACLE',json.dumps(dict(entry_count=1,review_count=reviews,journal=r['journals'],total=r['actual']['total'],book_value=r['nilai_buku_aktual'],stop=r['estimate']['berhenti']),default=str),flush=True)
        print('ORIGINAL_REGISTER_RECOGNITION_HISTORICAL_JOURNALS_UNCHANGED true',flush=True)
        print('ONE_BALANCED_JOURNAL_AND_AUDIT_RECONCILED_UI_PASS true',flush=True)
