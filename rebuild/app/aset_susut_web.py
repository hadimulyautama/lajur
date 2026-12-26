"""Unwired synthetic manual book plan and pure preview. No posting actions."""
from html import escape
from . import aset_ui_web as ui
from datetime import date
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Request,Depends,HTTPException
from fastapi.responses import RedirectResponse
from . import aset_susut as domain,aset_susut_gate as gate,web,aset_susut_posting_gate,aset_projection110
from .aset_register_web import STYLE
from .produk_web import browser_form
from .isian_tanggal import field as date_field,STYLE as DATE_STYLE,SCRIPT as DATE_SCRIPT
router=APIRouter()
def base(asset):return '/aset-tetap/'+str(asset)+'/penyusutan-buku'
def session(request):
    ui.reset_formal()
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    active=web._session(request)
    with web._principal(active,read_snapshot=True)as c:
        if not gate.ready(c):raise HTTPException(503,'Rencana buku belum siap; tidak ada perubahan.')
        ui.bind_verified(c)
    return active

def page(title,body,active,status=200,*,activation=True):
    note=''if ui.formal()and not activation else('<p class="asset-note">Aktivasi dilakukan sekali. Setelah aktif, Sistem perusahaan membukukan penyusutan bulanan pada tanggal 20. Riwayat aktual berasal dari jurnal; pratinjau tetap estimasi.</p>'if ui.formal()else'<p class="asset-note">Kandidat sintetis · rencana buku dan pratinjau estimasi, bukan entri atau jurnal. Kebijakan HMU dan fiskal belum ditetapkan. Tiba, siap, pengakuan, dan mulai buku tetap terpisah.</p>')
    response=web._page(title,STYLE+note+ui.content_navigation(body),active);response.status_code=status;return response

def table(result):
    if ui.formal():return formal_table(result)
    rows=''.join('<tr><td>'+r['periode']+'</td><td>'+money(r['jumlah'])+'</td><td>'+money(r['akumulasi'])+'</td><td>'+money(r['nilai_buku'])+'</td><td>'+r.get('periode_status','Estimasi fixture')+'</td></tr>'for r in result['baris'])
    return '<p>'+escape(result['status'])+'</p><p>Tanggal mulai eksplisit: '+ui.day(result['mulai'])+'</p><div class="table-wrap"><table><caption>Pratinjau — belum dibukukan</caption><thead><tr><th>Periode</th><th>Estimasi penyusutan</th><th>Akumulasi estimasi</th><th>Nilai buku estimasi</th><th>Periode buku</th></tr></thead><tbody>'+rows+'</tbody></table></div><p>Total estimasi '+money(result['total'])+' · nilai akhir estimasi '+money(result['nilai_akhir'])+'</p>'
def money(minor):return 'Rp'+f'{minor//100:,}'.replace(',','.')+','+f'{minor%100:02}'

