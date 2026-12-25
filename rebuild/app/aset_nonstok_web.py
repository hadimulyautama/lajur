"""Dedicated asset-purchasing candidate entry; isolated synthetic scope only."""
import os
from html import escape
from . import aset_ui_web as ui
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import aset_nonstok as domain,aset_nonstok_gate as gate,web
from .aset_register_web import STYLE
from .produk_web import browser_form
from .isian_tanggal import field as date_field,STYLE as DATE_STYLE,SCRIPT as DATE_SCRIPT

PLAN_HOLD='Pengakuan menjadi dasar rencana penyusutan. Pembalik pengakuan belum tersedia; penghentian tidak membatalkan rencana.'
router=APIRouter();LABELS=dict(dp='Catat DP pemasok',akui='Akui perolehan pokok',alokasi='Alokasikan DP',bayar='Catat pembayaran pokok',balik='Balik kejadian')


def money(n):
    n=int(n);whole,cents=divmod(abs(n),100)
    return ('−'if n<0 else'')+'Rp'+f'{whole:,}'.replace(',','.')+(','+f'{cents:02}'if cents else'')


def session(request,*,financial=False):
    ui.reset_formal()
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    active=web._session(request)
    with web._principal(active,read_snapshot=True)as c:
        if not(gate.ready(c)if financial else gate.operational_ready(c)):raise HTTPException(503,'Kandidat nonstok belum siap. Tidak ada perubahan.')
        ui.bind_verified(c)
    return active


def page(title,body,active,status=200):
    note=('<p class="asset-note">Pembelian ini mendukung satu aset dan pokok rupiah tanpa PPN, biaya, atau bunga. Komponen lain belum didukung. Penerimaan dan pelunasan tidak mengaktifkan penyusutan.</p>'if ui.formal()else'<p class="asset-note">Kandidat terisolasi · data sintetis · hanya pokok IDR. Pajak/bunga/biaya belum menjadi kebijakan HMU; tidak dianggap bebas PPN. Pilihan penyusutan buku tidak menetapkan jadwal fiskal.</p>')
    result=web._page(title,STYLE+'<style>.asset-facts a{display:inline-block}</style>'+note+ui.content_navigation(body),active)
    result.status_code=status;return result


def load(c,ident):
    item=domain.detail(c,ident)
    if not item:raise HTTPException(404,'Pembelian aset tidak ditemukan.')
    return item


