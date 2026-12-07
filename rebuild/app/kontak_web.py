"""Direktori kontak per perusahaan. Semua perintah tulis melewati satu fungsi PostgreSQL."""
from .list_paging import size as list_size,offset as list_offset,page as list_page,history_sql,history_controls,window as list_window
from .list_paging import sql as list_sql,controls as list_controls
from html import escape
from urllib.parse import urlencode
from uuid import UUID, uuid4

import base64
import hashlib
import hmac
import psycopg
from psycopg.types.json import Jsonb
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse, Response

from . import kontak as k, kontak_csv, web
from . import daftar_transaksi_mobile as mobile

router = APIRouter()
SELECT = """SELECT c.id,c.revisi,c.tipe,c.nama,c.organisasi,c.email,c.telepon,c.alamat,
            c.detail,coalesce(g.nama,'') AS grup,c.aktif FROM lajur.kontak c
            LEFT JOIN lajur.grup_kontak g ON (g.perusahaan_id,g.id)=(c.perusahaan_id,c.grup_id)"""
HEADERS = ('Nama','Tipe','Organisasi','Grup','Email','Telepon','Status')


def _session(request):
    if not k.enabled():
        raise HTTPException(404,'Tidak tersedia.')
    return web._session(request)


def options(items, selected):
    return ''.join(f'<option value="{escape(key)}"' + (' selected' if key==selected else '')
                   + f'>{escape(label)}</option>' for key,label in items)


FILTER = """ WHERE (%s='semua' OR c.aktif=%s) AND (%s='' OR %s=ANY(c.tipe))
              AND strpos(lower(concat_ws(' ',c.nama,c.organisasi,c.detail->>'nomor',g.nama)),lower(%s))>0"""


def filter_params(q,tipe,status):
    if len(q)>160 or tipe not in ('',*k.TIPE) or status not in ('aktif','arsip','semua'):
        raise HTTPException(422,'Filter kontak tidak valid.')
    return (status,status=='aktif',tipe,tipe,q)


def column_controls():
    checks=''.join(f'<label><input type="checkbox" data-col="{index}" checked> {label}</label>'
                   for index,label in enumerate(HEADERS[1:],2))
    return ('<details class="columns"><summary>Kolom daftar</summary>'+checks+'</details>'
            """<script>document.currentScript.previousElementSibling.addEventListener('change',e=>{
                const el=e.target;if(!el.matches('[data-col]'))return;
                const rows=el.closest('section').querySelector('table').rows,index=Number(el.dataset.col);
                for(const row of rows){if(row.cells[index])row.cells[index].hidden=!el.checked}
            });</script>""")


