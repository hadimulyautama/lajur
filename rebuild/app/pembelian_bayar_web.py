"""Purchase payment UI: one explicit save, shared recovery, no implicit posting."""
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Request,Depends,HTTPException
from fastapi.responses import RedirectResponse
from . import web,pembelian_bayar as domain,pembelian_bayar_gate as gate,pembelian_barang as purchase
from . import pembelian_web as base
from .produk_web import browser_form,text,field
from .persediaan_forms import picker,json_data,checked_json,response_page,cancel_control
from .persediaan_form_client import script
from .tampilan_rupiah import rupiah,isian,JS as RUPIAH_JS
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
router=APIRouter();BASE='/pembelian/pembayaran'
from .pembelian_bayar_tampilan import STYLE,summary_html
SCRIPT=script(RUPIAH_JS+r"""
 function render(data){
  const s=data.snapshot,deleting=form.dataset.mode==='hapus';
  impact.replaceChildren(node('h2',deleting?'Dampak hapus pembayaran':'Dampak pembayaran'));
  impact.append(node('p','Sisa utang '+rupiah(s.sisa_sebelum)+' → '+rupiah(s.sisa_sesudah),{class:'impact-total'}));
  impact.append(node('p','Rekening '+s.akun_kas.kode+' · '+s.akun_kas.nama+' '+(deleting?'bertambah ':'berkurang ')+rupiah(s.jumlah)));
  impact.append(node('p','Stok dan nilai persediaan tetap. '+(deleting?'Jurnal pembayaran asal tetap tercatat; pembalik memakai tanggal pembayaran asal.':'Pencatatan ini tidak melakukan transfer uang melalui bank.')));
 }
 form.querySelector('[data-fill]')?.addEventListener('click',event=>{const amount=form.elements.namedItem('jumlah');amount.value=event.currentTarget.dataset.fill;amount.dispatchEvent(new Event('input',{bubbles:true}));amount.focus();});
 initializeStockForm({statusURL:key=>'/pembelian/pembayaran/status/'+encodeURIComponent(key),lookupURL:'/pembelian/pembayaran/pilihan',message:'Isi rekening, tanggal dan jumlah untuk melihat dampak sebelum Simpan.',render});
""")

def available(conn):
    if not base.available(conn):return False
    if not gate.installed(conn):return False
    return True

def problem(exc):
    if isinstance(exc,domain.IsianTidakValid):return 422,str(exc)
    if isinstance(exc,psycopg.errors.NoDataFound):return 404,'Pembayaran atau tagihan tidak tersedia di perusahaan ini.'
    if isinstance(exc,psycopg.errors.InvalidParameterValue):return 422,exc.diag.message_primary or 'Periksa tanggal, rekening dan jumlah pembayaran.'
    if isinstance(exc,(psycopg.errors.TooManyRows,psycopg.errors.UniqueViolation)):return 409,exc.diag.message_primary or 'Permintaan bertabrakan. Periksa hasil atau hitung dampak terbaru.'
    if isinstance(exc,(psycopg.errors.CheckViolation,psycopg.errors.ForeignKeyViolation,psycopg.errors.InvalidTextRepresentation,psycopg.errors.NumericValueOutOfRange)):
        return 422,'Pembayaran tidak sesuai tagihan atau jurnal. Tidak ada perubahan disimpan.'
    return 503,'Hasil penyimpanan belum dapat dipastikan. Pertahankan isian dan periksa hasil sebelum mencoba lagi.'

def impact(snap=None,mode='bayar'):
    if not snap:return '<p>Isi rekening, tanggal dan jumlah untuk melihat dampak sebelum Simpan.</p>'
    deleting=mode=='hapus'
    return '<h2>'+('Dampak hapus pembayaran' if deleting else 'Dampak pembayaran')+'</h2><p class="impact-total">Sisa utang '+rupiah(snap['sisa_sebelum'])+' → '+rupiah(snap['sisa_sesudah'])+'</p><p>Rekening '+text(snap['akun_kas']['kode'])+' · '+text(snap['akun_kas']['nama'])+' '+('bertambah ' if deleting else 'berkurang ')+rupiah(snap['jumlah'])+'</p><p>Stok dan nilai persediaan tetap. '+('Jurnal asal tetap tercatat; pembalik memakai tanggal pembayaran asal.' if deleting else 'Catat pembayaran yang sudah dilakukan; aplikasi tidak mengirim uang melalui bank.')+'</p>'

