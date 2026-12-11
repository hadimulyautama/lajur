"""Katalog produk dan satuan perusahaan. Semua perubahan melalui fungsi domain PostgreSQL."""
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from decimal import Decimal
from html import escape
from urllib.parse import parse_qsl, urlencode
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from psycopg.types.json import Jsonb
from starlette.datastructures import FormData

from . import produk, web, persediaan,produk_persediaan
from . import daftar_transaksi_mobile as mobile

router = APIRouter()
STATUS = (('aktif', 'Aktif'), ('arsip', 'Diarsipkan'), ('semua', 'Semua status'))
PAGE_SIZE = 50
PRODUCT_COLUMNS = ('sku','nama','jenis','kategori','deskripsi','dasar','dijual','dibeli',
                   'jual','beli','akun_jual','akun_beli','aktif')
STYLES = """<style>
.catalog{min-width:0}.catalog .actions{display:flex;align-items:center;flex-wrap:wrap;gap:16px;margin:18px 0}
.catalog .actions a:not(.action),.catalog summary,.catalog a.page-link{padding:8px 0}
.catalog button,.catalog input,.catalog select,.catalog textarea{font:inherit}
.catalog input[type=checkbox]{display:inline-block;width:20px;min-height:20px;height:20px;
margin:0 8px 0 0;vertical-align:middle;accent-color:#20583f}
.catalog input:not([type=checkbox]),.catalog select{font-size:16px}.catalog .check{display:flex;align-items:center;min-height:44px}
.catalog .fields,.catalog .ratio{border:0;margin:0;padding:0;min-width:0}
.catalog .ratio{display:grid;grid-template-columns:minmax(115px,1.2fr) repeat(2,minmax(115px,1fr)) auto;
align-items:end;gap:12px;border-top:1px solid #dce4dd;padding:10px 0}
.catalog .ratio label{margin:0}.catalog .ratio button{margin:0}
.catalog .secondary{background:#edf3ee;color:#23503d}
.catalog .flag{display:inline-block;font-size:13px;padding:2px 8px;border-radius:6px;background:#e8f1ea;color:#274d36}
.catalog .archived{background:#f0eeeb;color:#574c40}
.catalog .note{color:#455d50;font-size:14px;margin:5px 0 12px}
.catalog .alert{background:#fff5e9;border-left:4px solid #995500;color:#593914;padding:14px 18px}
.catalog .clip{overflow-wrap:anywhere}.catalog .number{font-variant-numeric:tabular-nums;white-space:nowrap}
.catalog td small{display:block;color:#526457}.catalog .table-wrap:focus-visible,.catalog summary:focus-visible{
outline:3px solid #28754e;outline-offset:2px}
.catalog caption{text-align:left;font-size:17px;font-weight:700;color:#213d31;padding:0 0 12px}
.catalog .ratio legend{font-size:13px;font-weight:700;padding:6px 0}
.catalog .sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
@media(max-width:960px){.catalog .ratio{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:580px){.catalog .ratio{grid-template-columns:minmax(0,1fr);gap:8px}
.catalog .forms .actions>*{width:100%;text-align:center}}
</style>"""


def session_for(request):
    if not produk.enabled():
        raise HTTPException(404, 'Tidak tersedia.')
    return web._session(request)


def text(value):
    return escape('' if value is None else str(value), quote=True)


def number(value):
    if value is None or value == '':
        return ''
    if isinstance(value, Decimal):
        value = format(value, 'f')
    return str(value).replace('.', ',')


def price_label(value):
    """Display a master price exactly; keep input serialization in number()."""
    amount = Decimal(str(value))
    raw = format(amount.copy_abs(), 'f')
    whole, _, fraction = raw.partition('.')
    grouped = format(int(whole), ',').replace(',', '.')
    return ('−' if amount < 0 else '') + 'Rp' + grouped + ',' + fraction.ljust(2, '0')


def options(items, selected):
    return ''.join(f'<option value="{text(code)}"' + (' selected' if code == selected else '')
                   + f'>{text(label)}</option>' for code, label in items)


def select(name, label, items, value, attrs=''):
    return f'<label>{label}<select name="{name}" {attrs}>'+options(items,value)+'</select></label>'