def listing(session,csrf,q, tipe, status, page, rows=None):
    filters = ('<form method="get" action="/kontak"><div class="form-grid">'
               f'<label>Cari nama, nomor, organisasi atau grup<input name="q" maxlength="160" value="{escape(q)}"></label>'
               '<label>Tipe kontak<select name="tipe">' + options([('','Semua tipe'),*k.TIPE.items()],tipe)
               + '</select></label><label>Status<select name="status">'
               + options([('aktif','Aktif'),('arsip','Arsip'),('semua','Semua status')],status)
               + '</select></label></div><p><button>Terapkan filter</button></p></form>')
    body = ''
    nav = list_controls('/kontak',page,False,dict(q=q,tipe=tipe,status=status),loading=True)
    if rows is not None:
        for ident,revision,jenis,nama,organisasi,grup,email,telepon,aktif in rows[:list_size()]:
            cells = (', '.join(k.TIPE[v] for v in jenis),organisasi,grup,email,telepon,'Aktif' if aktif else 'Diarsipkan')
            checkbox=f'<input type="checkbox" name="pilih" form="bulk-kontak" aria-label="Pilih {escape(nama)}" value="{ident}.{revision}">'
            desktop=[(checkbox,{'data-mobile-actions':'1'}),f'<a href="/kontak/{ident}">{escape(nama)}</a>',*[escape(value or '—')for value in cells]]
            context=' · '.join(str(value)for value in(organisasi,grup,email,telepon)if value)
            body+=mobile.row(desktop,day=None,url='/kontak/'+str(ident),number='',party=nama,amount='',status='Aktif'if aktif else'Diarsipkan',status_kind='success'if aktif else'neutral',marker=', '.join(k.TIPE[v]for v in jenis),balance=context)
        if not rows:
            msg = 'Belum ada kontak aktif.' if not q and not tipe and status=='aktif' and page==1 else 'Tidak ada kontak yang cocok.'
            body = f'<tr><td colspan="8" class="empty">{msg}</td></tr>'
        nav=list_controls('/kontak',page,len(rows)>list_size(),dict(q=q,tipe=tipe,status=status),count=len(rows))
    bulk=('<details><summary>Ubah pilihan secara massal</summary><form method="post" id="bulk-kontak" action="/kontak/massal">'
          +web._hidden(csrf)+web._company_hidden(session)+'<p>Pilih maksimal 50 kontak sekaligus. Jumlah baris per halaman tidak mengubah batas ini. Semua perubahan disimpan bersama.</p>'
          +'<label>Tindakan<select name="aksi"><option value="grup">Tetapkan grup</option><option value="arsip">Arsipkan</option>'
          +'<option value="aktif">Aktifkan kembali</option></select></label>'
          +'<label>Nama grup (untuk tindakan grup)<input name="grup" maxlength="100"></label><button>Terapkan pada pilihan</button></form></details>')
    if rows is None:
        bulk=bulk.replace('id="bulk-kontak"','').replace('<button>','<button disabled>')
        body='<tr><td colspan="8" role="status">Memuat kontak…</td></tr>'
    export_url='/kontak/ekspor?'+escape(urlencode(dict(q=q,tipe=tipe,status=status)))
    return ('<style>.columns input[type=checkbox],td input[type=checkbox]{display:inline;width:20px;min-height:24px} @media print{nav,.topbar,form,main>p,main button,main details,th:first-child,td:first-child,#page-scaffold,#loading-state{display:none!important}'
            '.app{display:block}main,.panel{padding:0;border:0}.table-wrap{overflow:visible}}</style><p><a class="action" href="/kontak/baru">Tambah kontak</a> · <a href="/kontak/grup">Kelola grup</a> · <a href="/kontak/impor">Impor CSV</a> · <a href="'+export_url+'">Ekspor hasil filter</a> · <button type="button" onclick="print()">Cetak halaman ini</button></p><section class="panel contact-list">'
            + mobile.STYLE+'<style>@media screen and (max-width:760px){.contact-list .columns{display:none}}</style>'+filters+bulk+column_controls()+'<div class="table-wrap"><table data-transaction-list data-list-primary><caption>Daftar kontak</caption><thead><tr><th scope="col">Pilih</th>'
            + ''.join(f'<th scope="col">{col}</th>' for col in HEADERS)
            + '</tr></thead><tbody>'+body+'</tbody></table></div>'+mobile.SCRIPT+nav+'</section>')


@router.get('/kontak')
def daftar(request: Request, q: str='', tipe: str='', status: str='aktif', page: int=1):
    session = _session(request)
    params=filter_params(q,tipe,status)
    if not 1<=page<=100000:
        raise HTTPException(422,'Filter kontak tidak valid.')
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            rows = conn.execute(list_sql("""SELECT c.id,c.revisi,c.tipe,c.nama,c.organisasi,coalesce(g.nama,''),c.email,c.telepon,c.aktif
                FROM lajur.kontak c LEFT JOIN lajur.grup_kontak g ON (g.perusahaan_id,g.id)=(c.perusahaan_id,c.grup_id)
                """+FILTER+' ORDER BY lower(c.nama),c.id LIMIT 51 OFFSET %s'),
                (*params,list_offset(page))).fetchall()
        return listing(session,request.cookies.get('lajur_csrf',''),q,tipe,status,page,rows)
    return web._stream_page('Kontak',session,request,load,listing(session,request.cookies.get('lajur_csrf',''),q,tipe,status,page))


