"""Direktori kontak per perusahaan. Semua perintah tulis melewati satu fungsi PostgreSQL."""
from html import escape
from urllib.parse import urlencode
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse

from . import kontak as k, web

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


def listing(q, tipe, status, page, rows=None):
    filters = ('<form method="get" action="/kontak"><div class="form-grid">'
               f'<label>Cari nama, nomor, organisasi atau grup<input name="q" maxlength="160" value="{escape(q)}"></label>'
               '<label>Tipe kontak<select name="tipe">' + options([('','Semua tipe'),*k.TIPE.items()],tipe)
               + '</select></label><label>Status<select name="status">'
               + options([('aktif','Aktif'),('arsip','Arsip'),('semua','Semua status')],status)
               + '</select></label></div><p><button>Terapkan filter</button></p></form>')
    body = ''
    nav = ''
    if rows is not None:
        for ident,jenis,nama,organisasi,grup,email,telepon,aktif in rows[:50]:
            cells = (', '.join(k.TIPE[v] for v in jenis),organisasi,grup,email,telepon,'Aktif' if aktif else 'Diarsipkan')
            body += (f'<tr><td><a href="/kontak/{ident}">{escape(nama)}</a></td>'
                     + ''.join('<td>'+escape(value or '—')+'</td>' for value in cells)+'</tr>')
        if not rows:
            msg = 'Belum ada kontak aktif.' if not q and not tipe and status=='aktif' and page==1 else 'Tidak ada kontak yang cocok.'
            body = f'<tr><td colspan="7" class="empty">{msg}</td></tr>'
        for n,label in ((page-1,'Sebelumnya'),(page+1,'Berikutnya')):
            if n>=1 and (n<page or len(rows)>50):
                href = urlencode(dict(q=q,tipe=tipe,status=status,page=n))
                nav += f'<a href="/kontak?{escape(href)}">{label}</a> '
    return ('<p><a class="action" href="/kontak/baru">Tambah kontak</a> · <a href="/kontak/grup">Kelola grup</a></p><section class="panel">'
            + filters+'<div class="table-wrap"><table><caption>Daftar kontak</caption><thead><tr>'
            + ''.join(f'<th scope="col">{col}</th>' for col in HEADERS)
            + '</tr></thead><tbody>'+body+'</tbody></table></div>'+nav+'</section>')


@router.get('/kontak')
def daftar(request: Request, q: str='', tipe: str='', status: str='aktif', page: int=1):
    session = _session(request)
    if len(q)>160 or tipe not in ('',*k.TIPE) or status not in ('aktif','arsip','semua') or not 1<=page<=100000:
        raise HTTPException(422,'Filter kontak tidak valid.')
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            rows = conn.execute("""SELECT c.id,c.tipe,c.nama,c.organisasi,coalesce(g.nama,''),c.email,c.telepon,c.aktif
                FROM lajur.kontak c LEFT JOIN lajur.grup_kontak g ON (g.perusahaan_id,g.id)=(c.perusahaan_id,c.grup_id)
                WHERE (%s='semua' OR c.aktif=%s) AND (%s='' OR %s=ANY(c.tipe))
                AND strpos(lower(concat_ws(' ',c.nama,c.organisasi,c.detail->>'nomor',g.nama)),lower(%s))>0
                ORDER BY lower(c.nama),c.id LIMIT 51 OFFSET %s""",
                (status,status=='aktif',tipe,tipe,q,(page-1)*50)).fetchall()
        return listing(q,tipe,status,page,rows)
    return web._stream_page('Kontak',session,request,load,listing(q,tipe,status,page))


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
            '<p><a href="/kontak">Kembali ke kontak</a></p>'+error_html+'<form method="post" action="/kontak/'+str(ident)+'">'
            +web._hidden(csrf)+web._company_hidden(session)+f'<input type="hidden" name="revisi" value="{revision}">'
            +'<fieldset class="contact-fields"'+(' disabled' if loading else '')+'><section class="panel"><h2>Profil kontak</h2>'
            +'<fieldset><legend>Tipe kontak · pilih satu atau lebih</legend>'+checkbox+'</fieldset><div class="form-grid">'+basic+state
            +'</div></section>'+section('Alamat penagihan',field('alamat','Alamat penagihan','text',500,values.get('alamat',''))+fields(k.WILAYAH,detail))
            +section('Identitas pajak dan legalitas',fields(k.PAJAK,detail))+section('Jam operasional',fields(k.JAM,detail))
            +''.join(repeat(group,title,spec,detail.get(group,[])) for group,title,spec in k.BERULANG)
            +section('Pemetaan akun',mapping)+section('Informasi tambahan',fields(k.LAIN,detail))
            +'<button>Simpan kontak</button></fieldset></form>'+('' if loading else REPEAT_JS+PHOTO_JS))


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
    def layout(body):
        return ('<p><a href="/kontak">Kembali ke kontak</a></p><section class="panel"><h2>Tambah grup</h2>'+new
                +'</section><section class="panel"><div class="table-wrap"><table><thead><tr>'
                +'<th>Grup</th><th>Jumlah kontak</th><th>Kelola</th></tr></thead><tbody>'+body+'</tbody></table></div></section>')
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            rows=conn.execute("""SELECT g.id,g.nama,count(c.id) FROM lajur.grup_kontak g LEFT JOIN lajur.kontak c
                ON (g.perusahaan_id,g.id)=(c.perusahaan_id,c.grup_id) GROUP BY g.id,g.perusahaan_id,g.nama ORDER BY lower(g.nama)""").fetchall()
        return layout(''.join(f'<tr><td>{escape(name)}</td><td>{count}</td><td><details><summary>Kelola {escape(name)}</summary>'
                              +group_form(session,csrf,ident,name,name,count)+'</details></td></tr>' for ident,name,count in rows)
                      or '<tr><td colspan="3">Belum ada grup.</td></tr>')
    return web._stream_page('Grup kontak',session,request,load,layout(''))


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


@router.get('/kontak/{ident}')
def detail_kontak(request: Request, ident: UUID):
    session=_session(request)
    csrf=request.cookies.get('lajur_csrf','')
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            row=conn.execute(SELECT+' WHERE c.id=%s',(ident,)).fetchone()
            if not row: return '<section class="panel"><p>Kontak tidak tersedia di perusahaan ini.</p><a href="/kontak">Daftar kontak</a></section>'
            accounts,groups=choices(conn)
        keys=('tipe','nama','organisasi','email','telepon','alamat','detail','grup')
        values=dict(zip(keys,row[2:-1],strict=True),status='aktif' if row[-1] else 'arsip')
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
            conn.execute('SELECT lajur.simpan_kontak(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                (ident,revision,sorted(values['tipe']),*(values[key].strip() for key,_,_ in k.BIDANG),
                 Jsonb(values['detail']),values['grup'].strip(),values['status']=='aktif'))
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
