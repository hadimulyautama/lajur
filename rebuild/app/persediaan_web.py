"""Warehouse and inventory profiles: explicit master saves, no ledger events."""
from .navigasi_halaman import halaman
from .list_paging import size as list_size,offset as list_offset,page as paging_number,history_sql,history_controls,window as list_window
from .list_paging import sql as list_sql,controls as list_controls
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse,HTMLResponse
from . import persediaan as domain,persediaan_gate as gate,web
from .produk_web import browser_form,text,field,select,table,navigate,datalist,STATUS,PAGE_SIZE
from .tampilan_tanggal import waktu_tampil
from . import daftar_transaksi_mobile as mobile
from .produk_web import master_table

router=APIRouter()
STYLES='''<style>
.inventory{min-width:0}.inventory a{display:inline-flex;align-items:center;min-height:44px;min-width:44px}.inventory .actions{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:16px 0}
.inventory .actions a,.inventory td a{display:inline-flex;align-items:center;min-height:44px;min-width:44px;padding:8px 8px}
.inventory .stock-shortcut{background:transparent;color:#245f47;text-decoration:underline;text-underline-offset:4px;padding:8px;font-weight:600}.inventory .actions a.action{padding:10px 16px}.inventory .audit-date{white-space:nowrap}
.inventory .note{color:#455d50;font-size:14px}.inventory .notice{padding:14px 18px;border-left:4px solid #64826e;background:#edf3ee;margin:16px 0}
.inventory .form-panel{max-width:760px}.inventory .form-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
.inventory .form-grid>*{min-width:0}.inventory input,.inventory select{font-size:16px}
.inventory .clip,.inventory td,.inventory .owner{overflow-wrap:anywhere}.inventory small{display:block;color:#526457}
.inventory .flag{display:inline-block;white-space:nowrap;border-radius:6px;padding:3px 8px;background:#e4efe6;color:#264b34}
.inventory .archived{background:#f0eeeb;color:#574c40}.inventory .warning{background:#fff0d9;color:#62400d}
.inventory .error{padding:16px;border-left:4px solid #a32e23;background:#fff0ed;color:#792317}
.inventory .actions a:focus-visible,.inventory td a:focus-visible,.inventory .error:focus-visible{outline:3px solid #28754e;outline-offset:3px}
.inventory .master-list table{min-width:560px}.inventory .master-list th:first-child{min-width:180px}.inventory .master-list th:nth-child(2){min-width:230px}.inventory .master-list th:last-child{min-width:110px}
.inventory caption{text-align:left;font-weight:750;font-size:17px;padding-bottom:12px}.inventory details summary{cursor:pointer;min-height:44px;padding:10px 0}
@media(max-width:580px){.inventory .form-grid{grid-template-columns:minmax(0,1fr)}.inventory .form-panel{padding:18px}.inventory .actions button{width:100%}}
</style>'''


ACCOUNT_SCRIPT="""<script>(()=>{
 const form=document.currentScript.previousElementSibling;
 for(const key of ['akun_persediaan','akun_hpp']){
  const input=form.elements.namedItem(key),note=form.querySelector('[data-account-name="'+key+'"]');
  if(!input||!note)continue;
  const update=()=>{
   const code=input.value.trim(),list=document.getElementById(input.getAttribute('list'));
   const match=list&&[...list.options].find(option=>option.value===code);
   note.textContent=match?code+' · '+match.label:code?'Nama untuk kode '+code+' belum dimuat. Periksa Daftar Akun.':'Pilih kode akun; nama akan ditampilkan jika tersedia.';
  };
  input.addEventListener('input',update);update();
 }
})();</script>"""


def session_for(request):
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    return web._session(request)


def header(tab,owner=None):
    if tab == 'kartu-stok':
        return STYLES  # Shared report header/breadcrumb owns this destination.
    primary=(('stok','/persediaan/stok','Stok'),('transfer','/persediaan/transfer','Transfer Gudang'))
    setup=(('gudang','/persediaan/gudang','Gudang'),('barang','/persediaan/barang','Profil persediaan'),('saldo-awal','/persediaan/saldo-awal','Saldo Awal'))
    tabs=halaman('Persediaan',primary,tab)
    settings='<details'+(' open'if tab in('gudang','barang','saldo-awal')else'')+'><summary>Pengaturan Persediaan</summary>'+halaman('Pengaturan Persediaan',setup,tab)+'</details>'
    owner_text=text(owner)if owner else'sesuai perusahaan aktif yang tercantum di atas'
    return (STYLES+'<div class="inventory"><p class="owner">Pemilik persediaan: <strong>'+owner_text+'</strong></p>'
        +tabs+settings+'<p><a href="/pembelian/tagihan/baru">Catat pembelian barang</a></p><p class="notice">Persediaan hanya untuk barang milik perusahaan aktif. Lokasi fisik tidak menentukan kepemilikan; barang pelanggan jasa giling tidak termasuk.</p></div>')