def editor(request,active,asset,state,action,*,v=None,error='',status=200,uncertain=False):
    if ui.formal():return formal_editor(request,active,asset,state,action,v=v,error=error,status=status,uncertain=uncertain)
    v=v or {};body='<p><a href="'+base(asset)+'">Rencana dan pratinjau buku</a></p>'
    if error:body+='<p role="alert">'+escape(error)+'</p>'
    key=v.get('permintaan',str(uuid4()));event=v.get('event',str(uuid4()))
    if uncertain:body+='<p>Periksa hasil dan pertahankan request yang sama.</p><a href="'+base(asset)+'/status/'+key+'">Periksa hasil request</a>'
    body+='<form method="post" action="'+base(asset)+'/aksi/'+action+'">'+web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(active)+'<input type="hidden" name="permintaan" value="'+escape(key,quote=True)+'"><input type="hidden" name="event" value="'+escape(event,quote=True)+'"><fieldset'+(' disabled'if uncertain or not gate.writable()else'')+'>'+DATE_STYLE
    if action=='mulai':
        body+='<label>Pengakuan aset sumber<select name="pengakuan_id" required><option value="">Pilih pengakuan aktif berjejak</option>'+''.join('<option value="'+str(i)+'"'+(' selected'if v.get('pengakuan_id')==str(i)else'')+'>'+ui.day(d)+' · '+money(amount)+'</option>'for i,d,amount,o in state['sources'])+'</select></label>'
        body+=date_field('mulai','Tanggal mulai buku',v.get('mulai',''),prefix='susut',help_id='susut-help')
        for name,label,options in [('metode','Metode buku',[('garis_lurus','Garis lurus — fixture')]),('prorata','Konvensi prorata',[('bulan_penuh','Bulan penuh mulai tanggal1 — fixture')]),('kebijakan','Lingkup aturan',[('buku_eksplisit','Input eksplisit fixture; belum kebijakan HMU')])]:
            body+='<label>'+label+'<select name="'+name+'" required><option value="">Pilih eksplisit</option>'+''.join('<option value="'+key+'"'+(' selected'if v.get(name)==key else'')+'>'+label+'</option>'for key,label in options)+'</select></label>'
        for name,label in [('umur_bulan','Umur manfaat (bulan)'),('residu','Nilai residu rupiah (tanpa pemisah ribuan)')]:body+='<label>'+label+'<input name="'+name+'" value="'+escape(v.get(name,''),quote=True)+'" required></label>'
    else:
        body+=date_field('efektif','Tanggal efektif penghentian',v.get('efektif',''),prefix='susut',help_id='susut-help')
        body+='<label>Kejadian penghentian<select name="kejadian" required><option value="">Pilih kejadian eksplisit</option><option value="penghentian_permanen"'+(' selected'if v.get('kejadian')=='penghentian_permanen'else'')+'>Pelepasan dengan bukti — fixture</option></select></label><label>Konvensi batas penghentian<select name="prorata" required><option value="">Pilih eksplisit</option><option value="batas_bulan"'+(' selected'if v.get('prorata')=='batas_bulan'else'')+'>Batas bulan — fixture</option></select></label><label>Referensi kejadian dan otorisasi<input name="referensi" value="'+escape(v.get('referensi',''),quote=True)+'" maxlength="240" required></label><p>Ini kontrak fixture, bukan pembuktian pelepasan produksi. Habis tersusut memerlukan bukti posting aktual; proyeksi tidak cukup. Tidak ada Jeda/Lanjut.</p>'
    body+='<label>Alasan tindakan<input name="alasan" value="'+escape(v.get('alasan',''),quote=True)+'" maxlength="240" required></label><p id="susut-help">Semua input eksplisit. Tidak mengisi dari tanggal tiba/siap/invoice. Fixture tanggal1 ditolak bila berbeda, tanpa pembulatan tanggal diam-diam.</p>'+DATE_SCRIPT+'</fieldset>'
    if uncertain:
        for key in domain.FIELDS[action]:body+='<input type="hidden" name="'+key+'" value="'+escape(v.get(key,''),quote=True)+'">'
    body+='<button'+(''if gate.writable()else' disabled')+'>'+('Retry request yang sama'if uncertain else domain.LABELS[action])+'</button></form>'
    return page(domain.LABELS[action],ui.protect(body,uncertain),active,status)

@router.get('/aset-tetap/{asset}/penyusutan-buku')
def detail(request:Request,asset:UUID):
    active=session(request)
    if ui.formal():return formal_detail(request,active,asset)
    with web._principal(active,read_snapshot=True)as c:
        try:
            state=domain.facts(c,asset);result=domain.preview(state);periods=c.execute('SELECT awal,akhir,terbuka FROM lajur.periode').fetchall()
            posted=set();journal_status_known=True
            if c.execute("SELECT to_regclass('lajur.entry_susut_kandidat')IS NOT NULL").fetchone()[0]:
                journal_status_known=c.execute("SELECT has_table_privilege(to_regclass('lajur.entry_susut_kandidat'),'SELECT')").fetchone()[0]
                if journal_status_known:posted={str(r[0])[:7]for r in c.execute('SELECT periode FROM lajur.entry_susut_kandidat WHERE aset_id=%s',(asset,))}
        except domain.Invalid as exc:
            return page('Rencana buku ditahan','<p role="alert">'+escape(str(exc))+'</p>',active,409)
    body='<p><a href="/aset-tetap/'+str(asset)+'">Detail aset</a></p><h2>'+escape(state['nama'])+'</h2><dl>'
    for label,value in [('Pilihan buku',state['mode']),('Tiba fisik',state['tiba']or'Belum dicatat'),('Siap digunakan',state['siap']or'Belum dicatat'),('Pengakuan aktif',', '.join(ui.day(s[1])for s in state['sources'])or'Belum ada'),('Mulai buku',(state['plan']or{}).get('tanggal_mulai','Belum ditetapkan')),('Fiskal','Terpisah; belum dipetakan')]:body+='<dt>'+label+'</dt><dd>'+escape(ui.day(value))+'</dd>'
    body+='</dl>'
    if aset_susut_posting_gate.enabled():body+='<p>Pratinjau bukan saldo aktual. <a href="/aset-tetap/'+str(asset)+'/posting-buku">Posting buku fixture dan rekonsiliasi jurnal</a></p>'
    else:body+='<p>Belum ada entri penyusutan; tabel di bawah hanya estimasi.</p>'
    stopped=any(a=='hentikan'for a,*_ in state['audit'])
    if result:
        for row in result['baris']:
            day=date.fromisoformat(row['periode']+'-01');states=[opened for start,end,opened in periods if start<=day<=end]
            row['periode_status']='Entry buku tersimpan — lihat rekonsiliasi'if row['periode']in posted else'Status jurnal perlu diverifikasi'if not journal_status_known else'Terbuka — belum dibukukan'if states==[True]else'Tertutup/belum tersedia — tidak diposting'
        if stopped:body+='<p>Penghentian permanen tercatat pada kontrak fixture. Tidak ada Lanjut; riwayat dan estimasi sebelumnya dipertahankan.</p>'
        if aset_susut_posting_gate.enabled():result['status']='Rencana estimasi; lihat riwayat jurnal untuk saldo aktual'
        body+=table(result)
        if not stopped:body+='<p><a href="'+base(asset)+'/form/hentikan">Tetapkan penghentian permanen</a></p>'
    elif state['mode']=='dengan'and state['siap']and len(state['sources'])==1:body+='<a class="action" href="'+base(asset)+'/form/mulai">Tetapkan mulai buku</a>'
    else:body+='<p>Mulai ditahan sampai pilihan Dengan, kesiapan faktual, dan pengakuan aktif berjejak lengkap.</p>'
    body+='<h2>Audit rencana (bukan entri penyusutan)</h2><ol>'+''.join('<li>'+domain.LABELS[a]+' · '+ui.history(p['data'])+' · pelaku '+str(actor)+' · '+escape(ui.day(when))+'</li>'for a,p,actor,when,i in state['audit'])+'</ol>'
    return page('Penyusutan buku — rencana dan pratinjau',body,active)