def field(key,label,kind,limit,value='',attrs=''):
    return (f'<label>{escape(label)}<input name="{key}" type="{kind}" maxlength="{limit}" '
            f'value="{escape(value)}" {attrs}></label>')


def fields(spec,values,prefix=''):
    return ''.join(field(prefix+key,label,kind,limit,values.get(key,'')) for key,label,kind,limit in spec)


def section(title,body,opened=False):
    return ('<details class="panel"'+(' open' if opened else '')+'><summary>'+title+'</summary>'
            '<div class="form-grid">'+body+'</div></details>')


def repeat(group,title,spec,rows):
    def row(values):
        return (f'<fieldset class="wide"><legend>{title}</legend><div class="form-grid">'
                +fields(spec,values,group+'_')+'</div><button type="button" data-remove>Hapus baris</button></fieldset>')
    return section(title,'<div class="wide" data-repeat>'+''.join(row(item) for item in (rows or [{}]))
                   +'<template>'+row({})+'</template><p><button type="button" data-add>Tambah '+title.lower()
                   +'</button></p></div>')


REPEAT_JS = """<script>
document.addEventListener('click',function(e){
  const button=e.target.closest('button[data-add],button[data-remove]');
  if(!button)return;
  const panel=button.closest('[data-repeat]'), template=panel.querySelector('template');
  if(button.hasAttribute('data-add')){
    if(panel.querySelectorAll('fieldset').length>=20)return;
    template.before(template.content.cloneNode(true));
    template.previousElementSibling.querySelector('input').focus();
  }else{
    button.closest('fieldset').remove();panel.querySelector('[data-add]').focus();
  }
});
</script>"""


def photo(encoded):
    try:
        url=k.photo_url(encoded)
    except k.IsianTidakValid:
        url=encoded=''
    preview=('<img width="96" height="96" alt="Foto kontak" src="'+url+'">' if url else '')
    return ('<fieldset class="wide" data-photo><legend>Foto kontak</legend>'+preview
            +'<label>Pilih foto (JPG atau PNG)<input type="file" accept="image/png,image/jpeg" data-file></label>'
            +'<input type="hidden" name="foto" value="'+escape(encoded)+'">'
            +'<button type="button" data-clear>Hapus foto</button><span role="status"></span></fieldset>')


PHOTO_JS = """<script>
document.querySelectorAll('form [data-photo]').forEach(box=>{
  const file=box.querySelector('[data-file]'), field=box.querySelector('[name=foto]'), note=box.querySelector('[role=status]');
  let pending=0;
  file.onchange=async()=>{
    const item=file.files[0]; if(!item)return;
    const ticket=++pending; file.setCustomValidity('Tunggu foto selesai diproses.');
    try{
      if(item.size>5*1024*1024||!['image/png','image/jpeg'].includes(item.type))throw Error();
      const bmp=await createImageBitmap(item);
      if(ticket!==pending){bmp.close();return}
      const c=document.createElement('canvas'); c.width=c.height=96;
      const ctx=c.getContext('2d'); ctx.fillStyle='white';ctx.fillRect(0,0,96,96);
      const scale=96/Math.max(bmp.width,bmp.height), w=bmp.width*scale, h=bmp.height*scale;
      ctx.drawImage(bmp,(96-w)/2,(96-h)/2,w,h);bmp.close();
      const rgba=ctx.getImageData(0,0,96,96).data, rgb=new Uint8Array(96*96*3);
      for(let i=0,j=0;i<rgba.length;i+=4){rgb[j++]=rgba[i];rgb[j++]=rgba[i+1];rgb[j++]=rgba[i+2]}
      field.value=btoa(String.fromCharCode(...rgb));file.setCustomValidity('');
      let img=box.querySelector('img'); if(!img){img=document.createElement('img');img.alt='Foto kontak';img.width=img.height=96;box.prepend(img)}
      img.src=c.toDataURL('image/png'); note.textContent='Foto siap disimpan.';
    }catch(e){if(ticket===pending){file.setCustomValidity('Gunakan foto JPG atau PNG hingga 5 MB.');file.reportValidity()}}
  };
  box.querySelector('[data-clear]').onclick=()=>{++pending;field.value='';file.value='';file.setCustomValidity('');
    box.querySelector('img')?.remove();note.textContent='Foto akan dihapus saat kontak disimpan.'};
});
</script>"""