def badge(active):return '<span class="flag'+('' if active else ' archived')+'">'+('Aktif' if active else 'Diarsipkan')+'</span>'


def filters(tab,q,status):
    label='gudang' if tab=='gudang' else 'barang persediaan'
    return ('<div class="inventory"><div class="actions"><a class="action" href="/persediaan/'+tab+'/baru">Tambah '+label+'</a></div>'
        '<section class="panel"><form method="get" action="/persediaan/'+tab+'"><div class="form-grid">'
        +field('q','Cari nama, '+('kode atau lokasi' if tab=='gudang' else 'SKU'),{'q':q},'type="search" maxlength="160"')
        +select('status','Status '+('gudang' if tab=='gudang' else 'profil'),STATUS,status)
        +'</div><p><button>Terapkan filter</button></p></form></section></div>')


def listing(tab,q,status,page,records=None):
    rows=''
    for row in (records or [])[:list_size()]:
        if tab=='gudang':
            ident,code,name,site,active=row
            cells=[f'<a href="/persediaan/gudang/{ident}">{text(name)}</a><small>{text(code)}</small>',text(site),badge(active)]
            rows+=mobile.row(cells,day=None,url='/persediaan/gudang/'+str(ident),number=code,party=name,amount='',status='Aktif' if active else 'Diarsipkan',status_kind='success' if active else 'neutral',balance='Lokasi: '+str(site))
        else:
            ident,sku,name,unit,asset,asset_name,hpp,hpp_name,active,product_active,valid=row
            alert='' if valid else '<small class="flag warning">Pemetaan akun perlu diperiksa</small>'
            identity=f'<a href="/persediaan/barang/{ident}">{text(name)}</a><small>{text(sku)} · {text(unit)}</small>'+('' if product_active else '<small>Produk katalog diarsipkan</small>')
            mapping=f'Aset: {text(asset)} · {text(asset_name)}<small>HPP: {text(hpp)} · {text(hpp_name)}</small>{alert}'
            # A native GET retains the explicit product even when header history restores a prior stock-card link.
            stock_link=f'<form method="get" action="/persediaan/stok"><input type="hidden" name="barang" value="{ident}"><button class="stock-shortcut" type="submit" aria-label="Lihat Stok: {text(name)}">Lihat Stok</button></form>'
            cells=[identity,mapping,badge(active),(stock_link,{'data-mobile-actions':'1'})]
            note='Aset '+str(asset)+' · HPP '+str(hpp)+(' · Pemetaan akun perlu diperiksa' if not valid else '')+(' · Produk katalog diarsipkan' if not product_active else '')
            rows+=mobile.row(cells,day=None,url='/persediaan/barang/'+str(ident),number=sku,party=name,amount='',status='Aktif' if active else 'Diarsipkan',status_kind='warning' if not valid else 'success' if active else 'neutral',marker=unit,balance=note)
    if records==[]:
        msg=('Tidak ada hasil yang cocok. Ubah pencarian atau tampilkan semua status.' if q or status!='aktif' or page!=1 else
             'Belum ada gudang. Tambahkan gudang untuk menyiapkan persediaan perusahaan ini.' if tab=='gudang' else
             'Belum ada barang persediaan. Pilih barang milik perusahaan dari Produk dan Satuan.')
        rows=f'<tr><td colspan="{3 if tab=="gudang" else 4}">{msg}</td></tr>'
    elif records is None:rows=f'<tr><td colspan="{3 if tab=="gudang" else 4}" role="status">Memuat daftar persediaan…</td></tr>'
    columns=('Gudang / kode','Lokasi fisik','Status') if tab=='gudang' else ('Barang / SKU / satuan dasar','Pemetaan akun','Status profil','Stok')
    return '<div class="inventory"><section class="panel master-list">'+master_table('Daftar '+('gudang' if tab=='gudang' else 'barang persediaan'),columns,rows)+navigate('/persediaan/'+tab,page,bool(records and len(records)>list_size()),dict(q=q,status=status))+'</section></div>'


@router.get('/persediaan')
def index(request:Request):
    session_for(request)
    return RedirectResponse('/persediaan/stok',status_code=303)


