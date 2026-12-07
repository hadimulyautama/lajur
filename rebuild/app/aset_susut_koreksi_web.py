from html import escape
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Request,Depends,HTTPException
from fastapi.responses import RedirectResponse
from . import aset_susut_koreksi as domain,aset_susut_koreksi_gate as gate,aset_susut_posting as posting,web
from .aset_susut_web import money
from .produk_web import browser_form
router=APIRouter()
def base(a):return '/aset-tetap/'+str(a)+'/koreksi-buku-fixture'
def session(request):
 if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
 active=web._session(request)
 with web._principal(active,read_snapshot=True)as c:
  if not gate.ready(c):raise HTTPException(503,'Koreksi fixture belum siap.')
 return active

def page(title,body,active,status=200):
 r=web._page(title,'<p>Fixture sintetis; bukan approval Finance HMU. Pembalik penuh mempertahankan jurnal asli. Periode asal tertutup ditahan, tidak digeser. Rencana pengganti belum didukung; tanpa Jeda/Lanjut.</p>'+body,active);r.status_code=status;return r

def form(request,active,asset,source,v=None,snap=None,error='',status=200,uncertain=False):
 v=v or {};v.setdefault('event',str(uuid4()));v.setdefault('permintaan',str(uuid4()));v.setdefault('fingerprint','')
 body='<p><a href="'+base(asset)+'">Riwayat koreksi</a></p>'
 if error:body+='<p role="alert">'+escape(error)+'</p>'
 if uncertain:body+='<p>Periksa hasil request yang sama sebelum membuat ulang.</p><a href="'+base(asset)+'/status/'+v['permintaan']+'">Periksa receipt</a>'
 body+='<form method="post" action="'+base(asset)+'/'+str(source)+'">'+web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(active)
 for k in('event','permintaan','fingerprint'):body+='<input type="hidden" name="'+k+'" value="'+escape(v[k],quote=True)+'">'
 body+='<fieldset'+(' disabled'if uncertain or not gate.writable()else'')+'>'
 for k,label,val,text in [('scope','Lingkup koreksi','balik_penuh_fixture','Pembalik penuh — fixture'),('konfirmasi','Review Finance sintetis','ditinjau_fixture','Ditinjau pada fixture')]:body+='<label>'+label+'<select name="'+k+'" required><option value="">Pilih eksplisit</option><option value="'+val+'"'+(' selected'if v.get(k)==val else'')+'>'+text+'</option></select></label>'
 for k,label in [('referensi','Referensi review koreksi'),('alasan','Alasan pembalik')]:body+='<label>'+label+'<input name="'+k+'" value="'+escape(v.get(k,''),quote=True)+'" maxlength="240" required></label>'
 if snap:body+='<p>Pratinjau belum dibukukan: pembalik '+money(snap['entry']['jumlah'])+' pada tanggal asal '+snap['entry']['tanggal']+'. Jurnal asli '+snap['entry']['jurnal_id']+' tetap. Setelah pembalik, posting baru ditahan untuk review rencana pengganti.</p>'
 body+='</fieldset>'
 if uncertain:
  for k in domain.FIELDS:body+='<input type="hidden" name="'+k+'" value="'+escape(v[k],quote=True)+'">'
 body+='<button name="tahap" value="'+('simpan'if snap or uncertain else'tinjau')+'"'+(''if gate.writable()else' disabled')+'>'+('Retry request yang sama'if uncertain else'Catat pembalik fixture'if snap else'Tinjau pembalik')+'</button></form>'
 return page('Pembalik penyusutan fixture',body,active,status)

@router.get('/aset-tetap/{asset}/koreksi-buku-fixture')
def detail(request:Request,asset:UUID):
 active=session(request)
 try:
  with web._principal(active,read_snapshot=True)as c:r=posting.reconciliation(c,asset)
 except domain.Invalid as exc:raise HTTPException(404,str(exc))from None
 corrected={x['asal_id']for x in r.get('corrections',[])}
 body='<p><a href="/aset-tetap/'+str(asset)+'/posting-buku-fixture">Riwayat posting</a></p><p>Akumulasi asli '+money(r.get('original_total',r['actual']['total']))+' · pembalik '+money(r.get('reversed_total',0))+' · akumulasi bersih '+money(r['actual']['total'])+'</p><p>Nilai buku bersih '+(money(r['nilai_buku_aktual'])if r['nilai_buku_aktual']is not None else'Perlu rekonsiliasi')+'</p>'
 if r.get('needs_plan_review'):body+='<p role="status">'+('Jurnal bersih terverifikasi; jadwal memerlukan review koreksi.'if r['clean']else'Rekonsiliasi ditahan; saldo entry belum tervalidasi terhadap jurnal.')+' Posting baru ditahan; tidak ada Lanjut.</p>'
 body+='<ol>'
 for j in r['journals']:body+='<li>'+j['periode']+' · '+money(j['jumlah'])+' · <a href="/aset-tetap/'+str(asset)+'/posting-buku-fixture/jurnal/'+str(j['jurnal'])+'">Jurnal asli</a> · '+('Sudah dibalik'if str(j['jurnal'])in corrected else'<a href="'+base(asset)+'/'+str(j['jurnal'])+'">Tinjau pembalik penuh</a>')+'</li>'
 body+='</ol><h2>Jejak pembalik</h2><ol>'
 for x in r.get('corrections',[]):body+='<li>'+escape(x['tanggal'])+' · '+money(x['jumlah'])+' · <a href="'+base(asset)+'/jurnal/'+x['id']+'">Jurnal pembalik</a> · '+('terverifikasi'if x['verified']else'Perlu rekonsiliasi')+' · '+escape(x['payload']['data']['alasan'])+'</li>'
 return page('Koreksi dan rekonsiliasi buku fixture',body+'</ol>',active)

