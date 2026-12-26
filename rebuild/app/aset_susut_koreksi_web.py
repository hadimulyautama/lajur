from html import escape
from . import aset_ui_web as ui
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Request,Depends,HTTPException
from fastapi.responses import RedirectResponse
from . import aset_susut_koreksi as domain,aset_susut_koreksi_gate as gate,aset_susut_posting as posting,web
from .aset_susut_web import money
from .produk_web import browser_form
router=APIRouter()
def base(a):return '/aset-tetap/'+str(a)+'/koreksi-buku'
def session(request):
 ui.reset_formal()
 if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
 active=web._session(request)
 with web._principal(active,read_snapshot=True)as c:
  if not gate.ready(c):raise HTTPException(503,'Koreksi fixture belum siap.')
  ui.bind_verified(c)
 return active

def page(title,body,active,status=200):
 note=('<p>Pembalik penuh mempertahankan jurnal asli dan memakai tanggal asal. Periode asal tertutup ditahan. Setelah pembalik, otomasi tertahan karena rencana pengganti belum didukung.</p>'if ui.formal()else'<p>Fixture sintetis; bukan approval Finance HMU. Pembalik penuh mempertahankan jurnal asli. Periode asal tertutup ditahan, tidak digeser. Rencana pengganti belum didukung; tanpa Jeda/Lanjut.</p>')
 r=web._page(title,ui.STYLE+note+ui.content_navigation(body),active);r.status_code=status;return r

def form(request,active,asset,source,v=None,snap=None,error='',status=200,uncertain=False,context=''):
 v=v or {};v.setdefault('event',str(uuid4()));v.setdefault('permintaan',str(uuid4()));v.setdefault('fingerprint','')
 body=context
 if error:body+='<p role="alert">'+escape(error)+'</p>'
 if uncertain:body+='<p>Periksa hasil request yang sama sebelum membuat ulang.</p><a href="'+base(asset)+'/status/'+v['permintaan']+'">Periksa receipt</a>'
 body+='<form method="post" action="'+base(asset)+'/'+str(source)+'">'+web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(active)
 for k in('event','permintaan','fingerprint'):body+='<input type="hidden" name="'+k+'" value="'+escape(v[k],quote=True)+'">'
 body+='<fieldset'+(' disabled'if uncertain or not gate.writable()else'')+'>'
 options=[('scope','Lingkup koreksi','balik_penuh','Pembalik penuh'),('konfirmasi','Konfirmasi peninjauan','ditinjau','Sudah ditinjau untuk pembalik ini')]if ui.formal()else[('scope','Lingkup koreksi','balik_penuh','Pembalik penuh — fixture'),('konfirmasi','Review Finance sintetis','ditinjau','Ditinjau pada fixture')]
 for k,label,val,text in options:body+='<label>'+label+'<select name="'+k+'" required><option value="">Pilih eksplisit</option><option value="'+val+'"'+(' selected'if v.get(k)==val else'')+'>'+text+'</option></select></label>'
 for k,label in [('referensi','Referensi review koreksi'),('alasan','Alasan pembalik')]:body+='<label>'+label+'<input name="'+k+'" value="'+escape(v.get(k,''),quote=True)+'" maxlength="240" required></label>'
 if snap:body+='<p>Pratinjau belum dibukukan: pembalik '+money(snap['entry']['jumlah'])+' pada tanggal asal '+ui.day(snap['entry']['tanggal'])+'. Jurnal asli '+snap['entry']['jurnal_id']+' tetap. Setelah pembalik, posting baru ditahan untuk review rencana pengganti.</p>'
 body+='</fieldset>'
 if uncertain:
  for k in domain.FIELDS:body+='<input type="hidden" name="'+k+'" value="'+escape(v[k],quote=True)+'">'
 body+='<button name="tahap" value="'+('simpan'if snap or uncertain else'tinjau')+'"'+(''if gate.writable()else' disabled')+'>'+('Retry request yang sama'if uncertain else('Simpan pembalik'if ui.formal()else'Catat pembalik fixture')if snap else'Tinjau pembalik')+'</button></form>'
 return page('Pembalik penyusutan buku',ui.protect(body,uncertain),active,status)

