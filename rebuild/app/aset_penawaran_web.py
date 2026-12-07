"""Dedicated supplier-quote entry; immutable nonposting documents, synthetic only."""
from html import escape
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import aset_penawaran as domain,aset_penawaran_gate as gate,web
from .aset_nonstok_web import money,page
from .produk_web import browser_form
from .isian_tanggal import field as date_field,STYLE as DATE_STYLE,SCRIPT as DATE_SCRIPT
router=APIRouter()

def session(request):
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    active=web._session(request)
    with web._principal(active,read_snapshot=True)as c:
        if not gate.ready(c):raise HTTPException(503,'Dokumen nonposting belum siap. Tidak ada perubahan.')
    return active

def load(c,ident):
    h=domain.get(c,ident)
    if not h:raise HTTPException(404,'Penawaran tidak ditemukan.')
    return h

def sources(c):
    assets=c.execute('SELECT id,nama FROM lajur.aset_register ORDER BY nama LIMIT 100').fetchall()
    suppliers=c.execute("SELECT id,nama FROM lajur.kontak WHERE aktif AND 'pemasok'=ANY(tipe)ORDER BY nama LIMIT 100").fetchall()
    return dict(aset=assets,pemasok=suppliers)

def editor(request,active,h,action,*,v=None,error='',code=200,uncertain=False):
    v=v or {};ident=h['id'];key=v.get('permintaan',str(uuid4()))
    body='<p><a href="'+domain.BASE+'">Penawaran pemasok aset</a> · <a href="/pembelian-aset">Pembelian Aset Tetap / beli langsung</a></p><section class="panel asset-form"><p>Dokumen nonposting satu aset IDR. Nilai penawaran bukan penetapan kapitalisasi atau pajak. Tutup administratif tidak membatalkan DP, utang, pesanan atau jurnal.</p>'
    if error:body+='<p role="alert">'+escape(error)+'</p>'
    if uncertain:body+='<p>Hasil belum pasti. Jangan buat request baru.</p><a href="'+domain.BASE+'/status/'+key+'">Periksa hasil request</a>'
    body+='<form method="post" action="'+domain.BASE+'/'+str(ident)+'/aksi/'+action+'">'+web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(active)
    for k,value in [('permintaan',key),('event',v.get('event',str(uuid4()))),('revisi',v.get('revisi',str(h.get('revisi',0))))]:body+='<input type="hidden" name="'+k+'" value="'+escape(value,quote=True)+'">'
    labels=dict(nomor='Nomor penawaran pemasok',tanggal='Tanggal dokumen',berlaku_sampai='Berlaku sampai (opsional)',uraian='Uraian aset pada dokumen',nilai='Nilai penawaran rupiah (bukan nilai kapitalisasi)',referensi='Nomor pesanan yang sah',alasan='Referensi bukti atau alasan')
    if action=='tambah':
        if uncertain:options={k:[(v[k],'Sumber pilihan semula; periksa hasil request')]for k in ('aset','pemasok')}
        else:
            with web._principal(active,read_snapshot=True)as c:options=sources(c)
    body+='<fieldset'+(' disabled'if uncertain else'')+'>'
    for k in domain.FIELDS[action]:
        if k in ('aset','pemasok'):
            body+='<label>'+('Informasi aset'if k=='aset'else'Pemasok')+'<select name="'+k+'" required><option value="">Pilih</option>'+''.join('<option value="'+str(i)+'"'+(' selected'if str(i)==v.get(k)else'')+'>'+escape(n)+'</option>'for i,n in options[k])+'</select></label>'
        elif k=='perolehan':body+='<input type="hidden" name="perolehan" value="'+escape(v.get(k,str(uuid4())),quote=True)+'">'
        elif k=='mata_uang':body+='<input type="hidden" name="mata_uang" value="IDR">'
        elif k=='berlaku_sampai':body+='<label>'+labels[k]+'<input name="berlaku_sampai" maxlength="10" placeholder="DD-MM-YYYY atau kosong" value="'+escape(v.get(k,''),quote=True)+'"></label>'
        elif k=='tanggal':body+=DATE_STYLE+date_field(k,labels[k],v.get(k,''),prefix='quote',help_id='quote-date-help')
        else:body+='<label>'+labels[k]+'<input name="'+k+'" maxlength="'+('1000'if k=='uraian'else'240')+'" value="'+escape(v.get(k,''),quote=True)+'" required></label>'
    body+='<p id="quote-date-help">Tanggal eksplisit. Dokumen tidak membuat jurnal, tagihan atau tanggal mulai penyusutan.</p>'+DATE_SCRIPT+'</fieldset>'
    if uncertain:
        for k in domain.FIELDS[action]:body+='<input type="hidden" name="'+k+'" value="'+escape(v[k],quote=True)+'">'
    body+='<button'+(''if gate.writable()else' disabled')+'>'+('Retry request dan isian yang sama'if uncertain else domain.LABELS[action])+'</button></form></section>'
    return page(domain.LABELS[action],body,active,code)

