"""Manual review/posting UI for an isolated synthetic ledger adapter only."""
from html import escape
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Request,Depends,HTTPException
from fastapi.responses import RedirectResponse
from . import aset_susut_posting as domain,aset_susut_posting_gate as gate,web
from .aset_susut_web import money
from .produk_web import browser_form
router=APIRouter()
def base(asset):return '/aset-tetap/'+str(asset)+'/posting-buku-fixture'
def session(request):
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    active=web._session(request)
    with web._principal(active,read_snapshot=True)as c:
        if not gate.ready(c):raise HTTPException(503,'Adapter posting fixture belum siap; tidak ada perubahan.')
    return active

def page(title,body,active,status=200):
    result=web._page(title,'<p class="asset-note">Fixture sintetis terisolasi. Review Finance simulasi bukan persetujuan HMU. Buku dan fiskal terpisah; tidak ada mulai otomatis atau Jeda/Lanjut.</p>'+body,active);result.status_code=status;return result

def entry_form(request,active,asset,action,values,body,*,error='',uncertain=False,status=200):
    v=values.copy();v.setdefault('event',str(uuid4()));v.setdefault('permintaan',str(uuid4()))
    if error:body='<p role="alert">'+escape(error)+'</p>'+body
    if uncertain:body='<p>Hasil belum pasti; jangan membuat request baru.</p><a href="'+base(asset)+'/status/'+v['permintaan']+'">Periksa hasil request yang sama</a>'+body
    html='<form method="post" action="'+base(asset)+'/aksi/'+action+'">'+web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(active)
    for name in('event','permintaan','fingerprint'):
        html+='<input type="hidden" name="'+name+'" value="'+escape(v[name],quote=True)+'">'
    html+='<fieldset'+(' disabled'if uncertain or not gate.writable()else'')+'>'+body+'</fieldset>'
    if uncertain:
        fields=domain.REVIEW_FIELDS if action=='review'else('periode',)
        for name in fields:
            if name!='fingerprint':html+='<input type="hidden" name="'+name+'" value="'+escape(v.get(name,''),quote=True)+'">'
    html+='<button'+(''if gate.writable()else' disabled')+'>'+('Retry request yang sama'if uncertain else'Simpan review simulasi'if action=='review'else'Bukukan periode ke jurnal fixture')+'</button></form>'
    return page('Review Finance simulasi'if action=='review'else'Posting penyusutan buku fixture','<p><a href="'+base(asset)+'">Riwayat dan rekonsiliasi</a></p>'+html,active,status)

def review_body(snapshot,v):
    b=snapshot['binding'];p=b['plan'];ready=b['aset']['tanggal_siap'];manual=b['aktivasi_manual']['waktu']
    body='<p>Tanggal siap faktual: '+ready+' · pengakuan: '+p['tanggal_pengakuan']+' · mulai usulan: '+p['tanggal_mulai']+'</p><p>Aktivasi manual dicatat pada '+manual+'. Waktu aktivasi tidak diubah menjadi tanggal historis.</p>'
    if ready!=p['tanggal_mulai']:body+='<p role="status">Tanggal mulai berbeda dari kesiapan. Perlu peninjauan Finance; jangan posting atau menggeser tanggal diam-diam.</p>'
    body+='<p>Basis '+money(p['basis'])+' · metode '+escape(p['konfigurasi']['metode'])+' · umur '+p['konfigurasi']['umur_bulan']+' bulan · residu '+money(int(p['konfigurasi']['residu']))+' · akun '+b['profil']['akun_beban']+'/'+b['profil']['akun_akumulasi']+'</p><input type="hidden" name="revisi" value="'+escape(v['revisi'],quote=True)+'">'
    for name,label,option,text in [('kebijakan','Kebijakan yang ditinjau','fixture_garis_lurus_bulan_penuh','Garis lurus/bulan penuh — fixture'),('konfirmasi_tanggal','Review tanggal efektif dan kesiapan','ditinjau_fixture','Sudah ditinjau pada fixture'),('konfirmasi_aktivasi','Review aktivasi manual dan periode lampau','ditinjau_fixture','Sudah ditinjau pada fixture')]:
        body+='<label>'+label+'<select name="'+name+'" required><option value="">Pilih eksplisit</option><option value="'+option+'"'+(' selected'if v.get(name)==option else'')+'>'+text+'</option></select></label>'
    for name,label in [('referensi','Referensi review/otorisasi sintetis'),('alasan','Alasan keputusan tanggal dan kebijakan')]:body+='<label>'+label+'<input name="'+name+'" value="'+escape(v.get(name,''),quote=True)+'" maxlength="240" required></label>'
    return body

