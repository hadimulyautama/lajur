"""Loopback-only rendering fixture; no database, credentials or persistence.

Run from rebuild: python -m uvicorn qa.persediaan_nav96.fixture:app --host 127.0.0.1 --port 8796
Uses the candidate's real routes, streaming shell and HTML. Database/stock results
are synthetic adapters: this verifies navigation, not database/RLS or stock math.
"""
from contextlib import nullcontext
import os
from decimal import Decimal
from uuid import UUID
from fastapi import FastAPI
from fastapi.responses import Response
from app import frontend_assets
from app import web,persediaan_web as inventory,saldo_awal_web as stock,transfer_web as transfer
from app import persediaan_gate,produk

ACTOR=UUID(int=1);COMPANY=UUID(int=2);PRODUCT=UUID(int=3)
WAREHOUSES=(UUID(int=4),UUID(int=5))
SESSION=(ACTOR,COMPANY,'synthetic')
class Cursor:
    def __init__(self,one=None,many=()):self.one=one;self.many=many
    def fetchone(self):return self.one
    def fetchall(self):return self.many
class Identity:
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def execute(self,sql,args=()):
        if 'SELECT c.nama,u.email' in sql:return Cursor(('QA Persediaan sintetis','qa@example.invalid'))
        if 'SELECT count(*)' in sql:return Cursor((1,))
        raise AssertionError('Unexpected identity query')
class Connection:
    def execute(self,sql,args=()):
        if 'FROM lajur.profil_persediaan WHERE produk_id=' in sql:return Cursor((1,) if args[0]==PRODUCT else None)
        if 'SELECT 1 FROM lajur.gudang WHERE id=' in sql:return Cursor((1,) if args[0] in WAREHOUSES else None)
        if 'SELECT id,kode,nama,lokasi_fisik,aktif' in sql:return Cursor(many=[(WAREHOUSES[0],'G-A','Gudang A sintetis','Lokasi QA',True)])
        if 'SELECT s.produk_id,p.sku' in sql:return Cursor(many=[(PRODUCT,'QA-STOK','Beras QA','kg','1300','Persediaan','5100','HPP',True,True,True)])
        if sql.lstrip().startswith(('SELECT','WITH')):return Cursor(many=[])
        raise AssertionError('Writes are forbidden in this rendering fixture')
def session(request):return SESSION

def choices(conn,kind,q='',selected=None,**kwargs):
    pairs=[(PRODUCT,'QA-STOK · Beras QA')] if kind=='barang' else list(zip(WAREHOUSES,('G-A · Gudang A sintetis','G-B · Gudang B sintetis')))
    return {'items':[{'value':str(i),'label':label}for i,label in pairs]}
def balances(conn,cutoff,warehouse,product,page):
    rows=[(w,'G-'+letter,'Gudang '+letter+' sintetis',PRODUCT,'QA-STOK','Beras QA','kg',Decimal(q),Decimal(v))for w,letter,q,v in zip(WAREHOUSES,('A','B'),('12.5','7'),('125000','70000')) if warehouse in(None,w)]
    return rows,[],[],0
# Replace external boundaries only. No overrides of route/query/navigation logic.
web.db.identitas=Identity
web._session=session
web._principal=lambda *args,**kwargs:nullcontext(Connection())
persediaan_gate.enabled=lambda:True
produk.enabled=lambda:True
stock.available=lambda conn:True
stock.domain.choices=choices
stock.domain.card=balances
# Empty transaction lists retain their actual route renderers; no form submission.
transfer.available=lambda conn:True
transfer.gate.partial_installed=lambda conn:False
# Test-only timing: click/GET submit -> next frame/data render; never included in product source.
TIMING=r'''<script>(()=>{
 const key='qa.persediaan.nav96.click',now=()=>performance.timeOrigin+performance.now();
 let start=Number(sessionStorage.getItem(key));sessionStorage.removeItem(key);
 const observer=new MutationObserver(()=>{
  const root=document.documentElement;
  if(document.querySelector('nav[aria-label="Halaman Persediaan"]')&&!root.dataset.qaFrameMs)
   requestAnimationFrame(()=>{if(!root.dataset.qaFrameMs)root.dataset.qaFrameMs=String(start?now()-start:performance.now())});
  if(document.querySelector('style')&&document.getElementById('page-scaffold')&&Array.from(document.querySelectorAll('style')).some(e=>e.textContent.includes('#loading-state,#page-scaffold{display:none}'))&&!root.dataset.qaDataMs)
   requestAnimationFrame(()=>{if(!root.dataset.qaDataMs)root.dataset.qaDataMs=String(start?now()-start:performance.now())});
 });observer.observe(document.documentElement,{childList:true,subtree:true});
 document.addEventListener('click',e=>{if(e.target.closest('a[href]'))sessionStorage.setItem(key,String(now()))},true);
 document.addEventListener('submit',e=>{if(e.target.method==='get')sessionStorage.setItem(key,String(now()))},true);
})();</script>'''
original_page=web._page
def timed_page(*args,**kwargs):
    response=original_page(*args,**kwargs)
    if os.environ.get('LAJUR_QA_NAV_TIMING')=='1':
        response.body=response.body.replace(b'<head>',b'<head>'+TIMING.encode())
        response.headers['content-length']=str(len(response.body))
    return response
web._page=timed_page
app=FastAPI()
app.include_router(frontend_assets.router)
app.include_router(inventory.router)
app.include_router(stock.router)
app.include_router(transfer.router)

@app.middleware("http")
async def read_only(request,call_next):
    if request.method not in ("GET","HEAD"):return Response(status_code=405)
    return await call_next(request)
