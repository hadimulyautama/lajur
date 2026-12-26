"""Manual reconciliation: immutable bank evidence, no implicit journal posting."""
import json,re
from datetime import date,datetime
from contextlib import contextmanager
from html import escape
from urllib.parse import quote,urlencode
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Form,HTTPException,Request
from fastapi.responses import RedirectResponse,JSONResponse
from fastapi.encoders import jsonable_encoder
from . import web,rekonsiliasi_bank as reader,rekonsiliasi_bank_api as api,rekonsiliasi_bank_tampilan as view,rekonsiliasi_bank_gate as gate
from .kas_bank import rupiah
from .list_paging import size as list_size
from .tampilan_tanggal import tanggal_tampil,waktu_tampil

router=APIRouter()
E=lambda v:escape(str(v),quote=True)

def session(request,*,write=False):
    if not web._posting_enabled():raise HTTPException(404,'Tidak tersedia.')
    s=web._session(request)
    if write and not gate.writable():raise HTTPException(503,'Mode baca: perubahan rekonsiliasi dimatikan.')
    return s

@contextmanager
def principal(s,*,read_snapshot=False):
    with web._principal(s,read_snapshot=read_snapshot)as c:
        if not gate.installed(c):raise HTTPException(404,'Rekonsiliasi bank belum tersedia.')
        if not gate.ready(c):raise HTTPException(503,'Rekonsiliasi bank belum siap. Tidak ada perubahan disimpan.')
        yield c

def path(account):return '/kas-bank/'+quote(account,safe='')+'/rekonsiliasi'

def hidden(s,csrf,key,revision):
    return web._hidden(csrf)+web._company_hidden(s)+'<input type="hidden" name="key" value="'+E(key)+'"><input type="hidden" name="revision" value="'+str(revision)+'">'

def shell(account,message,content,s,status=200):
    response=web._page('Rekonsiliasi Bank','<style>.recon-dialog input[type=checkbox]{display:inline-block;width:20px;min-height:20px;vertical-align:middle}</style><div class="recon-dialog">'+('<p role="alert">'+E(message)+'</p>'if message else'')+content+'</div>',s)
    response.status_code=status;return response

def csrf_guard(request,s,csrf,company):
    if not csrf.isascii()or not request.cookies.get('lajur_csrf','').isascii():raise HTTPException(403,'Permintaan tidak sah.')
    web._csrf(request,s,csrf);web._check_company(s,company)

def response_context(request,s):
    # A fresh post-read/post-commit guard still revalidates identity and module
    # metadata. It performs no write, so its own RR/RO snapshot may batch reads.
    with principal(s,read_snapshot=True):pass
    if web._session(request)[:2]!=s[:2]:raise HTTPException(409,'Perusahaan telah berubah.')

def error(account,s,request,fields,*,failure=None):
    if isinstance(failure,ValueError):return validation_error(account,s,request,fields,str(failure))
    if isinstance(failure,psycopg.Error)and failure.sqlstate in('P0003','22023','22P02','22008','23514','23503','23505'):
        message=failure.diag.message_primary or str(failure)
        if failure.sqlstate=='P0003'and message.startswith('Kunci permintaan telah digunakan'):
            response_context(request,s)
            return shell(account,'Kunci permintaan sudah digunakan. Periksa bukti dan jejak sebelum memulai perubahan lain.','<p><a href="'+path(account)+'">Periksa hasil pada rekening</a></p>',s,409)
        if failure.sqlstate not in('P0003','22023'):message='Tanggal, referensi atau nilai tidak memenuhi aturan. Periksa isian dan pilihan sumber.'
        return validation_error(account,s,request,fields,message)
    response_context(request,s)
    body='<p>Isian dan kunci permintaan yang sama dipertahankan. Jika koneksi terputus, periksa daftar bukti atau ulangi permintaan yang sama; jangan membuat kunci baru untuk hasil yang belum pasti.</p><p data-engine-recovery><a data-nav-outcome href="'+path(account)+'">Periksa hasil pada bukti dan jejak rekening</a></p><form data-uncertain="1" method="post" action="'+E(request.url.path)+'">'
    for name,value in fields.items():
        for v in value if isinstance(value,list)else[value]:body+='<input type="hidden" name="'+E(name)+'" value="'+E(v)+'">'
    return shell(account,'Hasil permintaan belum dapat dikonfirmasi. Periksa kembali bukti, izin, periode dan nilai.',body+'<button>Ulangi permintaan yang sama</button></form>',s,409)


