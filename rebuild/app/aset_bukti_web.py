"""Read-only preview for physical arrival vs BAST acceptance vs manual dates."""
from html import escape
from . import aset_ui_web as ui
from datetime import date
from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException,Request
from . import aset_bukti as domain,web
from .aset_nonstok_web import session,load,page
from .aset_nonstok import parse_date
from .produk_web import browser_form
router=APIRouter()
FIELDS=('nomor_bast','digest_bast','tanggal_bast','tanggal_terima_bukti','status_bukti','penguasaan','referensi_review','tanggal_invoice','tanggal_pengakuan','tanggal_mulai')
LABELS=dict(nomor_bast='Nomor BAST/serah terima',digest_bast='SHA256 dokumen sintetis',tanggal_bast='Tanggal serah terima DD-MM-YYYY',tanggal_terima_bukti='Tanggal bukti diterima DD-MM-YYYY',referensi_review='Referensi pemeriksaan skenario sintetis',tanggal_invoice='Tanggal invoice DD-MM-YYYY',tanggal_pengakuan='Usulan pengakuan eksplisit DD-MM-YYYY',tanggal_mulai='Usulan mulai penyusutan manual DD-MM-YYYY')

def render(request,active,h,v=None,result=None):
    v=v or {};body='<p><a href="/pembelian-aset/'+str(h['id'])+'">Kembali ke pembelian aset</a></p><section class="panel asset-form"><h2>Pratinjau validasi — tidak menyimpan atau memposting</h2><p>Tiba fisik: '+escape(ui.day(h['tiba']))+' · siap digunakan: '+escape(ui.day(h['siap']))+' · pilihan buku: '+escape(h['mode'])+'</p><p>BAST diterima berbeda dari kedatangan logistik. Isian tetap kosong sampai diisi eksplisit; tidak ada tanggal yang disalin otomatis.</p><form method="post">'+web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(active)
    for key in FIELDS:
        if key in ('status_bukti','penguasaan'):
            options=[('belum_ada','Belum ada'),('menunggu_verifikasi','Menunggu verifikasi'),('diterima_sintetis','Diterima untuk skenario sintetis'),('ditolak','Ditolak')]if key=='status_bukti'else[('belum_jelas','Belum jelas'),('terverifikasi','Terverifikasi hanya pada skenario sintetis')]
            body+='<label>'+('Status bukti penerimaan'if key=='status_bukti'else'Penilaian penguasaan')+'<select name="'+key+'">'+''.join('<option value="'+value+'"'+(' selected'if v.get(key)==value else'')+'>'+label+'</option>'for value,label in options)+'</select></label>'
        else:body+='<label>'+LABELS[key]+'<input name="'+key+'" value="'+escape(v.get(key,''),quote=True)+'" maxlength="240"></label>'
    body+='<button>Tinjau validasi tanpa menyimpan</button></form></section>'
    if result:
        body+='<section class="panel"><h2>Hasil pratinjau</h2><p>'+escape(result['depreciation_status'])+'</p><ul>'
        for text in result['errors']+result['holds']:body+='<li>'+escape(text)+'</li>'
        body+='</ul><p>Pengakuan tersimpan: tidak ada · mulai tersimpan: tidak ada · entri penyusutan: 0.</p><p>'+escape(result['note'])+'</p></section>'
    return page('Validasi bukti dan tanggal aset',body,active)

@router.get('/pembelian-aset/{ident}/validasi-bukti')
def form(request:Request,ident:UUID):
    active=session(request)
    if ui.formal():raise HTTPException(404,'Gunakan bukti serah terima yang tersimpan.')
    with web._principal(active,read_snapshot=True)as c:h=load(c,ident)
    return render(request,active,h)

@router.post('/pembelian-aset/{ident}/validasi-bukti')
def preview(request:Request,ident:UUID,data=Depends(browser_form)):
    active=session(request)
    if ui.formal():raise HTTPException(404,'Gunakan bukti serah terima yang tersimpan.')
    pairs=list(data.multi_items())
    if len(pairs)!=len(FIELDS)+2 or{k for k,v in pairs}!=set(FIELDS+('csrf','company'))or any(type(v)is not str or len(v)>240 for k,v in pairs):raise HTTPException(422,'Field validasi tidak sesuai; pratinjau tidak menerima request keuangan.')
    v=dict(pairs)
    try:web._check_company(active,UUID(v['company']));web._csrf(request,active,v['csrf'])
    except ValueError:raise HTTPException(422,'Perusahaan tidak sah.')from None
    def day(k):return parse_date(v[k])if v[k]else None
    try:
        bast,received,invoice,recognition,start=map(day,('tanggal_bast','tanggal_terima_bukti','tanggal_invoice','tanggal_pengakuan','tanggal_mulai'))
    except ValueError:raise HTTPException(422,'Tanggal eksplisit tidak sah.')from None
    with web._principal(active,read_snapshot=True)as c:
        h=load(c,ident);today=c.execute('SELECT CURRENT_DATE').fetchone()[0]
        periods=c.execute('SELECT awal,akhir,terbuka FROM lajur.periode').fetchall()
    def open_day(d):return len([p for p in periods if p[0]<=d<=p[1]])==1 and any(p[0]<=d<=p[1]and p[2]for p in periods)
    proof=domain.Evidence(UUID(v['company']),ident,h['aset'],h['pemasok'],v['nomor_bast'],v['digest_bast'],bast,received,v['status_bukti'],active[0]if v['status_bukti']=='diterima_sintetis'else None,v['penguasaan'],v['referensi_review'])
    dates=domain.Dates(h['tiba'],h['siap'],invoice,recognition,h['mode'],start)
    result=domain.validate(proof,dates,company=UUID(v['company']),acquisition=ident,asset=h['aset'],supplier=h['pemasok'],today=today,open_day=open_day)
    return render(request,active,h,v,result)
