"""Dedicated asset-purchasing candidate entry; isolated synthetic scope only."""
from html import escape
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import aset_nonstok as domain,aset_nonstok_gate as gate,web
from .aset_register_web import STYLE
from .produk_web import browser_form
from .isian_tanggal import field as date_field,STYLE as DATE_STYLE,SCRIPT as DATE_SCRIPT

router=APIRouter();LABELS=dict(dp='Catat DP pemasok',akui='Akui perolehan pokok',alokasi='Alokasikan DP',bayar='Catat pembayaran pokok',balik='Balik kejadian')


def money(n):
    n=int(n);whole,cents=divmod(abs(n),100)
    return ('−'if n<0 else'')+'Rp'+f'{whole:,}'.replace(',','.')+(','+f'{cents:02}'if cents else'')


def session(request,*,financial=False):
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    active=web._session(request)
    with web._principal(active,read_snapshot=True)as c:
        if not(gate.ready(c)if financial else gate.operational_ready(c)):raise HTTPException(503,'Kandidat nonstok belum siap. Tidak ada perubahan.')
    return active


def page(title,body,active,status=200):
    result=web._page(title,STYLE+'<style>.asset-facts a{display:inline-block}</style><p class="asset-note">Kandidat terisolasi · data sintetis · hanya pokok IDR. Pajak/bunga/biaya belum menjadi kebijakan HMU; tidak dianggap bebas PPN. Pilihan penyusutan buku tidak menetapkan jadwal fiskal.</p>'+body,active)
    result.status_code=status;return result


def load(c,ident):
    item=domain.detail(c,ident)
    if not item:raise HTTPException(404,'Pembelian aset tidak ditemukan.')
    return item


@router.get(domain.BASE)
def listing(request:Request):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:
        rows=c.execute('SELECT h.id,a.nama,k.nama,h.jenis FROM lajur.perolehan_nonstok_kandidat h JOIN lajur.aset_register a ON(a.perusahaan_id,a.id)=(h.perusahaan_id,h.aset_id)JOIN lajur.kontak k ON(k.perusahaan_id,k.id)=(h.perusahaan_id,h.pemasok_id)ORDER BY a.nama,h.id').fetchall()
    body='<p><a class="action" href="'+domain.BASE+'/baru">Pembelian aset baru</a> · <a href="/aset-tetap">Register aset</a></p><section class="panel">'
    for ident,asset,supplier,kind in rows:body+='<article class="asset-card"><h2><a href="'+domain.BASE+'/'+str(ident)+'">'+escape(asset)+'</a></h2><p>'+escape(supplier)+' · '+('Pesanan pemasok'if kind=='pesanan'else'Pembelian langsung')+'</p></article>'
    from . import aset_penawaran_gate
    if aset_penawaran_gate.enabled():body+='<p><a href="/penawaran-aset">Penawaran pemasok aset</a></p>'
    return page('Pembelian Aset Tetap',body+('Belum ada pembelian aset.'if not rows else'')+'</section>',active)


@router.get(domain.BASE+'/baru')
def new(request:Request):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:
        assets=c.execute('SELECT id,nama FROM lajur.aset_register a WHERE NOT EXISTS(SELECT FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.aset_id)=(a.perusahaan_id,a.id))ORDER BY nama LIMIT 100').fetchall()
        suppliers=c.execute("SELECT id,nama FROM lajur.kontak WHERE aktif AND 'pemasok'=ANY(tipe)ORDER BY nama LIMIT 100").fetchall()
    ident=uuid4();body='<p><a href="'+domain.BASE+'">Pembelian aset</a></p><section class="panel"><p>Satu aset, satu pemasok, satu invoice pokok IDR. Pesanan bersifat nonposting; pembelian langsung tidak membuat pesanan rekaan.</p><form method="post" action="'+domain.BASE+'/'+str(ident)+'/buat">'+web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(active)+'<input type="hidden" name="permintaan" value="'+str(uuid4())+'">'
    for name,label,rows in [('aset','Informasi aset',assets),('pemasok','Pemasok',suppliers)]:
        body+='<label>'+label+'<select name="'+name+'" required><option value="">Pilih</option>'+''.join('<option value="'+str(i)+'">'+escape(n)+'</option>'for i,n in rows)+'</select></label>'
    body+='<label>Jalur pembelian<select name="jenis"><option value="pesanan">Pesanan pemasok</option><option value="langsung">Pembelian langsung</option></select></label><label>Tanggal pesanan (kosong untuk pembelian langsung)<input name="tanggal" placeholder="DD-MM-YYYY" maxlength="10"></label><label>Referensi dokumen yang ada<input name="referensi" maxlength="240" required></label><input type="hidden" name="mata_uang" value="IDR"><button'+(''if gate.writable()else' disabled')+'>Simpan dokumen nonposting</button></form></section>'
    return page('Pembelian aset baru',body,active)