def choice_label(row):
    direction='Masuk'if row['jumlah_minor']>0 else'Keluar'
    identity=(' · baris '+str(row['urutan']))if row['urutan']is not None else(' · '+row['referensi'])
    if row.get('nomor_bukti'):identity=' · '+row['nomor_bukti']+identity
    return tanggal_tampil(row['tanggal'])+' · '+row['deskripsi']+identity+' · '+direction+' '+rupiah(abs(row['jumlah_minor']))+' · sisa '+rupiah(row['sisa'])

def statement_payload(account,tanggal,arah,jumlah,referensi,deskripsi):
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',tanggal):raise ValueError('Isi tanggal bukti yang valid.')
    try:date.fromisoformat(tanggal)
    except ValueError:raise ValueError('Isi tanggal bukti yang valid.')from None
    if arah not in('masuk','keluar'):raise ValueError('Pilih arah Masuk atau Keluar.')
    if not 1<=len(referensi.strip())<=200 or any(ord(c)<32 or ord(c)==127 for c in referensi):raise ValueError('Isi referensi bank 1 sampai 200 karakter tanpa karakter kontrol.')
    if len(deskripsi)>480 or any(ord(c)<32 or ord(c)==127 for c in deskripsi):raise ValueError('Deskripsi paling banyak 480 karakter tanpa karakter kontrol.')
    return dict(akun=account,tanggal=tanggal,jumlah_minor=api.minor(jumlah)*(1 if arah=='masuk'else -1),referensi=referensi,deskripsi=deskripsi,konfirmasi_sumber='rekening_koran_bank')

def input_field(name,label,values,*,kind='text',limit=480,required=False):
    return '<label>'+E(label)+'<input type="'+kind+'" name="'+name+'" value="'+E(values.get(name,''))+'" maxlength="'+str(limit)+'"'+(' required'if required else'')+(' inputmode="decimal"'if name in('jumlah','amount')else'')+'></label>'

def direction(values):
    return '<label>Arah<select name="arah">'+''.join('<option value="'+key+'"'+(' selected'if values.get('arah','masuk')==key else'')+'>'+label+'</option>'for key,label in(('masuk','Masuk'),('keluar','Keluar')))+'</select></label>'

def manual_editor(s,csrf,key,revision,values,action):
    return '<form method="post" action="'+E(action)+'">'+hidden(s,csrf,key,revision)+input_field('tanggal','Tanggal',values,kind='date',required=True)+direction(values)+input_field('jumlah','Nominal IDR (contoh 1250,50; tanpa pemisah ribuan)',values,required=True)+input_field('referensi','Referensi rekening koran',values,limit=200,required=True)+input_field('deskripsi','Deskripsi',values)+'<label><input type="checkbox" name="konfirmasi" value="rekening_koran_bank" required'+(' checked'if values.get('konfirmasi')=='rekening_koran_bank'else'')+'>Saya memakai bukti rekening koran bank, bukan perhitungan kas fisik.</label><button>Simpan bukti bank</button></form>'