def field(name, label, values, attrs=''):
    return f'<label>{label}<input name="{name}" value="{text(values.get(name))}" {attrs}></label>'


def table(caption, headers, rows):
    return ('<div class="table-wrap" tabindex="0" role="region" aria-label="'+text(caption)+'"><table>'
            '<caption>'+text(caption)+'</caption><thead><tr>'
            + ''.join('<th scope="col">'+text(col)+'</th>' for col in headers)
            + '</tr></thead><tbody>'+rows+'</tbody></table></div>')


def master_table(caption,headers,rows):
    """Primary master list only; ordinary detail/item tables keep their markup."""
    return mobile.STYLE+table(caption,headers,rows).replace('<table>','<table data-transaction-list data-list-primary>',1)+mobile.SCRIPT


async def _browser_form(request: Request, max_fields):
    # The native forms post URL-encoded text; bound bytes before parsing, including chunked bodies.
    if request.headers.get('content-type','').split(';',1)[0].strip().lower() != 'application/x-www-form-urlencoded':
        raise HTTPException(415, 'Format formulir tidak didukung.')
    body = bytearray()
    async for chunk in request.stream():
        if len(body)+len(chunk)>65536:
            raise HTTPException(413, 'Formulir terlalu besar.')
        body.extend(chunk)
    try:
        pairs = parse_qsl(body.decode('ascii'), keep_blank_values=True, errors='strict', max_num_fields=max_fields)
    except (ValueError, UnicodeError):
        raise HTTPException(422, 'Formulir tidak valid.') from None
    return FormData(pairs)


async def browser_form(request: Request):
    return await _browser_form(request,96)


def authorize_form(request, data):
    session = session_for(request)
    web._csrf(request,session,str(data.get('csrf','')))
    try:
        company = UUID(data.get('company',''))
    except ValueError:
        raise HTTPException(422, 'Identitas perusahaan tidak valid.') from None
    web._check_company(session,company)
    return session


def navigate(path,page,more,query):
    if path.endswith('/baru'):
        return '<nav aria-label="Halaman pilihan">'+''.join('<a class="page-link" href="'+text(path+'?'+urlencode(dict(query,page=n)))+'">'+label+'</a>' for n,label,ok in ((page-1,'Sebelumnya',page>1),(page+1,'Berikutnya',more)) if ok)+'</nav>'
    return list_controls(path,page,more,query)


def manufaktur_available():
    from . import manufaktur_gate
    return manufaktur_gate.configured()


def product_filters(q, jenis, status):
    filters = ('<form method="get" action="/produk"><div class="form-grid">'
               +field('q','Cari nama atau SKU',{'q':q},'type="search" maxlength="160"')
               +select('jenis','Jenis',[('','Semua jenis'),*produk.JENIS.items()],jenis)
               +select('status','Status',STATUS,status)
               +'</div><p><button>Terapkan filter</button></p></form>')
    return (STYLES+'<div class="catalog"><div class="actions"><a class="action" href="/produk/baru">Tambah produk</a>'
            '<a href="/produk/satuan">Kelola satuan</a></div><section class="panel">'+filters+'</section></div>')


def listing(q,jenis,status,page,records=None):
    rows = ''
    for ident,sku,nama,kind,unit,sell,price,buy,cost,active in (records or [])[:list_size()]:
        def price_cell(enabled, amount):
            if not enabled:return '—'
            return 'Belum diisi' if amount is None else text(price_label(amount))
        badge = '<span class="flag">Aktif</span>' if active else '<span class="flag archived">Diarsipkan</span>'
        cells=[(f'<a href="/produk/{ident}">{text(nama)}</a><small>{text(sku)}</small>',{'class':'clip'}),text(produk.JENIS[kind]),text(unit),(price_cell(sell,price),{'class':'number'}),(price_cell(buy,cost),{'class':'number'}),badge]
        prices=[]
        if sell:prices.append('Harga jual: '+('belum diisi' if price is None else price_label(price)))
        if buy:prices.append('Harga beli: '+('belum diisi' if cost is None else price_label(cost)))
        rows+=mobile.row(cells,day=None,url='/produk/'+str(ident),number=sku,party=nama,amount='',status='Aktif' if active else 'Diarsipkan',status_kind='success' if active else 'neutral',marker=produk.JENIS[kind]+' · '+str(unit),balance=' · '.join(prices))
    if records == []:
        msg = 'Belum ada produk aktif.' if not q and not jenis and status=='aktif' and page==1 else 'Tidak ada produk yang cocok dengan filter.'
        rows = f'<tr><td class="empty" colspan="6">{msg}</td></tr>'
    elif records is None:rows='<tr><td colspan="6" role="status">Memuat produk…</td></tr>'
    return ('<div class="catalog"><section class="panel">'
            + master_table('Daftar produk',('Produk / SKU','Jenis','Satuan dasar','Harga jual','Harga beli','Status'),rows)
            + navigate('/produk',page,bool(records and len(records)>list_size()),dict(q=q,jenis=jenis,status=status))
            + '</section></div>')


