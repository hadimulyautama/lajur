"""Presentation-only Beranda. Existing report API owns all financial reads."""
from html import escape
import json
from fastapi import APIRouter,HTTPException,Request
from . import web,frontend_assets,report_catalog_web,header_navigasi
router=APIRouter()
BASE='/beranda'

def configuration(request,active):
    available={item['id']:item['href'] for item in report_catalog_web.reports(request)}
    mounted={r.path for r in request.app.routes if 'GET'in getattr(r,'methods',())}
    links={}
    for key,report_id,path in (
        ('cash','kas-bank','/kas-bank'),('sales','piutang','/penjualan'),
        ('purchases','utang','/pembelian'),('receivables','piutang','/penjualan/piutang'),
        ('payables','utang','/pembelian/utang')):
        if report_id in available and path in mounted:links[key]=path
    if web._posting_enabled()and'/draf'in mounted:links['drafts']='/draf'
    return dict(actor=str(active[0]),company=str(active[1]),cashAvailable='arus-kas'in available,links=links)

@router.get(BASE)
def dashboard(request:Request):
    active=web._session(request)
    if request.query_params:raise HTTPException(422,'Halaman ini tidak menerima parameter.')
    config=configuration(request,active)
    payload=json.dumps(config,ensure_ascii=True,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    fallback='<h1>Beranda</h1><p>Ringkasan belum tersedia. Aktifkan JavaScript atau buka halaman terkait.</p>'
    fallback+='<ul>'+''.join('<li><a href="'+escape(path,quote=True)+'">'+escape(label)+'</a></li>'for key,label in(('cash','Kas & Bank'),('sales','Penjualan'),('purchases','Pembelian'))if(path:=config['links'].get(key)))+'</ul>'
    body='<div id="lajur-dashboard">'+fallback+'</div><script id="lajur-dashboard-config" type="application/json">'+payload+'</script>'+frontend_assets.dashboard_markup()+header_navigasi.SCRIPT
    response=web._page('Beranda',body,active,frontend_header=True)
    response.headers['Cache-Control']='no-store'
    if web._session(request)!=active:raise HTTPException(409,'Perusahaan atau sesi berubah. Buka kembali Beranda.')
    return response