def editor(ident,values,invoice=None,state=None,receipt=None,options=None,*,mode='bayar',loading=False,error='',snap=None,uncertain=False):
    deleting=mode=='hapus';state=state or {};options=options or {}
    ids=('csrf','company','permintaan','tagihan','fingerprint')+(('sumber',) if deleting else ())
    hidden=''.join('<input type="hidden" name="'+k+'" value="'+text(values.get(k,''))+'">' for k in ids)
    context='<p>Konteks tagihan belum dapat dimuat. Isian dan identitas permintaan tetap.</p>'+('<p><a href="'+text(domain.invoice_url(None,values['tagihan']))+'">Buka tagihan</a></p>' if values.get('tagihan') else '')+('<p>Pembayaran yang dipilih: '+text(values.get('sumber',''))+'</p>' if deleting else '')
    if invoice:
        context='<h2>'+text(invoice['nomor'])+'</h2><p>'+text(invoice['snapshot']['pemasok']['nama'])+'</p>'
        if invoice['jenis']!='masuk' or invoice['pengganti'] or invoice['pembalik']:
            target=invoice['pengganti'] or invoice['asal'] or invoice['id']
            context+='<p>Tagihan ini merupakan histori yang sudah dikoreksi/dihapus; nilainya bukan sisa utang aktif. Isian dipertahankan tanpa menyimpan.</p><a href="'+text(domain.invoice_url(None,target))+'">Buka tagihan terkait</a>'
        else:context+='<p>Sisa utang: <strong>'+rupiah(state.get('remaining',invoice['total']))+'</strong></p>'
    controls=''
    if deleting and receipt:
        controls='<p>Pembayaran '+tanggal_tampil(receipt['tanggal'])+' · '+text(receipt['snapshot']['akun_kas']['kode'])+' · '+text(receipt['snapshot']['akun_kas']['nama'])+' · <strong>'+rupiah(receipt['jumlah'])+'</strong>.</p><p>Hanya pembayaran ini yang dihapus melalui jurnal pembalik pada tanggal asal. Pembayaran lain tetap.</p>'
    elif not deleting:
        remaining=int(state.get('remaining') or 0) if invoice else 0
        fill='<button type="button" class="secondary" data-fill="'+isian(remaining)+'">Isi sebesar sisa utang</button>' if remaining>0 else ''
        controls='<div class="payment-fields"><div>'+field('jumlah','Jumlah pembayaran (Rp)',values,'inputmode="decimal" maxlength="18" required autocomplete="off"')+fill+'</div>'+picker('akun_kas','Rekening kas/bank','kas',options.get('kas',{}),values.get('akun_kas',''))+field('tanggal','Tanggal pembayaran (DD-MM-YYYY)',values,'maxlength="10" inputmode="numeric" placeholder="DD-MM-YYYY" required')+'</div>'
    controls+=field('referensi','Alasan hapus pembayaran (opsional)' if deleting else 'Referensi (opsional)',values,'maxlength="240"')
    alert='<div role="alert" class="error" tabindex="-1" id="payment-error">'+text(error)+'</div><script>document.getElementById("payment-error").focus()</script>' if error else ''
    paused='' if gate.writable() else '<p class="notice">Pencatatan pembayaran sedang dijeda; riwayat dan hasil penyimpanan tetap dapat dibaca.</p>'
    recovery=''
    if uncertain:
        names=('referensi',) if deleting else ('tanggal','akun_kas','jumlah','referensi')
        recovery=''.join('<input type="hidden" name="'+k+'" value="'+text(values.get(k,''))+'">' for k in names)
        recovery+='<p role="status">Isian dikunci. Periksa hasil sebelum mencoba lagi dengan request yang sama.</p><div class="actions"><a href="'+BASE+'/status/'+text(values['permintaan'])+'" target="_blank" rel="noopener">Periksa hasil (tab baru)</a><button type="submit" data-retry>Coba simpan isian yang sama</button></div>'
    enabled=gate.writable() and bool(values.get('fingerprint')) and not(loading or uncertain)
    cancel=domain.invoice_url(invoice,values['tagihan']) if values.get('tagihan') else base.BASE
    parent=' data-navigation-parent="'+text(cancel)+'"'if deleting and invoice else''
    return STYLE+'<div class="inventory stock-form"'+parent+'><section class="panel">'+alert+paused+'<form method="post" action="'+BASE+'/simpan/'+mode+'/'+str(ident)+'" data-mode="'+mode+'" data-loading="'+('1' if loading else '0')+'" data-uncertain="'+('1' if uncertain else '0')+'" data-writable="'+('1' if gate.writable() else '0')+'">'+hidden+'<script type="application/json" data-choices>'+json_data({k:v.get('items',[]) for k,v in options.items()})+'</script><fieldset'+(' disabled' if loading or uncertain else '')+'>'+context+'<p>Catat pembayaran yang sudah dilakukan. Pembayaran terikat pada tagihan ini.</p>'+controls+'<section class="impact" data-impact aria-live="polite">'+impact(snap,mode)+'</section><noscript><p>Hitung dampak hanya membaca data; Simpan mencatat jurnal.</p></noscript><div class="actions"><button type="submit" class="secondary" name="aksi" value="hitung" data-preview formnovalidate>Hitung dampak</button><button type="submit" data-save'+('' if enabled else ' disabled')+'>'+('Hapus pembayaran' if deleting else 'Simpan pembayaran')+'</button>'+cancel_control(cancel,uncertain=uncertain,deleting=deleting)+'</div></fieldset>'+recovery+'</form>'+SCRIPT+'</section></div>'