def proof_editor(s,csrf,key,revision,values,*,can_correct=True):
    deletion=values.get('bukti_aksi')=='batal';effect='Bukti dihapus dari pilihan aktif. Riwayat tetap ada; tidak membuat bukti pengganti, nomor baru atau jurnal.'if deletion else'Bukti asal tetap tersimpan. Pengganti memperoleh nomor bukti baru. Alokasi tidak dipindahkan dan jurnal tidak dibuat.'
    result='<form method="post" data-proof-editor>'+hidden(s,csrf,key,revision)+'<label>Tindakan<select name="bukti_aksi">'+('<option value="koreksi"'+(' selected'if not deletion else'')+'>Ubah bukti (buat pengganti)</option>'if can_correct else'')+'<option value="batal"'+(' selected'if deletion else'')+'>Hapus bukti salah / duplikat</option></select></label>'+input_field('alasan','Alasan',values,required=True)+'<fieldset data-proof-replacement'+(' hidden'if deletion else'')+'><legend>Bukti pengganti (untuk Ubah)</legend>'+input_field('tanggal','Tanggal',values,kind='date')+direction(values)+input_field('jumlah','Nominal IDR (tanpa pemisah ribuan)',values)+input_field('referensi','Referensi bank',values,limit=200)+input_field('deskripsi','Deskripsi',values)+'</fieldset><p data-proof-effect>'+effect+'</p><noscript><p>Ubah memakai isian pengganti. Hapus mengabaikan isian pengganti dan tidak membuat nomor baru.</p></noscript><label><input type="checkbox" name="konfirmasi" value="bukti" required'+(' checked'if values.get('konfirmasi')=='bukti'else'')+'>Saya sudah memeriksa bukti asal dan rincian tindakan.</label><button data-proof-save>'+('Hapus bukti'if deletion else'Simpan perubahan')+'</button></form>'
    return result+"""<script>(()=>{const f=document.querySelector('[data-proof-editor]');if(!f)return;const select=f.querySelector('[name=bukti_aksi]');select.addEventListener('change',()=>{const remove=select.value==='batal';f.querySelector('[data-proof-replacement]').hidden=remove;f.querySelector('[data-proof-effect]').textContent=remove?'Bukti dihapus dari pilihan aktif. Riwayat tetap ada; tidak membuat bukti pengganti, nomor baru atau jurnal.':'Bukti asal tetap tersimpan. Pengganti memperoleh nomor bukti baru. Alokasi tidak dipindahkan dan jurnal tidak dibuat.';f.querySelector('[data-proof-save]').textContent=remove?'Hapus bukti':'Simpan perubahan';});})();</script>"""

def validation_error(account,s,request,fields,message):
    """Known validation did not reach a successful write; preserve editable inputs."""
    response_context(request,s);csrf=request.cookies.get('lajur_csrf','');key=fields['key']
    try:
        with principal(s,read_snapshot=True)as c:context=reader.read(c,account,size=10)
    except ValueError as exc:raise HTTPException(404,'Rekening tidak tersedia pada perusahaan ini.')from exc
    revision=context['revisi']
    base=path(account);action=request.url.path
    intro='<p>Perbaiki isian berikut. Isian dan kunci permintaan dipertahankan.</p>'
    if action==base+'/manual':body=manual_editor(s,csrf,key,revision,fields,action)
    elif '/bukti/'in action:body=proof_editor(s,csrf,key,revision,fields,can_correct=context['aktif'])
    elif action==base+'/periksa':
        with principal(s,read_snapshot=True)as c:
            context=reader.read(c,account);banks=reader.read(c,account,size=20)['rows'];journals=reader.read(c,account,side='jurnal',size=20)['rows']
        bank=fields.get('bank',[]);journal=fields.get('journal',[]);amount=fields.get('amount',[])
        def options(rows,side,value):
            result='<option value="">Pilih bukti</option>';known=False
            for row in rows:
                ident=str(row['id'])+(':'+str(row['urutan'])if side=='jurnal'else'');selected=ident==value;known=known or selected
                result+='<option value="'+E(ident)+'"'+(' selected'if selected else'')+'>'+E(choice_label(row))+'</option>'
            if value and not known:result+='<option selected value="'+E(value)+'">Pilihan sebelumnya — periksa kembali rincian</option>'
            return result
        body='<form method="post" action="'+base+'/periksa">'+hidden(s,csrf,key,context['revisi'])
        for i in range(min(50,max(len(bank),len(journal),len(amount),1))):
            b=bank[i]if i<len(bank)else'';j=journal[i]if i<len(journal)else'';a=amount[i]if i<len(amount)else''
            body+='<fieldset><legend>Pasangan '+str(i+1)+'</legend><label>Bukti bank<select name="bank">'+options(banks,'bank',b)+'</select></label><label>Baris jurnal<select name="journal">'+options(journals,'jurnal',j)+'</select></label>'+input_field('amount','Dialokasikan (IDR)',dict(amount=a))+'</fieldset>'
        body+=input_field('catatan','Catatan',fields)+'<button>Periksa pencocokan</button></form>'
    elif action==base+'/batal':
        body='<form method="post" action="'+base+'/batal">'+hidden(s,csrf,key,revision)+'<input type="hidden" name="cocok_id" value="'+E(fields.get('cocok_id',''))+'">'+input_field('alasan','Alasan pembatalan',fields)+'<label><input type="checkbox" name="konfirmasi" value="batal" required>Saya membatalkan alokasi; bukti dan jurnal tetap utuh.</label><button>Batalkan pencocokan</button></form>'
    else:body='<p><a href="'+base+'">Periksa kembali pasangan dari rekening</a>. Belum ada penyimpanan baru yang terkonfirmasi dari isian ini.</p>'
    return shell(account,message or'Periksa pilihan, nominal, alasan dan konfirmasi tindakan.',intro+body,s,422)