@router.get('/produk')
def daftar(request: Request, q: str='', jenis: str='', status: str='aktif', page: int=1):
    session = session_for(request)
    if len(q)>160 or jenis not in ('',*produk.JENIS) or status not in dict(STATUS) or not 1<=page<=100000:
        raise HTTPException(422,'Filter produk tidak valid.')
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            records = conn.execute("""SELECT id,sku,nama,jenis,dasar,dijual,jual,dibeli,beli,aktif FROM lajur.produk
                 WHERE (%s='semua' OR aktif=%s) AND (%s='' OR jenis=%s)
                 AND (strpos(lower(nama),lower(%s))>0 OR strpos(lower(sku),lower(%s))>0)
                 ORDER BY lower(nama),id LIMIT %s OFFSET %s""",
                 (status,status=='aktif',jenis,jenis,q,q,list_size()+1,list_offset(page))).fetchall()
        return listing(q,jenis,status,page,records)
    return web._stream_page('Produk dan Satuan',session,request,load,listing(q,jenis,status,page),
                            fixed=product_filters(q,jenis,status))


def choices(conn):
    # Datalists provide suggestions. An existing or valid code outside this bounded
    # page can also be typed; the database checks the exact unit and account.
    units = conn.execute('SELECT kode,nama,dimensi FROM lajur.satuan ORDER BY kode LIMIT 200').fetchall()
    accounts = conn.execute("""SELECT r.kode,r.nama,r.kategori FROM lajur.rekening r
        WHERE r.aktif AND r.kategori IN ('pendapatan','beban')
          AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE c.perusahaan_id=r.perusahaan_id
                         AND c.induk_kode=r.kode AND c.aktif)
        ORDER BY r.kode LIMIT 200""").fetchall()
    return units,accounts


def datalist(ident, items):
    return '<datalist id="'+ident+'">'+''.join(f'<option value="{text(v)}">{text(label)}</option>' for v,label in items)+'</datalist>'


def conversion_row(row, unit_list, index):
    return ('<fieldset class="ratio"><legend>Konversi '+str(index)+'</legend>'
            +field('satuan_alt','Satuan alternatif',{'satuan_alt':row.get('satuan','')},
                   'list="'+unit_list+'" maxlength="24" autocomplete="off"')
            +field('qty_satuan','Jumlah alternatif',row,'inputmode="decimal" maxlength="18"')
            +field('qty_dasar','Setara satuan dasar',row,'inputmode="decimal" maxlength="18"')
            +'<button class="secondary" type="button" data-remove>Hapus baris</button></fieldset>')


RATIO_SCRIPT = """<script>
(()=>{
  const form=document.currentScript.previousElementSibling;
  const area=form.querySelector('[data-ratios]'), template=area.querySelector('template'), add=area.querySelector('[data-add]');
  function update(){
    const rows=area.querySelectorAll('.ratio');
    rows.forEach((r,i)=>{r.querySelector('legend').textContent='Konversi '+(i+1)});
    add.disabled=rows.length>=20;
  }
  area.addEventListener('click',event=>{
    if(event.target===add && !add.disabled){
      template.before(template.content.cloneNode(true));
      template.previousElementSibling.querySelector('input').focus();update();form.dispatchEvent(new CustomEvent('lajur:product-units-changed'));
    }else if(event.target.matches('[data-remove]')){
      const fieldset=event.target.closest('.ratio');
      const target=fieldset.nextElementSibling?.querySelector('input') || add;
      fieldset.remove();update();target.focus();form.dispatchEvent(new CustomEvent('lajur:product-units-changed'));
    }
  });
  update();
})();
</script>"""


