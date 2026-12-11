"""Synthetic HTTP shell/asset smoke. No DB, credentials, worker or listener.

Run from repository root with a prepared Python runtime, after frontend build.
Identity adapters intentionally do not prove production authentication/RLS.
"""
from pathlib import Path
from uuid import UUID
from unittest.mock import patch
import hashlib,json,os,sys
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT/'rebuild'))
from fastapi import FastAPI,HTTPException
from fastapi.responses import Response
from fastapi.testclient import TestClient
from app import web,frontend_assets,receiving_web,purchasing_web
ACTOR=UUID(int=1);COMPANIES=(UUID(int=2),UUID(int=3));DOC=str(UUID(int=4))
class Cursor:
 def __init__(self,row):self.row=row
 def fetchone(self):return self.row
class Identity:
 def __enter__(self):return self
 def __exit__(self,*args):pass
 def execute(self,sql,args=()):
  if sql.startswith('SELECT c.nama,u.email'):
   assert args[0]==ACTOR and args[1]in COMPANIES
   return Cursor(('QA Pembelian '+('A'if args[1]==COMPANIES[0]else'B'),'qa@example.invalid'))
  if sql.startswith('SELECT count(*)'):return Cursor((2,))
  raise AssertionError('Unexpected identity query; no DB access allowed')
def session(request):
 selected=request.headers.get('X-Fixture-Company','A')
 if selected=='none':return ACTOR,None,'synthetic'
 if selected not in ('A','B'):raise HTTPException(403,'Fixture company unavailable')
 return ACTOR,COMPANIES[selected=='B'],'synthetic'
def verify():
 flags={'LAJUR_RECEIVING_ENABLED':'1','LAJUR_PURCHASING69_ENABLED':'1','LAJUR_PURCHASING70_ENABLED':'1','LAJUR_SUPPLIER_MONEY71_ENABLED':'1','LAJUR_ASET_TETAP_ENABLED':'1','LAJUR_POSTING_ENABLED':'1','LAJUR_FRONTEND_DIST':str(ROOT/'frontend/dist')}
 app=FastAPI();app.include_router(receiving_web.router);app.include_router(purchasing_web.router);app.include_router(frontend_assets.router)
 @app.middleware('http')
 async def readonly(request,call_next):
  return Response(status_code=405)if request.method not in('GET','HEAD')else await call_next(request)
 checks=[]
 with patch.dict(os.environ,flags),patch.object(web,'_session',session),patch.object(web.db,'identitas',Identity),TestClient(app)as client:
  frontend_assets.artifact.cache_clear()
  paths=['/pembelian/penerimaan','/pembelian/penerimaan/new/'+DOC,'/pembelian/penerimaan/'+DOC+'/edit','/pembelian/penyelesaian/retur','/pembelian/penyelesaian/sumber/refund','/pembelian/penyelesaian/dokumen/'+DOC+'/ubah','/pembelian/penyelesaian/dp/pesanan/'+DOC]
  for path in paths:
   response=client.get(path);assert response.status_code==200,(path,response.status_code)
   html=response.text;mount='lajur-receiving'if'/penerimaan'in path else'lajur-purchasing'
   assert html.count('<h1>Pembelian</h1>')==1 and html.count('data-purchase-navigation')==2 # nav attribute + scoped style
   assert html.index('data-purchase-shell')<html.index('id="'+mount+'"')
   assert 'data-purchase-stage="retur"'in html and'data-purchase-stage="utang"'in html
   checks.append({'path':path,'status':200,'heading_once':True,'navigation_before_mount':True})
  for company in ('A','B'):
   response=client.get(paths[0],headers={'X-Fixture-Company':company});assert'QA Pembelian '+company in response.text
   assert 'data-company="'+str(COMPANIES[company=='B'])+'"'in response.text
  assert client.get(paths[0],headers={'X-Fixture-Company':'none'}).status_code==403
  assert client.get('/pembelian/penyelesaian/dokumen/not-a-uuid').status_code==404
  assert client.post(paths[0],data={'fixture':'discard'}).status_code==405
  for entry in ('index.html','src/purchasing/main.tsx'):
   asset=frontend_assets.artifact(entry);assert asset
   response=client.get('/static/lajur/'+asset[0]);assert response.status_code==200
   checks.append({'entry':entry,'asset_status':200,'sha256':hashlib.sha256(response.content).hexdigest()})
  with patch.dict(os.environ,{'LAJUR_SUPPLIER_MONEY71_ENABLED':'0'}):
   response=client.get(paths[-1]);assert'data-purchase-stage="pembayaran"'not in response.text
   assert'Uang muka pemasok'in response.text
   assert client.get('/pembelian/penyelesaian/uangsupplier').status_code==404
  with patch.dict(os.environ,{'LAJUR_PURCHASING70_ENABLED':'0'}):assert client.get(paths[-1]).status_code==404
 frontend_assets.artifact.cache_clear()
 return {'baseline':'454436269070c737bed5bf39b75b901f2fd14df6','status':'PASS_SYNTHETIC_HTTP_SHELL_ASSETS','checks':checks,'synthetic_company_markup_isolated':True,'existing_feature_failures_preserved':True,'fixture_post_rejected':True,'database_used':False,'business_writes':0,'listener_started':False,'fixture_context_closed':True,'not_proven':['production authentication/RLS','Rust HTTP–PostgreSQL18.7','real browser layout/mobile','latency p50/p95/p99/max']}
if __name__=='__main__':
 result=verify();print(json.dumps(result,indent=2))