@router.get('/aset-tetap/{asset}/koreksi-buku')
def detail(request:Request,asset:UUID):
 active=session(request)
 try:
  with web._principal(active,read_snapshot=True)as c:context=ui.asset_context(c,asset);r=posting.book_state(c,asset)
 except domain.Invalid as exc:raise HTTPException(404,str(exc))from None
 corrected={x['asal_id']for x in r.get('corrections',[])}
 from . import aset_projection110 as projection
 parts=projection.by_component(r['book'])
 body=context+('<p>'+('Aset ini memiliki komponen, tetapi Tanpa Penyusutan sehingga tidak ada jadwal penyusutan.'if r['book']['mode']=='tanpa'else'Aset ini memakai jadwal per komponen.')+' Halaman ini hanya memuat pembalik jurnal penyusutan tingkat aset.</p>'if parts else'')+'<p>Akumulasi '+('tingkat aset 'if parts else'')+'asli '+money(r.get('original_total',r['actual']['total']))+' · pembalik '+money(r.get('reversed_total',0))+' · akumulasi bersih '+money(r['actual']['total'])+'</p><p>Nilai buku aktual '+(money(r['nilai_buku_aktual'])if r['nilai_buku_aktual']is not None else'Perlu rekonsiliasi')+'</p>'
 if r['held']:body+='<p role="alert">'+escape(r['held'])+'</p>'
 if r.get('needs_plan_review'):body+='<p role="status">'+('Jurnal bersih terverifikasi; jadwal memerlukan review koreksi.'if r['clean']else'Rekonsiliasi ditahan; saldo entry belum tervalidasi terhadap jurnal.')+' Posting baru ditahan; tidak ada Lanjut.</p>'
 active_rows=[j for j in r['journals']if str(j['jurnal'])not in corrected]
 tail=max((j['periode']for j in active_rows),default=None)
 body+='<h2>Jurnal penyusutan</h2>'+('<ol>'if r['journals']else'<p>Belum ada jurnal penyusutan yang dapat dibalik.</p>')
 for j in r['journals']:body+='<li>'+j['periode']+' · '+money(j['jumlah'])+' · <a href="/aset-tetap/'+str(asset)+'/posting-buku/jurnal/'+str(j['jurnal'])+'">Jurnal asli</a> · '+('Sudah dibalik'if str(j['jurnal'])in corrected else'<a href="'+base(asset)+'/'+str(j['jurnal'])+'">Tinjau pembalik penuh</a>'if not ui.formal()or j['periode']==tail and r['clean']else'Balik periode aktif terakhir terlebih dahulu')+'</li>'
 corrections=r.get('corrections',[])
 body+=('</ol>'if r['journals']else'')+'<h2>Jejak pembalik</h2>'+('<ol>'if corrections else'<p>Belum ada pembalik penyusutan.</p>')
 for x in corrections:body+='<li>'+escape(ui.day(x['tanggal']))+' · '+money(x['jumlah'])+' · <a href="'+base(asset)+'/jurnal/'+x['id']+'">Jurnal pembalik</a> · '+('terverifikasi'if x['verified']else'Perlu rekonsiliasi')+' · '+escape(x['payload']['data']['alasan'])+'</li>'
 return page('Pembalik dan rekonsiliasi penyusutan'if ui.formal()else'Koreksi dan rekonsiliasi buku fixture',body+('</ol>'if corrections else''),active)

@router.get('/aset-tetap/{asset}/koreksi-buku/status/{key}')
def receipt(request:Request,asset:UUID,key:UUID):
 active=session(request)
 with web._principal(active,read_snapshot=True)as c:r=c.execute('SELECT id FROM lajur.koreksi_susut_kandidat WHERE(aset_id,permintaan_id)=(%s,%s)',(asset,key)).fetchone()
 return page('Receipt koreksi','<p>'+('Tersimpan; jangan membuat ulang.'if r else'Belum ditemukan; pertahankan request/isian yang sama.')+'</p><a href="'+base(asset)+'">Riwayat koreksi</a>',active)