@router.get('/aset-tetap/{asset}/koreksi-buku-fixture/status/{key}')
def receipt(request:Request,asset:UUID,key:UUID):
 active=session(request)
 with web._principal(active,read_snapshot=True)as c:r=c.execute('SELECT id FROM lajur.koreksi_susut_kandidat WHERE(aset_id,permintaan_id)=(%s,%s)',(asset,key)).fetchone()
 return page('Receipt koreksi','<p>'+('Tersimpan; jangan membuat ulang.'if r else'Belum ditemukan; pertahankan request/isian yang sama.')+'</p><a href="'+base(asset)+'">Riwayat koreksi</a>',active)

@router.get('/aset-tetap/{asset}/koreksi-buku-fixture/jurnal/{ident}')
def journal(request:Request,asset:UUID,ident:UUID):
 active=session(request)
 with web._principal(active,read_snapshot=True)as c:
  r=c.execute('SELECT asal_id,tanggal,waktu FROM lajur.koreksi_susut_kandidat WHERE(aset_id,id)=(%s,%s)',(asset,ident)).fetchone()
  if not r:raise HTTPException(404,'Tidak ditemukan.')
  lines=c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(ident,)).fetchall()
 body='<p><a href="'+base(asset)+'">Riwayat koreksi</a></p><p>Asal '+str(r[0])+' · tanggal buku '+str(r[1])+' · waktu tindakan '+escape(str(r[2]))+'</p><table><caption>Pembalik fixture</caption><thead><tr><th>Akun</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>'+''.join('<tr><td>'+escape(a)+'</td><td>'+money(d)+'</td><td>'+money(k)+'</td></tr>'for a,d,k in lines)+'</tbody></table>'
 return page('Jurnal pembalik penyusutan fixture',body,active)

@router.get('/aset-tetap/{asset}/koreksi-buku-fixture/{source}')
def edit(request:Request,asset:UUID,source:UUID):
 active=session(request)
 with web._principal(active,read_snapshot=True)as c:
  if not c.execute('SELECT id FROM lajur.entry_susut_kandidat WHERE(aset_id,id)=(%s,%s)',(asset,source)).fetchone():raise HTTPException(404,'Entry tidak ditemukan.')
 return form(request,active,asset,source)

@router.post('/aset-tetap/{asset}/koreksi-buku-fixture/{source}')
def save(request:Request,asset:UUID,source:UUID,data=Depends(browser_form)):
 active=session(request)
 try:v,payload=domain.parse(data)
 except domain.Invalid as exc:raise HTTPException(422,str(exc))from None
 web._csrf(request,active,v['csrf']);web._check_company(active,UUID(v['company']))
 if v['tahap']not in('tinjau','simpan'):raise HTTPException(422,'Tahap tidak sah.')
 if not gate.writable():return form(request,active,asset,source,v,error='Write belum aktif; isian tetap.',status=503)
 try:
  if v['tahap']=='tinjau':
   with web._principal(active,read_snapshot=True)as c:snap,fp=domain.preview(c,asset,source,payload)
   v['fingerprint']=fp;return form(request,active,asset,source,v,snap)
  with web._principal(active)as c:domain.store(c,asset,source,v,payload)
 except psycopg.Error as exc:
  uncertain=isinstance(exc,psycopg.OperationalError)
  return form(request,active,asset,source,v,error='Hasil belum pasti; periksa receipt.'if uncertain else'Pembalik ditahan; periksa urutan, periode asal, review, dan perubahan sumber. Tanggal tidak digeser.',status=503 if uncertain else 409,uncertain=uncertain)
 return RedirectResponse(base(asset),303)
