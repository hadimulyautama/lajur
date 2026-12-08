import socket,json
import uvicorn
from fastapi import Request
from fastapi.responses import Response,RedirectResponse
from susut_koreksi_fixture import *
with cluster()as connect:
 seed_correction(connect);order,asset,source=planned(connect);review_store(connect,asset);entry=book_post(connect,asset)[0]
 def original():
  with connect()as c:return c.execute('SELECT to_jsonb(j),to_jsonb(b)FROM lajur.jurnal j JOIN lajur.baris_jurnal b ON b.jurnal_id=j.id WHERE j.id=%s ORDER BY b.urutan',(entry,)).fetchall()
 before=original();listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(20);port=listener.getsockname()[1];base=f'http://127.0.0.1:{port}';application=app_correction()
 @application.middleware('http')
 async def proxy(request:Request,call_next):
  if request.client.host not in('127.0.0.1','::1'):return Response(status_code=403)
  h=dict(request.scope['headers'])
  if h.get(b'host')!=f'127.0.0.1:{port}'.encode()or request.method=='POST'and h.get(b'origin')!=base.encode():return Response(status_code=403)
  h[b'host']=b'asset-fixture.up.railway.app'
  if b'origin'in h:h[b'origin']=b'https://asset-fixture.up.railway.app'
  request.scope['headers']=list(h.items());return await call_next(request)
 @application.get('/__fixture__/a')
 def session():
  r=RedirectResponse('/aset-tetap/'+str(asset)+'/posting-buku-fixture',303);r.set_cookie('lajur_session',TOKENS['a'],httponly=True,samesite='strict');r.set_cookie('lajur_csrf',CSRF,samesite='strict');return r
 print('CORRECTION_UI',base+'/__fixture__/a',flush=True);print('SEEDED_SQL_NOT_UI',json.dumps(dict(asset=str(asset),entry=str(entry),original_amount=3333333300)),flush=True)
 try:
  with environment_correction(connect):uvicorn.Server(uvicorn.Config(application,log_level='warning')).run(sockets=[listener])
 finally:
  listener.close()
  with connect(A)as c:r=posting.reconciliation(c,asset)
  assert r['clean']and r['needs_plan_review']and r['actual']['total']==0 and r['nilai_buku_aktual']==10000000000 and len(r['corrections'])==1 and original()==before
  print('UI_NET_RECON_ORIGINAL_JOURNAL_UNCHANGED',json.dumps(dict(net=0,book_value=r['nilai_buku_aktual'],reversals=1,source=str(entry))),flush=True)