def form_page(request,invoice_id=None,receipt_id=None):
    active=base.session_for(request);mode='hapus' if receipt_id else 'bayar';ident=uuid4()
    fields=domain.DELETE_FIELDS if receipt_id else domain.FIELDS
    values={k:'' for k in fields};values.update(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),tagihan=str(invoice_id) if invoice_id else '')
    if receipt_id:values['sumber']=str(receipt_id)
    else:values['tanggal']=tanggal_tampil(purchase.today())
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return '<section class="panel"><p>Pembayaran pembelian sedang disiapkan.</p></section>'
            receipt=domain.receipt(conn,receipt_id) if receipt_id else None
            if receipt_id and not receipt:raise HTTPException(404,'Pembayaran tidak tersedia.')
            invoice=domain.invoice_source(conn,receipt['tagihan'] if receipt else invoice_id)
            if not invoice:raise HTTPException(404,'Tagihan tidak tersedia.')
            if invoice['jenis']!='masuk' or invoice['pengganti'] or invoice['pembalik']:
                target=invoice['pengganti'] or invoice['asal'] or invoice['id']
                return '<section class="panel"><p>Tagihan ini merupakan histori yang sudah dikoreksi/dihapus. Pembayaran baru tidak dapat dicatat pada versi ini.</p><a href="'+text(domain.invoice_url(None,target))+'">Buka tagihan terkait</a></section>'
            current=dict(values,tagihan=str(invoice['id']));st=domain.state(conn,invoice,include_history=False);opts={};snap=None;error=''
            if mode=='bayar':opts={'kas':domain.choices(conn)}
            else:
                try:
                    with conn.transaction():snap,fp=domain.preview(conn,ident,current,mode);current['fingerprint']=fp
                except (domain.IsianTidakValid,psycopg.Error) as exc:_,error=problem(exc)
            return editor(ident,current,invoice,st,receipt,opts,mode=mode,error=error,snap=snap)
    return web._stream_page('Hapus pembayaran' if receipt_id else 'Catat pembayaran',active,request,load,editor(ident,values,mode=mode,loading=True),fixed=base.header())

@router.get('/pembelian/tagihan/{invoice_id}/bayar')
def new(request:Request,invoice_id:UUID):return form_page(request,invoice_id=invoice_id)

@router.get(BASE+'/tagihan/{invoice_id}')
def invoice_detail(request:Request,invoice_id:UUID):
    active=base.session_for(request)
    with web._principal(active,read_snapshot=True) as conn:
        if not available(conn):raise HTTPException(503,'Tagihan belum siap dibaca.')
        invoice=domain.invoice_source(conn,invoice_id)
        if not invoice:raise HTTPException(404,'Tagihan tidak tersedia di perusahaan ini.')
        target=domain.invoice_url(invoice,invoice_id)
    return RedirectResponse(target,status_code=303)

@router.get(BASE+'/{ident}/hapus')
def remove(request:Request,ident:UUID):return form_page(request,receipt_id=ident)

@router.get(BASE+'/pilihan')
def choices(request:Request,jenis:str,company:UUID,q:str='',selected:str='',page:int=1):
    active=base.session_for(request);web._check_company(active,company)
    if jenis!='kas':raise HTTPException(422,'Pilihan pembayaran tidak tersedia.')
    try:
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Rekening pembayaran belum siap.')
            result=domain.choices(conn,q,selected or None,page)
    except domain.IsianTidakValid as exc:raise HTTPException(422,str(exc)) from None
    return checked_json(request,active,result)