@router.get('/aset-tetap/{asset}/koreksi-buku/jurnal/{ident}')
def journal(request:Request,asset:UUID,ident:UUID):
 active=session(request)
 with web._principal(active,read_snapshot=True)as c:
  r=c.execute('SELECT asal_id,tanggal,waktu FROM lajur.koreksi_susut_kandidat WHERE(aset_id,id)=(%s,%s)',(asset,ident)).fetchone()
  if not r:raise HTTPException(404,'Tidak ditemukan.')
  lines=c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(ident,)).fetchall()
  number=c.execute('SELECT nomor FROM lajur.nomor_jurnal37 WHERE jurnal_id=%s',(ident,)).fetchone();context=ui.asset_context(c,asset)
 body=context+'<p>Nomor jurnal '+escape(number[0]if number else'Belum terverifikasi')+' · <a href="/aset-tetap/'+str(asset)+'/posting-buku/jurnal/'+str(r[0])+'">Jurnal asal</a> · tanggal buku '+ui.day(r[1])+' · waktu tindakan '+escape(ui.day(r[2]))+'</p>'+ui.journal_table(lines,caption='Jurnal pembalik penyusutan'if ui.formal()else'Pembalik fixture',key=str(ident))
 return page('Jurnal pembalik penyusutan'if ui.formal()else'Jurnal pembalik penyusutan fixture',body,active)

@router.get('/aset-tetap/{asset}/koreksi-buku/{source}')
def edit(request:Request,asset:UUID,source:UUID):
 active=session(request)
 with web._principal(active,read_snapshot=True)as c:
  context=ui.asset_context(c,asset)
  if not c.execute('SELECT id FROM lajur.entry_susut_kandidat WHERE(aset_id,id)=(%s,%s)',(asset,source)).fetchone():raise HTTPException(404,'Entry tidak ditemukan.')
  if ui.formal():
   state=posting.reconciliation(c,asset);corrected={x['asal_id']for x in state.get('corrections',[])};active_rows=[j for j in state['journals']if str(j['jurnal'])not in corrected];tail=max(active_rows,key=lambda j:j['periode'])if active_rows else None
   if not state['clean']or tail is None or tail['jurnal']!=source:raise HTTPException(409,'Hanya periode aktif terakhir yang dapat dibalik; periksa urutan dan rekonsiliasi.')
 return form(request,active,asset,source,context=context)

@router.post('/aset-tetap/{asset}/koreksi-buku/{source}')
def save(request:Request,asset:UUID,source:UUID,data=Depends(browser_form)):
 active=session(request);raw=ui.submitted(data,request,active);context=ui.retained_context(active,asset)
 try:v,payload=domain.parse(data)
 except domain.Invalid as exc:return form(request,active,asset,source,raw,error=str(exc),status=422,context=context)
 web._csrf(request,active,v['csrf']);web._check_company(active,UUID(v['company']))
 if v['tahap']not in('tinjau','simpan'):raise HTTPException(422,'Tahap tidak sah.')
 if not gate.writable():return form(request,active,asset,source,v,error='Write belum aktif; isian tetap.',status=503,context=context)
 try:
  if v['tahap']=='tinjau':
   with web._principal(active,read_snapshot=True)as c:snap,fp=domain.preview(c,asset,source,payload)
   v['fingerprint']=fp;return form(request,active,asset,source,v,snap,context=context)
  with web._principal(active)as c:domain.store(c,asset,source,v,payload)
 except psycopg.Error as exc:
  uncertain=isinstance(exc,psycopg.OperationalError)
  return form(request,active,asset,source,v,error='Hasil belum pasti; periksa receipt.'if uncertain else'Pembalik ditahan; periksa urutan, periode asal, review, dan perubahan sumber. Tanggal tidak digeser.',status=503 if uncertain else 409,uncertain=uncertain,context=context)
 return RedirectResponse(base(asset),303)