@router.get(domain.BASE)
def listing(request:Request,q:str=''):
    active=session(request);number=ui.list_page();size=ui.list_size()
    base=domain.BASE+'/riwayat'if request.url.path==domain.BASE+'/riwayat'else domain.BASE
    if len(q)>160:raise HTTPException(422,'Pencarian terlalu panjang.')
    headers=('Aset / dokumen','Pemasok','Tanggal','Jalur pembelian','Pokok diakui','Status')
    def load():
        ui.reset_formal()
        with web._principal(active,read_snapshot=True)as c:
            if not gate.operational_ready(c):raise ValueError('Pembelian aset belum siap.')
            ui.bind_verified(c)
            from . import aset_adapter62 as release62,aset_startup65 as successor
            exclude=" AND NOT EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 unit WHERE(unit.perusahaan_id,unit.perolehan_id)=(h.perusahaan_id,h.id))"if successor.installed(c)else''
            rows=c.execute(release62.sql(c,"""WITH chosen AS(SELECT h.id,a.nama asset,k.nama supplier,h.jenis,h.referensi,h.nomor_tagihan,coalesce(h.tanggal_tagihan,h.tanggal_pesanan)hari
            FROM lajur.perolehan_nonstok_kandidat h JOIN lajur.aset_register a ON(a.perusahaan_id,a.id)=(h.perusahaan_id,h.aset_id)
            JOIN lajur.kontak k ON(k.perusahaan_id,k.id)=(h.perusahaan_id,h.pemasok_id)
            WHERE strpos(lower(a.nama||' '||k.nama||' '||h.referensi||' '||coalesce(h.nomor_tagihan,'')),lower(%s))>0"""+exclude+"""
            ORDER BY coalesce(h.tanggal_tagihan,h.tanggal_pesanan)DESC NULLS LAST,h.id LIMIT %s OFFSET %s)
            SELECT chosen.*,lajur.saldo_nonstok_kandidat(id)FROM chosen ORDER BY hari DESC NULLS LAST,id"""),(q,size+1,ui.offset(number))).fetchall()
        more=len(rows)>size;rendered=[];previous_month=None
        for ident,asset,supplier,kind,reference,invoice,hari,balance in rows[:size]:
            month=ui.mobile.month(hari)[0]
            if month!=previous_month:rendered.append(ui.mobile.heading(hari,6));previous_month=month
            target=domain.BASE+'/'+str(ident);amount=money(balance['aset'])if balance['akui_aktif']else''
            state=('Lunas'if balance['utang']==0 else'Belum lunas')if balance['akui_aktif']else'Belum diakui'
            marker='Pesanan pemasok'if kind=='pesanan'else'Pembelian langsung'
            cells=['<a href="'+target+'">'+escape(asset)+'</a><br>'+escape(invoice or reference),escape(supplier),escape(ui.day(hari)),escape(marker),escape(amount or'Belum ada pengakuan'),escape(state)]
            rendered.append(ui.mobile.row(cells,day=hari,url=target,number=invoice or reference,party=supplier+' · '+asset,amount=amount,status=state,marker=marker,balance='Sisa utang '+money(balance['utang'])if balance['akui_aktif']else'',row_key=str(ident)))
        return ui.listing(base,headers,rendered,number=number,more=more,count=len(rows))
    filters='<form method="get"><label>Cari aset, pemasok atau referensi<input name="q" maxlength="160" value="'+escape(q,quote=True)+'"></label><input type="hidden" name="per_page" value="'+str(size)+'"><button>Terapkan</button></form>'
    fixed=STYLE+'<p><a class="action" href="'+domain.BASE+'/baru">Tambah pembelian aset</a></p><section class="panel">'+filters+'</section>'
    return web._stream_page('Pembelian Aset Tetap',active,request,load,ui.listing(base,headers,[],number=number,more=False,count=0,loading=True),fixed=fixed)

def new_form(request,active,ident,*,v=None,error='',code=200,uncertain=False):
    v=dict(v or{});v.setdefault('permintaan',str(uuid4()));v.setdefault('jenis','');selected_asset=v.get('aset',request.query_params.get('aset',''));selected_supplier=v.get('pemasok',request.query_params.get('pemasok',''))
    if uncertain:
        assets={'items':[dict(value=selected_asset,label='Aset pilihan semula; periksa hasil permintaan')]if selected_asset else[]}
        suppliers={'items':[dict(value=selected_supplier,label='Pemasok pilihan semula; periksa hasil permintaan')]if selected_supplier else[]}
    else:
        with web._principal(active,read_snapshot=True)as c:
            assets=ui.lookup_choices(c,'aset',q=request.query_params.get('cari_aset','')[:160],selected=selected_asset,available=True)
            suppliers=ui.lookup_choices(c,'pemasok',q=request.query_params.get('cari_pemasok','')[:160],selected=selected_supplier)
    body='<section class="panel asset-form"><p>Satu aset, satu pemasok, satu tagihan dalam rupiah. Pesanan belum membuat jurnal; pembelian langsung tidak memerlukan pesanan.</p>'
    if error:body+='<p role="alert">'+escape(error)+'</p>'
    if uncertain:body+=ui.recovery(domain.BASE+'/status/'+v['permintaan'])
    body+='<noscript><form method="get"><p>Cari pilihan terlebih dahulu, kemudian isi rincian pembelian.</p><label>Cari aset<input name="cari_aset" maxlength="160"></label><label>Cari pemasok<input name="cari_pemasok" maxlength="160"></label><button>Cari pilihan</button></form></noscript>'
    body+=ui.form_open(domain.BASE+'/'+str(ident)+'/buat',uncertain)+web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(active)+'<input type="hidden" name="permintaan" value="'+escape(v['permintaan'],quote=True)+'"><fieldset'+(' disabled'if uncertain or not gate.writable()else'')+'>'
    body+=ui.lookup('aset','Aset',assets['items'],selected_asset,available=True)+ui.lookup('pemasok','Pemasok',suppliers['items'],selected_supplier)
    body+='<label>Jalur pembelian<select name="jenis" required><option value="">Pilih jalur</option>'+''.join('<option value="'+value+'"'+(' selected'if v.get('jenis')==value else'')+'>'+label+'</option>'for value,label in [('pesanan','Pesanan pemasok'),('langsung','Pembelian langsung')])+'</select></label><label>Tanggal pesanan (kosong untuk pembelian langsung)<input name="tanggal" placeholder="DD-MM-YYYY" maxlength="10" value="'+escape(v.get('tanggal',''),quote=True)+'"></label><label>Referensi dokumen<input name="referensi" maxlength="240" value="'+escape(v.get('referensi',''),quote=True)+'" required></label><input type="hidden" name="mata_uang" value="IDR"><button>Simpan pembelian aset</button></fieldset>'
    if uncertain:
        for k in ('aset','pemasok','jenis','tanggal','referensi','mata_uang'):body+='<input type="hidden" name="'+k+'" value="'+escape(v.get(k,''),quote=True)+'">'
        body+='<button>Kirim ulang isian dan permintaan yang sama</button>'
    body+='</form></section>'+ui.LOOKUP_SCRIPT
    return page('Tambah pembelian aset',ui.protect(body,uncertain),active,code)