def forms(data,banks,journals,s,csrf,history,*,writable=False):
    base=path(data['akun']);common=lambda:hidden(s,csrf,uuid4(),data['revisi'])
    manual='<section class="panel"><h2>Tambah bukti rekening koran manual</h2>'+manual_editor(s,csrf,uuid4(),data['revisi'],{},base+'/manual')+'</section>'
    def options(rows,side):
        return '<option value="">Pilih bukti</option>'+''.join('<option value="'+E(str(r['id'])+(':'+str(r['urutan'])if side=='jurnal'else''))+'">'+E(choice_label(r))+'</option>'for r in rows if r['sisa']>0 and r.get('bukti_aktif',True))
    chooser=lambda side:'<button type="button" data-choice="'+side+'" data-step="-1" disabled>Sebelumnya</button><span data-page="'+side+'" aria-live="polite">Pilihan halaman 1</span><button type="button" data-choice="'+side+'" data-step="1">Berikutnya</button>'
    row='<fieldset class="pair"><legend>Pasangan</legend><label>Bukti bank<select name="bank" aria-label="Bukti bank">'+options(banks,'bank')+'</select></label>'+chooser('bank')+'<label>Baris jurnal<select name="journal" aria-label="Baris jurnal">'+options(journals,'jurnal')+'</select></label>'+chooser('jurnal')+'<label>Dialokasikan (IDR)<input name="amount" inputmode="decimal"></label></fieldset>'
    match='<section class="panel"><h2>Pilih pasangan</h2><p>Pilih bukti dan nominal yang dialokasikan. Sisa kedua sisi diperiksa sebelum konfirmasi. Pilihan berhalaman 20 baris per sisi. Gunakan Sebelumnya/Berikutnya untuk bukti lama; pilihan yang sudah dipilih tetap dipertahankan.</p><form method="post" action="'+base+'/periksa">'+common()+'<div id="pairs">'+row+'</div><button type="button" id="add-pair">Tambah pasangan</button><label>Catatan<input name="catatan" maxlength="480"></label><button>Periksa pencocokan</button></form></section><script>(()=>{const b=document.getElementById("add-pair"),p=document.getElementById("pairs");b.onclick=()=>{if(p.children.length>=50)return;const r=p.firstElementChild.cloneNode(true);r.querySelectorAll("input,select").forEach(x=>x.value="");p.append(r);r.querySelector("select").focus();};})();</script>'
    match+='<script>(()=>{const root=document.getElementById("pairs");root.addEventListener("click",async event=>{const b=event.target.closest("button[data-choice]");if(!b)return;const f=b.closest("fieldset"),side=b.dataset.choice,select=f.querySelector("select[name="+(side==="bank"?"bank":"journal")+"]"),status=f.querySelector("[data-page="+side+"]"),current=Number(status.dataset.number||1),page=current+Number(b.dataset.step);if(page<1)return;const buttons=f.querySelectorAll("button[data-choice="+side+"]");buttons.forEach(x=>x.disabled=true);try{const response=await fetch("'+base+'/pilihan?sisi="+side+"&page="+page,{credentials:"same-origin",cache:"no-store"});if(!response.ok)throw Error();const data=await response.json(),value=select.value,chosen=value?select.selectedOptions[0].cloneNode(true):null;select.replaceChildren(new Option("Pilih bukti",""));if(chosen)select.append(chosen);for(const row of data.rows){if(row.value!==value)select.append(new Option(row.label,row.value));}select.value=value;status.dataset.number=String(page);status.textContent="Pilihan halaman "+page;buttons.forEach(x=>x.disabled=(Number(x.dataset.step)<0?page===1:!data.more));}catch(_){status.textContent="Pilihan belum dapat dimuat. Coba lagi.";buttons.forEach(x=>x.disabled=false);}});})();</script>'
    cancel=''
    for h in history:
        if writable and h['aksi']=='cocok' and h['aktif']:
            cancel+='<details><summary>Batalkan pasangan '+E(h.get('nomor')or str(h['id'])[:8])+'</summary><form method="post" action="'+base+'/batal">'+common()+'<input type="hidden" name="cocok_id" value="'+E(h['id'])+'"><label>Alasan pembatalan<input name="alasan" maxlength="480" required></label><label><input type="checkbox" name="konfirmasi" value="batal" required>Saya membatalkan alokasi; bukti dan jurnal tetap utuh.</label><button>Batalkan pencocokan</button></form></details>'
    return '<style>.pair{display:grid;gap:12px;margin:16px 0;min-width:0}.pair label{min-width:0}.pair select{max-width:100%}.recon-actions input[type=checkbox]{display:inline-block;width:20px;min-height:20px;vertical-align:middle}.recon-actions label{display:block;margin:10px 0}</style><div class="recon-actions">'+ (manual+match if data['aktif']and writable else'<p>Mode baca atau rekening nonaktif: bukti dan jejak tetap dapat dibaca; perubahan dimatikan.</p>')+'<section class="panel"><h2>Koreksi alokasi</h2>'+cancel+'</section></div>'