def form(session,csrf,ident,revision,values,*,accounts=(),groups=(),loading=False,error=''):
    detail=values.get('detail',{})
    checkbox=''.join('<label><input type="checkbox" name="tipe" value="'+key+'"'
                     +(' checked' if key in values.get('tipe',[]) else '')+'> '+label+'</label>' for key,label in k.TIPE.items())
    group=field('grup','Grup kontak','text',100,values.get('grup',''),'list="grup-kontak"')
    group+=('<datalist>' if loading else '<datalist id="grup-kontak">')+''.join('<option value="'+escape(name)+'"></option>' for name, in groups)+'</datalist>'
    basic=(''.join(field(key,label,{'email':'email','telepon':'tel'}.get(key,'text'),limit,
                         values.get(key,''),'required' if key=='nama' else '') for key,label,limit in k.BIDANG if key!='alamat')
           + group+fields(k.PROFIL,detail)+photo(detail.get('foto','')))
    mapping=''
    for key,label,kind in (('akun_utang','Akun utang','liabilitas'),('akun_piutang','Akun piutang','aset')):
        items=[('','Belum ditetapkan')]+[(code,code+' · '+name) for code,name,cat in accounts if cat==kind]
        current=detail.get(key,'')
        if current and current not in dict(items): items.append((current,current+' (periksa kembali)'))
        mapping+=f'<label>{label}<select name="{key}">'+options(items,current)+'</select></label>'
    mapping+=fields(k.BATAS,detail)+'<label><input type="checkbox" name="pajak" value="1"'+(' checked' if detail.get('pajak') else '')+'> Kena pajak</label>'
    state=('<label>Status<select name="status">'+options([('aktif','Aktif'),('arsip','Diarsipkan')],values.get('status','aktif'))+'</select></label>') if revision else ''
    error_html=(f'<p role="alert">{escape(error)}</p>' if error else '')
    return ('<style>main input[type=checkbox]{display:inline;width:1.2em;min-height:1.2em;vertical-align:middle}'
            'main fieldset{min-width:0;border:1px solid #bacabf;border-radius:10px;margin:.8em 0;padding:1em}'
            'main details summary{cursor:pointer;font-weight:700}main summary:focus-visible{outline:3px solid #28754e}'
            '.contact-fields{border:0!important;padding:0!important}main td{overflow-wrap:anywhere}</style>'
            ''+error_html+'<form method="post" action="/kontak/'+str(ident)+'">'
            +web._hidden(csrf)+web._company_hidden(session)+f'<input type="hidden" name="revisi" value="{revision}">'
            +'<fieldset class="contact-fields"'+(' disabled' if loading else '')+'><section class="panel"><h2>Profil kontak</h2>'
            +'<fieldset><legend>Tipe kontak · pilih satu atau lebih</legend>'+checkbox+'</fieldset><div class="form-grid">'+basic+state
            +'</div></section>'+section('Alamat penagihan',field('alamat','Alamat penagihan','text',500,values.get('alamat',''))+fields(k.WILAYAH,detail))
            +section('Identitas pajak dan legalitas',fields(k.PAJAK,detail))+section('Jam operasional',fields(k.JAM,detail))
            +''.join(repeat(group,title,spec,detail.get(group,[])) for group,title,spec in k.BERULANG)
            +section('Pemetaan akun',mapping)+section('Informasi tambahan',fields(k.LAIN,detail))
            +'<button>Simpan kontak</button> <a href="/kontak">Batal</a></fieldset></form>'+('' if loading else REPEAT_JS+PHOTO_JS))


