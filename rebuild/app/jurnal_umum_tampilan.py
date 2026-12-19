"""Accessible manual-journal form and audit detail, independent of stock UI."""
from .list_paging import history_controls
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from html import escape
from . import jurnal_umum as domain,isian_tanggal
from . import daftar_transaksi_mobile as mobile
from .tampilan_tanggal import tanggal_tampil
from .baris_jurnal_ui import controls as line_controls
BASE=domain.BASE
def e(value):return escape(str(value),quote=True)
def money(value):
    return 'Rp'+f'{value/100:,.2f}'.replace(',','X').replace('.',',').replace('X','.')
STYLE="""<style>
.journal-form{min-width:0}.journal-form fieldset{min-width:0}.journal-line{border:1px solid #ccd9cf;border-radius:12px;padding:16px;margin:16px 0;background:#fbfdfb}
.journal-line legend{font-weight:700;padding:0 6px}.journal-fields{display:grid;grid-template-columns:minmax(160px,1.2fr) minmax(180px,1.5fr) repeat(2,minmax(130px,1fr));gap:12px;align-items:end}.journal-fields>*{min-width:0}
.journal-fields input{width:100%}.journal-form .journal-impact{padding:18px;border:1px solid #aac3b0;background:#f1f7f2;border-radius:12px;margin:18px 0}
.journal-actions{display:flex;gap:14px;align-items:center;flex-wrap:wrap}.journal-form .secondary{background:#edf3ee;color:#23503d;border:1px solid #92aa9a}.journal-error{padding:14px;background:#fff0ed;border-left:4px solid #a32e23}.journal-error:focus{outline:3px solid var(--focus,#28754e);outline-offset:3px}
.journal-summary{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}.journal-summary>*{min-width:0;overflow-wrap:anywhere}.journal-table{min-width:650px}.journal-list td{vertical-align:top}.journal-list td:nth-child(2){min-width:170px;max-width:480px;overflow-wrap:anywhere}.journal-status{display:block;width:fit-content;margin-top:6px;padding:2px 8px;border:1px solid #c2d4c8;border-radius:20px;background:#f1f7f2;font-size:.85rem;color:#264f3b}.journal-table .number{white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}
@media(max-width:900px){.journal-fields{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:580px){.journal-fields{grid-template-columns:repeat(2,minmax(0,1fr))}.journal-fields>label:nth-child(-n+2){grid-column:1/-1}.journal-summary{grid-template-columns:minmax(0,1fr)}.journal-line{padding:12px}.journal-actions>button{width:100%}}
</style>"""
CLIENT=r"""<script>(()=>{
const f=document.querySelector('[data-journal-form]');if(!f)return;
const list=f.querySelector('[data-journal-lines]'),out=f.querySelector('[data-journal-total]'),save=f.querySelector('[data-journal-save]');
const saveLabel=save.textContent,transport=document.createElement('p'),check=document.createElement('a'),pendingKey='lajur.journal.pending.v1';
transport.hidden=true;transport.dataset.journalTransportCheck='1';check.textContent='Periksa hasil Simpan';
const actionURL=new URL(f.action,location.origin),parts=actionURL.pathname.split('/'),kind=parts.at(-1),root=parts.at(-2),base=parts.slice(0,-2).join('/'),actor=f.dataset.journalActor||'',company=f.elements.company.value;
const uuid=v=>/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(v||'');
const ownPending=()=>{try{const p=JSON.parse(sessionStorage.getItem(pendingKey)||'null');return p&&(p.base===base||base==='/jurnal-manual'&&p.base==='/jurnal-umum')&&p.company===company&&p.actor===actor&&uuid(p.key)&&uuid(p.root)&&['buat','ubah'].includes(p.kind)&&(kind==='buat'&&p.kind==='buat'||p.kind===kind&&p.root===root)?p:null;}catch{return null;}};
const displayPending=p=>{check.href=base+'/status/'+encodeURIComponent(p?.key||f.elements.permintaan.value);transport.hidden=false;};
transport.append(check,document.createTextNode(' — Jika respons terputus, periksa hasil sebelum mencoba lagi. Identitas permintaan tetap sama agar tidak ganda.'));save.parentElement.after(transport);
const restorePending=()=>{const p=ownPending();if(p){displayPending(p);if(kind==='buat'&&p.kind==='buat'){f.action=base+'/'+p.root+'/buat';f.elements.permintaan.value=p.key;}}if(f.dataset.sent){displayPending(p);delete f.dataset.sent;save.disabled=false;save.textContent=saveLabel;}};
restorePending();window.addEventListener('pageshow',restorePending);
const minor=v=>{v=v.trim()||'0';if(!/^\d{1,13}(?:\.\d{1,2})?$/.test(v))return null;let[a,b='']=v.split('.');return BigInt(a)*100n+BigInt(b.padEnd(2,'0'));};
const fmt=n=>(Number(n)/100).toLocaleString('id-ID',{style:'currency',currency:'IDR'});
const update=()=>{let d=0n,k=0n,valid=true;const lines=[...list.children];
 lines.forEach((line,i)=>{line.querySelector('legend').textContent='Baris '+(i+1);line.querySelector('[data-remove]').value='hapusbaris:'+i;line.querySelector('[data-remove]').setAttribute('aria-label','Hapus baris '+(i+1));line.querySelector('[data-remove]').disabled=lines.length<=2;
 let dr=minor(line.querySelector('[name=debit]').value),cr=minor(line.querySelector('[name=kredit]').value);
 if(dr===null||cr===null||dr>100000000000000n||cr>100000000000000n||(dr>0n)===(cr>0n))valid=false;else{d+=dr;k+=cr;}});
 if(d>100000000000000n||k>100000000000000n)valid=false;
 out.textContent='Debit '+fmt(d)+' · Kredit '+fmt(k)+' · Selisih '+fmt(d-k)+(valid&&d===k&&d>0n?' — Seimbang':' — Periksa baris dan keseimbangan');
 f.querySelector('[data-add]').disabled=lines.length>=50;
};
f.querySelector('[data-add]').addEventListener('click',ev=>{ev.preventDefault();if(list.children.length>=50)return;const line=list.firstElementChild.cloneNode(true);line.querySelectorAll('input').forEach(i=>{i.value='';i.removeAttribute('id');});line.querySelectorAll('label').forEach(l=>l.removeAttribute('for'));list.append(line);update();line.querySelector('input').focus();});
f.addEventListener('click',ev=>{const b=ev.target.closest('[data-remove]');if(!b)return;ev.preventDefault();if(list.children.length<=2)return;const next=b.closest('fieldset').nextElementSibling||b.closest('fieldset').previousElementSibling;b.closest('fieldset').remove();update();next?.querySelector('input')?.focus();});
f.addEventListener('input',update);f.addEventListener('submit',ev=>{if(ev.submitter?.name==='aksi'&&ev.submitter.value!=='simpan')return;if(f.dataset.sent){ev.preventDefault();return;}f.dataset.sent='1';transport.hidden=false;try{const u=new URL(f.action,location.origin);sessionStorage.setItem(pendingKey,JSON.stringify({base,company,actor,root:u.pathname.split('/').at(-2),kind,key:f.elements.permintaan.value}));}catch{}displayPending(null);save.disabled=true;save.textContent='Menyimpan…';});
update();
})();</script>"""
ERROR_FOCUS='<script>(()=>{const alert=document.querySelector("main .journal-error[role=alert]");if(alert){alert.tabIndex=-1;alert.focus();}})();</script>'
def hidden(name,value):return '<input type="hidden" name="'+e(name)+'" value="'+e(value)+'">'
def recovery(root,values,kind,error=''):
    body=STYLE+'<section class="panel"><h2>Periksa hasil Simpan</h2><div class="journal-error" role="alert">'+e(error or 'Hasil Simpan belum dapat dipastikan.')+'</div><p>Isian dan identitas permintaan tetap disimpan pada halaman ini. Periksa hasil terlebih dahulu; pemeriksaan tidak membuat jurnal.</p>'
    body+='<dl><dt>Tanggal</dt><dd>'+e(values['tanggal'])+'</dd><dt>Nomor</dt><dd>'+e(values['nomor'] or 'Otomatis saat Simpan')+'</dd><dt>Referensi</dt><dd>'+e(values['referensi'])+'</dd></dl><div class="table-wrap"><table class="journal-table"><thead><tr><th>Akun</th><th>Deskripsi</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>'
    for row in values['baris']:body+='<tr>'+''.join('<td>'+e(row[k])+'</td>' for k in ('akun','deskripsi','debit','kredit'))+'</tr>'
    body+='</tbody></table></div><form method="post" action="'+BASE+'/'+str(root)+'/'+kind+'/periksa">'
    for name in ('csrf','company','permintaan','revisi','tanggal','nomor','referensi'):body+=hidden(name,values[name])
    for row in values['baris']:
        for name in ('akun','deskripsi','debit','kredit'):body+=hidden(name,row[name])
    return body+'<button>Periksa hasil Simpan</button></form><p>Pemeriksaan tidak membatalkan permintaan yang sudah dikirim. Tidak ada pengiriman ulang otomatis.</p></section>'+ERROR_FOCUS