@router.get('/pembelian-aset/pilihan')
def lookup_options(request:Request,jenis:str,q:str='',page:int=1,tersedia:int=0):
    from fastapi.responses import JSONResponse
    active=session(request)
    if tersedia not in(0,1):raise HTTPException(422,'Pilihan tidak sesuai.')
    with web._principal(active,read_snapshot=True)as c:
        if jenis=='pajak':
            from . import pembelian_aset65 as purchasing
            if not purchasing.tax_ready(c):raise HTTPException(503,'PPN Pembelian Aset belum siap.')
            try:choices=purchasing.tax_choices(c,q=q,page=page)
            except purchasing.documents.Invalid as exc:raise HTTPException(422,str(exc))from None
        else:choices=ui.lookup_choices(c,jenis,q=q,number=page,available=tersedia==1)
    return JSONResponse(choices,headers={'Cache-Control':'no-store'})

@router.get(domain.BASE+'/baru')
def new(request:Request):return new_form(request,session(request),uuid4())

@router.post(domain.BASE+'/{ident}/buat')
def create(request:Request,ident:UUID,data=Depends(browser_form)):
    active=session(request);v=ui.submitted(data,request,active);expected={'csrf','company','permintaan','aset','pemasok','jenis','tanggal','referensi','mata_uang'}
    if set(v)!=expected:return new_form(request,active,ident,v=v,error='Field pembelian tidak sesuai. Tidak ada perubahan disimpan.',code=422)
    try:
        asset,supplier,key=UUID(v['aset']),UUID(v['pemasok']),UUID(v['permintaan']);day=domain.parse_date(v['tanggal'])if v['tanggal']else None
        if v['jenis']not in('pesanan','langsung')or not v['referensi'].strip()or v['mata_uang']!='IDR':raise ValueError
    except ValueError:return new_form(request,active,ident,v=v,error='Pilih aset, pemasok, jalur pembelian serta tanggal yang sesuai. Isian tetap.',code=422)
    if not gate.writable():return new_form(request,active,ident,v=v,error='Penyimpanan sedang dinonaktifkan. Isian tetap.',code=503)
    try:
        from . import aset_adapter62 as release62
        with web._principal(active)as c:c.execute(release62.sql(c,'SELECT lajur.buat_perolehan_nonstok_kandidat(%s,%s,%s,%s,%s,%s,%s,%s)'),(ident,key,asset,supplier,v['jenis'],day,v['referensi'],v['mata_uang']))
    except psycopg.Error as exc:
        uncertain=isinstance(exc,psycopg.OperationalError)
        return new_form(request,active,ident,v=v,error='Hasil belum pasti; periksa permintaan yang sama.'if uncertain else'Dokumen ditahan. Periksa sumber dan referensi; isian tetap.',code=503 if uncertain else 409,uncertain=uncertain)
    return RedirectResponse(domain.BASE+'/'+str(ident),303)