def choices(conn):
    return (conn.execute("SELECT kode,nama,kategori FROM lajur.rekening WHERE aktif AND kategori IN ('aset','liabilitas') ORDER BY kode").fetchall(),
            conn.execute('SELECT nama FROM lajur.grup_kontak ORDER BY lower(nama)').fetchall())


@router.get('/kontak/baru')
def baru(request: Request):
    session=_session(request)
    ident=uuid4()
    csrf=request.cookies.get('lajur_csrf','')
    def load():
        with web._principal(session,read_snapshot=True) as conn: accounts,groups=choices(conn)
        return form(session,csrf,ident,0,{},accounts=accounts,groups=groups)
    return web._stream_page('Tambah kontak',session,request,load,form(session,csrf,ident,0,{},loading=True))


def group_form(session,csrf,ident,old='',initial='',count=None):
    hidden=web._hidden(csrf)+web._company_hidden(session)+f'<input type="hidden" name="lama" value="{escape(old)}">'
    action='/kontak/grup/'+str(ident)
    output=(f'<form method="post" action="{action}">'+hidden
            +field('nama','Nama grup','text',100,initial,'required')
            +'<button name="aksi" value="'+('ubah' if old else 'tambah')+'">'+('Ubah nama' if old else 'Tambah grup')+'</button></form>')
    if count==0:
        output+=(f'<details><summary>Hapus grup kosong</summary><form method="post" action="{action}">'+hidden
                 +'<p>Grup ini akan dihapus.</p><button name="aksi" value="hapus">Konfirmasi hapus grup</button></form></details>')
    return output


@router.get('/kontak/grup')
def daftar_grup(request: Request):
    session=_session(request)
    csrf=request.cookies.get('lajur_csrf','')
    new=group_form(session,csrf,uuid4())
    def layout(body,footer=""):
        return (mobile.STYLE+'<section class="panel"><h2>Tambah grup</h2>'+new
                +'</section><section class="panel"><div class="table-wrap"><table data-transaction-list data-list-primary><thead><tr>'
                +'<th>Grup</th><th>Jumlah kontak</th><th>Kelola</th></tr></thead><tbody>'+body+'</tbody></table></div>'+footer+mobile.SCRIPT+'</section>')
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            rows=conn.execute("""SELECT g.id,g.nama,count(c.id) FROM lajur.grup_kontak g LEFT JOIN lajur.kontak c
                ON (g.perusahaan_id,g.id)=(c.perusahaan_id,c.grup_id) GROUP BY g.id,g.perusahaan_id,g.nama ORDER BY lower(g.nama),g.id LIMIT %s OFFSET %s""",(list_size()+1,list_offset(list_page()))).fetchall()
        entries=''
        for ident,name,count in rows[:list_size()]:
            actions='<details><summary>Kelola '+escape(name)+'</summary>'+group_form(session,csrf,ident,name,name,count)+'</details>'
            cells=[escape(name),str(count),(actions,{'data-mobile-actions':'1'})]
            entries+=mobile.row(cells,day=None,url='',row_key='grup:'+str(ident),number='',party=name,amount='',status='',marker=str(count)+' kontak')
        return layout(entries or '<tr><td colspan="3">Tidak ada grup pada halaman ini.</td></tr>',history_controls(rows,'page','Grup per halaman'))
    return web._stream_page('Grup kontak',session,request,load,layout('<tr><td colspan="3" role="status">Memuat grup kontak…</td></tr>'))