@router.get('/kas-bank/{account}/rekonsiliasi')
def home(request:Request,account:str,sisi:str='bank',status:str='semua',page:int=1,per_page:int|None=None,history_page:int=1):
    s=session(request);csrf=request.cookies.get('lajur_csrf','')
    per_page=list_size()if per_page is None else per_page
    if sisi not in ('bank','jurnal')or status not in reader.STATUSES or not 1<=page<=100000 or per_page not in(10,20,50,100)or not 1<=history_page<=100000:raise HTTPException(422,'Filter atau halaman tidak sah.')
    def load():
        with principal(s,read_snapshot=True)as c:
            data=reader.read(c,account,side=sisi,status=status,page=page,size=per_page)
            banks=reader.read(c,account,size=20)['rows'];journals=reader.read(c,account,side='jurnal',size=20)['rows'];history=reader.history(c,account,size=20,page=history_page)
        audit_pager='<nav aria-label="Halaman jejak">'
        for target,label,enabled in [(history_page-1,'Jejak sebelumnya',history_page>1),(history_page+1,'Jejak berikutnya',len(history)>20)]:
            if enabled:audit_pager+='<a href="'+path(account)+'?'+urlencode(dict(sisi=sisi,status=status,page=page,per_page=per_page,history_page=target))+'">'+label+'</a> '
        return view.render(data,history[:20],prototype=False,history_page=history_page)+audit_pager+'</nav>'+forms(data,banks,journals,s,csrf,history[:20],writable=gate.writable())
    scaffold=dict(akun=account,nama='Rekening',aktif=False,revisi=0,side=sisi,status=status,page=page,size=per_page,more=False,rows=None)
    try:return web._stream_page('Rekonsiliasi Bank',s,request,load,view.render(scaffold,prototype=False,history_page=history_page))
    except ValueError as exc:raise HTTPException(422,str(exc))from exc