def editor(session,csrf,ident,revision,values,units=(),accounts=(),*,loading=False,error='',inventory_locked=False,extra_content='',action_path=None,submit_label='Simpan produk',manufacturing=False,inventory=None):
    action = action_path or ('/produk/'+str(ident))
    suffix = 'shell' if loading else 'form'
    unit_list = 'produk-units-'+suffix
    basic = (field('nama','Nama produk',values,'maxlength="160" required')
             +field('sku','SKU',values,'maxlength="60" required')
             +('<div><label>Jenis produk<input value="Barang" readonly></label><input type="hidden" name="jenis" value="barang"><p class="note">'+('Produk manufaktur tetap berjenis Barang.' if manufacturing else persediaan.TYPE_MESSAGE)+'</p></div>' if inventory_locked or manufacturing else select('jenis','Jenis produk',produk.JENIS.items(),values.get('jenis','barang')))
             +field('kategori','Kategori',values,'maxlength="100" required')
             +field('deskripsi','Deskripsi (opsional)',values,'maxlength="1000"')
             +field('dasar','Satuan dasar',values,'list="'+unit_list+'" maxlength="24" required'
                    +(' readonly' if revision else '')))
    active = values.get('aktif','1')
    basic += (select('aktif','Status produk',[('1','Aktif'),('0','Diarsipkan')],active) if manufacturing else f'<input type="hidden" name="aktif" value="{text(active)}">')
    sides = ''
    for flag, label, price, account, kind in (
            ('dijual','Dijual','jual','akun_jual','pendapatan'),('dibeli','Dibeli','beli','akun_beli','beban')):
        acc_list = account+'-'+suffix
        checked = ' checked' if values.get(flag,flag=='dijual') else ''
        sides += (f'<section><label class="check"><input type="checkbox" name="{flag}" value="1"{checked}>{label}</label>'
                  +field(price,'Harga '+price+' per satuan dasar (Rp)',values,'inputmode="decimal" maxlength="20"')
                  +field(account,('Akun beban pembelian (acuan, opsional)' if account=='akun_beli' else 'Akun '+kind+' (opsional)'),values,'list="'+acc_list+'" maxlength="100" autocomplete="off"')
                  +datalist(acc_list,((c,c+' · '+n) for c,n,k in accounts if k==kind))+('<p class="note">Acuan akun pembelian pada master. Pembelian barang persediaan menggunakan akun persediaan di atas; HPP memakai profil HPP. Mengisi acuan ini tidak membukukan transaksi.</p>' if account=='akun_beli' else '')+'</section>')
    ratios = values.get('konversi') or [{}]
    error_html = f'<div class="alert" role="alert" tabindex="-1" autofocus>{text(error)}</div>' if error else ''
    conversion = ('<section class="panel" data-ratios><h2>Konversi satuan</h2>'
                  '<p class="note">Berlaku hanya untuk SKU ini. Contoh untuk satuan dasar kg: 1 karung setara 25 kg. '
                  'Satuan alternatif harus sejenis dengan satuan dasar. '
                  '<a href="/produk/satuan" target="_blank" rel="noopener">Tambah satuan di tab baru</a>.</p>'
                  + ''.join(conversion_row(row,unit_list,i) for i,row in enumerate(ratios,1))
                  + '<template>'+conversion_row({},unit_list,1)+'</template>'
                  '<p><button class="secondary" type="button" data-add>Tambah baris konversi</button></p></section>')
    status_form = ''
    if revision and not manufacturing:
        archive = active == '1'
        status_form = (f'<section class="panel"><h2>Status produk</h2><p>{"Aktif" if archive else "Diarsipkan"}</p>'
                       f'<form method="post" action="/produk/{ident}/status">'+web._hidden(csrf)+web._company_hidden(session)
                       +f'<input type="hidden" name="revisi" value="{revision}"><input type="hidden" name="aktif" value="{int(not archive)}">'
                       +'<button class="secondary" type="submit"'+(' disabled' if loading else '')+'>'
                       +('Arsipkan produk' if archive else 'Aktifkan kembali')+'</button></form></section>')
    return (STYLES+'<div class="catalog">'+error_html
            +f'<form class="forms" method="post" action="{text(action)}">'+web._hidden(csrf)+web._company_hidden(session)
            +f'<input type="hidden" name="revisi" value="{revision}"><fieldset class="fields"'
            +(' disabled' if loading else '')+'><legend class="sr">Rincian produk</legend>'
            +'<section class="panel"><h2>Identitas produk</h2><div class="form-grid">'+basic+'</div>'
            +datalist(unit_list,((c,n+' · '+produk.DIMENSI[d]) for c,n,d in units))+'</section>'
            +produk_persediaan.panel(values,inventory,suffix=suffix)+conversion+'<section class="panel"><h2>Penjualan dan pembelian</h2><p class="note">Kosongkan harga jika belum ditetapkan. '
            'Isi 0 untuk harga acuan nol. Harga beli adalah harga acuan pembelian.'+(' Produk internal boleh tidak dijual maupun dibeli.' if manufacturing else '')+'</p><div class="form-grid">'+sides+'</div></section>'
            +extra_content+'<div class="actions"><button type="submit">'+text(submit_label)+'</button><a href="'+('/manufaktur' if manufacturing else '/produk')+'">Batal</a></div></fieldset></form>'
            +('' if loading else RATIO_SCRIPT+produk_persediaan.SCRIPT)+status_form+'</div>')