@router.post('/kontak/grup/{ident}')
def simpan_grup(request: Request,ident: UUID,company: UUID=Form(...),csrf: str=Form(...),
                aksi: str=Form(...),nama: str=Form(''),lama: str=Form('')):
    session=_session(request)
    web._csrf(request,session,csrf)
    web._check_company(session,company)
    try:
        with web._principal(session) as conn:
            if aksi not in ('tambah','ubah','hapus') or (aksi!='hapus' and
                    (not nama.strip() or len(nama)>100 or any(ord(c)<32 for c in nama))):
                raise k.IsianTidakValid('Masukkan nama grup yang valid.')
            conn.execute('SELECT lajur.kelola_grup_kontak(%s,%s,%s,%s)',(ident,aksi,lama,nama))
    except psycopg.errors.NoDataFound:
        raise HTTPException(404,'Grup tidak tersedia.') from None
    except (k.IsianTidakValid,psycopg.errors.UniqueViolation,psycopg.errors.ForeignKeyViolation,psycopg.errors.TooManyRows):
        body=('<p role="alert">Periksa nama terbaru dan keunikannya. Hanya grup tanpa anggota yang dapat dihapus.</p>'
              +group_form(session,csrf,ident,lama,nama)+'<p><a href="/kontak/grup">Kembali ke grup</a></p>')
        response=web._page('Periksa grup',body,session)
        response.status_code=409
        return response
    return RedirectResponse('/kontak/grup',status_code=303)


def values_from_row(row):
    keys=('tipe','nama','organisasi','email','telepon','alamat','detail','grup')
    return dict(zip(keys,row[2:-1],strict=True),status='aktif' if row[-1] else 'arsip')


def store(conn,ident,revision,values):
    conn.execute('SELECT lajur.simpan_kontak(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                 (ident,revision,sorted(values['tipe']),*(values[key].strip() for key,_,_ in k.BIDANG),
                  Jsonb(values['detail']),values['grup'].strip(),values['status']=='aktif'))


def csv_response(text,name):
    return Response(content='\ufeff'+text,media_type='text/csv; charset=utf-8',
                    headers={'Content-Disposition':f'attachment; filename="{name}"','Cache-Control':'no-store',
                             'X-Content-Type-Options':'nosniff'})


@router.get('/kontak/ekspor')
def ekspor(request: Request,q: str='',tipe: str='',status: str='semua'):
    session=_session(request)
    params=filter_params(q,tipe,status)
    with web._principal(session,read_snapshot=True) as conn:
        # Stream from a server cursor and avoid fetching photos in bulk.
        with conn.cursor(name='kontak_ekspor') as cur:
            cur.execute(SELECT.replace('c.detail,', "c.detail-'foto',")+FILTER+' ORDER BY lower(c.nama),c.id LIMIT 5001',params)
            try: output=kontak_csv.export_data(values_from_row(row) for row in cur)
            except k.IsianTidakValid as exc: raise HTTPException(422,str(exc)) from None
    return csv_response(output,'kontak-lajur.csv')


@router.get('/kontak/templat')
def templat(request: Request):
    session=_session(request)
    with web._principal(session,read_snapshot=True):
        return csv_response(kontak_csv.export_data([]),'templat-kontak-lajur.csv')


def import_form(session,csrf,error=''):
    return ('<section class="panel"><p>Gunakan nomor kontak unik. '
            'Impor menambahkan profil. Foto dan transaksi tidak termasuk. Berkas diperiksa sebelum disimpan.</p>'
            +('<p role="alert">'+escape(error)+'</p>' if error else '')
            +'<a href="/kontak/templat">Unduh templat CSV</a><form method="post" enctype="multipart/form-data" action="/kontak/impor">'
            +web._hidden(csrf)+web._company_hidden(session)+'<label>Berkas CSV (maksimum 200 baris, 512 KB)'
            '<input type="file" name="csv" accept=".csv,text/csv" required></label><button>Pratinjau</button> <a href="/kontak">Batal</a></form></section>')


@router.get('/kontak/impor')
def impor(request: Request):
    session=_session(request)
    return web._page('Impor kontak',import_form(session,request.cookies.get('lajur_csrf','')),session)


def preview_signature(session,raw):
    _,key=web._settings()
    return hmac.new(key,str(session[0]).encode()+str(session[1]).encode()+session[2].encode()+raw,hashlib.sha256).hexdigest()


