"""Source-linked receipt/review UI, synthetic isolated candidate only."""
from html import escape
from . import aset_ui_web as ui
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import aset_penerimaan as domain,web
from .aset_nonstok_web import session,load,page
from .aset_nonstok_gate import writable
from .produk_web import browser_form
from .isian_tanggal import field as date_field,STYLE as DATE_STYLE,SCRIPT as DATE_SCRIPT
router=APIRouter()
CONTROL={'belum_jelas':'Belum jelas — pengakuan ditahan','terverifikasi':'Terverifikasi pada skenario sintetis'}
def control_label(value):return ('Penguasaan terverifikasi'if value=='terverifikasi'else'Belum jelas — pengakuan ditahan'if value=='belum_jelas'else'Belum ditinjau')if ui.formal()else CONTROL.get(value,'Belum direview')
def base(order):return '/pembelian-aset/'+str(order)+'/bukti'

def editor(request,active,order,ident,action,rev=0,*,v=None,error='',code=200,uncertain=False):
    v=v or {};body='<p><a href="'+base(order)+'">Bukti serah terima</a></p><section class="panel asset-form"><p>Bukti dan review tidak memposting atau memulai penyusutan. Cantumkan referensi dokumen yang disimpan di luar aplikasi. Sidik metadata dibuat otomatis; aplikasi belum menerima atau memverifikasi isi berkas.</p>'
    if error:body+='<p role="alert">'+escape(error)+'</p>'
    key=v.get('permintaan',str(uuid4()))
    if uncertain:body+='<a href="'+base(order)+'/status/'+key+'">Periksa hasil request yang sama</a>'
    body+='<form method="post" action="'+base(order)+'/'+str(ident)+'/aksi/'+action+'">'+web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(active)
    for k,value in [('event',v.get('event',str(uuid4()))),('permintaan',key),('revisi',v.get('revisi',str(rev)))]:body+='<input type="hidden" name="'+k+'" value="'+escape(value,quote=True)+'">'
    choices=[]
    if action=='catat'and not uncertain:
        with web._principal(active,read_snapshot=True)as c:choices=c.execute("SELECT b.id,b.nomor,a.status FROM lajur.bukti_penerimaan_aset_kandidat b JOIN LATERAL(SELECT e.status FROM lajur.audit_penerimaan_aset_kandidat e WHERE(e.perusahaan_id,e.bukti_id)=(b.perusahaan_id,b.id)ORDER BY revisi DESC LIMIT 1)a ON true WHERE b.perolehan_id=%s AND a.status IN('ditolak','dicabut')ORDER BY b.nomor,b.id",(order,)).fetchall()
    if uncertain and action=='catat'and v.get('mengganti'):choices=[(v['mengganti'],'Bukti pilihan semula','dipertahankan')]
    body+='<fieldset'+(' disabled'if uncertain else'')+'>'+DATE_STYLE
    labels=dict(nomor='Nomor BAST/serah terima',digest='Sidik dokumen sintetis SHA256',tanggal_serah_terima='Tanggal serah terima',tanggal_diterima='Tanggal bukti diterima',tanggal_penguasaan='Tanggal penguasaan eksplisit (kosong bila belum jelas)',referensi='Referensi lokasi/ID dokumen sumber',referensi_review='Referensi hasil review dan alasan',alasan='Alasan tindakan',mengganti='ID bukti ditolak/dicabut yang diganti (opsional)')
    for k in domain.FIELDS[action]:
        if k=='digest':body+='<input type="hidden" name="digest" value="'+escape(v.get(k,''),quote=True)+'">'
        elif k in ('jenis','penguasaan'):
            options=[('bast','BAST'),('serah_terima','Serah terima')]if k=='jenis'else[('belum_jelas','Belum jelas — pengakuan ditahan'),('terverifikasi','Penguasaan terverifikasi'if ui.formal()else'Terverifikasi pada skenario sintetis')]
            body+='<label>'+('Jenis dokumen'if k=='jenis'else'Penilaian penguasaan')+'<select name="'+k+'">'+''.join('<option value="'+val+'"'+(' selected'if v.get(k)==val else'')+'>'+text+'</option>'for val,text in options)+'</select></label>'
        elif k=='mengganti':body+='<label>Bukti yang dikoreksi (opsional)<select name="mengganti"><option value="">Dokumen baru</option>'+''.join('<option value="'+str(i)+'"'+(' selected'if str(i)==v.get(k)else'')+'>'+escape(n)+' · '+escape(state)+'</option>'for i,n,state in choices)+'</select></label>'
        elif k in ('tanggal_serah_terima','tanggal_diterima'):body+=date_field(k,labels[k],v.get(k,''),prefix='bast',help_id='bast-date-help')
        else:body+='<label>'+labels[k]+'<input name="'+k+'" value="'+escape(v.get(k,''),quote=True)+'" maxlength="240"'+(''if k in ('mengganti','tanggal_penguasaan')else' required')+'></label>'
    body+='<p id="bast-date-help">Tanggal tiba fisik, tanggal serah terima/penguasaan dan tanggal mulai buku berbeda. Tidak ada tanggal pengakuan atau mulai yang diisi otomatis.</p>'+DATE_SCRIPT+'</fieldset>'
    if uncertain:
        for k in domain.FIELDS[action]:body+='<input type="hidden" name="'+k+'" value="'+escape(v[k],quote=True)+'">'
    body+='<button'+(''if writable()else' disabled')+'>'+('Retry request/isian yang sama'if uncertain else domain.LABELS[action])+'</button></form></section>'
    return page(domain.LABELS[action],ui.protect(body,uncertain),active,code)

