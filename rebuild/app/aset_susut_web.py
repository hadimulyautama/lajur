"""Unwired synthetic manual book plan and pure preview. No posting actions."""
from html import escape
from datetime import date
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Request,Depends,HTTPException
from fastapi.responses import RedirectResponse
from . import aset_susut as domain,aset_susut_gate as gate,web,aset_susut_posting_gate
from .aset_register_web import STYLE
from .produk_web import browser_form
from .isian_tanggal import field as date_field,STYLE as DATE_STYLE,SCRIPT as DATE_SCRIPT
router=APIRouter()
def base(asset):return '/aset-tetap/'+str(asset)+'/penyusutan-buku'
def session(request):
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    active=web._session(request)
    with web._principal(active,read_snapshot=True)as c:
        if not gate.ready(c):raise HTTPException(503,'Rencana buku belum siap; tidak ada perubahan.')
    return active

def page(title,body,active,status=200):
    response=web._page(title,STYLE+'<p class="asset-note">Kandidat sintetis · rencana buku dan pratinjau estimasi, bukan entri atau jurnal. Kebijakan HMU dan fiskal belum ditetapkan. Tiba, siap, pengakuan, dan mulai buku tetap terpisah.</p>'+body,active);response.status_code=status;return response

def table(result):
    rows=''.join('<tr><td>'+r['periode']+'</td><td>'+money(r['jumlah'])+'</td><td>'+money(r['akumulasi'])+'</td><td>'+money(r['nilai_buku'])+'</td><td>'+r.get('periode_status','Estimasi fixture')+'</td></tr>'for r in result['baris'])
    return '<p>'+escape(result['status'])+'</p><p>Tanggal mulai eksplisit: '+result['mulai']+'</p><div class="table-wrap"><table><caption>Pratinjau — belum dibukukan</caption><thead><tr><th>Periode</th><th>Estimasi penyusutan</th><th>Akumulasi estimasi</th><th>Nilai buku estimasi</th><th>Periode buku</th></tr></thead><tbody>'+rows+'</tbody></table></div><p>Total estimasi '+money(result['total'])+' · nilai akhir estimasi '+money(result['nilai_akhir'])+'</p>'
def money(minor):return 'Rp'+f'{minor//100:,}'.replace(',','.')+','+f'{minor%100:02}'

def editor(request,active,asset,state,action,*,v=None,error='',status=200,uncertain=False):
    v=v or {};body='<p><a href="'+base(asset)+'">Rencana dan pratinjau buku</a></p>'
    if error:body+='<p role="alert">'+escape(error)+'</p>'
    key=v.get('permintaan',str(uuid4()));event=v.get('event',str(uuid4()))
    if uncertain:body+='<p>Periksa hasil dan pertahankan request yang sama.</p><a href="'+base(asset)+'/status/'+key+'">Periksa hasil request</a>'
    body+='<form method="post" action="'+base(asset)+'/aksi/'+action+'">'+web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(active)+'<input type="hidden" name="permintaan" value="'+escape(key,quote=True)+'"><input type="hidden" name="event" value="'+escape(event,quote=True)+'"><fieldset'+(' disabled'if uncertain or not gate.writable()else'')+'>'+DATE_STYLE
    if action=='mulai':
        body+='<label>Pengakuan aset sumber<select name="pengakuan_id" required><option value="">Pilih pengakuan aktif berjejak</option>'+''.join('<option value="'+str(i)+'"'+(' selected'if v.get('pengakuan_id')==str(i)else'')+'>'+str(d)+' · '+money(amount)+'</option>'for i,d,amount,o in state['sources'])+'</select></label>'
        body+=date_field('mulai','Tanggal mulai buku',v.get('mulai',''),prefix='susut',help_id='susut-help')
        for name,label,options in [('metode','Metode buku',[('garis_lurus','Garis lurus — fixture')]),('prorata','Konvensi prorata',[('bulan_penuh','Bulan penuh mulai tanggal1 — fixture')]),('kebijakan','Lingkup aturan',[('fixture_buku_eksplisit','Input eksplisit fixture; belum kebijakan HMU')])]:
            body+='<label>'+label+'<select name="'+name+'" required><option value="">Pilih eksplisit</option>'+''.join('<option value="'+key+'"'+(' selected'if v.get(name)==key else'')+'>'+label+'</option>'for key,label in options)+'</select></label>'
        for name,label in [('umur_bulan','Umur manfaat (bulan)'),('residu','Nilai residu rupiah (tanpa pemisah ribuan)')]:body+='<label>'+label+'<input name="'+name+'" value="'+escape(v.get(name,''),quote=True)+'" required></label>'
    else:
        body+=date_field('efektif','Tanggal efektif penghentian',v.get('efektif',''),prefix='susut',help_id='susut-help')
        body+='<label>Kejadian penghentian<select name="kejadian" required><option value="">Pilih kejadian eksplisit</option><option value="pelepasan_terverifikasi_fixture"'+(' selected'if v.get('kejadian')=='pelepasan_terverifikasi_fixture'else'')+'>Pelepasan dengan bukti — fixture</option></select></label><label>Konvensi batas penghentian<select name="prorata" required><option value="">Pilih eksplisit</option><option value="batas_bulan"'+(' selected'if v.get('prorata')=='batas_bulan'else'')+'>Batas bulan — fixture</option></select></label><label>Referensi kejadian dan otorisasi<input name="referensi" value="'+escape(v.get('referensi',''),quote=True)+'" maxlength="240" required></label><p>Ini kontrak fixture, bukan pembuktian pelepasan produksi. Habis tersusut memerlukan bukti posting aktual; proyeksi tidak cukup. Tidak ada Jeda/Lanjut.</p>'
    body+='<label>Alasan tindakan<input name="alasan" value="'+escape(v.get('alasan',''),quote=True)+'" maxlength="240" required></label><p id="susut-help">Semua input eksplisit. Tidak mengisi dari tanggal tiba/siap/invoice. Fixture tanggal1 ditolak bila berbeda, tanpa pembulatan tanggal diam-diam.</p>'+DATE_SCRIPT+'</fieldset>'
    if uncertain:
        for key in domain.FIELDS[action]:body+='<input type="hidden" name="'+key+'" value="'+escape(v.get(key,''),quote=True)+'">'
    body+='<button'+(''if gate.writable()else' disabled')+'>'+('Retry request yang sama'if uncertain else domain.LABELS[action])+'</button></form>'
    return page(domain.LABELS[action],body,active,status)