def editor(root,values,accounts,*,kind='buat',error='',uncertain=False,before=None):
    title={'buat':'Tambah Jurnal Manual','ubah':'Ubah Jurnal Manual','hapus':'Hapus Jurnal Manual'}[kind]
    head=STYLE+isian_tanggal.STYLE+'<section class="panel"><h2>'+('Konfirmasi Hapus Jurnal' if kind=='hapus' else 'Rincian jurnal')+'</h2>'
    if error:head+='<div class="journal-error" role="alert" tabindex="-1">'+e(error)+'</div>'
    if uncertain:return recovery(root,values,kind,error)
    fields=''.join(hidden(k,values[k]) for k in ('csrf','company','permintaan','revisi'))
    body='<form class="journal-form" data-journal-form data-journal-actor="'+e(values.get('operator_id',''))+'" method="post" action="'+BASE+'/'+str(root)+'/'+kind+'">'+fields
    if kind=='hapus':
        for k in ('tanggal','nomor','referensi'):body+=hidden(k,values[k])
        for r in values['baris']:
            for k in ('akun','deskripsi','debit','kredit'):body+=hidden(k,r[k])
        try:total=sum(r['debit'] for r in (before['baris'] if before else domain.payload(values)['baris']))
        except (domain.Invalid,ValueError,TypeError,KeyError):total=None
        body+='<p>Hapus '+e(values['nomor'])+' akan membalik jurnal sebesar '+(money(total) if total is not None else 'yang belum dapat dihitung; buka ulang konfirmasi dari detail')+'. Transaksi asal dan riwayat audit tetap tersimpan; efek saldo menjadi nol.</p><p>Tanggal pembalik: '+e(tanggal_tampil(values['tanggal']))+'.</p><div class="journal-actions"><button name="aksi" value="simpan"'+(' disabled' if total is None else '')+'>Hapus Jurnal</button><a href="'+BASE+'/'+str(root)+'">Batal</a></div></form></section>'
        return head+body+(ERROR_FOCUS if error else '')
    body+='<div class="form-grid">'+isian_tanggal.field('tanggal','Tanggal Transaksi',values['tanggal'],prefix='journal',help_id='journal-date-note')+'<div><label>Nomor<input name="nomor" maxlength="80" value="'+e(values['nomor'])+'" placeholder="Otomatis saat Simpan"'+(' required' if kind=='ubah' else '')+'></label></div><div class="wide"><label>Referensi<input name="referensi" maxlength="500" value="'+e(values['referensi'])+'"></label></div></div><p id="journal-date-note">Tanggal-bulan-tahun. Nominal rupiah tanpa pemisah ribuan; gunakan titik untuk desimal.</p>'
    body+=line_controls(values['baris'],accounts)
    if before:
        body+='<p>Jurnal sebelumnya: '+e(before['nomor'])+', '+money(sum(r['debit'] for r in before['baris']))+'. Simpan akan membalik versi sebelumnya dan membukukan isian ini dalam satu transaksi.</p>'
        body+='<details><summary>Baris sebelum perubahan</summary><p>Tanggal '+e(tanggal_tampil(before['tanggal']))+' · Referensi '+e(before['referensi'] or '—')+'</p><div class="table-wrap"><table class="journal-table"><thead><tr><th>Akun</th><th>Deskripsi</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>'
        for old in before['baris']:body+='<tr><td>'+e(old['akun'])+'</td><td>'+e(old['deskripsi'])+'</td><td>'+money(old['debit'])+'</td><td>'+money(old['kredit'])+'</td></tr>'
        body+='</tbody></table></div></details>'
    body+='<section class="journal-impact"><h3>Dampak sebelum Simpan</h3><p data-journal-total aria-live="polite">Debit dan kredit harus seimbang. Seluruh baris dibukukan sekaligus setelah Simpan berhasil.</p><noscript><p>Keseimbangan diperiksa saat Simpan; jika tidak valid, isian tetap dan tidak ada jurnal sebagian.</p></noscript></section><div class="journal-actions"><button name="aksi" value="simpan" data-journal-save>Simpan'+(' Perubahan' if kind=='ubah' else '')+'</button><a href="'+(BASE+'/'+str(root) if kind=='ubah' else BASE)+'">Batal</a></div></form></section>'
    return head+body+isian_tanggal.SCRIPT+CLIENT+(ERROR_FOCUS if error else '')