@router.get('/pembelian-aset/{order}/bukti')
def listing(request:Request,order:UUID):
    active=session(request);number=ui.list_page();size=ui.list_size()
    with web._principal(active,read_snapshot=True)as c:
        h=load(c,order)
        rows=c.execute("""SELECT b.id,b.nomor,a.status,a.payload,b.tanggal_serah_terima
        FROM lajur.bukti_penerimaan_aset_kandidat b JOIN LATERAL(SELECT e.* FROM lajur.audit_penerimaan_aset_kandidat e
        WHERE(e.perusahaan_id,e.bukti_id)=(b.perusahaan_id,b.id)ORDER BY revisi DESC LIMIT 1)a ON true
        WHERE b.perolehan_id=%s ORDER BY b.tanggal_serah_terima DESC,b.id LIMIT %s OFFSET %s""",(order,size+1,ui.offset(number))).fetchall()
    rendered=[]
    for ident,ref,status,payload,hari in rows[:size]:
        target=base(order)+'/'+str(ident);label=domain.STATUS[status];control=control_label(payload['data'].get('penguasaan'))
        cells=['<a href="'+target+'">'+escape(ref)+'</a>',escape(ui.day(hari)),label,escape(control)]
        # Receipt paths are contextual rather than global transaction adapters.
        card='<a class="asset-receipt-card" href="'+target+'"><strong>'+escape(ref)+'</strong><span>'+escape(ui.day(hari))+'</span><span>'+escape(label+' · '+control)+'</span></a>'
        rendered.append('<tr data-record-row data-row-key="'+str(ident)+'"><td><div class="asset-receipt-desktop">'+cells[0]+'</div>'+card+'</td>'+''.join('<td>'+x+'</td>'for x in cells[1:])+'</tr>')
    style='<style>.asset-receipt-card{display:none}@media(max-width:760px){table.asset-receipts tr[data-record-row]>td:not(:first-child),.asset-receipt-desktop{display:none!important}.asset-receipt-card{display:flex;flex-direction:column;gap:8px;width:100%;min-height:44px;text-decoration:none;color:inherit}}</style>'
    table=ui.listing(base(order),('Bukti','Serah terima','Status','Penguasaan'),rendered,number=number,more=len(rows)>size,count=len(rows)).replace('data-transaction-list data-list-primary','data-record-list class="asset-receipts" data-list-primary')
    body='<p><a href="/pembelian-aset/'+str(order)+'">Pembelian aset terkait</a></p><p>Tiba fisik: '+escape(ui.day(h['tiba']))+' · siap digunakan: '+escape(ui.day(h['siap']))+'.</p><p><a class="action" href="'+base(order)+'/baru">Catat bukti dokumen</a></p><section class="panel">'+table+'</section>'
    return page('Bukti serah terima dan penguasaan',style+body,active)

