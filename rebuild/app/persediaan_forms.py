"""Shared inventory form HTML and response safety, without module business rules."""
import json
import psycopg
from fastapi import HTTPException
from fastapi.responses import HTMLResponse,JSONResponse
from . import web
from .produk_web import text,select


def json_data(value):return json.dumps(value,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')


def cancel_control(url,*,uncertain=False,deleting=False):
    if uncertain:return '<span data-engine-submitted-status role="status">Penyimpanan sudah dikirim. Periksa hasilnya.</span>'
    return '<a data-stock-cancel href="'+text(url)+'"'+(' data-cancel-delete' if deleting else '')+'>Batal</a><noscript><p>Setelah menekan Simpan, meninggalkan halaman tidak membatalkan penyimpanan. Periksa riwayat sebelum mencoba lagi.</p></noscript>'


def check_response_context(request,active):
    if active:
        if web._session(request)[:2]!=active[:2]:raise HTTPException(409,'Perusahaan telah berubah. Buka kembali halaman untuk melanjutkan.')
        with web._principal(active,read_snapshot=True):pass
        if web._session(request)[:2]!=active[:2]:raise HTTPException(409,'Perusahaan telah berubah. Buka kembali halaman untuk melanjutkan.')

def checked_json(request,active,result,status_code=200):
    # A lookup may finish after another tab switches company or revokes access.
    # Recheck before publishing data, including errors that carry a document link.
    if active:
        try:
            check_response_context(request,active)
        except psycopg.Error:
            return JSONResponse(dict(error='Akses belum dapat diperiksa. Isian tetap; buka kembali halaman sebelum melanjutkan.'),status_code=503,headers={'Cache-Control':'no-store'})
    return JSONResponse(result,status_code=status_code,headers={'Cache-Control':'no-store'})


def picker(name,label,kind,data,value='',*,loading=False):
    items=data.get('items',[]);codes={i['value'] for i in items}
    if value and value not in codes:items=[dict(value=value,label='Pilihan sebelumnya dipertahankan (nama belum dapat dimuat)'),*items]
    opts=[('','Pilih '+label.lower()),*((i['value'],i['label']) for i in items)]
    return ('<div class="picker" data-picker data-kind="'+kind+'">'+select(name,label,opts,value,'required')
        +'<small class="note" data-picked-note>Pilih data yang sesuai.</small><details><summary>Cari '+label.lower()+'</summary>'
        '<div class="picker-search"><label>Cari nama atau kode<input type="search" data-query maxlength="160" autocomplete="off"></label>'
        '<button type="button" data-search>Cari</button></div><div class="pick-pages"><button type="button" data-previous disabled>Sebelumnya</button>'
        '<button type="button" data-next'+('' if data.get('more') else ' disabled')+'>Berikutnya</button></div>'
        '<small role="status" data-pick-state>Pencarian tidak mengubah isian lain.</small>'
        '<noscript><p>Pencarian langsung memerlukan JavaScript. Pilihan yang sudah dimuat tetap dapat dipakai; Batal tidak menyimpan.</p></noscript></details></div>')


def access_unavailable():
    return HTMLResponse('<!doctype html><html lang="id"><meta name="viewport" content="width=device-width,initial-scale=1"><main><h1>Akses belum dapat diperiksa</h1><p>Buka kembali halaman sebelum melanjutkan. Periksa riwayat sebelum mencoba menyimpan lagi.</p></main></html>',status_code=503,headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})


def response_page(title,body,active,status_code=200,*,request=None):
    if request is not None:
        try:check_response_context(request,active)
        except psycopg.Error:
            return access_unavailable()

    try:
        if not active:raise psycopg.OperationalError('identity unavailable')
        response=web._page(title,body,active)
    except (psycopg.OperationalError,psycopg.InterfaceError):
        if request is not None:return access_unavailable()
        response=HTMLResponse('<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+text(title)+' · Lajur</title></head><body><main><h1>'+text(title)+'</h1>'+body+'</main></body></html>')
    response.status_code=status_code;response.headers['Cache-Control']='no-store';response.headers['X-Content-Type-Options']='nosniff';response.headers['Referrer-Policy']='same-origin'
    return response

STYLES='''<style>
.stock-form{min-width:0}.stock-form fieldset{border:0;padding:0;margin:0;min-width:0}.stock-form .item{border:1px solid #c1d2c5;border-radius:12px;padding:18px;margin:18px 0;background:#fbfdfb}
.stock-form .item legend{font-weight:750;color:#254b36;padding:0 8px}.stock-form .item-grid{display:grid;grid-template-columns:minmax(240px,2fr) repeat(2,minmax(130px,1fr));gap:12px;min-width:0}
.stock-form button.secondary{background:#edf3ee;color:#23503d;border:1px solid #8fa99a}.stock-form .item-grid>*{min-width:0}.stock-form .picker{min-width:0}.stock-form .picker-search{display:flex;gap:8px;align-items:end;flex-wrap:wrap}.stock-form .picker-search label{flex:1;min-width:140px}
/* Contain native selected-label overflow without clipping its focus outline. */
.stock-form .picker>label{overflow:hidden;padding:6px;margin:-6px}
.stock-form .picker small,.stock-form .note{overflow-wrap:anywhere}.stock-form .pick-pages{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:8px 0}.stock-form .pick-pages button{background:#edf3ee;color:#23503d}
.stock-form .impact{border:1px solid #9ab6a1;background:#f2f8f2;border-radius:12px;padding:20px;margin:22px 0}.stock-form .impact p{overflow-wrap:anywhere}.stock-form .impact caption{text-align:left;font-weight:700}
.stock-form .impact td:not(:first-child){text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}.stock-form .impact table{min-width:440px}
.stock-report table{min-width:680px}.stock-report .money,.stock-report .date{white-space:nowrap;font-variant-numeric:tabular-nums}.stock-report .flag{white-space:nowrap}
.stock-report .stock-events{min-width:0}.stock-report .stock-events table{min-width:1000px}.stock-report .stock-events th:nth-child(2),.stock-report .stock-events td:nth-child(2){min-width:250px}.stock-report .stock-events td:nth-child(n+3){white-space:nowrap;min-width:120px}.stock-form .impact .impact-total{font-weight:750;overflow-wrap:anywhere}.stock-report td{overflow-wrap:normal}.stock-report td:first-child{min-width:190px}.stock-report caption{text-align:left;font-weight:750;padding-bottom:10px}
.stock-report .summary{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.stock-report .summary>*{min-width:0;overflow-wrap:anywhere}.stock-report .diff{font-weight:750;color:#7c3419}
.stock-form .error{background:#fff0ed;color:#792317;padding:16px;border-left:4px solid #a32e23}.stock-form .error:focus-visible{outline:3px solid #28754e;outline-offset:2px}
@media(max-width:760px){.stock-form .item-grid{grid-template-columns:minmax(0,1fr)}.stock-report .summary{grid-template-columns:minmax(0,1fr)}}
@media(max-width:580px){.stock-form .item{padding:14px}.stock-form .impact{padding:14px}.stock-form .actions button{width:100%}}
</style>'''