@router.get('/kas-bank/{account}/rekonsiliasi/pilihan')
def choices(request:Request,account:str,sisi:str='bank',page:int=1):
    s=session(request)
    try:
        with principal(s,read_snapshot=True)as c:data=reader.read(c,account,side=sisi,page=page,size=20)
    except ValueError as exc:raise HTTPException(422,str(exc))from exc
    rows=[dict(value=str(r['id'])+(':'+str(r['urutan'])if sisi=='jurnal'else''),label=choice_label(r))for r in data['rows']if r['sisa']>0 and r.get('bukti_aktif',True)]
    response_context(request,s)
    return JSONResponse(jsonable_encoder(dict(rows=rows,more=data['more'])),headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})

@router.post('/kas-bank/{account}/rekonsiliasi/manual')
def manual(request:Request,account:str,company:UUID=Form(...),csrf:str=Form(...),key:UUID=Form(...),revision:int=Form(...),tanggal:str=Form(...),arah:str=Form(...),jumlah:str=Form(...),referensi:str=Form(...),deskripsi:str=Form(''),konfirmasi:str=Form(...)):
    s=session(request,write=True);csrf_guard(request,s,csrf,company)
    try:
        if arah not in('masuk','keluar')or konfirmasi!='rekening_koran_bank':raise ValueError('Pilih arah Masuk/Keluar dan konfirmasikan sumber rekening koran.')
        payload=statement_payload(account,tanggal,arah,jumlah,referensi,deskripsi)
        with principal(s)as c:api.write(c,'manual',key,revision,payload)
    except (ValueError,psycopg.Error)as failure:return error(account,s,request,{k:v for k,v in locals().copy().items()if k in ('company','csrf','key','revision','tanggal','arah','jumlah','referensi','deskripsi','konfirmasi','bank','journal','amount','catatan','payload','cocok_id','alasan') and not isinstance(v,dict)},failure=failure)
    response_context(request,s)
    return RedirectResponse(path(account),303)

@router.post('/kas-bank/{account}/rekonsiliasi/periksa')
def preview(request:Request,account:str,company:UUID=Form(...),csrf:str=Form(...),key:UUID=Form(...),revision:int=Form(...),bank:list[str]=Form(...),journal:list[str]=Form(...),amount:list[str]=Form(...),catatan:str=Form('')):
    s=session(request,write=True);csrf_guard(request,s,csrf,company)
    try:
        allocations=api.pairs(bank,journal,amount)
        with principal(s,read_snapshot=True)as c:rows=api.review(c,account,revision,allocations)
        payload=dict(akun=account,alokasi=allocations,catatan=catatan)
        body='<section class="panel"><h2>Konfirmasi pasangan</h2><p>Belum ada pencocokan disimpan. Periksa setiap alokasi berikut.</p>'+preview_rows(rows)+'<form method="post" action="'+path(account)+'/cocok">'+hidden(s,csrf,key,revision)+'<input type="hidden" name="payload" value="'+E(json.dumps(payload))+'"><label><input type="checkbox" name="konfirmasi" value="cocok" required>Saya telah memeriksa bukti dan alokasi kedua sisi.</label><button>Konfirmasi pencocokan</button></form></section>'
        response_context(request,s)
        return shell(account,'',body,s)
    except (ValueError,psycopg.Error)as failure:return error(account,s,request,{k:v for k,v in locals().copy().items()if k in ('company','csrf','key','revision','tanggal','arah','jumlah','referensi','deskripsi','konfirmasi','bank','journal','amount','catatan','payload','cocok_id','alasan') and not isinstance(v,dict)},failure=failure)