@router.get('/pembelian-aset/{order}/bukti/baru')
def new(request:Request,order:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:load(c,order)
    return editor(request,active,order,uuid4(),'catat')

@router.get('/pembelian-aset/{order}/bukti/status/{key}')
def receipt(request:Request,order:UUID,key:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:
        load(c,order);row=c.execute('SELECT bukti_id FROM lajur.audit_penerimaan_aset_kandidat WHERE(perolehan_id,permintaan_id)=(%s,%s)',(order,key)).fetchone()
    body=('<p>Permintaan tersimpan; jangan membuat ulang.</p><a href="'+base(order)+'/'+str(row[0])+'">Buka bukti dan audit</a>')if row else'<p>Belum ditemukan; pertahankan request dan isian yang sama.</p>'
    return page('Hasil request bukti',body,active)

@router.get('/pembelian-aset/{order}/bukti/{ident}/form/{action}')
def form(request:Request,order:UUID,ident:UUID,action:str):
    active=session(request)
    if action not in domain.FIELDS or action=='catat':raise HTTPException(404,'Tindakan tidak tersedia.')
    with web._principal(active,read_snapshot=True)as c:load(c,order);r=domain.get(c,order,ident)
    if not r:raise HTTPException(404,'Bukti tidak ditemukan.')
    return editor(request,active,order,ident,action,r['audit']['revisi'])

@router.get('/pembelian-aset/{order}/bukti/{ident}')
def detail(request:Request,order:UUID,ident:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:
        h=load(c,order);r=domain.get(c,order,ident)
        from . import aset_susut
        book=aset_susut.display(c,h['aset'])
        events=c.execute('SELECT revisi,aksi,payload,pengguna_id,waktu FROM lajur.audit_penerimaan_aset_kandidat WHERE(perolehan_id,bukti_id)=(%s,%s)ORDER BY revisi',(order,ident)).fetchall()
    if not r:raise HTTPException(404,'Bukti tidak ditemukan.')
    b,a=r['bukti'],r['audit'];decision=a['payload']['data'];body='<p><a href="'+base(order)+'">Daftar bukti</a> · <a href="/pembelian-aset/'+str(order)+'">Pembelian aset terkait</a></p><section class="panel asset-history"><p>'+domain.STATUS[a['status']]+' · revisi '+str(a['revisi'])+'</p><dl class="asset-facts">'
    for label,value in [('Pemasok',h['supplier']),('Aset',h['nama']),('Tanggal tiba fisik',h['tiba']or'Belum dicatat'),('Serah terima',b['tanggal_serah_terima']),('Bukti diterima',b['tanggal_diterima']),('Penguasaan',control_label(decision.get('penguasaan'))),('Tanggal penguasaan',decision.get('tanggal_penguasaan')or'Belum ditetapkan'),('Referensi',b['referensi']),('Sidik metadata (bukan isi berkas)'if ui.formal()else'Digest dokumen',b['digest']),('Mulai penyusutan',ui.day(book['tanggal'])if book else'Belum ditetapkan')]:body+='<div><dt>'+label+'</dt><dd>'+escape(ui.day(value))+'</dd></div>'
    body+='</dl><p>Penerimaan/review ini tidak membuat jurnal. Pengakuan harus dipilih eksplisit dengan invoice dan kebijakan biaya/pajak yang jelas.</p><div class="actions">'
    actions=['terima','tolak']if a['status']=='draf'else['review','cabut']if a['status']=='diterima'else[]
    for action in actions:body+='<a class="action" href="'+base(order)+'/'+str(ident)+'/form/'+action+'">'+domain.LABELS[action]+'</a>'
    body+='</div></section><section class="panel asset-history"><h2>Riwayat bukti</h2><ol>'
    for rev,action,payload,actor,when in events:body+='<li>Revisi '+str(rev)+' · '+domain.LABELS[action]+' · '+ui.history(payload['data'])+' · pelaku '+str(actor)+' · '+escape(ui.day(when))+'</li>'
    return page(b['nomor'],body+'</ol></section>',active)

@router.post('/pembelian-aset/{order}/bukti/{ident}/aksi/{action}')
def save(request:Request,order:UUID,ident:UUID,action:str,data=Depends(browser_form)):
    active=session(request);raw=ui.submitted(data,request,active)
    if action not in domain.FIELDS:raise HTTPException(404,'Tindakan tidak tersedia.')
    try:v,payload=domain.parse(data,action,source=order)
    except domain.Invalid as exc:return editor(request,active,order,ident,action,v=raw,error=str(exc),code=422)
    web._csrf(request,active,v['csrf']);web._check_company(active,UUID(v['company']))
    if not writable():return editor(request,active,order,ident,action,v=v,error='Write kandidat belum aktif; isian tetap.',code=503)
    try:
        with web._principal(active)as c:load(c,order);domain.store(c,order,ident,action,v,payload)
    except psycopg.Error as exc:
        uncertain=isinstance(exc,psycopg.OperationalError)
        return editor(request,active,order,ident,action,v=v,error='Hasil belum pasti; periksa request yang sama.'if uncertain else'Bukti ditahan. Periksa sumber, revisi, tanggal, review dan pemakaian jurnal; isian tetap.',code=503 if uncertain else 409,uncertain=uncertain)
    return RedirectResponse(base(order)+'/'+str(ident),303)
