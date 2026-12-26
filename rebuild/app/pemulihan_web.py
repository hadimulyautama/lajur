"""Browser recovery without database access, payload echo, or automatic retries."""
from html import escape
import re
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.responses import HTMLResponse
from .pwa import HEAD

HEADERS={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'same-origin'}


def wants_html(request):
    qualities={}
    for entry in request.headers.get('accept','').lower().split(','):
        parts=[p.strip() for p in entry.split(';')]
        media=parts[0]
        quality=1.0
        for param in parts[1:]:
            if param.startswith('q='):
                raw=param[2:].strip()
                quality=float(raw) if re.fullmatch(r'(?:0(?:\.[0-9]{0,3})?|1(?:\.0{0,3})?)',raw) else 0.0
        qualities[media]=max(quality,qualities.get(media,0.0))
    html=qualities.get('text/html',0.0)
    json=qualities.get('application/json',qualities.get('application/*',qualities.get('*/*',0.0)))
    return html>0 and html>=json


def page(title,message,actions,*,status=200,headers=None):
    return HTMLResponse('<!doctype html><html lang="id"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>'+escape(title)+' · Lajur</title>'+HEAD+
        '<style>*{box-sizing:border-box}body{margin:0;background:#f4f6f2;color:#183a2e;font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}'
        'header{max-width:1080px;margin:auto;padding:26px 22px;font-size:23px;font-weight:750}'
        'main{max-width:620px;margin:7vh auto;padding:0 20px 50px}.card{background:#fff;border:1px solid #dce6de;border-radius:20px;padding:32px}'
        'h1{font-size:29px;line-height:1.2;margin:0 0 18px}p{color:#4b6254;overflow-wrap:anywhere}.actions{display:flex;gap:12px;flex-wrap:wrap;margin-top:24px;align-items:center}'
        'a{color:#245f47;padding:10px 4px}.primary,button{background:#1d5947;color:#fff;border:0;border-radius:9px;padding:12px 18px;font:inherit;font-weight:700;text-decoration:none;min-height:46px}'
        '.actions form{margin:0}a:focus-visible,button:focus-visible{outline:3px solid #28754e;outline-offset:3px}'
        '@media(max-width:500px){main{margin:30px auto}.card{padding:26px 22px}h1{font-size:26px}.actions{align-items:stretch;flex-direction:column}.actions>*{text-align:center}}</style>'
        '</head><body><header>Lajur</header><main><section class="card"><h1>'+escape(title)+'</h1>'
        '<p role="alert" tabindex="-1" autofocus>'+escape(message)+'</p><div class="actions">'+actions+
        '</div></section></main></body></html>',status_code=status,headers={**(headers or {}),**HEADERS})


def recovery(request,status,*,company_changed=False,headers=None):
    if status==401:
        title='Silakan masuk' if request.method=='GET' else 'Sesi Anda perlu diperiksa'
        message=('Masuk untuk membuka halaman ini.' if request.method=='GET' else
                 'Masuk kembali, lalu periksa status dokumen sebelum mengirim ulang. Isian yang belum disimpan tidak tersimpan otomatis.')
        actions='<a class="primary" href="/login">Masuk kembali</a>'
    elif company_changed:
        title='Perusahaan telah berubah'
        message='Halaman ini berasal dari perusahaan sebelumnya. Pilih perusahaan yang sesuai, lalu buka kembali dokumen. Periksa statusnya sebelum mengirim ulang.'
        actions='<a class="primary" href="/perusahaan">Pilih perusahaan</a><a href="/draf">Buka perusahaan aktif</a>'
    else:
        title,message={403:('Permintaan belum dapat diproses','Buka kembali dokumen dari daftar, lalu periksa status dan isian sebelum mencoba lagi.'),
            404:('Halaman tidak tersedia','Buka halaman melalui menu perusahaan yang berwenang.'),
            409:('Data perlu diperiksa kembali','Dokumen atau pengaturan mungkin sudah berubah. Buka kembali dari daftar dan periksa statusnya sebelum mengirim ulang.'),
            413:('Formulir terlalu besar','Buka kembali formulir dan periksa isian sebelum mencoba lagi.'),
            415:('Format formulir tidak didukung','Buka formulir dari aplikasi untuk melanjutkan.'),
            422:('Periksa isian formulir','Ada isian yang belum lengkap atau tidak sesuai. Buka kembali formulir dan periksa status dokumen sebelum mengirim ulang.')
        }.get(status,('Permintaan belum selesai','Periksa kembali status dokumen sebelum mencoba lagi.'))
        actions='<a class="primary" href="/draf">Buka daftar</a><a href="/login">Halaman masuk</a>'
        path=str(getattr(request,'scope',{}).get('path',''))
        goods=re.fullmatch(r'(/pembelian/dokumen/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})/(?:ubah|duplikat|pesan|aksi/[a-z]+)',path)
        if goods and request.method=='GET':
            actions='<a class="primary" href="'+goods[1]+'">Buka dokumen</a><a href="/pembelian">Buka Pembelian</a>'
        elif path.startswith('/pembelian/'):
            actions='<a class="primary" href="/pembelian">Buka Pembelian</a>'
        if path=='/login':
            actions='<a class="primary" href="/login">Buka formulir masuk</a>'
    return page(title,message,actions,status=status,headers=headers)


async def http_error(request,exc):
    if wants_html(request):
        return recovery(request,exc.status_code,
            company_changed=exc.status_code==409 and str(exc.detail).startswith('Perusahaan telah berubah.'),headers=exc.headers)
    response=await http_exception_handler(request,exc)
    response.headers.update(HEADERS)
    return response


async def validation_error(request,exc):
    if wants_html(request):
        return recovery(request,422)
    response=await request_validation_exception_handler(request,exc)
    response.headers.update(HEADERS)
    return response