def posting_body(snap,v):
    return '<p>Periode '+v['periode']+' · tanggal pembukuan fixture '+snap['tanggal_buku']+' · jumlah '+money(snap['jumlah'])+'</p><p>Debit '+snap['binding']['profil']['akun_beban']+' / Kredit '+snap['binding']['profil']['akun_akumulasi']+'</p><p>Akumulasi aktual sebelum '+money(snap['akumulasi_sebelum'])+' · nilai buku setelah '+money(snap['nilai_buku_setelah'])+'</p><p>Pratinjau belum dibukukan. Konvensi fixture memakai akhir bulan yang dipilih; tanggal tidak digeser.</p><input type="hidden" name="periode" value="'+v['periode']+'">'

@router.get('/aset-tetap/{asset}/posting-buku-fixture')
def detail(request:Request,asset:UUID):
    active=session(request)
    try:
        with web._principal(active,read_snapshot=True)as c:
            state=domain.reconciliation(c,asset);reviews=c.execute('SELECT id,revisi,pengguna_id,waktu FROM lajur.review_susut_posting_kandidat WHERE aset_id=%s ORDER BY revisi',(asset,)).fetchall()
    except(domain.Invalid,psycopg.errors.NoDataFound)as exc:return page('Posting ditahan','<p role="alert">Perlu aktivasi manual, pengakuan dan kebijakan yang sah. Tidak ada entry dibuat.</p>',active,409)
    p=state['state']['plan'];body='<p><a href="/aset-tetap/'+str(asset)+'/penyusutan-buku">Rencana dan pratinjau jadwal</a></p>'
    if p:
        body+='<p>Mulai efektif usulan '+p['tanggal_mulai']+' · siap '+p['tanggal_siap']+' · pengakuan '+p['tanggal_pengakuan']+'</p>'
        if p['tanggal_mulai']!=p['tanggal_siap']:body+='<p role="status">Selisih tanggal siap dan mulai memerlukan peninjauan Finance. Tanggal tidak disesuaikan otomatis.</p>'
        body+='<a href="'+base(asset)+'/review">Tinjau Finance simulasi — fixture</a>'
    else:body+='<p>Belum diaktifkan manual; tidak ada entry penyusutan.</p>'
    if state['held']:body+='<p role="alert">'+escape(state['held'])+'</p>'
    body+='<h2>Saldo aktual dari jurnal</h2><p>'+('Akumulasi dibukukan 'if state['clean']else'Akumulasi entry belum tervalidasi ')+money(state['actual']['total'])+' · nilai buku aktual '+(money(state['nilai_buku_aktual'])if state['nilai_buku_aktual']is not None else'Perlu rekonsiliasi'if p else'Belum ditetapkan')+'</p><p>Rekonsiliasi '+('sesuai'if state['clean']else'ditahan/perlu tinjau')+'</p><ol>'
    for j in state['journals']:body+='<li>'+j['periode']+' · '+money(j['jumlah'])+' · <a href="'+base(asset)+'/jurnal/'+str(j['jurnal'])+'">Jurnal asli</a> · '+('seimbang dan cocok jadwal'if j['seimbang']and j['cocok_jadwal']else'perlu tinjau')+'</li>'
    from . import aset_susut_koreksi_gate
    if aset_susut_koreksi_gate.enabled():body+='<p><a href="/aset-tetap/'+str(asset)+'/koreksi-buku-fixture">Koreksi dan pembalik buku fixture</a></p>'
    if state.get('needs_plan_review'):body+='<p role="status">'+('Jurnal bersih telah direkonsiliasi; jadwal perlu review setelah koreksi.'if state['clean']else'Rekonsiliasi koreksi ditahan; saldo entry belum tervalidasi.')+' Posting baru ditahan.</p>'
    body+='</ol><h2>Review tersimpan</h2><ol>'+''.join('<li>Versi '+str(rev)+' · '+str(actor)+' · '+escape(str(when))+'</li>'for ident,rev,actor,when in reviews)+'</ol>'
    if p:body+='<form method="get" action="'+base(asset)+'/periode"><label>Periode buku (YYYY-MM)<input name="periode" placeholder="YYYY-MM" required></label><button>Tinjau periode</button></form>'
    return page('Posting buku fixture — riwayat dan rekonsiliasi',body,active)