@router.post(domain.BASE+'/{ident}/buat')
def create(request:Request,ident:UUID,data=Depends(browser_form)):
    active=session(request);expected={'csrf','company','permintaan','aset','pemasok','jenis','tanggal','referensi','mata_uang'};pairs=list(data.multi_items())
    if len(pairs)!=len(expected)or{k for k,v in pairs}!=expected or any(type(v)is not str for k,v in pairs):raise HTTPException(422,'Field pembelian tidak sesuai.')
    v=dict(pairs);web._csrf(request,active,v['csrf'])
    try:
        web._check_company(active,UUID(v['company']));asset,supplier,key=UUID(v['aset']),UUID(v['pemasok']),UUID(v['permintaan'])
        day=domain.parse_date(v['tanggal'])if v['tanggal']else None
    except ValueError:raise HTTPException(422,'Identitas atau tanggal dokumen tidak sesuai.')from None
    if not gate.writable():raise HTTPException(503,'Penyimpanan kandidat belum diaktifkan.')
    try:
        with web._principal(active)as c:c.execute('SELECT lajur.buat_perolehan_nonstok_kandidat(%s,%s,%s,%s,%s,%s,%s,%s)',(ident,key,asset,supplier,v['jenis'],day,v['referensi'],v['mata_uang']))
    except psycopg.Error as exc:
        uncertain=isinstance(exc,psycopg.OperationalError)
        body='<p role="alert">'+('Hasil dokumen belum pasti. Periksa request yang sama.'if uncertain else'Dokumen ditahan. Periksa sumber dan lingkup; isian dipertahankan.')+'</p><a href="'+domain.BASE+'/status/'+str(key)+'">Periksa hasil request</a><form method="post" action="'+domain.BASE+'/'+str(ident)+'/buat">'
        for k,value in v.items():body+='<input type="hidden" name="'+escape(k,quote=True)+'" value="'+escape(value,quote=True)+'">'
        body+='<button>Retry dokumen dan request yang sama</button></form>'
        return page('Hasil dokumen pembelian',body,active,503 if uncertain else 409)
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
        h=load(c,ident);financial_ok=gate.ready(c)
        from . import aset_susut
        book=aset_susut.display(c,h['aset'])
    source_quote=None
    from . import aset_penawaran_gate
    if aset_penawaran_gate.enabled():
        with web._principal(active,read_snapshot=True)as c:
            if aset_penawaran_gate.ready(c):
                row=c.execute('SELECT penawaran_id FROM lajur.asal_pesanan_aset_kandidat WHERE perolehan_id=%s',(ident,)).fetchone()
                source_quote=row[0]if row else None
    b=h['saldo'];body='<p><a href="'+domain.BASE+'">Pembelian Aset Tetap</a> · <a href="/aset-tetap/'+str(h['aset'])+'">Register aset terkait</a></p><section class="panel"><p>'+escape(h['supplier'])+' · '+('Pesanan'if h['jenis']=='pesanan'else'Pembelian langsung')+' · '+escape(h['referensi'])+'</p><div class="asset-states"><span>'+('Sudah tiba'if h['tiba']else'Belum tiba')+'</span><span>'+(escape(book['status'])if book else'Tanpa Penyusutan'if h['mode']=='tanpa'else'Belum Dimulai')+'</span></div><dl class="asset-facts">'
    for label,value in [('DP tersedia',money(b['dp'])),('Pokok aset diakui',money(b['aset'])),('Sisa utang pokok',money(b['utang'])if b['akui_aktif']else'Belum diakui'),('Kas keluar neto (pokok)',money(b['kas_keluar'])),('Invoice',h['invoice']or'Belum ada pengakuan'),('Mulai penyusutan',book['tanggal']if book else'Belum ditetapkan')]:body+='<div><dt>'+label+'</dt><dd>'+escape(value)+'</dd></div>'
    if h['recognized_proof']:
        proof_id,number,revision=h['recognized_proof'];body+='<div><dt>Bukti pengakuan tersimpan</dt><dd><a href="/pembelian-aset/'+str(ident)+'/bukti/'+str(proof_id)+'">'+escape(number)+' · revisi '+str(revision)+'</a></dd></div>'
    if source_quote:body+='<div><dt>Penawaran pemasok sumber</dt><dd><a href="/penawaran-aset/'+str(source_quote)+'">Buka dokumen dan riwayat penawaran</a></dd></div>'
    body+='</dl><div class="actions">'
    if book:body+='<a href="/aset-tetap/'+str(h['aset'])+'/penyusutan-buku">Rencana dan pratinjau buku</a>'
    if not h['tiba']:body+='<a href="/aset-tetap/'+str(h['aset'])+'/form/catat_tiba">Catat penerimaan logistik</a>'
    if financial_ok:
        for action in ('dp','akui','alokasi','bayar'):body+='<a class="action" href="'+domain.BASE+'/'+str(ident)+'/form/'+action+'">'+LABELS[action]+'</a>'
    else:body+='<p>Keuangan ditahan sampai integrasi ledger dan kebijakan terkait siap. Dokumen dan bukti nonposting tetap dapat dicatat.</p>'
    body+='<a class="action" href="/pembelian-aset/'+str(ident)+'/bukti">Bukti serah terima dan penguasaan</a>'
    body+='<a class="action" href="/pembelian-aset/'+str(ident)+'/validasi-bukti">Tinjau bukti dan tanggal — tanpa posting</a>'
    body+='</div><p>Pengakuan harus eksplisit dengan bukti penguasaan dan invoice. Penerimaan/pelunasan tidak memulai penyusutan.</p></section><section class="panel"><h2>Riwayat dan jurnal</h2><ol>'
    reversed_ids={str(e[2])for e in h['events']if e[1]=='balik'}
    for eid,kind,source,day,amount,business,journal in h['events']:
        body+='<li>'+escape(kind)+' · '+escape(str(day or''))+' · '+money(amount)+' · '+escape(business)
        if journal:
            body+=' · <a href="'+domain.BASE+'/'+str(ident)+'/jurnal/'+str(eid)+'">Lihat jurnal</a>'
            if kind!='balik'and str(eid)not in reversed_ids:body+=' · <a href="'+domain.BASE+'/'+str(ident)+'/form/balik?asal='+str(eid)+'">Balik kejadian ini</a>'
        body+='</li>'
    return page(h['nama'],body+'</ol></section>',active)