@router.get(BASE+'/status/{key}')
def status(request:Request,key:UUID):
    active=base.session_for(request)
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return '<section class="panel"><p>Hasil pembayaran belum siap dibaca.</p></section>'
            row=conn.execute('SELECT tagihan_id FROM lajur.pembayaran_pembelian WHERE permintaan_id=%s AND pengguna_id=%s',(key,active[0])).fetchone()
        return '<section class="panel">'+('<p>Permintaan sudah tersimpan. Jangan membuat pembayaran baru.</p><a href="'+text(domain.invoice_url(None,row[0]))+'">Buka tagihan dan riwayat pembayaran</a>' if row else '<p>Belum ditemukan hasil. Pertahankan isian dan request yang sama sebelum mencoba lagi.</p>')+'</section>'
    return web._stream_page('Status pembayaran',active,request,load,fixed=base.header())

@router.post(BASE+'/simpan/{mode}/{ident}/pratinjau')
def preview(request:Request,mode:str,ident:UUID,data=Depends(browser_form)):
    try:values=domain.parse(data,mode)
    except domain.IsianTidakValid as exc:raise HTTPException(422,str(exc)) from None
    active=base.authorize(request,values)
    try:
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Dampak pembayaran belum siap.')
            with conn.transaction():snap,fp=domain.preview(conn,ident,values,mode)
    except HTTPException as exc:
        if exc.status_code!=503:raise
        return checked_json(request,active,dict(error='Dampak belum siap. Tidak ada perubahan disimpan.'),503)
    except (domain.IsianTidakValid,psycopg.Error) as exc:
        code,error=problem(exc)
        if code==503:error='Dampak belum dapat dibaca. Isian tetap; Hitung lagi. Tidak ada perubahan disimpan.'
        return checked_json(request,active,dict(error=error),code)
    return checked_json(request,active,dict(snapshot=snap,fingerprint=fp))

@router.post(BASE+'/simpan/{mode}/{ident}')
def save(request:Request,mode:str,ident:UUID,data=Depends(browser_form)):
    try:values=domain.parse(data,mode)
    except domain.IsianTidakValid as exc:raise HTTPException(422,str(exc)) from None
    active=base.authorize(request,values);attempted=False;uncertain=False;snap=None;invoice=None;st=None;receipt=None;opts={};error='';code=200
    try:
        with web._principal(active,read_snapshot=values['aksi']=='hitung' or not gate.writable()) as conn:
            if not available(conn):raise HTTPException(503,'Pembayaran belum siap.')
            if values['aksi']=='hitung':
                with conn.transaction():snap,fp=domain.preview(conn,ident,values,mode);values['fingerprint']=fp
            else:
                result=domain.known(conn,active[0],ident,values,mode)
                if result:return RedirectResponse(domain.invoice_url(None,values['tagihan']),status_code=303)
                if not gate.writable():raise HTTPException(503,'Penyimpanan pembayaran dijeda. Isian tetap; tidak ada perubahan disimpan.')
                attempted=True
                with conn.transaction():domain.store(conn,ident,values,mode)
                return RedirectResponse(domain.invoice_url(None,values['tagihan']),status_code=303)
    except HTTPException as exc:
        if exc.status_code!=503:raise
        code,error=503,str(exc.detail);uncertain=attempted
    except (domain.IsianTidakValid,psycopg.Error) as exc:
        code,error=problem(exc);uncertain=code==503 and attempted
    if code==503 and not attempted:error='Pembayaran belum dapat dimulai. Tidak ada perubahan disimpan; isian tetap.'
    if values['aksi']=='hitung' and code==503:error='Dampak belum dapat dibaca. Isian tetap; Hitung lagi. Tidak ada perubahan disimpan.'
    if error and not uncertain:values['fingerprint']=''
    if not uncertain:
        try:
            with web._principal(active,read_snapshot=True) as conn:
                if available(conn):
                    invoice=domain.invoice_source(conn,purchase.stock.uuid(values['tagihan'],'tagihan'))
                    if invoice:st=domain.state(conn,invoice,include_history=False)
                    if mode=='bayar':opts={'kas':domain.choices(conn,selected=values['akun_kas'] or None)}
                    else:receipt=domain.receipt(conn,purchase.stock.uuid(values['sumber'],'pembayaran'))
        except HTTPException as exc:
            if exc.status_code!=503:raise
        except (ValueError,psycopg.Error):pass
    return response_page('Periksa pembayaran' if error else 'Pembayaran',base.header()+editor(ident,values,invoice,st,receipt,opts,mode=mode,error=error,snap=snap,uncertain=uncertain),active,code if error else 200,request=request)