async def import_payload(request: Request):
    # Bound the actual stream, including chunked requests, before the multipart parser.
    body=bytearray()
    async for chunk in request.stream():
        if len(body)+len(chunk)>kontak_csv.MAX_BYTES+16384:
            raise HTTPException(413,'Berkas terlalu besar.')
        body.extend(chunk)
    async def receive():
        return {'type':'http.request','body':bytes(body),'more_body':False}
    buffered=Request(request.scope,receive=receive)
    async with buffered.form(max_files=1,max_fields=8) as data:
        yield data


@router.post('/kontak/impor')
def preview(request: Request,data=Depends(import_payload)):
    session=_session(request)
    csrf=str(data.get('csrf',''))
    web._csrf(request,session,csrf)
    if str(session[1])!=data.get('company'): raise HTTPException(409,'Perusahaan telah berubah.')
    with web._principal(session,read_snapshot=True):
        pass
    item=data.get('csv')
    if not hasattr(item,'file'): raise HTTPException(422,'Pilih berkas CSV.')
    raw=item.file.read(kontak_csv.MAX_BYTES+1)
    try: rows=kontak_csv.parse(raw)
    except k.IsianTidakValid as exc:
        res=web._page('Impor kontak',import_form(session,csrf,str(exc)),session)
        res.status_code=422
        return res
    preview_rows=''.join('<tr><td>'+escape(v['detail']['nomor'])+'</td><td>'+escape(v['nama'])+'</td><td>'
                         +escape(', '.join(k.TIPE[t] for t in v['tipe']))+'</td></tr>' for v in rows)
    body=(f'<p>{len(rows)} profil akan diperiksa saat disimpan. Bila ada konflik, seluruh impor dibatalkan.</p>'
          '<section class="panel table-wrap"><table><thead><tr><th>Nomor</th><th>Nama</th><th>Tipe</th></tr></thead><tbody>'
          +preview_rows+'</tbody></table></section><form method="post" action="/kontak/impor/simpan">'+web._hidden(csrf)
          +web._company_hidden(session)+'<input type="hidden" name="isi" value="'+base64.b64encode(raw).decode()+'">'
          +'<input type="hidden" name="bukti" value="'+preview_signature(session,raw)+'">'
          +'<button>Simpan impor</button> <a href="/kontak">Batal</a></form>')
    return web._page('Pratinjau kontak',body,session)