@router.post('/kas-bank/{account}/rekonsiliasi/cocok')
def match(request:Request,account:str,company:UUID=Form(...),csrf:str=Form(...),key:UUID=Form(...),revision:int=Form(...),payload:str=Form(...),konfirmasi:str=Form(...)):
    s=session(request,write=True);csrf_guard(request,s,csrf,company)
    try:
        if len(payload)>50000 or konfirmasi!='cocok':raise ValueError()
        data=json.loads(payload)
        if type(data)is not dict or data.get('akun')!=account:raise ValueError()
        with principal(s)as c:api.write(c,'cocok',key,revision,data)
    except (ValueError,psycopg.Error)as failure:return error(account,s,request,{k:v for k,v in locals().copy().items()if k in ('company','csrf','key','revision','tanggal','arah','jumlah','referensi','deskripsi','konfirmasi','bank','journal','amount','catatan','payload','cocok_id','alasan') and not isinstance(v,dict)},failure=failure)
    response_context(request,s)
    return RedirectResponse(path(account),303)

@router.post('/kas-bank/{account}/rekonsiliasi/batal')
def cancel(request:Request,account:str,company:UUID=Form(...),csrf:str=Form(...),key:UUID=Form(...),revision:int=Form(...),cocok_id:UUID=Form(...),alasan:str=Form(...),konfirmasi:str=Form(...)):
    s=session(request,write=True);csrf_guard(request,s,csrf,company)
    try:
        if konfirmasi!='batal':raise ValueError()
        with principal(s)as c:api.write(c,'batal',key,revision,dict(akun=account,cocok_id=str(cocok_id),alasan=alasan))
    except (ValueError,psycopg.Error)as failure:return error(account,s,request,{k:v for k,v in locals().copy().items()if k in ('company','csrf','key','revision','tanggal','arah','jumlah','referensi','deskripsi','konfirmasi','bank','journal','amount','catatan','payload','cocok_id','alasan') and not isinstance(v,dict)},failure=failure)
    response_context(request,s)
    return RedirectResponse(path(account),303)


def preview_rows(rows):
    result=''
    for r in rows:
        direction='Masuk'if r['bank'][3]>0 else'Keluar'
        result+='<section><p>Bukti bank '+E(r['bank'][1])+' · '+E(tanggal_tampil(r['bank'][0]))+' · '+direction+' '+rupiah(abs(r['bank'][3]))+'</p><p>Jurnal '+E(r['jurnal'][1])+' · '+E(tanggal_tampil(r['jurnal'][0]))+' · baris '+str(r['alokasi']['urutan'])+' · '+direction+' '+rupiah(abs(r['jurnal'][2]))+'</p><p>Dialokasikan '+rupiah(r['alokasi']['jumlah_minor'])+'</p><p>Sisa bank: '+rupiah(r['bank_sisa_sebelum'])+' → '+rupiah(r['bank_sisa_sesudah'])+' · Sisa jurnal: '+rupiah(r['jurnal_sisa_sebelum'])+' → '+rupiah(r['jurnal_sisa_sesudah'])+'</p></section>'
    return result