@router.get('/produk/baru')
def baru(request: Request):
    session = session_for(request)
    ident = uuid4()
    csrf = request.cookies.get('lajur_csrf','')
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            units,accounts = choices(conn)
            values={}
            inventory=produk_persediaan.load(conn,session,ident,0,values)
        return editor(session,csrf,ident,0,values,units,accounts,inventory=inventory)
    return web._stream_page('Tambah produk',session,request,load,editor(session,csrf,ident,0,{},loading=True))


def unit_form(session,csrf,values,error=''):
    return ('<section class="panel"><h2>Tambah satuan khusus</h2>'
            '<p class="note">Pilih kelompok yang sesuai. Tentukan ukuran kemasan per SKU pada formulir produk.</p>'
            + (f'<p class="alert" role="alert" tabindex="-1" autofocus>{text(error)}</p>' if error else '')
            +'<form method="post" action="/produk/satuan">'+web._hidden(csrf)+web._company_hidden(session)
            +'<div class="form-grid">'+field('kode','Kode satuan',values,'maxlength="24" pattern="[a-z0-9][a-z0-9_\\-]*" required')
            +field('nama','Nama satuan',values,'maxlength="80" required')
            +select('dimensi','Kelompok satuan',[('','Pilih kelompok'),*produk.DIMENSI.items()],values.get('dimensi',''),'required')
            +'</div><p><button>Simpan satuan</button></p></form></section>')


def unit_page(q,page,records=None):
    rows = ''
    for code,name,dimension,scale in (records or [])[:list_size()]:
        unit_type = 'Per produk' if scale is None else 'Baku'
        cells=[text(code),(text(name),{'class':'clip'}),text(produk.DIMENSI[dimension]),unit_type]
        rows+=mobile.row(cells,day=None,url='',row_key='satuan:'+str(code),number=code,party=name,amount='',status=unit_type,marker=produk.DIMENSI[dimension])
    if records == []:
        msg='Tidak ada satuan yang cocok.' if q or page!=1 else 'Belum ada satuan.'
        rows=f'<tr><td colspan="4" class="empty">{msg}</td></tr>'
    elif records is None:rows='<tr><td colspan="4" role="status">Memuat satuan…</td></tr>'
    return ('<div class="catalog"><section class="panel">'
            +master_table('Daftar satuan',('Kode','Nama satuan','Kelompok','Konversi'),rows)
            +navigate('/produk/satuan',page,bool(records and len(records)>list_size()),{'q':q})+'</section></div>')