@router.get('/aset-tetap/{asset}/penyusutan-buku')
def detail(request:Request,asset:UUID):
    active=session(request)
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
    for label,value in [('Pilihan buku',state['mode']),('Tiba fisik',state['tiba']or'Belum dicatat'),('Siap digunakan',state['siap']or'Belum dicatat'),('Pengakuan aktif',', '.join(str(s[1])for s in state['sources'])or'Belum ada'),('Mulai buku',(state['plan']or{}).get('tanggal_mulai','Belum ditetapkan')),('Fiskal','Terpisah; belum dipetakan')]:body+='<dt>'+label+'</dt><dd>'+escape(str(value))+'</dd>'
    body+='</dl>'
    if aset_susut_posting_gate.enabled():body+='<p>Pratinjau bukan saldo aktual. <a href="/aset-tetap/'+str(asset)+'/posting-buku-fixture">Posting buku fixture dan rekonsiliasi jurnal</a></p>'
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
    body+='<h2>Audit rencana (bukan entri penyusutan)</h2><ol>'+''.join('<li>'+domain.LABELS[a]+' · '+escape(str(p['data']))+' · pelaku '+str(actor)+' · '+escape(str(when))+'</li>'for a,p,actor,when,i in state['audit'])+'</ol>'
    return page('Penyusutan buku — rencana dan pratinjau',body,active)

@router.get('/aset-tetap/{asset}/penyusutan-buku/form/{action}')
def form(request:Request,asset:UUID,action:str):
    active=session(request)
    if action not in domain.FIELDS:raise HTTPException(404,'Tindakan tidak tersedia.')
    with web._principal(active,read_snapshot=True)as c:
        try:state=domain.facts(c,asset)
        except domain.Invalid as exc:raise HTTPException(404,str(exc))from None
    return editor(request,active,asset,state,action)

@router.get('/aset-tetap/{asset}/penyusutan-buku/status/{key}')
def receipt(request:Request,asset:UUID,key:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:r=c.execute('SELECT id FROM lajur.audit_rencana_susut_kandidat WHERE(aset_id,permintaan_id)=(%s,%s)',(asset,key)).fetchone()
    return page('Hasil request rencana','<p>'+('Tersimpan; jangan membuat ulang.'if r else'Belum ditemukan; pertahankan request dan isian yang sama.')+'</p><a href="'+base(asset)+'">Buka rencana dan audit</a>',active)

@router.post('/aset-tetap/{asset}/penyusutan-buku/aksi/{action}')
def save(request:Request,asset:UUID,action:str,data=Depends(browser_form)):
    active=session(request)
    try:v,payload=domain.parse(data,action)
    except domain.Invalid as exc:raise HTTPException(422,str(exc))from None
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