@router.get(domain.BASE+'/{ident}/jurnal/{event}')
def journal(request:Request,ident:UUID,event:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:
        load(c,ident)
        rows=c.execute('SELECT j.id,j.tanggal,b.akun,b.debit,b.kredit FROM lajur.event_nonstok_kandidat e JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(e.perusahaan_id,e.jurnal_id)JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)WHERE e.perolehan_id=%s AND e.id=%s ORDER BY b.urutan',(ident,event)).fetchall()
    with web._principal(active,read_snapshot=True)as c:
        proof=c.execute("SELECT b.id,b.nomor,a.revisi FROM lajur.event_nonstok_kandidat e LEFT JOIN lajur.event_nonstok_kandidat src ON(src.perusahaan_id,src.id)=(e.perusahaan_id,e.asal_id)JOIN lajur.bukti_penerimaan_aset_kandidat b ON(b.perusahaan_id,b.id)=(e.perusahaan_id,coalesce(e.penerimaan_id,src.penerimaan_id))JOIN lajur.audit_penerimaan_aset_kandidat a ON(a.perusahaan_id,a.id)=(e.perusahaan_id,coalesce(e.penerimaan_audit_id,src.penerimaan_audit_id))WHERE e.perolehan_id=%s AND e.id=%s",(ident,event)).fetchone()
    if not rows:raise HTTPException(404,'Jurnal tidak ditemukan.')
    caption=('<caption><a href="/pembelian-aset/'+str(ident)+'/bukti/'+str(proof[0])+'">Bukti '+escape(proof[1])+' · revisi tersimpan '+str(proof[2])+'</a></caption>')if proof else''
    body='<p><a href="'+domain.BASE+'/'+str(ident)+'">Kembali ke pembelian aset</a></p><p>Jurnal kanonis '+str(rows[0][0])+' · '+str(rows[0][1])+'</p><section class="panel"><table>'+caption+'<thead><tr><th>Akun</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>'
    for jid,day,account,debit,credit in rows:body+='<tr><td>'+escape(account)+'</td><td>'+money(debit)+'</td><td>'+money(credit)+'</td></tr>'
    return page('Jurnal pembelian aset',body+'</tbody></table></section>',active)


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
            body+='<label>Lingkup komponen<select name="scope_pajak"><option value="">Belum dipetakan — ditahan</option><option value="fixture_pokok_terpisah"'+(' selected'if v.get(k)=='fixture_pokok_terpisah'else'')+'>Fixture pokok terpisah; bukan bebas PPN</option></select></label>'
        elif k=='penerimaan_id':
            body+='<label>Bukti serah terima diterima<select name="penerimaan_id" required><option value="">Pilih bukti yang telah direview</option>'+''.join('<option value="'+str(i)+'"'+(' selected'if str(i)==v.get(k)else'')+'>'+escape(n)+' · '+str(d)+' · revisi '+str(rev)+'</option>'for i,n,d,rev in h['proof_choices'])+'</select></label>'
        elif k in ('akun_kas','dp_sumber'):
            choices=h['cash_choices']if k=='akun_kas'else[dict(value=str(i),label=b+' · '+str(d)+' · tersedia '+money(n))for i,b,d,n in h['dp_choices']if n>0]
            body+='<label>'+('Rekening kas/bank'if k=='akun_kas'else'Bukti DP sumber')+'<select name="'+k+'" required><option value="">Pilih sumber yang sah</option>'+''.join('<option value="'+escape(str(o['value']),quote=True)+'"'+(' selected'if str(o['value'])==v.get(k)else'')+'>'+escape(o['label'])+'</option>'for o in choices)+'</select></label>'
        elif k in ('bunga','biaya'):body+='<label>'+('Bunga'if k=='bunga'else'Biaya')+' dalam scope fixture (isi 0 hanya bila terverifikasi)<input name="'+k+'" value="'+escape(v.get(k,''),quote=True)+'" required></label>'
        else:body+='<label>'+('Referensi bukti aset diterima/dikuasai'if k=='bukti'and action=='akui'else labels[k])+'<input name="'+k+'" value="'+escape(v.get(k,''),quote=True)+'" maxlength="240" required></label>'
    body+='<p id="nonstok-date-help">Tanggal eksplisit; tidak mengisi tanggal mulai buku maupun fiskal.</p>'+DATE_SCRIPT
    if snap:
        body+='<section aria-live="polite"><h2>Pratinjau — belum dibukukan</h2><p>Pokok '+money(snap['jumlah'])+' · tanggal '+escape(snap['tanggal'])+'</p>'
        if action!='balik':body+='<p>Debit '+escape(snap['debit'])+' / Kredit '+escape(snap['kredit'])+'</p>'
        else:body+='<p>Pembalik eksak jurnal sumber pada tanggal asal. Histori dipertahankan.</p>'
        body+='</section>'
    body+='<div class="actions"><button name="aksi" value="pratinjau">Tinjau dampak</button><button name="aksi" value="simpan"'+(''if snap and gate.writable()else' disabled')+'>Catat ke jurnal sintetis</button></div></fieldset>'
    if uncertain:
        for k in domain.FIELDS[action]:body+='<input type="hidden" name="'+k+'" value="'+escape(v.get(k,''),quote=True)+'">'
        body+='<button name="aksi" value="simpan">Retry isian dan request yang sama</button>'
    return page(LABELS[action],body+'</form></section>',active,code)


@router.get(domain.BASE+'/{ident}/form/{action}')
def form(request:Request,ident:UUID,action:str,asal:str=''):
    active=session(request,financial=True)
    if action not in domain.FIELDS:raise HTTPException(404,'Tindakan tidak tersedia.')
    with web._principal(active,read_snapshot=True)as c:h=load(c,ident)
    return editor(request,active,h,action,v=dict(asal=asal))


@router.post(domain.BASE+'/{ident}/aksi/{action}')
def save(request:Request,ident:UUID,action:str,data=Depends(browser_form)):
    active=session(request,financial=True)
    try:v,payload=domain.parse(data,action)
    except domain.Invalid as exc:raise HTTPException(422,str(exc))from None
    web._csrf(request,active,v['csrf']);web._check_company(active,UUID(v['company']))
    attempted=False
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
        with web._principal(active,read_snapshot=True)as c:h=load(c,ident)
        text=('Hasil belum pasti; periksa request yang sama.'if uncertain else'Skenario ditahan. Periksa bukti, pengakuan, saldo, akun, pajak/charges dan periode; tinjau ulang. Isian dipertahankan.')
        return editor(request,active,h,action,v=v,error=text,code=503 if uncertain else 409,uncertain=uncertain)