@router.get(domain.BASE+'/status/{key}')
def status_request(request:Request,key:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:r=c.execute('SELECT perolehan_id,id FROM lajur.event_nonstok_kandidat WHERE permintaan_id=%s',(key,)).fetchone()
    body=('<p>Permintaan tersimpan; jangan membuat kejadian baru.</p><a href="'+domain.BASE+'/'+str(r[0])+'">Buka pembelian dan jurnal</a>')if r else'<p>Belum ditemukan. Pertahankan request dan isian sama untuk verifikasi/retry.</p>'
    return page('Hasil permintaan nonstok',body,active)


@router.get(domain.BASE+'/{ident}')
def detail(request:Request,ident:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:
        from . import aset_startup65
        if aset_startup65.installed(c):
            if not gate.ready(c):raise HTTPException(503,'Pembelian Aset belum siap.')
            parent=c.execute('SELECT dokumen_id FROM lajur.identitas_unit_pembelian65 WHERE perolehan_id=%s',(ident,)).fetchone()
            if parent:return RedirectResponse('/pembelian-aset/dokumen/'+str(parent[0])+'?tab=tagihan',303)
        h=load(c,ident);financial_ok=gate.ready(c)
        from . import aset_susut
        book=aset_susut.display(c,h['aset'])
        if ui.formal():
            from . import aset_otomasi63
            automated=aset_otomasi63.status(c,h['aset'])
            book=dict(tanggal=book['tanggal']if book else'Belum ditetapkan',status=automated['label'])if h['mode']=='dengan'else None
    source_quote=None
    from . import aset_penawaran_gate
    if aset_penawaran_gate.enabled():
        with web._principal(active,read_snapshot=True)as c:
            if aset_penawaran_gate.ready(c):
                row=c.execute('SELECT penawaran_id FROM lajur.asal_pesanan_aset_kandidat WHERE perolehan_id=%s',(ident,)).fetchone()
                source_quote=row[0]if row else None
    b=h['saldo'];body='<p><a href="'+domain.BASE+'">Pembelian Aset Tetap</a> · <a href="/aset-tetap/'+str(h['aset'])+'">Register aset terkait</a></p><section class="panel"><p>'+escape(h['supplier'])+' · '+('Pesanan'if h['jenis']=='pesanan'else'Pembelian langsung')+' · '+escape(h['referensi'])+'</p><div class="asset-states"><span>'+('Sudah tiba'if h['tiba']else'Belum tiba')+'</span><span>'+(escape(book['status'])if book else'Tanpa Penyusutan'if h['mode']=='tanpa'else'Belum Dimulai')+'</span></div><dl class="asset-facts">'
    for label,value in [('DP tersedia',money(b['dp'])),('Pokok aset diakui',money(b['aset'])),('Sisa utang pokok',money(b['utang'])if b['akui_aktif']else'Belum diakui'),('Kas keluar neto (pokok)',money(b['kas_keluar'])),('Invoice',h['invoice']or'Belum ada pengakuan'),('Mulai penyusutan',ui.day(book['tanggal'])if book else'Belum ditetapkan')]:body+='<div><dt>'+label+'</dt><dd>'+escape(value)+'</dd></div>'
    if h['recognized_proof']:
        proof_id,number,revision=h['recognized_proof'];body+='<div><dt>Bukti pengakuan tersimpan</dt><dd><a href="/pembelian-aset/'+str(ident)+'/bukti/'+str(proof_id)+'">'+escape(number)+' · revisi '+str(revision)+'</a></dd></div>'
    if source_quote:body+='<div><dt>Penawaran pemasok sumber</dt><dd><a href="/penawaran-aset/'+str(source_quote)+'">Buka dokumen dan riwayat penawaran</a></dd></div>'
    body+='</dl><div class="actions">'
    if book:body+='<a href="/aset-tetap/'+str(h['aset'])+'/penyusutan-buku">Rencana dan pratinjau buku</a>'
    if not h['tiba']:body+='<a href="/aset-tetap/'+str(h['aset'])+'/form/catat_tiba">Catat penerimaan logistik</a>'
    if ui.formal():body+=formal_purchase_actions(h,financial_ok and gate.writable())
    elif financial_ok:
        for action in ('dp','akui','alokasi','bayar'):body+='<a class="action" href="'+domain.BASE+'/'+str(ident)+'/form/'+action+'">'+LABELS[action]+'</a>'
    else:body+='<p>Keuangan ditahan sampai integrasi ledger dan kebijakan terkait siap. Dokumen dan bukti nonposting tetap dapat dicatat.</p>'
    body+='<a class="action" href="/pembelian-aset/'+str(ident)+'/bukti">Bukti serah terima dan penguasaan</a>'
    if not ui.formal():body+='<a class="action" href="/pembelian-aset/'+str(ident)+'/validasi-bukti">Tinjau bukti dan tanggal — tanpa posting</a>'
    else:body+='<a class="action" href="/aset-tetap/'+str(h['aset'])+'/akun">Akun aset</a>'
    body+='</div>'
    if ui.formal():body+='<p class="asset-note">Hapus pembelian aset dan penggantian nominal setelah pembalik belum tersedia. Jurnal asal dan riwayat tetap tersimpan.</p>'
    body+='<p>Pengakuan harus eksplisit dengan bukti penguasaan dan invoice. Penerimaan/pelunasan tidak memulai penyusutan.</p></section><section class="panel"><h2>Riwayat dan jurnal</h2><ol>'
    reversed_ids={str(e[2])for e in h['events']if e[1]=='balik'}
    for eid,kind,source,day,amount,business,journal in h['events']:
        body+='<li>'+escape(({'buat':'Dokumen dibuat','dp':'DP pemasok','akui':'Perolehan diakui','alokasi':'DP dialokasikan','bayar':'Pembayaran utang','balik':'Pembalik'}.get(kind,kind))if ui.formal()else kind)+' · '+escape(ui.day(day))+' · '+money(amount)+' · '+escape(business)
        if journal:
            body+=' · <a href="'+domain.BASE+'/'+str(ident)+'/jurnal/'+str(eid)+'">Lihat jurnal</a>'
            if kind=='akui'and h.get('has_depreciation_plan')and str(eid)not in reversed_ids:
                body+='<span class="asset-note"> · Pembalik pengakuan ditahan: sudah menjadi dasar rencana penyusutan. Penghentian tidak membatalkan rencana.</span>'
            elif kind!='balik'and str(eid)not in reversed_ids:body+=' · <a href="'+domain.BASE+'/'+str(ident)+'/form/balik?asal='+str(eid)+'">Balik kejadian ini</a>'
        body+='</li>'
    return page(h['nama'],body+'</ol></section>',active)


@router.get(domain.BASE+'/{ident}/jurnal/{event}')
def journal(request:Request,ident:UUID,event:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:
        load(c,ident)
        rows=c.execute('SELECT j.id,j.tanggal,b.akun,b.debit,b.kredit,n.nomor FROM lajur.event_nonstok_kandidat e JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(e.perusahaan_id,e.jurnal_id)JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)LEFT JOIN lajur.nomor_jurnal37 n ON(n.perusahaan_id,n.jurnal_id)=(j.perusahaan_id,j.id)WHERE e.perolehan_id=%s AND e.id=%s ORDER BY b.urutan',(ident,event)).fetchall()
    with web._principal(active,read_snapshot=True)as c:
        proof=c.execute("SELECT b.id,b.nomor,a.revisi FROM lajur.event_nonstok_kandidat e LEFT JOIN lajur.event_nonstok_kandidat src ON(src.perusahaan_id,src.id)=(e.perusahaan_id,e.asal_id)JOIN lajur.bukti_penerimaan_aset_kandidat b ON(b.perusahaan_id,b.id)=(e.perusahaan_id,coalesce(e.penerimaan_id,src.penerimaan_id))JOIN lajur.audit_penerimaan_aset_kandidat a ON(a.perusahaan_id,a.id)=(e.perusahaan_id,coalesce(e.penerimaan_audit_id,src.penerimaan_audit_id))WHERE e.perolehan_id=%s AND e.id=%s",(ident,event)).fetchone()
    if not rows:raise HTTPException(404,'Jurnal tidak ditemukan.')
    proof_link=('<p><a href="/pembelian-aset/'+str(ident)+'/bukti/'+str(proof[0])+'">Bukti '+escape(proof[1])+' · revisi tersimpan '+str(proof[2])+'</a></p>')if proof else''
    body='<p><a href="'+domain.BASE+'/'+str(ident)+'">Kembali ke pembelian aset</a></p><p>Nomor jurnal '+escape(rows[0][5]or'Belum terverifikasi')+' · '+ui.day(rows[0][1])+'</p><section class="panel">'+proof_link
    body+=ui.journal_table([(account,debit,credit)for jid,day,account,debit,credit,number in rows],caption='Jurnal pembelian aset',key=str(event))
    return page('Jurnal pembelian aset',body+'</section>',active)


def editor(request,active,h,action,*,v=None,snap=None,error='',code=200,uncertain=False):
    v=v or {};event=v.get('event',str(uuid4()));key=v.get('permintaan',str(uuid4()));fp=v.get('fingerprint','');source=v.get('asal','')
    body='<p><a href="'+domain.BASE+'/'+str(h['id'])+'">Kembali ke pembelian aset</a></p><section class="panel asset-form">'
    if error:body+='<p role="alert">'+escape(error)+'</p>'
    if uncertain:body+='<p role="status">Hasil belum pasti. Pertahankan request ini.</p><a href="'+domain.BASE+'/status/'+key+'">Periksa hasil request</a>'
    body+='<form method="post" action="'+domain.BASE+'/'+str(h['id'])+'/aksi/'+action+'">'+web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(active)
    for k,value in [('permintaan',key),('event',event),('fingerprint',fp),('asal',source)]:body+='<input type="hidden" name="'+k+'" value="'+escape(value,quote=True)+'">'
    body+='<fieldset'+(' disabled'if uncertain else'')+'>'+DATE_STYLE
    labels=dict(tanggal='Tanggal pencatatan',jumlah='Jumlah pokok rupiah (tanpa pemisah ribuan)',akun_kas='Kode rekening kas/bank',bukti='Referensi bukti kejadian',nomor_tagihan='Nomor invoice pokok',tanggal_tagihan='Tanggal invoice',dp_sumber='ID DP sumber')
    for k in domain.FIELDS[action]:
        if k in ('tanggal','tanggal_tagihan'):body+=date_field(k,labels[k],v.get(k,''),prefix='aset',help_id='nonstok-date-help')
        elif k=='scope_pajak':
            text='Tagihan ini tidak memuat PPN, biaya, atau bunga'if ui.formal()else'Fixture pokok terpisah; bukan bebas PPN'
            body+='<label>Komponen tagihan<select name="scope_pajak" required><option value="">Pilih sesuai tagihan</option><option value="tanpa_ppn_biaya_bunga"'+(' selected'if v.get(k)=='tanpa_ppn_biaya_bunga'else'')+'>'+text+'</option></select></label>'
        elif k=='penerimaan_id':
            body+='<label>Bukti serah terima diterima<select name="penerimaan_id" required><option value="">Pilih bukti yang telah direview</option>'+''.join('<option value="'+str(i)+'"'+(' selected'if str(i)==v.get(k)else'')+'>'+escape(n)+' · '+ui.day(d)+' · revisi '+str(rev)+'</option>'for i,n,d,rev in h['proof_choices'])+'</select></label>'
        elif k in ('akun_kas','dp_sumber'):
            choices=h['cash_choices']if k=='akun_kas'else[dict(value=str(i),label=b+' · '+ui.day(d)+' · tersedia '+money(n))for i,b,d,n in h['dp_choices']if n>0]
            body+='<label>'+('Rekening kas/bank'if k=='akun_kas'else'Bukti DP sumber')+'<select name="'+k+'" required><option value="">Pilih sumber yang sah</option>'+''.join('<option value="'+escape(str(o['value']),quote=True)+'"'+(' selected'if str(o['value'])==v.get(k)else'')+'>'+escape(o['label'])+'</option>'for o in choices)+'</select></label>'
        elif k in ('bunga','biaya')and ui.formal():body+='<input type="hidden" name="'+k+'" value="0">'
        elif k in ('bunga','biaya'):body+='<label>'+('Bunga'if k=='bunga'else'Biaya')+' dalam scope fixture (isi 0 hanya bila terverifikasi)<input name="'+k+'" value="'+escape(v.get(k,''),quote=True)+'" required></label>'
        else:body+='<label>'+('Referensi bukti aset diterima/dikuasai'if k=='bukti'and action=='akui'else labels[k])+'<input name="'+k+'" value="'+escape(v.get(k,''),quote=True)+'" maxlength="240" required></label>'
    body+='<p id="nonstok-date-help">Tanggal eksplisit; tidak mengisi tanggal mulai buku maupun fiskal.</p>'+DATE_SCRIPT
    if snap:
        body+='<section aria-live="polite"><h2>Pratinjau — belum dibukukan</h2><p>Pokok '+money(snap['jumlah'])+' · tanggal '+escape(ui.day(snap['tanggal']))+'</p>'
        if action!='balik':body+='<p>Debit '+escape(snap['debit'])+' / Kredit '+escape(snap['kredit'])+'</p>'
        else:body+='<p>Pembalik eksak jurnal sumber pada tanggal asal. Histori dipertahankan.</p>'
        body+='</section>'
    body+='<div class="actions"><button name="aksi" value="pratinjau">Tinjau dampak</button><button name="aksi" value="simpan"'+(''if snap and gate.writable()else' disabled')+'>'+('Simpan dan bukukan'if ui.formal()else'Catat ke jurnal sintetis')+'</button></div></fieldset>'
    if uncertain:
        for k in domain.FIELDS[action]:body+='<input type="hidden" name="'+k+'" value="'+escape(v.get(k,''),quote=True)+'">'
        body+='<button name="aksi" value="simpan">Retry isian dan request yang sama</button>'
    return page(LABELS[action],ui.protect(body+'</form></section>',uncertain),active,code)


@router.get(domain.BASE+'/{ident}/form/{action}')
def form(request:Request,ident:UUID,action:str,asal:str=''):
    active=session(request,financial=True)
    if action not in domain.FIELDS:raise HTTPException(404,'Tindakan tidak tersedia.')
    with web._principal(active,read_snapshot=True)as c:h=load(c,ident)
    notice=''
    if h.get('has_depreciation_plan'):
        if action=='balik'and any(str(e[0])==asal and e[1]=='akui'for e in h.get('events',[])):notice=PLAN_HOLD
        elif action=='akui':notice='Pengakuan pengganti belum tersedia untuk aset yang sudah memiliki rencana penyusutan. Penghentian tidak membuka koreksi.'
    return editor(request,active,h,action,v=dict(asal=asal),error=notice)


@router.post(domain.BASE+'/{ident}/aksi/{action}')
def save(request:Request,ident:UUID,action:str,data=Depends(browser_form)):
    active=session(request,financial=True);raw=ui.submitted(data,request,active)
    if action not in domain.FIELDS:raise HTTPException(404,'Tindakan tidak tersedia.')
    try:v,payload=domain.parse(data,action)
    except domain.Invalid as exc:
        with web._principal(active,read_snapshot=True)as c:h=load(c,ident)
        return editor(request,active,h,action,v=raw,error=str(exc),code=422)
    web._csrf(request,active,v['csrf']);web._check_company(active,UUID(v['company']))
    attempted=False;h=None
    try:
        with web._principal(active,read_snapshot=v['aksi']=='pratinjau')as c:
            h=load(c,ident)
            if v['aksi']=='pratinjau':
                snap,fp=domain.preview(c,ident,v,payload,action);v['fingerprint']=fp
                return editor(request,active,h,action,v=v,snap=snap)
            if not gate.writable():return editor(request,active,h,action,v=v,error='Penyimpanan kandidat belum aktif.',code=503)
            existing=domain.known(c,ident,active[0],v,payload,action)
            attempted=not existing
            result=existing or domain.store(c,ident,v,payload,action)
        return RedirectResponse(domain.BASE+'/'+str(ident),303)
    except (domain.Invalid,psycopg.Error)as exc:
        if isinstance(exc,psycopg.errors.NoDataFound):raise HTTPException(404,'Sumber tidak ditemukan.')from None
        uncertain=isinstance(exc,psycopg.OperationalError)and attempted
        if h is None:h=dict(id=ident,cash_choices=[],dp_choices=[],proof_choices=[])
        text=('Hasil belum pasti; periksa request yang sama.'if uncertain else'Skenario ditahan. Periksa bukti, pengakuan, saldo, akun, pajak/charges dan periode; tinjau ulang. Isian dipertahankan.')
        if not uncertain and h.get('has_depreciation_plan'):
            if action=='balik'and any(str(e[0])==v.get('asal')and e[1]=='akui'for e in h.get('events',[])):text=PLAN_HOLD+' Isian dipertahankan.'
            elif action=='akui':text='Pengakuan pengganti belum tersedia untuk aset yang sudah memiliki rencana penyusutan. Penghentian tidak membuka koreksi. Isian dipertahankan.'
        return editor(request,active,h,action,v=v,error=text,code=503 if uncertain else 409,uncertain=uncertain)



def formal_purchase_actions(h,writable):
    b=h['saldo'];ready=h.get('profile_ready')is True
    eligible={'dp':not b['akui_aktif'],'akui':not b['akui_aktif']and not h.get('has_depreciation_plan')and bool(h['tiba'])and bool(h['proof_choices']),
        'alokasi':bool(b['akui_aktif']and b['utang']>0 and b['dp']>0),'bayar':bool(b['akui_aktif']and b['utang']>0)}
    reasons={'dp':'Sesudah perolehan diakui, gunakan pembayaran utang.','akui':'Perlu kedatangan dan bukti penguasaan yang diterima; pengakuan hanya sekali.',
        'alokasi':'Perlu DP tersedia serta utang yang belum lunas.','bayar':'Perlu pengakuan aktif dan sisa utang.'}
    if h.get('has_depreciation_plan'):reasons['akui']='Sudah ada rencana penyusutan; pengakuan pengganti belum tersedia.'
    body='';unavailable=[]
    if not ready:body+='<p role="note">'+escape(h.get('profile_hold')or'Lengkapi pemetaan akun aset sebelum mencatat keuangan.')+'</p>'
    for action in('dp','akui','alokasi','bayar'):
        if ready and writable and eligible[action]:body+='<a class="action" href="'+domain.BASE+'/'+str(h['id'])+'/form/'+action+'">'+LABELS[action]+'</a>'
        else:unavailable.append('<li>'+LABELS[action]+' — '+escape(reasons[action]if not eligible[action]else'Pemetaan akun belum lengkap.'if not ready else'Penyimpanan sedang dinonaktifkan.')+'</li>')
    if ready and writable and b['dp']>0 and os.getenv('LAJUR_SUPPLIER_MONEY71_ENABLED')=='1':
        body+='<a class="action" href="/pembelian/penyelesaian/uangsupplier/baru/advance_refund?'+escape(urlencode({'supplier':h['pemasok'],'owner':h['id'],'from':domain.BASE+'/'+str(h['id'])}))+'">Terima sisa DP</a>'
    return body+('<details><summary>Aksi yang belum tersedia</summary><ul>'+''.join(unavailable)+'</ul></details>'if unavailable else'')