@router.get('/aset-tetap/{asset}/posting-buku-fixture/review')
def review(request:Request,asset:UUID):
    active=session(request)
    try:
        with web._principal(active,read_snapshot=True)as c:snapshot=domain.review_preview(c,asset)
    except psycopg.Error:return page('Review ditahan','<p>Aktivasi manual/sumber/kebijakan belum lengkap. Tidak ada posting.</p>',active,409)
    v=dict(fingerprint=snapshot['fingerprint'],revisi=str(snapshot['revisi']))
    return entry_form(request,active,asset,'review',v,review_body(snapshot,v))

@router.get('/aset-tetap/{asset}/posting-buku-fixture/periode')
def preview(request:Request,asset:UUID,periode:str=''):
    active=session(request)
    try:
        month=domain.period(periode)
        with web._principal(active,read_snapshot=True)as c:snap,fp=domain.posting_preview(c,asset,month)
    except(domain.Invalid,psycopg.Error):return page('Periode ditahan','<p role="alert">Posting ditahan. Periksa review Finance/tanggal efektif, jatuh tempo, periode terbuka, urutan, penghentian dan rekonsiliasi. Tidak ada entry dibuat.</p><a href="'+base(asset)+'">Riwayat dan review</a>',active,409)
    v=dict(periode=periode,fingerprint=fp);return entry_form(request,active,asset,'posting',v,posting_body(snap,v))

@router.get('/aset-tetap/{asset}/posting-buku-fixture/status/{key}')
def receipt(request:Request,asset:UUID,key:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:
        row=c.execute('SELECT id FROM lajur.entry_susut_kandidat WHERE(aset_id,permintaan_id)=(%s,%s)UNION ALL SELECT id FROM lajur.review_susut_posting_kandidat WHERE(aset_id,permintaan_id)=(%s,%s)',(asset,key,asset,key)).fetchall()
    return page('Hasil request buku','<p>'+('Tersimpan; jangan membuat ulang.'if row else'Belum ditemukan; pertahankan request dan isian yang sama.')+'</p><a href="'+base(asset)+'">Riwayat dan rekonsiliasi</a>',active)

@router.get('/aset-tetap/{asset}/posting-buku-fixture/jurnal/{ident}')
def journal(request:Request,asset:UUID,ident:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:
        r=c.execute('SELECT tanggal,jumlah,review_id,waktu FROM lajur.entry_susut_kandidat WHERE(aset_id,id)=(%s,%s)',(asset,ident)).fetchone()
        if not r:raise HTTPException(404,'Jurnal tidak ditemukan.')
        rows=c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(ident,)).fetchall()
    body='<p><a href="'+base(asset)+'">Riwayat dan rekonsiliasi</a></p><p>Jurnal asli '+str(ident)+' · tanggal buku '+str(r[0])+' · waktu tindakan '+escape(str(r[3]))+' · review '+str(r[2])+'</p><table><caption>Jurnal buku fixture</caption><thead><tr><th>Akun</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>'+''.join('<tr><td>'+a+'</td><td>'+money(d)+'</td><td>'+money(k)+'</td></tr>'for a,d,k in rows)+'</tbody></table>'
    return page('Jurnal penyusutan buku fixture',body,active)

@router.post('/aset-tetap/{asset}/posting-buku-fixture/aksi/{action}')
def save(request:Request,asset:UUID,action:str,data=Depends(browser_form)):
    active=session(request)
    try:v=domain.parse(data,action)
    except domain.Invalid as exc:raise HTTPException(422,str(exc))from None
    web._csrf(request,active,v['csrf']);web._check_company(active,UUID(v['company']))
    if not gate.writable():return entry_form(request,active,asset,action,v,'<p>Write belum aktif; isian dipertahankan.</p>'+retry_fields(v,action),status=503)
    try:
        with web._principal(active)as c:
            if action=='review':domain.save_review(c,asset,v)
            else:domain.post(c,asset,v)
    except psycopg.Error as exc:
        uncertain=isinstance(exc,psycopg.OperationalError)
        return entry_form(request,active,asset,action,v,retry_fields(v,action),error='Hasil belum pasti; periksa receipt.'if uncertain else'Tindakan ditahan; isian/request tetap. Tinjau ulang perubahan, jangan geser tanggal.',uncertain=uncertain,status=503 if uncertain else 409)
    return RedirectResponse(base(asset),303)

def retry_fields(v,action):
    fields=domain.REVIEW_FIELDS if action=='review'else('periode',)
    return ''.join('<label>'+escape(k)+'<input readonly name="'+k+'" value="'+escape(v[k],quote=True)+'"></label>'for k in fields if k!='fingerprint')