@router.get('/kas-bank/{account}/rekonsiliasi/bukti/{ident}')
def statement_detail(request:Request,account:str,ident:UUID):
    s=session(request)
    with principal(s,read_snapshot=True)as c:
        try:d=reader.statement(c,account,ident)
        except ValueError as exc:raise HTTPException(404,str(exc))from exc
    response_context(request,s)
    trace=d['bukti_jejak']or{};body='<h2>'+E(d['nomor_bukti'])+'</h2><p>'+E(tanggal_tampil(d['tanggal']))+' · '+('Masuk'if d['jumlah_minor']>0 else'Keluar')+' '+rupiah(abs(d['jumlah_minor']))+'</p><p>Referensi bank: '+E(d['referensi'])+'</p><p>'+E(d['deskripsi'])+'</p><p>Dialokasikan aktif '+rupiah(d['teralokasi'])+' · sisa aktif '+rupiah(d['sisa'])+'</p>'
    body+='<details><summary>Jejak pembuatan bukti</summary><p>'+E(waktu_tampil(d['dibuat_pada']))+' · pengguna '+E(d['pembuat'])+' · prinsipal '+E(d['pembuat_prinsipal'])+'</p></details>'
    if not d.get('cakupan_sumber',True):body+='<p>Sebagian hubungan sumber/pengganti belum dapat diverifikasi dengan izin ini.</p>'
    if d.get('perlu_tinjau'):body+='<p role="note">Perlu tinjau sumber: jurnal pasangan telah dikoreksi/dibalik; alokasi historis tetap utuh.</p>'
    for relation in d.get('relasi_sumber')or():
        body+='<p><a href="/jurnal/'+E(relation['asal'])+'">Jurnal asal</a> → <a href="/jurnal/'+E(relation['pembalik'])+'">Pembalik</a>'+(' → <a href="/jurnal/'+E(relation['pengganti'])+'">Pengganti</a>'if relation.get('pengganti')else'')+'</p>'
    for key,label in(('asal','Bukti asal'),('pengganti','Bukti pengganti')):
        if trace.get(key):body+='<p><a href="'+path(account)+'/bukti/'+E(trace[key])+'">'+label+'</a></p>'
    if not d['bukti_aktif']:body+='<p>Bukti '+E(trace['aksi'])+' · '+E(trace['alasan'])+' · '+E(waktu_tampil(datetime.fromisoformat(trace['waktu'])))+' · '+E(trace['prinsipal'])+'</p>'
    elif d['teralokasi']>0:body+='<p role="note">Batalkan pencocokan aktif secara eksplisit pada jejak pencocokan terlebih dahulu. Bukti yang masih dialokasikan tidak dapat dikoreksi atau dibatalkan.</p>'
    elif gate.writable():
        values=dict(tanggal=str(d['tanggal']),arah='masuk'if d['jumlah_minor']>0 else'keluar',jumlah=str(abs(d['jumlah_minor'])//100)+'.'+str(abs(d['jumlah_minor'])%100).zfill(2),referensi=d['referensi'],deskripsi=d['deskripsi'],bukti_aksi='koreksi'if d['rekening_aktif']else'batal')
        body+=proof_editor(s,request.cookies.get('lajur_csrf',''),uuid4(),d['revisi'],values,can_correct=d['rekening_aktif'])
    return shell(account,'',body,s)

@router.post('/kas-bank/{account}/rekonsiliasi/bukti/{ident}')
def statement_change(request:Request,account:str,ident:UUID,company:UUID=Form(...),csrf:str=Form(...),key:UUID=Form(...),revision:int=Form(...),bukti_aksi:str=Form(...),alasan:str=Form(...),tanggal:str=Form(''),arah:str=Form(''),jumlah:str=Form(''),referensi:str=Form(''),deskripsi:str=Form(''),konfirmasi:str=Form(...)):
    s=session(request,write=True);csrf_guard(request,s,csrf,company)
    try:
        if bukti_aksi not in('koreksi','batal')or konfirmasi!='bukti':raise ValueError('Pilih Ubah/Hapus dan konfirmasikan rincian tindakan.')
        replacement=None
        if bukti_aksi=='koreksi':
            if arah not in('masuk','keluar'):raise ValueError('Pilih arah Masuk atau Keluar untuk bukti pengganti.')
            replacement=statement_payload(account,tanggal,arah,jumlah,referensi,deskripsi)
        payload=dict(akun=account,asal_id=str(ident),alasan=alasan,pengganti=replacement)
        with principal(s)as c:api.write(c,'bukti_ubah',key,revision,payload)
    except (ValueError,psycopg.Error)as failure:
        return error(account,s,request,{k:v for k,v in locals().copy().items()if k in('company','csrf','key','revision','bukti_aksi','alasan','tanggal','arah','jumlah','referensi','deskripsi','konfirmasi')},failure=failure)
    response_context(request,s)
    return RedirectResponse(path(account)+'/bukti/'+str(ident),303)