REPORT_STYLE="""<style>
.journal-report{min-width:0;max-width:100%;box-sizing:border-box}
.journal-report[aria-busy="true"] .list-paging [role="status"]{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0}
.journal-report-note{margin:0 0 18px;max-width:84ch;color:var(--muted,#53665b);font-size:13px;line-height:1.6}
.journal-report .table-wrap{max-width:100%;overflow-x:auto}
.journal-report .journal-list{width:100%;min-width:620px;border-collapse:collapse}
.journal-report .journal-list th{font-size:12px;color:var(--muted,#53665b);font-weight:650;text-align:left;background:var(--soft,#edf3ee);padding:12px 14px;border-bottom:1px solid var(--line,#d4dfd7)}
.journal-report .journal-list td{padding:14px;border-bottom:1px solid var(--line,#d4dfd7);vertical-align:top;line-height:1.5}
.journal-report .journal-list th:last-child,.journal-report .journal-list td:last-child{text-align:right}
.journal-report .journal-list td:nth-child(3){white-space:nowrap;font-variant-numeric:tabular-nums}
.journal-report .transaction-desktop>a{display:inline-flex;align-items:center;min-height:44px;font-weight:650;overflow-wrap:anywhere;text-underline-offset:4px}
.journal-report .transaction-desktop>a:focus-visible{outline:3px solid var(--focus,#28754e);outline-offset:3px}
.journal-report .journal-status{font-size:12px;line-height:1.5;color:var(--ink,#1b3027);background:var(--soft,#edf3ee);border-color:var(--line,#d4dfd7)}
.journal-report .journal-report-caption{position:absolute!important;width:1px!important;height:1px;padding:0;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0}
.journal-report-state{min-height:144px;display:flex;flex-direction:column;justify-content:center;gap:8px;text-align:center;color:var(--muted,#53665b);padding:18px;box-sizing:border-box;line-height:1.6}
.journal-report-state strong{font-size:14px;color:var(--ink,#1b3027);font-weight:650}
.journal-report .list-paging{border-top:1px solid var(--line,#d4dfd7);padding-top:16px;margin:18px 0 0}
@media screen and (max-width:760px){
 .journal-report{padding:14px}
 .journal-report-note{margin-bottom:14px}
 .journal-report .table-wrap{overflow:visible}
 .journal-report table[data-transaction-list] .transaction-mobile-card{grid-template-columns:minmax(0,1fr);gap:8px;padding:14px;min-height:0}
 .journal-report table[data-transaction-list] .transaction-mobile-card>span{grid-column:1/-1;text-align:left}
 .journal-report .transaction-party{font-size:14px;font-weight:700}
 .journal-report .transaction-amount{font-size:18px}
 .journal-report .transaction-number,.journal-report .transaction-balance{white-space:normal;overflow-wrap:anywhere;word-break:normal}
 .journal-report .transaction-meta{gap:8px}
 .journal-report .journal-report-state-row,.journal-report .journal-report-state-row>td{display:block;padding:0;border:0}
 .journal-report .list-paging form{align-items:end}
}
@media print{
 .journal-report .journal-report-caption{position:static!important;width:auto!important;height:auto;clip-path:none;margin:0 0 12px;white-space:normal}
}
</style>"""
LIST_HEAD='<thead><tr><th scope="col">Nomor</th><th scope="col">Referensi</th><th scope="col">Tanggal</th><th scope="col">Jumlah</th></tr></thead>'
def list_actions():
    from .jurnal_berulang_gate import configured as recurring_enabled
    body='<div class="journal-actions"><a href="'+BASE+'/baru">Tambah Jurnal</a>'
    if recurring_enabled():body+='<a href="/jurnal-umum/berulang">Transaksi Berulang</a>'
    return body+'</div>'