def list_page(tab,request,q,status,page):
    session=session_for(request)
    if len(q)>160 or status not in dict(STATUS) or not 1<=page<=100000:raise HTTPException(422,'Filter persediaan tidak valid.')
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            if tab=='gudang':
                records=conn.execute('''SELECT id,kode,nama,lokasi_fisik,aktif FROM lajur.gudang
                 WHERE (%s='semua' OR aktif=%s) AND (strpos(lower(nama),lower(%s))>0 OR strpos(lower(kode),lower(%s))>0 OR strpos(lower(lokasi_fisik),lower(%s))>0)
                 ORDER BY lower(nama),id LIMIT %s OFFSET %s''',(status,status=='aktif',q,q,q,list_size()+1,list_offset(page))).fetchall()
            else:
                records=conn.execute('''SELECT s.produk_id,p.sku,p.nama,p.dasar,s.akun_persediaan,a.nama,s.akun_hpp,h.nama,s.aktif,p.aktif,'''+domain.MAPPING_VALID+''' FROM lajur.profil_persediaan s
                 JOIN lajur.produk p ON(p.perusahaan_id,p.id)=(s.perusahaan_id,s.produk_id)
                 JOIN lajur.rekening a ON(a.perusahaan_id,a.kode)=(s.perusahaan_id,s.akun_persediaan)
                 JOIN lajur.rekening h ON(h.perusahaan_id,h.kode)=(s.perusahaan_id,s.akun_hpp)
                 WHERE (%s='semua' OR s.aktif=%s) AND(strpos(lower(p.nama),lower(%s))>0 OR strpos(lower(p.sku),lower(%s))>0)
                 ORDER BY lower(p.nama),s.produk_id LIMIT %s OFFSET %s''',(status,status=='aktif',q,q,list_size()+1,list_offset(page))).fetchall()
        return listing(tab,q,status,page,records)
    return web._stream_page('Persediaan',session,request,load,listing(tab,q,status,page),fixed=header(tab)+filters(tab,q,status))


@router.get('/persediaan/gudang')
def warehouses(request:Request,q:str='',status:str='aktif',page:int=1):return list_page('gudang',request,q,status,page)


@router.get('/persediaan/barang')
def profiles(request:Request,q:str='',status:str='aktif',page:int=1):return list_page('barang',request,q,status,page)