@router.get('/produk/satuan')
def satuan(request: Request, q: str='', page: int=1):
    session = session_for(request)
    if len(q)>80 or not 1<=page<=100000:
        raise HTTPException(422,'Filter satuan tidak valid.')
    csrf = request.cookies.get('lajur_csrf','')
    fixed = (STYLES+'<div class="catalog">'
             +unit_form(session,csrf,{})+'<section class="panel"><form method="get" action="/produk/satuan">'
             +field('q','Cari nama atau kode satuan',{'q':q},'type="search" maxlength="80"')
             +'<p><button>Cari satuan</button></p></form></section></div>')
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            records = conn.execute("""SELECT kode,nama,dimensi,skala FROM lajur.satuan
                WHERE strpos(lower(kode),lower(%s))>0 OR strpos(lower(nama),lower(%s))>0
                ORDER BY kode LIMIT %s OFFSET %s""",(q,q,list_size()+1,list_offset(page))).fetchall()
        return unit_page(q,page,records)
    return web._stream_page('Satuan',session,request,load,unit_page(q,page),fixed=fixed)


@router.post('/produk/satuan')
def tambah_satuan(request: Request, data=Depends(browser_form)):
    session = authorize_form(request,data)
    values = {key:data.get(key,'').strip() for key in ('kode','nama','dimensi')}
    error = ''
    try:
        with web._principal(session) as conn:
            conn.execute('SELECT lajur.tambah_satuan(%s,%s,%s)',tuple(values.values()))
    except psycopg.errors.UniqueViolation:
        error='Kode satuan sudah digunakan. Pilih kode lain.'
    except (psycopg.errors.CheckViolation,psycopg.errors.InvalidParameterValue):
        error='Periksa kode, nama dan kelompok. Gunakan huruf kecil, angka, garis bawah atau tanda hubung pada kode.'
    if error:
        body = (STYLES+'<div class="catalog"><p><a href="/produk/satuan">Daftar satuan</a></p>'
                +unit_form(session,data.get('csrf',''),values,error)+'</div>')
        response = web._page('Periksa satuan',body,session)
        response.status_code=422
        return response
    return RedirectResponse('/produk/satuan',status_code=303)


def stored_product(conn,ident):
    row = conn.execute('SELECT revisi,'+','.join(PRODUCT_COLUMNS)+' FROM lajur.produk WHERE id=%s',(ident,)).fetchone()
    if not row:
        return None
    values = dict(zip(PRODUCT_COLUMNS,row[1:],strict=True))
    values.update(
        aktif='1' if values['aktif'] else '0', jual=number(values['jual']), beli=number(values['beli']),
        akun_jual=values['akun_jual'] or '', akun_beli=values['akun_beli'] or '')
    ratios = conn.execute('SELECT satuan,qty_satuan,qty_dasar FROM lajur.konversi_satuan WHERE produk_id=%s ORDER BY satuan',(ident,)).fetchall()
    values['konversi'] = [dict(satuan=code,qty_satuan=number(q1),qty_dasar=number(q2)) for code,q1,q2 in ratios]
    return row[0],values


@router.get('/produk/{ident}')
def detail(request: Request, ident: UUID):
    session = session_for(request)
    csrf = request.cookies.get('lajur_csrf','')
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            stored = stored_product(conn,ident)
            if stored is None:
                return '<section class="panel"><p>Produk tidak tersedia di perusahaan ini.</p></section>'
            if manufaktur_available() and conn.execute("SELECT to_regclass('lajur.produk_manufaktur') IS NOT NULL").fetchone()==(True,) and conn.execute('SELECT EXISTS(SELECT FROM lajur.produk_manufaktur WHERE produk_id=%s)',(ident,)).fetchone()==(True,):
                revision, values = stored
                return ('<section class="panel"><h2>'+text(values.get('nama') or 'Produk')+'</h2>'
                        +'<dl><div><dt>SKU</dt><dd>'+text(values.get('sku') or 'Belum diisi')+'</dd></div>'
                        +'<div><dt>Satuan dasar</dt><dd>'+text(values.get('dasar') or 'Belum tersedia')+'</dd></div></dl>'
                        +'<p>Produk ini mempunyai formula manufaktur. Identitas, satuan dan formula dikelola bersama pada halaman Manufaktur.</p>'
                        +'<a class="action" href="/manufaktur/'+str(ident)+'">Buka produk manufaktur</a></section>')
            revision,values = stored
            units,accounts = choices(conn)
            inventory_locked=persediaan.profile_exists(conn,ident)
            inventory=produk_persediaan.load(conn,session,ident,revision,values)
        return editor(session,csrf,ident,revision,values,units,accounts,inventory_locked=inventory_locked,inventory=inventory)
    return web._stream_page('Detail produk',session,request,load,editor(session,csrf,ident,1,{},loading=True))