def listing(rows,page,*,loading=False,general=False):
    listing_base='/jurnal-umum' if general else BASE
    note='Seluruh jurnal yang sudah dibukukan, termasuk jurnal manual, transaksi modul dan pembalik. Ubah/Hapus dilakukan dari transaksi asal.' if general else 'Jurnal yang diinput sendiri serta draf lama yang belum diposting. Draf tidak mengubah saldo.'
    panel=('<section class="panel journal-report" aria-label="Daftar Jurnal Umum"'+(' aria-busy="true"' if loading else '')+'>') if general else '<section class="panel">'
    caption='<caption class="journal-report-caption">Jurnal Umum</caption>' if general else '<caption>Jurnal Manual</caption>'
    headings=LIST_HEAD.replace('>Nomor<','>Nomor jurnal<').replace('>Jumlah<','>Total debit<') if general else LIST_HEAD
    note_html='<p'+(' class="journal-report-note"'if general else'')+'>'+note+' Jumlah adalah total debit jurnal, bukan nominal faktur atau saldo bersih.</p>'
    body=STYLE+mobile.STYLE+(REPORT_STYLE if general else '')+panel+('' if general else list_actions())+note_html+'<div class="table-wrap"><table class="journal-table journal-list" data-transaction-list data-list-primary>'+caption+headings+'<tbody>'
    for r in rows[:list_size()]:
        legacy=r.get('jenis')=='lama';draft=r['aksi']=='draf'
        path=('/jurnal/'+str(r['id'])) if general else BASE+('/draf/' if legacy else '/')+str(r['akar_id'])
        label=r['nomor'] or ('Belum bernomor' if draft else 'Tanpa nomor jurnal')
        status={'buat':'Tercatat','ubah':'Diubah','hapus':'Dihapus','draf':'Draf','balik':'Pembalik'}[r['aksi']]
        total=domain.display_total(r['baris'])
        identity=('<small class="journal-status">Jurnal '+e(r['nomor_jurnal'])+'</small>' if r.get('nomor_jurnal') and r['nomor_jurnal']!=r.get('nomor') else '')
        first='<a href="'+path+'">'+e(label)+'</a>'+identity+'<span class="journal-status">'+status+'</span>'+('<small class="journal-status">Versi '+e(r['nomor_versi'])+'</small>' if r.get('nomor_versi') and r['nomor_versi']!=r['nomor'] else '')
        cells=[first,e(r['referensi'] or '—'),e(tanggal_tampil(r['tanggal']) if r['tanggal'] else 'Belum ditentukan'),(money(total) if total is not None else 'Periksa isian',{'class':'number'})]
        extra=('Jurnal '+str(r['nomor_jurnal'])if r.get('nomor_jurnal')and r['nomor_jurnal']!=r.get('nomor')else'')
        if general and r.get('nomor_versi') and r['nomor_versi']!=r.get('nomor'):extra+=(' · 'if extra else'')+'Versi '+str(r['nomor_versi'])
        body+=mobile.row(cells,day=r['tanggal'],url=path,number=('Referensi: '+r['referensi']if r['referensi']else'Tanpa referensi')if general else label,party=label if general else r['referensi']or'Jurnal tanpa referensi',amount=money(total)if total is not None else'Periksa isian',status=status,status_kind='warning'if draft else'danger'if r['aksi']=='hapus'else'neutral',marker='Total debit jurnal',balance=extra)
    if general and not rows and not loading:
        state='<strong>Belum ada jurnal terposting.</strong><span>Jurnal yang sudah dibukukan akan tampil di sini.</span>'
        body+='<tr class="journal-report-state-row" data-list-decoration="state"><td colspan="4"><div class="journal-report-state" role="status">'+state+'</div></td></tr>'
    elif not rows and not loading:body+='<tr><td colspan="4">Belum ada jurnal.</td></tr>'
    return body+'</tbody></table></div>'+mobile.SCRIPT+list_controls(listing_base,page,len(rows)>list_size(),count=len(rows),loading=loading)+'</section>'