def editor(tab,session,csrf,ident,revision,values,goods=(),accounts=(),*,loading=False,error='',audit=(),q='',page=1,uncertain=False):
    is_warehouse=tab=='gudang'
    url='/persediaan/'+tab+'/'+str(ident) if ident else '/persediaan/barang/baru'
    status=select('aktif','Status '+('gudang' if is_warehouse else 'profil'),(('1','Aktif'),('0','Diarsipkan')),values.get('aktif','1')) if revision else '<input type="hidden" name="aktif" value="1">'
    if not is_warehouse and not revision and values.get('produk_id') and not any(str(row[0])==values['produk_id'] for row in goods):
        goods=[(values['produk_id'],'Pilihan sebelumnya',values.get('sku_display','Periksa barang pada detail'),'—'),*goods]
    if is_warehouse:
        fields=(field('kode','Kode gudang',values,'maxlength="32" required')+field('nama','Nama gudang',values,'maxlength="120" required')
            +field('lokasi_fisik','Lokasi fisik (nama pabrik atau alamat)',values,'maxlength="240" required')
            +field('catatan','Catatan (opsional)',values,'maxlength="500"')+status)
        help_text='Lokasi fisik tidak menentukan perusahaan pemilik barang.'
    else:
        suffix='shell' if loading else 'form'
        if revision:
            fields='<input type="hidden" name="produk_id" value="'+text(ident)+'">'
            fields+=field('sku_display','SKU barang',values,'readonly')
            fields+='<p>'+text(values.get('nama'))+'<small>Satuan dasar: '+text(values.get('dasar') or 'Belum dimuat')+' · Status produk: '+('Aktif' if values.get('produk_aktif') is True else 'Diarsipkan' if values.get('produk_aktif') is False else 'Belum dimuat')+'</small></p>'
        else:
            fields=select('produk_id','Barang milik perusahaan',[('','Pilih barang'),*((str(pid),sku+' · '+name+' · '+unit) for pid,sku,name,unit in goods[:100])],values.get('produk_id',''),'required')
            if not goods and not loading:fields+='<p>Belum ada barang aktif yang dapat dipilih. Tambahkan barang melalui Produk dan Satuan, atau ubah pencarian.</p>'
        for key,label,category in (('akun_persediaan','Akun persediaan (aset)','aset'),('akun_hpp','Akun HPP (beban)','beban')):
            listid=key+'-'+suffix
            fields+='<div>'+field(key,label,values,'maxlength="40" required list="'+listid+'"'+(' readonly' if values.get('mapping_locked') else ''))
            fields+=datalist(listid,[(code,name+(' · Diarsipkan' if not active else '')) for code,name,kind,active in accounts if kind==category or code==values.get(key)])
            selected=next((name+(' · Diarsipkan' if not active else '') for code,name,_,active in accounts if code==values.get(key)),None)
            fields+='<p class="note" data-account-name="'+key+'">'+('Terakhir dimuat: '+text(values[key])+' · '+text(selected)+'. Nama kode baru perlu diperiksa.' if selected else 'Pilih kode akun; nama akan ditampilkan jika tersedia.')+'</p>'
            fields+='</div>'
        if values.get('mapping_locked'):fields+='<p class="notice">'+domain.MAPPING_MESSAGE+'. Status profil tetap dapat diubah. Isian yang gagal belum disimpan; buka versi terbaru untuk melihat pemetaan tersimpan.</p>'
        fields+=status
        help_text='Hanya barang milik perusahaan. Barang pelanggan untuk jasa giling tidak termasuk. Menyimpan profil belum menambah stok atau saldo persediaan.'
    error_html=('<div class="error" role="alert" tabindex="-1" id="inventory-error">'+text(error)+'</div>'
        '<script>document.getElementById("inventory-error").focus()</script>') if error else ''
    audit_html=''
    if audit or paging_number('audit_page')>1:
        labels=(('kode','Kode'),('nama','Nama'),('lokasi_fisik','Lokasi fisik'),('catatan','Catatan')) if is_warehouse else (('akun_persediaan','Akun persediaan'),('akun_hpp','Akun HPP'))
        rows=''
        for rev,at,snap in audit[:list_size()]:
            summary='<dl>'+''.join('<dt>'+label+'</dt><dd>'+text(snap.get(key,''))+'</dd>' for key,label in labels)
            summary+='<dt>Status</dt><dd>'+('Aktif' if snap.get('aktif') else 'Diarsipkan')+'</dd></dl>'
            date_label,_,clock_label=waktu_tampil(at).partition(' ')
            cells=[str(rev),'<span class="audit-date">'+text(date_label)+'</span><small>'+text(clock_label)+'</small>',summary]
            rows+=mobile.record_row(cells,labels=('Revisi','Waktu','Nilai tersimpan'),row_key='konfigurasi:'+tab+':'+str(ident)+':revisi:'+str(rev))
        audit_html=mobile.STYLE+'<details><summary>Riwayat perubahan konfigurasi</summary>'+table('Riwayat konfigurasi',('Revisi','Waktu','Nilai tersimpan'),rows).replace('<table>','<table data-record-list data-list-primary>',1)+history_controls(audit,'audit_page','Revisi konfigurasi per halaman')+mobile.SCRIPT+'</details>'
    if values.get('mapping_valid') is False:error_html+='<p class="notice">Pemetaan akun perlu diperiksa sebelum transaksi persediaan dapat diaktifkan.</p>'
    picker=''
    if not is_warehouse and not revision:
        picker=('<section class="panel form-panel"><form method="get" action="/persediaan/barang/baru">'
            +field('q','Cari barang berdasarkan nama atau SKU',{'q':q},'type="search" maxlength="160"')
            +'<p><button>Cari barang</button></p></form><p class="note">Cari barang sebelum mengisi pemetaan akun. Pencarian tidak menyimpan formulir.</p>'
            +navigate('/persediaan/barang/baru',page,len(goods)>100,{'q':q})+'</section>')
    return ('<div class="inventory">'+picker+'<section class="panel form-panel">'+error_html+'<p class="note">'+help_text+'</p>'
        +('' if is_warehouse else '<p>Cari SKU atau kelola barang melalui menu Produk dan Satuan.</p><p class="note">Saran akun menampilkan sebagian kode. Kode akun sah di luar saran tetap dapat diketik; cari kode melalui Daftar Akun.</p>')
        +'<form method="post" action="'+url+'">'+web._hidden(csrf)+web._company_hidden(session)
        +f'<input type="hidden" name="revisi" value="{revision}"><fieldset'+(' disabled' if loading else '')+' style="border:0;padding:0;min-width:0"><div class="form-grid">'+fields+'</div>'
        +'</fieldset><div class="actions"><button'+(' disabled' if loading or uncertain else '')+'>'+('Simpan gudang' if is_warehouse else 'Simpan profil')+'</button><a href="/persediaan/'+tab+'">Batal</a></div></form>'+('' if is_warehouse else ACCOUNT_SCRIPT)+audit_html+'</section></div>')