@router.post('/kontak/impor/simpan')
def import_save(request: Request,csrf: str=Form(...),company: UUID=Form(...),isi: str=Form(...),bukti: str=Form(...)):
    session=_session(request)
    web._csrf(request,session,csrf)
    web._check_company(session,company)
    try:
        if len(isi)>4*((kontak_csv.MAX_BYTES+2)//3): raise ValueError
        raw=base64.b64decode(isi,validate=True)
        if not hmac.compare_digest(preview_signature(session,raw),bukti): raise ValueError
    except (ValueError,TypeError):
        raise HTTPException(422,'Pratinjau tidak sesuai.') from None
    rows=kontak_csv.parse(raw)
    try:
        with web._principal(session) as conn:
            for values in rows:
                ident=kontak_csv.stable_id(company,values['detail']['nomor'])
                if values['status']=='aktif':
                    store(conn,ident,0,values)
                else:
                    row=conn.execute(SELECT+' WHERE c.id=%s',(ident,)).fetchone()
                    if row and row[1]==2 and values_from_row(row)==values: continue
                    store(conn,ident,0,dict(values,status='aktif'))
                    store(conn,ident,1,values)
    except (psycopg.errors.UniqueViolation,psycopg.errors.TooManyRows,psycopg.errors.CheckViolation,psycopg.errors.InvalidParameterValue):
        res=web._page('Periksa impor',import_form(session,csrf,'Impor dibatalkan. Periksa nomor, akun dan isi kontak yang sudah ada.'),session)
        res.status_code=409
        return res
    return RedirectResponse('/kontak',status_code=303)


@router.post('/kontak/massal')
def bulk_save(request: Request, company: UUID=Form(...),csrf: str=Form(...),aksi: str=Form(...),
              pilih: list[str]=Form(default=[]),grup: str=Form('')):
    session=_session(request)
    web._csrf(request,session,csrf)
    web._check_company(session,company)
    if aksi not in ('grup','arsip','aktif') or not 1<=len(pilih)<=50 or len(grup)>100:
        raise HTTPException(422,'Pilih tindakan dan satu hingga 50 kontak.')
    try:
        stamps={UUID(ref):int(rev) for ref,rev in (item.split('.') for item in pilih)}
        if len(stamps)!=len(pilih) or min(stamps.values())<1: raise ValueError
    except ValueError: raise HTTPException(422,'Pilihan tidak valid.') from None
    with web._principal(session) as conn:
        rows=conn.execute(SELECT+' WHERE c.id=ANY(%s) ORDER BY c.id', (list(stamps),)).fetchall()
        if len(rows)!=len(stamps): raise HTTPException(404,'Sebagian kontak tidak tersedia.')
        try:
            for row in rows:
                values=values_from_row(row)
                if aksi=='grup': values['grup']=grup.strip()
                else: values['status']=aksi
                if row[1]==stamps[row[0]] and values==values_from_row(row): continue
                store(conn,row[0],stamps[row[0]],values)
        except psycopg.errors.TooManyRows:
            raise HTTPException(409,'Pilihan sudah berubah. Seluruh perubahan dibatalkan.') from None
    return RedirectResponse('/kontak',status_code=303)


@router.get('/kontak/{ident}')
def detail_kontak(request: Request, ident: UUID):
    session=_session(request)
    csrf=request.cookies.get('lajur_csrf','')
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            row=conn.execute(SELECT+' WHERE c.id=%s',(ident,)).fetchone()
            if not row: return '<section class="panel"><p>Kontak tidak tersedia di perusahaan ini.</p></section>'
            accounts,groups=choices(conn)
        values=values_from_row(row)
        return form(session,csrf,ident,row[1],values,accounts=accounts,groups=groups)
    return web._stream_page('Detail kontak',session,request,load,form(session,csrf,ident,0,{},loading=True))


async def posted_form(request: Request):
    return await request.form(max_fields=1024)


@router.post('/kontak/{ident}')
def simpan(request: Request, ident: UUID, data=Depends(posted_form)):
    session=_session(request)
    web._csrf(request,session,str(data.get('csrf','')))
    try:
        company=UUID(str(data.get('company','')))
        revision=int(str(data.get('revisi','')))
        if not 0<=revision<2147483647: raise ValueError
    except ValueError:
        raise HTTPException(422,'Identitas formulir tidak valid.') from None
    web._check_company(session,company)
    try:
        values=k.read_form(data)
    except ValueError:
        raise HTTPException(422,'Bagian formulir tidak lengkap.') from None
    error=''
    status=422
    try:
        with web._principal(session) as conn:
            k.validate(values)
            k.validate_detail(values)
            store(conn,ident,revision,values)
    except k.IsianTidakValid as exc:
        error=str(exc)
    except psycopg.errors.TooManyRows:
        error='Kontak sudah diubah. Buka kembali detail terbaru sebelum menyimpan.'; status=409
    except psycopg.errors.NoDataFound:
        raise HTTPException(404,'Kontak tidak tersedia.') from None
    except psycopg.errors.UniqueViolation:
        error='Nomor kontak sudah dipakai dalam perusahaan ini.'
    except (psycopg.errors.InvalidParameterValue,psycopg.errors.CheckViolation):
        error='Periksa isian, ukuran profil dan pemetaan akun kontak.'
    if error:
        with web._principal(session,read_snapshot=True) as conn: accounts,groups=choices(conn)
        response=web._page('Periksa kontak',form(session,request.cookies.get('lajur_csrf',''),ident,revision,values,
                           accounts=accounts,groups=groups,error=error),session)
        response.status_code=status
        return response
    return RedirectResponse(f'/kontak/{ident}',status_code=303)