def legacy_detail(row,*,csrf,company,posting_enabled,error="",posting_date="",request_key=None,revision=None):
    posted=bool(row['jurnal_id']);total=domain.display_total(row['baris'])
    body=STYLE+isian_tanggal.STYLE+'<section class="panel"><h2>'+('Jurnal pembalik' if row.get('pembalik') else 'Jurnal tercatat' if posted else 'Draf jurnal')+'</h2><dl class="journal-summary"><div><dt>Nomor</dt><dd>'+e(row.get('nomor') or ('Tanpa nomor jurnal' if posted else 'Belum bernomor'))+'</dd></div><div><dt>Referensi</dt><dd>'+e(row['referensi'] or '—')+'</dd></div><div><dt>Tanggal</dt><dd>'+e(tanggal_tampil(row['tanggal']) if row['tanggal'] else 'Belum ditentukan')+'</dd></div></dl>'
    if row.get('nomor_jurnal') and row['nomor_jurnal']!=row.get('nomor'):body+='<p>Nomor jurnal: <strong>'+e(row['nomor_jurnal'])+'</strong>.</p>'
    if row.get('nomor_jurnal_backfill'):body+='<p>Nomor jurnal diberikan saat pembaruan penomoran. Tanggal, nomor dokumen asal dan nilai pembukuan tetap.</p>'
    if row.get('nomor_versi') and row['nomor_versi']!=row.get('nomor'):body+='<p>Nomor versi: '+e(row['nomor_versi'])+'.</p>'
    if error:body+='<div class="journal-error" role="alert" tabindex="-1">'+e(error)+'</div>'
    body+='<div class="table-wrap"><table class="journal-table"><thead><tr><th>Akun</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>'
    for line in row['baris']:
        if not isinstance(line,dict):continue
        body+='<tr><td>'+e(line.get('akun','—'))+'</td>'
        for name in ('debit','kredit'):
            value=line.get(name);body+='<td class="number">'+(money(value) if type(value) is int and 0<=value<=100000000000000 else 'Periksa isian')+'</td>'
        body+='</tr>'
    body+='</tbody></table></div>'
    if posted:
        if row.get('sumber'):body+='<p>Dokumen asal: <a href="'+e(row['sumber'][1])+'">'+e(row['sumber'][0])+'</a>.</p>'
        elif row.get('label_sumber_jurnal'):body+='<p>Sumber: '+e(row['label_sumber_jurnal'])+'.</p>'
        body+='<p>Jurnal ini sudah dibukukan. Ubah/Hapus dilakukan pada transaksi asal, termasuk Jurnal Manual. Daftar Jurnal Umum tidak mengubah pembukuan.</p>'
    else:
        body+='<p>Belum diposting; draf ini tidak mengubah saldo. Nomor dan tanggal tidak pernah disimpan pada draf lama.</p>'
        problem=domain.legacy_problem(row['baris'])
        if problem:body+='<p role="status">'+e(problem)+'</p>'
        if posting_enabled and not problem and (revision is None or revision==row['revisi']):
            from uuid import uuid4
            body+='<form method="post" action="/draf/'+str(row['id'])+'/posting">'+hidden('csrf',csrf)+hidden('company',company)+hidden('revision',row['revisi'] if revision is None else revision)+hidden('request_key',request_key or uuid4())+isian_tanggal.field('posting_date','Tanggal Transaksi',posting_date,prefix='legacy',help_id='legacy-post-note')+'<p id="legacy-post-note">Posting akan membukukan '+money(total)+'. Debit dan kredit serta periode diperiksa sebelum disimpan.</p><button>Posting Jurnal</button> <a href="'+BASE+'">Batal</a></form>'
        else:body+='<p>Posting belum tersedia. Periksa isian dan ketersediaan periode sebelum membukukan jurnal.</p>'
        body+='<p>Ubah/Hapus draf lama belum tersedia di halaman ini.</p>'
    return body+'</section>'+isian_tanggal.SCRIPT