def stored(conn,tab,ident):
    if tab=='gudang':
        row=conn.execute('SELECT revisi,kode,nama,lokasi_fisik,catatan,aktif FROM lajur.gudang WHERE id=%s',(ident,)).fetchone()
        if not row:return None
        values=dict(zip(domain.WAREHOUSE_FIELDS,row[1:],strict=True))
    else:
        row=conn.execute('''SELECT s.revisi,p.sku,s.akun_persediaan,s.akun_hpp,s.aktif,p.nama,p.dasar,p.aktif,'''+domain.MAPPING_VALID+''' FROM lajur.profil_persediaan s
            JOIN lajur.produk p ON(p.perusahaan_id,p.id)=(s.perusahaan_id,s.produk_id) WHERE s.produk_id=%s''',(ident,)).fetchone()
        if not row:return None
        values=dict(zip(('sku_display','akun_persediaan','akun_hpp','aktif','nama','dasar','produk_aktif','mapping_valid'),row[1:],strict=True))
        values['produk_id']=str(ident)
        values['mapping_locked']=domain.profile_has_history(conn,ident)
    values['aktif']='1' if values['aktif'] else '0'
    return row[0],values


def form_page(tab,request,ident=None,new=False,q='',page=1):
    session=session_for(request);csrf=request.cookies.get('lajur_csrf','')
    if len(q)>160 or not 1<=page<=100000:raise HTTPException(422,'Pencarian barang tidak valid.')
    if tab=='gudang' and new:ident=uuid4()
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            if new:revision,values=0,{'aktif':'1'}
            else:
                result=stored(conn,tab,ident)
                if not result:return '<section class="panel"><p>Data tidak tersedia di perusahaan ini.</p><a href="/persediaan/'+tab+'">Kembali ke daftar</a></section>'
                revision,values=result
            goods,accounts=domain.choices(conn,values,q,page) if tab=='barang' else ((),())
            audit=() if new else conn.execute(history_sql('SELECT revisi,waktu,snapshot FROM lajur.'+('audit_gudang WHERE id=%s' if tab=='gudang' else 'audit_profil_persediaan WHERE produk_id=%s')+' ORDER BY revisi DESC LIMIT 20','audit_page'),(ident,list_offset(paging_number('audit_page')))).fetchall()
        return editor(tab,session,csrf,ident,revision,values,goods,accounts,audit=audit,q=q,page=page)
    return web._stream_page(('Tambah ' if new else 'Detail ')+('gudang' if tab=='gudang' else 'barang persediaan'),session,request,load,
        editor(tab,session,csrf,ident,0 if new else 1,{},loading=True,q=q,page=page),fixed=header(tab))


@router.get('/persediaan/gudang/baru')
def new_warehouse(request:Request):return form_page('gudang',request,new=True)


@router.get('/persediaan/barang/baru')
def new_profile(request:Request,q:str='',page:int=1):return form_page('barang',request,new=True,q=q,page=page)


@router.get('/persediaan/gudang/{ident}')
def warehouse_detail(request:Request,ident:UUID):return form_page('gudang',request,ident)


@router.get('/persediaan/barang/{ident}')
def profile_detail(request:Request,ident:UUID):return form_page('barang',request,ident)