@router.get('/aset-tetap/{asset}/penyusutan-buku/form/{action}')
def form(request:Request,asset:UUID,action:str):
    active=session(request)
    if action not in domain.FIELDS:raise HTTPException(404,'Tindakan tidak tersedia.')
    with web._principal(active,read_snapshot=True)as c:
        try:
            state=domain.facts(c,asset)
            if ui.formal():state=formal_state(c,asset,state)
        except domain.Invalid as exc:raise HTTPException(404,str(exc))from None
    if ui.formal()and action=='mulai'and state['plan']is not None:return RedirectResponse(base(asset),303)
    if ui.formal()and action=='mulai'and(state['mode']=='tanpa'or aset_projection110.by_component(state['book'])):return page('Aktivasi tidak berlaku','<p>'+escape(formal_activation_hold(state))+'</p>'+adjustment_link(asset,state),active,409,activation=False)
    if ui.formal()and action=='hentikan'and state['plan']is None:return page('Penghentian belum tersedia','<p>Belum ada aktivasi penyusutan yang dapat dihentikan.</p>',active,409)
    return editor(request,active,asset,state,action)

@router.get('/aset-tetap/{asset}/penyusutan-buku/status/{key}')
def receipt(request:Request,asset:UUID,key:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:r=c.execute('SELECT id FROM lajur.audit_rencana_susut_kandidat WHERE(aset_id,permintaan_id)=(%s,%s)',(asset,key)).fetchone()
    return page('Hasil request rencana','<p>'+('Tersimpan; jangan membuat ulang.'if r else'Belum ditemukan; pertahankan request dan isian yang sama.')+'</p><a href="'+base(asset)+'">Buka rencana dan audit</a>',active)

@router.post('/aset-tetap/{asset}/penyusutan-buku/aksi/{action}')
def save(request:Request,asset:UUID,action:str,data=Depends(browser_form)):
    active=session(request)
    if ui.formal():return formal_save(request,active,asset,action,data)
    raw=ui.submitted(data,request,active)
    if action not in domain.FIELDS:raise HTTPException(404,'Tindakan tidak tersedia.')
    try:v,payload=domain.parse(data,action)
    except domain.Invalid as exc:
        with web._principal(active,read_snapshot=True)as c:state=domain.facts(c,asset)
        return editor(request,active,asset,state,action,v=raw,error=str(exc),status=422)
    web._check_company(active,UUID(v['company']));web._csrf(request,active,v['csrf'])
    # Rendering values are raw submitted text; parsed dates/minor units go only to SQL.
    raw=dict(data.multi_items());state={'sources':[]}
    if not gate.writable():return editor(request,active,asset,state,action,v=raw,error='Write belum aktif; isian tetap.',status=503)
    try:
        with web._principal(active)as c:state=domain.facts(c,asset);domain.store(c,asset,v,payload,action)
    except(domain.Invalid,psycopg.Error)as exc:
        uncertain=isinstance(exc,psycopg.OperationalError)
        return editor(request,active,asset,state,action,v=raw,error='Hasil belum pasti; periksa request yang sama.'if uncertain else'Rencana ditahan. Periksa pilihan, sumber, tanggal, periode, revisi dan kebijakan; isian tetap.',status=503 if uncertain else 409,uncertain=uncertain)
    return RedirectResponse(base(asset),303)


# Production63 rendering is selected only after the authenticated session has
# passed full63 metadata readiness. Legacy fixture handlers above remain intact.
def formal_state(c,asset,state=None):
    from . import aset_pengaturan62,aset_otomasi63
    state=dict(state or domain.facts(c,asset))
    config=aset_pengaturan62.facts(c,asset)
    state['profile']=config['profile'];state['account_choices']=config['choices']
    state['automation']=aset_otomasi63.status(c,asset)
    state['book']=aset_projection110.canonical(c,asset)
    return state


def formal_table(result,*,paginate=False):
    size=ui.list_size();number=ui.list_page('jadwal_page')if paginate else 1
    source=result['baris'];start=(number-1)*size;rows=source[start:start+size]
    html='<div class="table-wrap"><table data-record-list data-list-primary><caption>Estimasi jadwal — bukan saldo jurnal</caption><thead><tr><th>Tanggal buku</th><th>Estimasi bulanan</th><th>Akumulasi estimasi</th><th>Nilai buku estimasi</th></tr></thead><tbody>'
    for row in rows:
        cells=[escape(ui.day(row['tanggal_buku'])),money(row['jumlah']),money(row['akumulasi']),money(row['nilai_buku'])]
        html+=ui.mobile.record_row(cells,labels=('Tanggal buku','Estimasi bulanan','Akumulasi estimasi','Nilai buku estimasi'),row_key='estimasi:'+row['periode'])
    if not rows:html+='<tr><td colspan="4">Tidak ada periode sebelum batas penghentian.</td></tr>'
    html+='</tbody></table></div><p>Total estimasi '+money(result['total'])+' · nilai akhir estimasi '+money(result['nilai_akhir'])+'</p>'
    if paginate:
        from .list_paging import path
        html+=ui.controls(path(),number,start+size<len(source),count=len(source)-start,page_key='jadwal_page',label='Periode estimasi per halaman')
    elif len(source)>size:html+='<p>'+str(size)+' dari '+str(len(source))+' periode ditampilkan. Total mencakup seluruh jadwal; rincian berhalaman tersedia setelah aktivasi.</p>'
    return html+ui.mobile.SCRIPT


def activation_preview(result=None,error=''):
    ready=result is not None and not result.get('aktivasi_ditahan',False)and not error
    body='<section class="asset-note" data-asset-activation-preview data-activation-ready="'+('1'if ready else'0')+'" aria-live="polite"><h2>Dampak sebelum aktivasi</h2>'
    if error:body+='<p role="alert">'+escape(error)+'</p>'
    if result:
        body+='<p>Mulai yang dipilih '+escape(ui.day(result['mulai']))+' · tanggal buku pertama <strong>'+escape(ui.day(result['tanggal_buku_pertama']))+'</strong>.</p>'
        if result.get('mulai_setelah_tanggal_20'):body+='<p>Karena mulai sesudah tanggal 20, pembukuan pertama jatuh pada tanggal 20 bulan berikutnya. Tanggal mulai tidak diubah.</p>'
        if result.get('aktivasi_ditahan'):body+='<p role="alert">'+escape(result['alasan_aktivasi'])+'</p>'
        body+='<p>Garis lurus, jumlah penuh per bulan; tidak ada prorata harian. Pembulatan dituntaskan agar total tidak melebihi basis dikurangi residu.</p>'+formal_table(result)
    elif not error:body+='<p>Isi tanggal mulai, umur manfaat dan residu untuk melihat jadwal sebelum satu kali Aktivasi.</p>'
    return body+'</section>'


def formal_editor(request,active,asset,state,action,*,v=None,error='',status=200,uncertain=False,preview=None):
    v=dict(v or{});v.setdefault('permintaan',str(uuid4()));v.setdefault('event',str(uuid4()))
    source=state.get('sources',[]);profile=state.get('profile')or{};auto=state.get('automation')or{}
    if action=='mulai'and not v.get('pengakuan_id')and len(source)==1:v['pengakuan_id']=str(source[0][0])
    title='Aktifkan Penyusutan'if action=='mulai'else'Hentikan Penyusutan Permanen'
    body='<section class="panel asset-form"><p>'+escape(state.get('nama','Aset Tetap'))+'</p>'
    if error:body+='<p role="alert">'+escape(error)+'</p>'
    if uncertain:body+=ui.recovery(base(asset)+'/status/'+v['permintaan'])
    body+=ui.form_open(base(asset)+'/aksi/'+action,uncertain)+web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(active)
    for key in('permintaan','event'):body+='<input type="hidden" name="'+key+'" value="'+escape(v[key],quote=True)+'">'
    body+='<fieldset'+(' disabled'if uncertain or not gate.writable()else'')+'>'+DATE_STYLE
    if action=='mulai':
        if len(source)==1 and v.get('pengakuan_id')==str(source[0][0]):
            body+='<input type="hidden" name="pengakuan_id" value="'+escape(v.get('pengakuan_id',''),quote=True)+'"><p>Pengakuan sumber '+escape(ui.day(source[0][1]))+' · basis <strong>'+money(source[0][2])+'</strong>.</p>'
        else:
            previous=v.get('pengakuan_id','');unknown='<option value="'+escape(previous,quote=True)+'" selected>Pilihan semula — sumber perlu diperiksa</option>'if previous and not any(str(item[0])==previous for item in source)else''
            body+='<label>Pengakuan sumber<select name="pengakuan_id" required><option value="">Pilih pengakuan aktif</option>'+unknown+''.join('<option value="'+str(i)+'"'+(' selected'if previous==str(i)else'')+'>'+escape(ui.day(d))+' · '+money(amount)+'</option>'for i,d,amount,o in source)+'</select></label>'
        names={str(item['kode']):item['nama']for item in state.get('account_choices',[])}
        body+='<dl class="asset-facts">'
        for name,label in(('akun_beban','Beban penyusutan'),('akun_akumulasi','Akumulasi penyusutan')):
            code=profile.get(name);body+='<div><dt>'+label+'</dt><dd>'+escape((str(code)+' · '+names.get(str(code),''))if code else'Belum dipetakan')+'</dd></div>'
        body+='</dl><p>Metode garis lurus · jumlah penuh bulanan · pembukuan tanggal 20. Jadwal ini milik perusahaan, tidak bergantung pada akun pembuat.</p>'
        body+=date_field('mulai','Tanggal mulai penyusutan',v.get('mulai',''),prefix='susut',help_id='susut63-help')
        for key,value in(('metode','garis_lurus'),('prorata','bulan_penuh'),('kebijakan','buku_eksplisit')):body+='<input type="hidden" name="'+key+'" value="'+value+'">'
        body+='<label>Umur manfaat (bulan)<input type="number" name="umur_bulan" min="1" max="1200" step="1" value="'+escape(v.get('umur_bulan',''),quote=True)+'" required></label><label>Nilai residu (Rp, tanpa pemisah ribuan)<input name="residu" inputmode="decimal" value="'+escape(v.get('residu',''),quote=True)+'" required></label>'
        body+='<p id="susut63-help">Pembukuan pertama adalah tanggal 20 pada atau sesudah tanggal mulai. Aktivasi periode yang sudah lewat ditahan; tanggal tidak digeser otomatis.</p>'
    else:
        body+=date_field('efektif','Tanggal efektif penghentian',v.get('efektif',''),prefix='susut',help_id='susut63-help')
        for key,value in(('kejadian','penghentian_permanen'),('prorata','batas_jadwal')):body+='<input type="hidden" name="'+key+'" value="'+value+'">'
        body+='<label>Referensi kejadian<input name="referensi" maxlength="240" value="'+escape(v.get('referensi',''),quote=True)+'" required></label><p id="susut63-help">Tanggal tidak boleh mendahului tanggal mulai. Jurnal pada atau sesudah batas ini tidak dijadwalkan; penghentian yang berbenturan dengan jurnal aktual ditahan. Nilai buku tersisa tetap tercatat. Ini bukan pelepasan aset dari buku.</p>'
    body+='<label>'+('Dasar aktivasi'if action=='mulai'else'Alasan penghentian')+'<input name="alasan" maxlength="240" value="'+escape(v.get('alasan',''),quote=True)+'" required></label>'+DATE_SCRIPT
    if action=='mulai':
        body+=activation_preview(preview,error)
        body+='<p role="status" data-activation-preview-status></p><div class="actions"><button type="submit" formaction="'+base(asset)+'/pratinjau/mulai" data-activation-preview-button class="secondary">Tinjau dampak</button><button type="submit" data-activation-save'+(' disabled'if not preview or preview.get('aktivasi_ditahan')else'')+'>Aktifkan Penyusutan</button></div>'
    else:body+='<button data-asset-stop>Hentikan Penyusutan Permanen</button>'
    body+='</fieldset>'
    if uncertain:
        for key in domain.FIELDS[action]:body+='<input type="hidden" name="'+key+'" value="'+escape(v.get(key,''),quote=True)+'">'
        body+='<button>Kirim ulang isian dan permintaan yang sama</button>'
    body+='</form><p><a href="'+base(asset)+'">Batal</a></p></section>'
    if action=='mulai'and not uncertain:body+=ACTIVATION_PREVIEW_SCRIPT
    return page(title,ui.protect(body,uncertain),active,status)



def formal_activation_hold(state):
    if state.get('plan')is not None:return 'Rencana sudah tersimpan. Periksa jadwal dan riwayat; jangan membuat aktivasi kedua.'
    if state.get('mode')=='tanpa':return 'Aset ini Tanpa Penyusutan. Aktivasi tidak berlaku.'
    if state.get('mode')!='dengan':return 'Aset ini belum memilih Dengan Penyusutan.'
    book=state.get('book')
    # The asset-level writer still takes the first recognition as its basis.
    if aset_projection110.by_component(book):return 'Aset ini memakai jadwal per komponen. Mulai penyusutan melalui Penyesuaian aset dan komponen.'
    if book and book.get('unreadable'):return 'Buku aset belum terverifikasi, sehingga jalur aktivasinya belum dapat dipastikan.'
    if not state.get('siap')or len(state.get('sources',[]))!=1:return 'Aktivasi memerlukan kesiapan dan satu pengakuan sumber yang aktif.'
    profile=state.get('profile')or{}
    if not profile.get('akun_beban')or not profile.get('akun_akumulasi'):return 'Lengkapi akun beban dan akumulasi penyusutan pada Akun aset sebelum aktivasi.'
    auto=state.get('automation')or{}
    if auto.get('available')is not True or auto.get('status')!='belum_aktif':return 'Keterkaitan jadwal Sistem belum dapat dinyatakan siap untuk aktivasi baru. Periksa status otomasi.'
    return ''


def pending_requirements(c,asset,state):
    """What activation still lacks, read from the same state the activation checks."""
    from . import aset_register as register,aset_register_web as register_web
    root='/aset-tetap/'+str(asset);items=[]
    if(state.get('book')or{}).get('unreadable'):items.append('Buku aset belum terverifikasi; periksa pengakuan dan akun aset.')
    item=register.get(c,asset)
    if item and ui.formal():
        # An unreadable return projection is not proof of a return; the writer still decides.
        try:register._book_summaries(c,[item])
        except ValueError:item.pop('disposed_return',None)
    if item and item.get('disposed_return'):return ['Aset telah diretur; penyusutan baru tidak tersedia.']
    def step(action,label):return ' <a href="'+root+'/form/'+action+'">'+label+'</a>'if register_web.writable()else''
    if state['mode']!='dengan':items.append('Pilihan Dengan Penyusutan belum ditetapkan.'+step('ubah_info','Ubah informasi'))
    if not state['siap']:
        # Readiness is a fact the user records; arrival comes first, as on the asset card.
        items.append('Kesiapan penggunaan belum dicatat.'+step('catat_siap','Catat kesiapan')if state['tiba']else'Kedatangan dan kesiapan penggunaan belum dicatat.'+step('catat_tiba','Catat kedatangan'))
    count=len(state['sources'])
    if not count:items.append('Belum ada pengakuan aset aktif yang terverifikasi.')
    elif count>1:items.append('Ada '+str(count)+' pengakuan aset aktif; aktivasi memerlukan tepat satu.')
    profile=state['profile']or{};missing=[label for key,label in(('akun_beban','beban penyusutan'),('akun_akumulasi','akumulasi penyusutan'))if not profile.get(key)]
    if missing:items.append('Akun '+' dan '.join(missing)+' belum dipetakan. <a href="'+root+'/akun">Periksa akun aset</a>')
    return items


def adjustments_open():
    import os
    from . import period_control_startup
    return os.getenv('LAJUR_ASSET_ADJUSTMENT76_ENABLED')=='1'and period_control_startup.compiled_contract()


def adjustment_link(asset,state):
    book=state.get('book')or{}
    if not adjustments_open()or not aset_projection110.by_component(book)or book.get('disposed_return'):return ''
    return '<p><a href="/aset-tetap/'+str(asset)+'/penyesuaian">Penyesuaian aset dan komponen</a></p>'


def formal_detail(request,active,asset):
    with web._principal(active,read_snapshot=True)as c:
        context=ui.asset_context(c,asset)
        try:
            state=formal_state(c,asset);result=domain.preview(state)
            pending=pending_requirements(c,asset,state)if state['automation']['status']=='belum_aktif'and not state['plan']and state['mode']!='tanpa'and not aset_projection110.by_component(state['book'])else[]
        except domain.Invalid as exc:return page('Penyusutan ditahan',context+'<p role="alert">'+escape(str(exc))+'</p>',active,409)
    auto=state['automation'];parts=aset_projection110.by_component(state['book']);body=context+ui.schedule_panel(auto,state['book'],state['mode'])
    body+='<section class="panel"><h2>Kesiapan penyusutan</h2><dl class="asset-facts">'
    for label,value in(('Tiba fisik',state['tiba']),('Siap digunakan',state['siap']),*(()if parts or state['mode']=='tanpa'else(('Mulai pilihan pengguna',(state['plan']or{}).get('tanggal_mulai')),))):body+='<div><dt>'+label+'</dt><dd>'+escape(ui.day(value))+'</dd></div>'
    body+='</dl><p><a href="/aset-tetap/'+str(asset)+'/posting-buku">Riwayat pembukuan dan jurnal</a></p>'
    if state['mode']=='tanpa':pass
    elif parts:body+='<p>Mulai atau hentikan penyusutan per komponen.</p>'+adjustment_link(asset,state)
    elif auto['status']=='belum_aktif'and not state['plan']:
        if not pending:body+='<a class="action" href="'+base(asset)+'/form/mulai">Aktifkan Penyusutan</a>'
        else:body+='<h3>Belum dapat diaktifkan</h3><ul class="asset-pending">'+''.join('<li>'+x+'</li>'for x in pending)+'</ul>'
    elif state['plan']and not auto['jadwal_id']:body+='<p role="alert">Rencana tersimpan belum membuktikan aktivasi jadwal Sistem. Periksa keterkaitan jadwal sebelum melanjutkan.</p>'
    if not parts and auto['status']in('aktif','tertahan')and not auto['penghentian']and gate.writable():body+='<p><a href="'+base(asset)+'/form/hentikan">Hentikan permanen</a></p>'
    body+='</section>'
    if result and not parts:body+='<section class="panel"><h2>Estimasi jadwal</h2>'+formal_table(result,paginate=True)+'</section>'
    if parts and adjustments_open():
        from . import asset_adjustment_web
        body+=asset_adjustment_web.history_panel(active,state['book']['acquisition_id'],asset)
    body+='<section class="panel asset-history"><h2>'+('Riwayat aktivasi tingkat aset'if parts else'Riwayat aktivasi dan penghentian')+'</h2>'+('<ol>'if state['audit']else'<p>Belum ada riwayat aktivasi atau penghentian.</p>')
    for action,payload,actor,when,ident in state['audit']:body+='<li>'+('Aktivasi penyusutan'if action=='mulai'else'Penghentian permanen')+' · '+escape(ui.day(when))+' · pelaku <span class="asset-ref">'+escape(str(actor))+'</span>'+ui.history(payload['data'])+'</li>'
    return page('Penyusutan Aset',body+('</ol>'if state['audit']else'')+'</section>',active,activation=not parts and state['mode']!='tanpa')


@router.post('/aset-tetap/{asset}/penyusutan-buku/pratinjau/mulai')
def formal_preview(request:Request,asset:UUID,data=Depends(browser_form)):
    active=session(request)
    if not ui.formal():raise HTTPException(404,'Tidak tersedia.')
    raw=ui.submitted(data,request,active)
    state={'sources':[]}
    try:
        with web._principal(active,read_snapshot=True)as c:state=formal_state(c,asset)
    except psycopg.Error:return formal_editor(request,active,asset,state,'mulai',v=raw,error='Pratinjau belum dapat dimuat. Isian tetap; coba kembali tanpa membuat permintaan baru.',status=503)
    try:
        values,payload=domain.parse(data,'mulai')
        hold=formal_activation_hold(state)
        if hold:raise domain.Invalid(hold)
        result=domain.preview(state,payload)
    except domain.Invalid as exc:return formal_editor(request,active,asset,state,'mulai',v=raw,error=str(exc),status=422)
    return formal_editor(request,active,asset,state,'mulai',v=raw,preview=result)



class PlanRequestConflict(domain.Invalid):pass


def known_plan_request(c,asset,active,values,payload,action):
    """Recognize only the immutable, exact same human request in this tenant.

    This is a replay hint for presentation, never a replacement for the public
    SQL writer: even a known match must call it again under current authority.
    """
    row=c.execute("""SELECT id,aset_id,aksi,pengguna_id,payload
    FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,permintaan_id)=(%s,%s)""",
        (active[1],UUID(values['permintaan']))).fetchone()
    if row is None:return False
    expected=dict(aset=str(asset),aksi=action,data=payload)
    if(tuple(str(value)for value in row[:4]),row[4])!=(
        (str(UUID(values['event'])),str(asset),action,str(active[0])),expected):
        raise PlanRequestConflict('Permintaan sudah digunakan oleh pelaku, peristiwa atau isian lain. Periksa hasil permintaan semula; jangan membuat aktivasi baru.')
    return True


def formal_save(request,active,asset,action,data):
    raw=ui.submitted(data,request,active)
    if action not in domain.FIELDS:raise HTTPException(404,'Tindakan tidak tersedia.')
    state={'sources':[]};attempted=False;result=None
    try:
        values,payload=domain.parse(data,action)
        with web._principal(active,read_snapshot=True)as c:
            known=known_plan_request(c,asset,active,values,payload,action)
            if not known:state=formal_state(c,asset)
        if not known:
            if action=='mulai':
                hold=formal_activation_hold(state)
                if hold:raise domain.Invalid(hold)
            result=domain.preview(state,payload)if action=='mulai'else None
            if result and result.get('aktivasi_ditahan'):return formal_editor(request,active,asset,state,action,v=raw,error=result['alasan_aktivasi'],status=422,preview=result)
    except PlanRequestConflict as exc:return formal_editor(request,active,asset,state,action,v=raw,error=str(exc),status=409)
    except domain.Invalid as exc:return formal_editor(request,active,asset,state,action,v=raw,error=str(exc),status=422)
    except psycopg.Error:return formal_editor(request,active,asset,state,action,v=raw,error='Sumber belum dapat dimuat. Belum ada permintaan penyimpanan dikirim; isian tetap.',status=503)
    if not gate.writable():return formal_editor(request,active,asset,state,action,v=raw,error='Penyimpanan sedang dinonaktifkan. Isian tetap.',status=503,preview=result)
    try:
        with web._principal(active)as c:attempted=True;domain.store(c,asset,values,payload,action)
    except(domain.Invalid,psycopg.Error)as exc:
        uncertain=attempted and isinstance(exc,psycopg.OperationalError)
        return formal_editor(request,active,asset,state,action,v=raw,error='Hasil belum pasti; periksa permintaan yang sama.'if uncertain else'Tindakan ditahan. Periksa sumber, akun, jadwal, periode serta perubahan data. Isian tetap.',status=503 if uncertain else 409,uncertain=uncertain,preview=result)
    return RedirectResponse(base(asset),303)


ACTIVATION_PREVIEW_SCRIPT=r'''<script>(()=>{
 const form=document.querySelector('form:has([data-activation-save])');if(!form)return;
 const save=form.querySelector('[data-activation-save]'),button=form.querySelector('[data-activation-preview-button]'),status=form.querySelector('[data-activation-preview-status]');let generation=0,controller=null,timer=null;
 function changed(){clearTimeout(timer);controller?.abort();generation++;save.disabled=true;if(!form.checkValidity()){status.textContent='Lengkapi isian untuk melihat dampak sebelum Aktivasi.';return;}const token=generation;timer=setTimeout(async()=>{controller=new AbortController();status.textContent='Menghitung pratinjau…';try{const response=await fetch(button.formAction,{method:'POST',body:new URLSearchParams(new FormData(form)),credentials:'same-origin',cache:'no-store',signal:controller.signal,headers:{Accept:'text/html'}});const html=await response.text();if(token!==generation||controller.signal.aborted)return;const doc=new DOMParser().parseFromString(html,'text/html'),preview=doc.querySelector('[data-asset-activation-preview]');if(!preview)throw Error('shape');const current=form.querySelector('[data-asset-activation-preview]');current.replaceWith(document.importNode(preview,true));save.disabled=!response.ok||preview.dataset.activationReady!=='1';status.textContent=save.disabled?'Pratinjau ditahan. Periksa pesan dan isian.':'Dampak siap ditinjau; belum ada data yang disimpan.';}catch(error){if(token===generation&&!controller.signal.aborted){status.textContent='Pratinjau belum dapat dimuat. Isian tetap; gunakan Tinjau dampak untuk mencoba.';save.disabled=true;}}},350);}
 form.addEventListener('input',changed);form.addEventListener('change',changed);form.addEventListener('submit',()=>{clearTimeout(timer);controller?.abort();generation++});addEventListener('pagehide',()=>{clearTimeout(timer);controller?.abort()});
})();</script>'''