def detail(row,history,reason='',*,actor='',company=''):
    root=str(row['akar_id'])
    body=STYLE+mobile.STYLE+'<section class="panel"><h2>'+e(row['nomor'])+'</h2><div class="journal-actions">'
    if row['aksi']!='hapus' and not reason:body+='<a href="'+BASE+'/'+root+'/ubah">Ubah</a><a href="'+BASE+'/'+root+'/hapus">Hapus</a>'
    body+='</div>'
    if reason:body+='<p>'+e(reason)+' Ubah dan Hapus tidak tersedia.</p>'
    if row['aksi']=='hapus':body+='<p role="status">Jurnal dihapus. Jurnal asal dan pembalik tersimpan dalam riwayat.</p>'
    body+='<dl class="journal-summary"><div><dt>Tanggal Transaksi</dt><dd>'+e(tanggal_tampil(row['tanggal']))+'</dd></div><div><dt>Referensi</dt><dd>'+e(row['referensi'] or '—')+'</dd></div><div><dt>Versi</dt><dd>'+str(row['versi'])+'</dd></div></dl><div class="table-wrap"><table class="journal-table"><thead><tr><th>Akun</th><th>Deskripsi</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>'
    for r in row['baris']:body+='<tr><td>'+e(r['akun'])+'</td><td>'+e(r['deskripsi'])+'</td><td class="number">'+money(r['debit'])+'</td><td class="number">'+money(r['kredit'])+'</td></tr>'
    total=sum(r['debit'] for r in row['baris']);body+='</tbody><tfoot><tr><th colspan="2">Total</th><td class="number">'+money(total)+'</td><td class="number">'+money(total)+'</td></tr></tfoot></table></div></section><section class="panel"><h2>Riwayat jurnal</h2><ol data-record-items data-list-items data-list-primary>'
    for r in history[:list_size()]:
        body+='<li data-record-row data-row-key="'+e('jurnal-manual:'+str(root)+':versi:'+str(r['versi']))+'">Versi '+str(r['versi'])+' — '+e({'buat':'Dibuat','ubah':'Diubah','hapus':'Dihapus'}[r['aksi']])+': '+e(r['nomor'])
        for key,label in [('jurnal_id','Jurnal'),('pembalik_id','Pembalik')]:
            if r[key]:body+=' · <a href="/jurnal/'+str(r[key])+'">'+label+'</a>'
        body+='</li>'
    return body+'</ol>'+history_controls(history,'versi_page','Versi jurnal per halaman')+'</section>'+clear_pending(root,base=BASE,actor=actor,company=company)+mobile.SCRIPT

def clear_pending(root,*,base,actor,company):
    # Only request identifiers, never amounts, CSRF/session tokens or line data.
    import json
    if not actor or not company:return ''
    expected=dict(root=str(root),base=base,actor=str(actor),company=str(company))
    return '<script>(()=>{try{const k="lajur.journal.pending.v1",p=JSON.parse(sessionStorage.getItem(k)||"null"),e='+json.dumps(expected)+';if(p&&Object.keys(e).every(n=>p[n]===e[n]||(n==="base"&&e.base==="/jurnal-manual"&&p.base==="/jurnal-umum")))sessionStorage.removeItem(k);}catch{}})();</script>'