def save(tab,request,data,ident=None):
    session=session_for(request)
    fields=domain.WAREHOUSE_FIELDS if tab=='gudang' else domain.PROFILE_FIELDS
    try:values=domain.form_values(data,fields)
    except domain.IsianTidakValid as exc:raise HTTPException(422,str(exc)) from None
    web._csrf(request,session,values['csrf'])
    try:company=UUID(values['company'])
    except ValueError:raise HTTPException(422,'Identitas perusahaan tidak valid.') from None
    web._check_company(session,company)
    revision=int(values['revisi']);error='';status=422
    if tab=='barang' and ident is None and revision!=0:raise HTTPException(422,'Revisi profil baru tidak valid.')
    uncertain=False
    try:
        params=domain.warehouse_parameters(values) if tab=='gudang' else domain.profile_parameters(values)
        with web._principal(session) as conn:
            if tab=='barang':
                target=UUID(values['produk_id'])
                if ident is not None and target!=ident:
                    raise domain.IsianTidakValid('Identitas barang tidak dapat diganti. Buat profil terpisah untuk barang lain.')
                conn.execute('SELECT lajur.simpan_profil_persediaan(%s,%s,%s,%s,%s)',(target,revision,*params))
            else:
                target=ident
                conn.execute('SELECT lajur.simpan_gudang(%s,%s,%s,%s,%s,%s,%s)',(target,revision,*params))
    except domain.IsianTidakValid as exc:error=str(exc)
    except psycopg.errors.NoDataFound:raise HTTPException(404,'Data tidak tersedia di perusahaan ini.') from None
    except psycopg.errors.TooManyRows:
        error='Data sudah diubah. Isian Anda belum disimpan. Bandingkan dengan versi terbaru sebelum menyimpan.';status=409
    except psycopg.errors.UniqueViolation:
        error='Kode gudang sudah digunakan dalam perusahaan ini. Pilih kode lain.';status=409
    except (psycopg.errors.CheckViolation,psycopg.errors.InvalidParameterValue,psycopg.errors.ForeignKeyViolation) as exc:
        if exc.diag.message_primary==domain.MAPPING_MESSAGE:
            error=domain.MAPPING_MESSAGE+'. Isian belum disimpan. Buka versi terbaru.';status=409
        else:error=('Periksa kode, nama dan lokasi fisik gudang.' if tab=='gudang' else 'Pilih Barang aktif dan akun aset/debit serta HPP beban/debit yang aktif, dapat diposting, dan milik perusahaan ini.')
    except (psycopg.errors.ActiveSqlTransaction,psycopg.errors.ReadOnlySqlTransaction):
        error='Penyimpanan sementara belum tersedia. Isian tetap di bawah; periksa detail, lalu buka kembali formulir setelah pemeliharaan selesai.'
        status=503;uncertain=True
    except (psycopg.OperationalError,psycopg.InterfaceError):
        error='Hasil penyimpanan belum dapat dipastikan karena koneksi terputus. Isian tetap di bawah. Periksa detail atau daftar terlebih dahulu; jangan membuat data baru untuk mencoba lagi.'
        status=503;uncertain=True
    if error:
        goods,accounts=(),()
        try:
            if uncertain:raise psycopg.OperationalError('unavailable')
            with web._principal(session,read_snapshot=True) as conn:
                goods,accounts=domain.choices(conn,values) if tab=='barang' else ((),())
                # Product descriptors are display-only; submitted values/revision stay intact.
                current=stored(conn,tab,ident) if ident and revision else None
                if current and tab=='barang':
                    values.update({k:current[1][k] for k in ('sku_display','nama','dasar','produk_aktif','mapping_valid','mapping_locked')})
        except (psycopg.OperationalError,psycopg.InterfaceError):
            pass
        body=header(tab)+editor(tab,session,values['csrf'],ident,revision,values,goods,accounts,error=error,uncertain=uncertain)
        if uncertain:
            check_id=ident if tab=='gudang' else values['produk_id']
            body+='<div class="inventory"><a href="/persediaan/'+tab+'/'+text(check_id)+'">Periksa hasil pada detail</a></div>'
        compare_id=ident or (values.get('produk_id') if tab=='barang' else None)
        if status==409 and compare_id:body+='<div class="inventory"><a href="/persediaan/'+tab+'/'+text(compare_id)+'" target="_blank" rel="noopener">Bandingkan dengan versi terbaru (tab baru)</a></div>'
        try: response=web._page('Periksa persediaan',body,session)
        except (psycopg.OperationalError,psycopg.InterfaceError):
            # Submitted input only, no server records or fabricated company name.
            response=HTMLResponse('<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Periksa persediaan · Lajur</title></head><body><main><h1>Periksa persediaan</h1>'+body+'</main></body></html>')
        response.status_code=status
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='same-origin'
        return response
    return RedirectResponse('/persediaan/'+tab+'/'+str(target),status_code=303)


@router.post('/persediaan/gudang/{ident}')
def save_warehouse(request:Request,ident:UUID,data=Depends(browser_form)):return save('gudang',request,data,ident)


@router.post('/persediaan/barang/baru')
def create_profile(request:Request,data=Depends(browser_form)):return save('barang',request,data)


@router.post('/persediaan/barang/{ident}')
def save_profile(request:Request,ident:UUID,data=Depends(browser_form)):return save('barang',request,data,ident)