@router.get(domain.BASE)
def listing(request:Request):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:
        rows=c.execute('''SELECT q.id,q.nomor,a.nama,k.nama,e.status FROM lajur.penawaran_aset_kandidat q
 JOIN lajur.aset_register a ON(a.perusahaan_id,a.id)=(q.perusahaan_id,q.aset_id)JOIN lajur.kontak k ON(k.perusahaan_id,k.id)=(q.perusahaan_id,q.pemasok_id)
 JOIN LATERAL(SELECT status FROM lajur.audit_penawaran_aset_kandidat z WHERE(z.perusahaan_id,z.penawaran_id)=(q.perusahaan_id,q.id)ORDER BY revisi DESC LIMIT 1)e ON true ORDER BY q.tanggal DESC,q.id''').fetchall()
    body='<p><a class="action" href="'+domain.BASE+'/baru">Catat penawaran pemasok</a> · <a href="/pembelian-aset">Pembelian Aset Tetap / beli langsung</a></p><section class="panel">'
    for ident,number,asset,supplier,state in rows:body+='<article class="asset-card"><h2><a href="'+domain.BASE+'/'+str(ident)+'">'+escape(number)+'</a></h2><p>'+escape(asset)+' · '+escape(supplier)+' · '+domain.STATUS[state]+'</p></article>'
    return page('Penawaran pemasok aset',body+('Belum ada penawaran.'if not rows else'')+'</section>',active)

@router.get(domain.BASE+'/baru')
def new(request:Request):return editor(request,session(request),dict(id=uuid4()),'tambah')

@router.get(domain.BASE+'/status/{key}')
def receipt(request:Request,key:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:r=c.execute('SELECT penawaran_id FROM lajur.audit_penawaran_aset_kandidat WHERE permintaan_id=%s',(key,)).fetchone()
    body=('<p>Permintaan tersimpan. Jangan membuat ulang dokumen.</p><a href="'+domain.BASE+'/'+str(r[0])+'">Buka penawaran dan sumber pesanan</a>')if r else'<p>Belum ditemukan. Pertahankan request/isian yang sama.</p>'
    return page('Hasil permintaan dokumen',body,active)

@router.get(domain.BASE+'/{ident}/form/{action}')
def form(request:Request,ident:UUID,action:str):
    active=session(request)
    if action not in domain.FIELDS or action=='tambah':raise HTTPException(404,'Tindakan tidak tersedia.')
    with web._principal(active,read_snapshot=True)as c:h=load(c,ident)
    return editor(request,active,h,action)

@router.get(domain.BASE+'/{ident}')
def detail(request:Request,ident:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:h=load(c,ident);events=domain.history(c,ident)
    body='<p><a href="'+domain.BASE+'">Penawaran pemasok aset</a> · <a href="/aset-tetap/'+str(h['aset'])+'">Register aset</a></p><section class="panel"><p>'+escape(h['supplier'])+' · '+escape(h['nama'])+'</p><div class="asset-states"><span>'+domain.STATUS[h['status']]+'</span><span>Nonposting</span></div><dl class="asset-facts">'
    for label,value in [('Tanggal dokumen',str(h['tanggal'])),('Berlaku sampai',str(h['expiry']or'Tidak dicantumkan')),('Nilai dokumen',money(h['nilai'])),('Pajak dan kapitalisasi','Belum ditentukan; bukan bebas PPN'),('Uraian',h['uraian'])]:body+='<div><dt>'+label+'</dt><dd>'+escape(value)+'</dd></div>'
    body+='</dl><div class="actions">'
    if h['status']not in ('ditutup','dibatalkan'):
        actions=(['setujui']if h['status']=='draf'else['pesan']if h['status']=='disetujui'else[])+['tutup']+(['batal']if h['status']!='dipesan'else[])
        for action in actions:body+='<a class="action" href="'+domain.BASE+'/'+str(ident)+'/form/'+action+'">'+domain.LABELS[action]+'</a>'
    if h['perolehan']:body+='<a class="action" href="/pembelian-aset/'+str(h['perolehan'])+'">Buka pesanan, DP dan tagihan terkait</a>'
    body+='</div><p>Persetujuan dokumen bukan persetujuan Finance untuk pengakuan. Tutup administratif tidak menghapus relasi atau menyelesaikan pembayaran.</p></section><section class="panel asset-history"><h2>Riwayat dokumen</h2><ol>'
    for rev,action,state,reason,when in events:body+='<li>Revisi '+str(rev)+' · '+domain.LABELS[action]+' · '+domain.STATUS[state]+' · '+escape(reason)+' · '+escape(str(when))+'</li>'
    return page(h['nomor'],body+'</ol></section>',active)

@router.post(domain.BASE+'/{ident}/aksi/{action}')
def save(request:Request,ident:UUID,action:str,data=Depends(browser_form)):
    active=session(request)
    try:v,payload,revision=domain.parse(data,action)
    except domain.Invalid as exc:raise HTTPException(422,str(exc))from None
    web._csrf(request,active,v['csrf']);web._check_company(active,UUID(v['company']))
    h=dict(id=ident,revisi=revision)
    if not gate.writable():return editor(request,active,h,action,v=v,error='Penyimpanan belum aktif; isian dipertahankan.',code=503)
    try:
        with web._principal(active)as c:domain.store(c,ident,v,payload,revision,action)
    except psycopg.Error as exc:
        uncertain=isinstance(exc,psycopg.OperationalError)
        return editor(request,active,h,action,v=v,error='Hasil belum pasti; periksa request yang sama.'if uncertain else'Dokumen ditahan. Periksa sumber, revisi, status, tanggal atau duplikasi; isian dipertahankan.',code=503 if uncertain else 409,uncertain=uncertain)
    return RedirectResponse(domain.BASE+'/'+str(ident),303)