def form_revision(data):
    try:
        revision = int(data.get('revisi',''))
        if not 0<=revision<2147483647:
            raise ValueError
    except ValueError:
        raise HTTPException(422,'Revisi produk tidak valid.') from None
    return revision


def store(conn,ident,revision,values):
    *params,ratios = produk.parameters(values)
    params = (ident,revision,*params,Jsonb(ratios))
    conn.execute('SELECT lajur.simpan_produk('+','.join(['%s']*len(params))+')',params)


@router.post('/produk/{ident}')
def simpan(request: Request, ident: UUID, data=Depends(browser_form)):
    session = authorize_form(request,data)
    revision = form_revision(data)
    try:
        values=produk.form_values(data)
    except produk.IsianTidakValid as exc:
        raise HTTPException(422,str(exc)) from None
    error = ''
    status = 422
    try:
        with web._principal(session) as conn:
            produk_persediaan.ordinary(conn,session,ident,revision,values,store)
    except produk_persediaan.Conflict as exc:
        error=str(exc);status=409
    except produk.IsianTidakValid as exc:
        error=str(exc)
    except psycopg.errors.NoDataFound:
        raise HTTPException(404,'Produk tidak tersedia.') from None
    except psycopg.errors.TooManyRows:
        error='Produk sudah diubah. Buka kembali detail terbaru sebelum menyimpan.'
        status=409
    except psycopg.errors.UniqueViolation:
        error='SKU sudah digunakan oleh produk lain dalam perusahaan ini.'
        status=409
    except (psycopg.errors.CheckViolation,psycopg.errors.InvalidParameterValue,psycopg.errors.ForeignKeyViolation) as exc:
        error=(exc.diag.message_primary if exc.diag.message_primary in (persediaan.TYPE_MESSAGE,persediaan.MAPPING_MESSAGE,'Pilih akun aset/debit dan HPP beban/debit yang aktif dan dapat diposting') else
               'Periksa satuan dasar, kelompok dan perbandingan konversi, serta pemetaan akun aktif yang dapat diposting.')
    if error:
        with web._principal(session,read_snapshot=True) as conn:
            units,accounts=choices(conn)
            inventory_locked=persediaan.profile_exists(conn,ident)
            inventory=produk_persediaan.load(conn,session,ident,revision,values,issue_context=False)
        body=editor(session,data.get('csrf',''),ident,revision,values,units,accounts,error=error,inventory_locked=inventory_locked,inventory=inventory)
        response=web._page('Periksa produk',body,session)
        response.status_code=status
        return response
    return RedirectResponse(f'/produk/{ident}',status_code=303)


@router.post('/produk/{ident}/status')
def ubah_status(request: Request, ident: UUID, data=Depends(browser_form)):
    session = authorize_form(request,data)
    revision = form_revision(data)
    new_status = data.get('aktif')
    if revision<1 or new_status not in ('0','1'):
        raise HTTPException(422,'Status produk tidak valid.')
    try:
        with web._principal(session) as conn:
            stored = stored_product(conn,ident)
            if stored is None:
                raise HTTPException(404,'Produk tidak tersedia.')
            current_revision,values = stored
            if current_revision==revision and values['aktif']!=new_status:
                values['aktif']=new_status
                store(conn,ident,revision,values)
            elif not (current_revision==revision+1 and values['aktif']==new_status):
                raise HTTPException(409,'Produk sudah diubah. Buka kembali detail terbaru.')
    except psycopg.errors.TooManyRows:
        raise HTTPException(409,'Produk sudah diubah. Buka kembali detail terbaru.') from None
    except (produk.IsianTidakValid,psycopg.errors.CheckViolation,psycopg.errors.InvalidParameterValue):
        raise HTTPException(422,'Periksa satuan dan pemetaan akun sebelum mengubah status produk.') from None
    return RedirectResponse(f'/produk/{ident}',status_code=303)
