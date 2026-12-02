"""Ubah/Hapus conversion: normal authorization and shared form transport only."""
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import konversi_koreksi as domain,konversi_koreksi_tampilan as view,konversi_koreksi_gate as gate
from . import konversi_produk as conversion,konversi_tampilan as forms,konversi_web as original,web
from .persediaan_forms import checked_json,response_page
from .produk_web import text
router=APIRouter();BASE=domain.BASE

def available(conn):
    if not gate.installed(conn):raise HTTPException(503,'Ubah/Hapus Konversi sedang disiapkan; tidak ada perubahan disimpan.')
    if not gate.ready(conn):raise HTTPException(503,'Data Ubah/Hapus Konversi belum siap; tidak ada perubahan disimpan.')

def recipe(row,options):
    units=options.get('satuan_utama',[]) or next((r.get('units',[]) for r in options.get('barang',{}).get('items',[]) if r['value']==str(row['produk'])),[])
    return dict(snapshot=row['snapshot']['formula']['snapshot'],metode=row['snapshot']['metode'],planned=[],output_units=units or [dict(code=row['payload']['satuan'],label=row['payload']['satuan'])])

def options_for(conn,values):
    opts=conversion.options(conn,values)
    # Main SKU is a separate bounded lookup: 20 materials + 20 sides may
    # already occupy all forty selected slots in the row lookup.
    main=conversion.choices(conn,'barang',selected=values['produk'])
    opts['satuan_utama']=next((r.get('units',[]) for r in main['items'] if r['value']==values['produk']),[])
    return opts

def render(ident,values,row,options,*,snapshot=None,error='',loading=False,uncertain=False):
    writable=gate.writable()
    if values['jenis']=='hapus':return view.deletion(ident,values,row,snapshot=snapshot,error=error,loading=loading,writable=writable,uncertain=uncertain)
    details=dict(nomor=row['nomor'],comparison=view.comparison(snapshot))
    picker_options={k:v for k,v in options.items() if k!='satuan_utama'}
    return view.STYLE+view.CLIENT+forms.editor(ident,values,picker_options,recipe(row,options),snap=snapshot.get('pengganti') if snapshot else None,error=error,loading=loading,writable=writable,uncertain=uncertain,preserve_inputs=bool(error),correction=details)

def open_form(request,source,kind):
    active=original.session_for(request);ident,key=uuid4(),uuid4()
    scaffold='<section class="panel"><h2>'+('Ubah' if kind=='ubah' else 'Hapus')+' Konversi</h2><p>Memuat transaksi, status dan dampak…</p><fieldset disabled><button>'+('Simpan Perubahan' if kind=='ubah' else 'Hapus Konversi')+'</button></fieldset></section>'
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            available(conn);row=conversion.source(conn,source)
            if not row:raise HTTPException(404,'Konversi tidak tersedia di perusahaan ini.')
            state=domain.state(conn,row)
            reason=state['reason'] or(state['edit_reason'] if kind=='ubah' else '')
            if state['op']:reason='Konversi ini sudah diubah atau dihapus. Buka versi pengganti dari detail.'
            if reason:return view.actions(row,state,writable=gate.writable())+'<p><a href="'+BASE+'/'+str(source)+'">Kembali ke detail</a></p>'
            values=domain.values_from(row,key,active[1],request.cookies.get('lajur_csrf',''),kind)
            opts=options_for(conn,values) if kind=='ubah' else {}
            # Hapus gets an immediate read-only summary. Ubah no-change is not a write.
            snapshot=None
            if kind=='hapus':snapshot,fp=domain.preview(conn,ident,values);values['fingerprint']=fp
        return render(ident,values,row,opts,snapshot=snapshot)
    return web._stream_page(('Ubah' if kind=='ubah' else 'Hapus')+' Konversi Produk',active,request,load,scaffold,fixed=forms.header())

@router.get(BASE+'/{source}/ubah')
def edit(request:Request,source:UUID):return open_form(request,source,'ubah')
@router.get(BASE+'/{source}/hapus')
def delete(request:Request,source:UUID):return open_form(request,source,'hapus')

