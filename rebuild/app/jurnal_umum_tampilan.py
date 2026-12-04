"""Accessible manual-journal form and audit detail, independent of stock UI."""
from html import escape
from . import jurnal_umum as domain,isian_tanggal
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
.journal-actions{display:flex;gap:14px;align-items:center;flex-wrap:wrap}.journal-form .secondary{background:#edf3ee;color:#23503d;border:1px solid #92aa9a}.journal-error{padding:14px;background:#fff0ed;border-left:4px solid #a32e23}
.journal-summary{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}.journal-summary>*{min-width:0;overflow-wrap:anywhere}.journal-table{min-width:650px}.journal-table .number{white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}
@media(max-width:900px){.journal-fields{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:580px){.journal-fields,.journal-summary{grid-template-columns:minmax(0,1fr)}.journal-line{padding:12px}.journal-actions>button{width:100%}}
</style>"""
CLIENT=r"""<script>(()=>{
const f=document.querySelector('[data-journal-form]');if(!f)return;
const list=f.querySelector('[data-journal-lines]'),out=f.querySelector('[data-journal-total]'),save=f.querySelector('[data-journal-save]');
const saveLabel=save.textContent,transport=document.createElement('p'),check=document.createElement('a'),pendingKey='lajur.journal.pending.v1';
transport.hidden=true;transport.dataset.journalTransportCheck='1';check.textContent='Periksa hasil Simpan';
const actionURL=new URL(f.action,location.origin),parts=actionURL.pathname.split('/'),kind=parts.at(-1),root=parts.at(-2),base=parts.slice(0,-2).join('/'),actor=f.dataset.journalActor||'',company=f.elements.company.value;
const uuid=v=>/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(v||'');
const ownPending=()=>{try{const p=JSON.parse(sessionStorage.getItem(pendingKey)||'null');return p&&p.base===base&&p.company===company&&p.actor===actor&&uuid(p.key)&&uuid(p.root)&&['buat','ubah'].includes(p.kind)&&(kind==='buat'&&p.kind==='buat'||p.kind===kind&&p.root===root)?p:null;}catch{return null;}};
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
def hidden(name,value):return '<input type="hidden" name="'+e(name)+'" value="'+e(value)+'">'
def recovery(root,values,kind,error=''):
    body=STYLE+'<section class="panel"><h2>Periksa hasil Simpan</h2><div class="journal-error" role="alert">'+e(error or 'Hasil Simpan belum dapat dipastikan.')+'</div><p>Isian dan identitas permintaan tetap disimpan pada halaman ini. Periksa hasil terlebih dahulu; pemeriksaan tidak membuat jurnal.</p>'
    body+='<dl><dt>Tanggal</dt><dd>'+e(values['tanggal'])+'</dd><dt>Nomor</dt><dd>'+e(values['nomor'] or 'Otomatis saat Simpan')+'</dd><dt>Referensi</dt><dd>'+e(values['referensi'])+'</dd></dl><div class="table-wrap"><table class="journal-table"><thead><tr><th>Akun</th><th>Deskripsi</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>'
    for row in values['baris']:body+='<tr>'+''.join('<td>'+e(row[k])+'</td>' for k in ('akun','deskripsi','debit','kredit'))+'</tr>'
    body+='</tbody></table></div><form method="post" action="'+BASE+'/'+str(root)+'/'+kind+'/periksa">'
    for name in ('csrf','company','permintaan','revisi','tanggal','nomor','referensi'):body+=hidden(name,values[name])
    for row in values['baris']:
        for name in ('akun','deskripsi','debit','kredit'):body+=hidden(name,row[name])
    return body+'<button>Periksa hasil Simpan</button></form><p>Pemeriksaan tidak membatalkan permintaan yang sudah dikirim. Tidak ada pengiriman ulang otomatis.</p></section>'

def editor(root,values,accounts,*,kind='buat',error='',uncertain=False,before=None):
    title={'buat':'Tambah Jurnal Umum','ubah':'Ubah Jurnal Umum','hapus':'Hapus Jurnal Umum'}[kind]
    head=STYLE+isian_tanggal.STYLE+'<section class="panel"><h2>'+title+'</h2>'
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
        return head+body
    body+='<div class="form-grid">'+isian_tanggal.field('tanggal','Tanggal Transaksi',values['tanggal'],prefix='journal',help_id='journal-date-note')+'<div><label>Nomor<input name="nomor" maxlength="80" value="'+e(values['nomor'])+'" placeholder="Otomatis saat Simpan"'+(' required' if kind=='ubah' else '')+'></label></div><div class="wide"><label>Referensi<input name="referensi" maxlength="500" value="'+e(values['referensi'])+'"></label></div></div><p id="journal-date-note">Tanggal-bulan-tahun. Nominal rupiah tanpa pemisah ribuan; gunakan titik untuk desimal.</p>'
    body+=line_controls(values['baris'],accounts)
    if before:
        body+='<p>Jurnal sebelumnya: '+e(before['nomor'])+', '+money(sum(r['debit'] for r in before['baris']))+'. Simpan akan membalik versi sebelumnya dan membukukan isian ini dalam satu transaksi.</p>'
        body+='<details><summary>Baris sebelum perubahan</summary><p>Tanggal '+e(tanggal_tampil(before['tanggal']))+' · Referensi '+e(before['referensi'] or '—')+'</p><div class="table-wrap"><table class="journal-table"><thead><tr><th>Akun</th><th>Deskripsi</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>'
        for old in before['baris']:body+='<tr><td>'+e(old['akun'])+'</td><td>'+e(old['deskripsi'])+'</td><td>'+money(old['debit'])+'</td><td>'+money(old['kredit'])+'</td></tr>'
        body+='</tbody></table></div></details>'
    body+='<section class="journal-impact"><h3>Dampak sebelum Simpan</h3><p data-journal-total aria-live="polite">Debit dan kredit harus seimbang. Seluruh baris dibukukan sekaligus setelah Simpan berhasil.</p><noscript><p>Keseimbangan diperiksa saat Simpan; jika tidak valid, isian tetap dan tidak ada jurnal sebagian.</p></noscript></section><div class="journal-actions"><button name="aksi" value="simpan" data-journal-save>Simpan'+(' Perubahan' if kind=='ubah' else '')+'</button><a href="'+(BASE+'/'+str(root) if kind=='ubah' else BASE)+'">Batal</a></div></form></section>'
    return head+body+isian_tanggal.SCRIPT+CLIENT
def listing(rows,page):
    from .jurnal_berulang_gate import configured as recurring_enabled
    body=STYLE+'<section class="panel"><div class="journal-actions"><a href="'+BASE+'/baru">Tambah Jurnal</a><a href="/draf">Draf lama</a></div><p>Jurnal manual yang dibuat di halaman ini. Jurnal otomatis tetap dapat dibuka melalui Buku Besar dan dokumen asal.</p><div class="table-wrap"><table class="journal-table"><caption>Jurnal Umum</caption><thead><tr><th>Nomor</th><th>Referensi</th><th>Tanggal</th><th>Jumlah</th><th>Status</th></tr></thead><tbody>'
    if recurring_enabled():body=body.replace('<a href="/draf">Draf lama</a>','<a href="/jurnal-umum/berulang">Transaksi Berulang</a><a href="/draf">Draf lama</a>')
    for r in rows[:50]:
        body+='<tr><td><a href="'+BASE+'/'+str(r['akar_id'])+'">'+e(r['nomor'])+'</a></td><td>'+e(r['referensi'] or '—')+'</td><td>'+e(tanggal_tampil(r['tanggal']))+'</td><td class="number">'+money(sum(l['debit'] for l in r['baris']))+'</td><td>'+{'buat':'Tercatat','ubah':'Diubah','hapus':'Dihapus'}[r['aksi']]+'</td></tr>'
    if not rows:body+='<tr><td colspan="5">Belum ada jurnal manual.</td></tr>'
    body+='</tbody></table></div><nav aria-label="Halaman jurnal">'
    if page>1:body+='<a href="'+BASE+'?page='+str(page-1)+'">Sebelumnya</a> '
    if len(rows)>50:body+='<a href="'+BASE+'?page='+str(page+1)+'">Berikutnya</a>'
    return body+'</nav></section>'
def detail(row,history,reason='',*,actor='',company=''):
    root=str(row['akar_id'])
    body=STYLE+'<section class="panel"><h2>'+e(row['nomor'])+'</h2><div class="journal-actions"><a href="'+BASE+'">Kembali ke Jurnal Umum</a>'
    if row['aksi']!='hapus' and not reason:body+='<a href="'+BASE+'/'+root+'/ubah">Ubah</a><a href="'+BASE+'/'+root+'/hapus">Hapus</a>'
    body+='</div>'
    if reason:body+='<p>'+e(reason)+' Ubah dan Hapus tidak tersedia.</p>'
    if row['aksi']=='hapus':body+='<p role="status">Jurnal dihapus. Jurnal asal dan pembalik tersimpan dalam riwayat.</p>'
    body+='<dl class="journal-summary"><div><dt>Tanggal Transaksi</dt><dd>'+e(tanggal_tampil(row['tanggal']))+'</dd></div><div><dt>Referensi</dt><dd>'+e(row['referensi'] or '—')+'</dd></div><div><dt>Versi</dt><dd>'+str(row['versi'])+'</dd></div></dl><div class="table-wrap"><table class="journal-table"><thead><tr><th>Akun</th><th>Deskripsi</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>'
    for r in row['baris']:body+='<tr><td>'+e(r['akun'])+'</td><td>'+e(r['deskripsi'])+'</td><td class="number">'+money(r['debit'])+'</td><td class="number">'+money(r['kredit'])+'</td></tr>'
    total=sum(r['debit'] for r in row['baris']);body+='</tbody><tfoot><tr><th colspan="2">Total</th><td class="number">'+money(total)+'</td><td class="number">'+money(total)+'</td></tr></tfoot></table></div></section><section class="panel"><h2>Riwayat jurnal</h2><ol>'
    for r in history:
        body+='<li>Versi '+str(r['versi'])+' — '+e({'buat':'Dibuat','ubah':'Diubah','hapus':'Dihapus'}[r['aksi']])+': '+e(r['nomor'])
        for key,label in [('jurnal_id','Jurnal'),('pembalik_id','Pembalik')]:
            if r[key]:body+=' · <a href="/jurnal/'+str(r[key])+'">'+label+'</a>'
        body+='</li>'
    return body+'</ol></section>'+clear_pending(root,base=BASE,actor=actor,company=company)

def clear_pending(root,*,base,actor,company):
    # Only request identifiers, never amounts, CSRF/session tokens or line data.
    import json
    if not actor or not company:return ''
    expected=dict(root=str(root),base=base,actor=str(actor),company=str(company))
    return '<script>(()=>{try{const k="lajur.journal.pending.v1",p=JSON.parse(sessionStorage.getItem(k)||"null"),e='+json.dumps(expected)+';if(p&&Object.keys(e).every(n=>p[n]===e[n]))sessionStorage.removeItem(k);}catch{}})();</script>'