@router.get(BASE+'/aksi/status/{key}')
def status(request:Request,key:UUID):
    active=original.session_for(request)
    with web._principal(active,read_snapshot=True) as conn:
        available(conn);row=domain.receipt(conn,key,active[0])
    if row:return RedirectResponse(BASE+'/'+str(row[1] or row[0]),status_code=303)
    return response_page('Hasil Ubah/Hapus Konversi',forms.header()+'<section class="panel"><h2>Hasil belum tercatat</h2><p>Pertahankan isian dan identitas permintaan yang sama sebelum mencoba lagi.</p><a href="'+BASE+'">Buka riwayat Konversi</a></section>',active,request=request)

@router.post(BASE+'/aksi/{ident}/simpan/pratinjau')
def preview(request:Request,ident:UUID,data=Depends(original.browser_form)):
    try:values=domain.form_values(data)
    except domain.Invalid as exc:raise HTTPException(422,str(exc)) from None
    active=original.authorize(request,values)
    try:
        with web._principal(active,read_snapshot=True) as conn:
            available(conn)
            if not gate.writable():raise HTTPException(503,'Ubah/Hapus sedang dijeda. Isian tetap.')
            snapshot,fp=domain.preview(conn,ident,values)
        return checked_json(request,active,dict(snapshot=snapshot['pengganti'] or {},correction=view.comparison_data(snapshot),fingerprint=fp))
    except (domain.Invalid,psycopg.Error) as exc:
        code,message=original.problem(exc);return checked_json(request,active,dict(error=message),code)

@router.post(BASE+'/aksi/{ident}/simpan')
def save(request:Request,ident:UUID,data=Depends(original.browser_form)):
    try:values=domain.form_values(data)
    except domain.Invalid as exc:raise HTTPException(422,str(exc)) from None
    active=original.authorize(request,values);snapshot=None;error='';code=200;uncertain=False;attempted=False;row=None;opts={}
    try:
        if values['aksi']=='hitung':
            with web._principal(active,read_snapshot=True) as conn:
                available(conn);snapshot,fp=domain.preview(conn,ident,values);values['fingerprint']=fp
        elif values['aksi']=='simpan':
            with web._principal(active) as conn:
                available(conn);known=domain.receipt(conn,conversion.stock.uuid(values['permintaan'],'identitas permintaan'),active[0])
                if not known and not gate.writable():raise HTTPException(503,'Ubah/Hapus Konversi sedang dijeda. Isian tetap.')
                attempted=True;saved=domain.store(conn,ident,values)
            return RedirectResponse(BASE+'/'+str(saved),status_code=303)
        else:raise domain.Invalid('Tindakan tidak valid.')
    except HTTPException as exc:
        if exc.status_code!=503:raise
        code,error=503,str(exc.detail);uncertain=attempted
    except (domain.Invalid,psycopg.Error) as exc:
        code,error=original.problem(exc);uncertain=code==503 and attempted and not isinstance(exc,(psycopg.errors.ActiveSqlTransaction,psycopg.errors.ReadOnlySqlTransaction))
    if error and not uncertain:values['fingerprint']=''
    try:
        with web._principal(active,read_snapshot=True) as conn:
            available(conn);_,row=domain.source_for(conn,values)
            if values['jenis']=='ubah' and not uncertain:opts=options_for(conn,values)
    except (domain.Invalid,psycopg.Error,HTTPException):pass
    if not row:
        # Preserve the exact transport after uncertain outcome without inventing a source.
        row=dict(id=values['sumber'],produk=values['produk'],nomor='yang dipilih',payload=dict(satuan=values['satuan_hasil']),snapshot=dict(formula=dict(snapshot={}),metode=''))
    return response_page('Ubah/Hapus Konversi',forms.header()+render(ident,values,row,opts,snapshot=snapshot,error=error,uncertain=uncertain),active,code if error else 200,request=request)
