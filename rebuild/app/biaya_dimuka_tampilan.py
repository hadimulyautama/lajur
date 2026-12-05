"""One payment and finite recognition; forecast is separate from posted actuals."""
from . import biaya_dimuka as domain,isian_tanggal
from .jurnal_umum_tampilan import money
from .produk_web import text
from .persediaan_forms import picker,json_data,cancel_control
from .persediaan_form_client import script
from .list_paging import size as list_size,controls,history_controls
from .tampilan_tanggal import tanggal_tampil
BASE=domain.BASE
STYLE='''<style>
.prepaid{min-width:0}.prepaid .intro{max-width:780px;color:var(--muted)}.prepaid fieldset{border:0;padding:0;margin:0;min-width:0}.prepaid .form-grid>div{min-width:0}.prepaid .picker-search{display:flex;gap:10px;flex-wrap:wrap;align-items:end}.prepaid .picker-search label{flex:1}.prepaid .pick-pages{display:flex;gap:10px;margin:12px 0}.prepaid small{color:var(--muted)}
.prepaid .impact,.prepaid .notice{padding:18px 20px;border:1px solid var(--line);border-radius:12px;background:var(--soft);margin:20px 0}.prepaid .actions{display:flex;align-items:center;gap:16px;flex-wrap:wrap;margin-top:20px}.prepaid .secondary{background:var(--surface);color:var(--link);border:1px solid var(--line)}.prepaid .danger{background:#922929;color:white}
.prepaid .summary{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}.prepaid .summary>div{min-width:0;padding:18px;background:var(--soft);border:1px solid var(--line);border-radius:12px}.prepaid .summary p{margin:0;color:var(--muted)}.prepaid .summary strong{display:block;font-size:23px;margin-top:8px;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.prepaid table{min-width:760px}.prepaid table.plan{min-width:530px}.prepaid .plan td:first-child,.prepaid .plan th:first-child{min-width:60px}.prepaid .money,.prepaid .day{white-space:nowrap;font-variant-numeric:tabular-nums}.prepaid th,.prepaid td{min-width:100px}.prepaid td:first-child{min-width:170px}.prepaid .error{padding:16px;background:var(--alert-bg);color:var(--alert);border-left:4px solid var(--alert)}.prepaid .flag{font-size:13px;padding:4px 8px;background:var(--soft);border:1px solid var(--line);border-radius:8px;display:inline-block}.prepaid dl{display:grid;grid-template-columns:minmax(130px,1fr) minmax(0,2fr);gap:10px 20px}.prepaid dt{color:var(--muted)}.prepaid dd{margin:0;overflow-wrap:anywhere}.prepaid details{margin:16px 0}.prepaid summary{cursor:pointer;min-height:44px;padding:10px 0;font-weight:650}
@media(max-width:760px){.prepaid .summary{grid-template-columns:1fr}.prepaid dl{grid-template-columns:1fr;gap:4px}.prepaid dd{margin-bottom:12px}.prepaid .actions button{width:100%}.prepaid .impact{padding:16px}.prepaid table{min-width:840px}}
</style>'''
CLIENT=script(r'''
 const field=name=>form.elements.namedItem(name)?.value||'';
 const day=value=>/^\d{4}-\d{2}-\d{2}$/.test(value)?value.split('-').reverse().join('-'):value;
 const line=(title,value)=>{const p=node('p');p.append(node('strong',title+' '),document.createTextNode(value));return p;};
 initializeStockForm({
  message:'Isi pembayaran, akun, dan jadwal untuk melihat dampak sebelum Simpan.',lookupURL:'/biaya-dibayar-di-muka/pilihan',statusURL:key=>'/biaya-dibayar-di-muka/status/'+encodeURIComponent(key),recoveryAtTop:true,
  isReady:()=>['tanggal','mulai','jumlah_bulan','nilai','akun_aset','akun_beban','rekening_bayar'].every(name=>field(name).trim()),
  render:data=>{
   const s=data.snapshot;impact.replaceChildren(node('h2',form.dataset.kind==='hapus'?'Dampak Hapus pencatatan':'Dampak sebelum Simpan'));
   if(form.dataset.kind==='hapus'){impact.append(line('Pembayaran asal dibalik:',money(s.total)+' pada '+day(s.tanggal)),line('Akun yang dibalik:',s.accounts.aset+' → '+s.accounts.kas),node('p','Neto pencatatan aset dan kas menjadi nol; jadwal berhenti. Ini tidak mengembalikan uang bank.'));return;}
   if(s.before){const b=s.before;impact.append(line('Pencatatan asal dibalik:',money(b.nilai)+' · '+b.accounts.aset+' → '+b.accounts.kas+' · '+day(b.tanggal)),line('Jadwal asal:',b.accounts.beban+' · '+day(b.mulai)+' sampai '+day(b.terakhir)+' · '+b.jumlah_bulan+' bulan'));for(const e of s.perubahan_kas)impact.append(line('Perubahan neto pencatatan kas '+e.akun+':',money(e.nilai)));}
   impact.append(line(s.before?'Pembayaran pengganti tercatat:':'Kas keluar sekali:',money(s.total)+' · '+s.accounts.kas+' · '+day(s.tanggal)),line('Aset bertambah:',money(s.total)+' · '+s.accounts.aset),line('Beban per bulan:',money(s.bulanan)+' · '+s.accounts.beban),line('Jadwal:',day(s.mulai)+' sampai '+day(s.terakhir)+' · '+s.jumlah_bulan+' bulan'),line('Pengakuan terakhir:',money(s.nilai_terakhir)+'; sisa aset akhir '+money(0)),node('p','Pengakuan bulanan tidak mengeluarkan kas lagi. Ini mencatat pembayaran yang sudah dilakukan, bukan transfer bank.'));
   if(s.jatuh_tempo>0)impact.append(node('p',s.jatuh_tempo+' pengakuan sudah jatuh tempo dan dapat diproses setelah Simpan. Setelah pengakuan pertama, Ubah/Hapus finansial dikunci.',{class:'notice'}));
   const details=node('details'),summary=node('summary','Rencana pengakuan — belum dibukukan'),wrap=node('div',undefined,{class:'table-wrap'}),table=node('table',undefined,{class:'plan'}),head=node('thead'),tr=node('tr');
   for(const title of['Bulan','Tanggal','Rencana beban','Sisa rencana'])tr.append(node('th',title,{scope:'col'}));head.append(tr);table.append(head);const body=node('tbody');
   for(const row of s.rencana){const tr=node('tr');for(const [i,value]of[String(row.ordinal),day(row.tanggal),money(row.nilai),money(row.sisa)].entries())tr.append(node('td',value,{class:i===1?'day':i>1?'money':''}));body.append(tr)}
   table.append(body);wrap.append(table);details.append(summary,wrap);impact.append(details);document.dispatchEvent(new CustomEvent('lajur:tables-updated'));
  }
 });
''')
def hidden(name,value):return '<input type="hidden" name="'+text(name)+'" value="'+text(value)+'">'
def forecast_html(s,kind):
    out='<h2>Dampak sebelum Simpan</h2>'
    if kind=='hapus':return out+'<p>Pencatatan '+money(s['total'])+' pada '+tanggal_tampil(s['tanggal'])+' dibalik: '+text(s['accounts']['aset'])+' → '+text(s['accounts']['kas'])+'. Jadwal berhenti; tidak ada refund bank.</p>'
    if s.get('before'):
        b=s['before'];out+='<p>Pencatatan asal dibalik: '+money(b['nilai'])+' · '+text(b['accounts']['aset'])+' → '+text(b['accounts']['kas'])+' · '+tanggal_tampil(b['tanggal'])+'. Jadwal asal '+tanggal_tampil(b['mulai'])+' sampai '+tanggal_tampil(b['terakhir'])+' ('+str(b['jumlah_bulan'])+' bulan), beban '+text(b['accounts']['beban'])+'.</p>'
        for e in s['perubahan_kas']:out+='<p>Perubahan neto pencatatan kas '+text(e['akun'])+': '+money(e['nilai'])+'</p>'
    out+='<p>'+('Pembayaran pengganti tercatat'if s.get('before')else 'Kas keluar sekali')+': '+money(s['total'])+' · '+text(s['accounts']['kas'])+' · '+tanggal_tampil(s['tanggal'])+'. Aset '+text(s['accounts']['aset'])+' bertambah '+money(s['total'])+'.</p><p>Beban '+text(s['accounts']['beban'])+' per bulan '+money(s['bulanan'])+'; pengakuan terakhir '+money(s['nilai_terakhir'])+'. Jadwal '+tanggal_tampil(s['mulai'])+' sampai '+tanggal_tampil(s['terakhir'])+' ('+str(s['jumlah_bulan'])+' bulan), sisa akhir '+money(0)+'. Pengakuan tidak mengeluarkan kas lagi. Ini mencatat pembayaran yang sudah dilakukan, bukan transfer bank.</p>'
    if s['jatuh_tempo']:out+='<p>'+str(s['jatuh_tempo'])+' pengakuan sudah jatuh tempo dan dapat diproses setelah Simpan; Ubah/Hapus finansial dikunci setelah pengakuan pertama.</p>'
    return out
def editor(root,values,options=None,*,kind='buat',before=None,state=None,error='',loading=False,uncertain=False,forecast=None):
    options=options or {};prefix='prepaid-loading'if loading else 'prepaid';deleting=kind=='hapus';readonly=loading or uncertain
    headers=''.join(hidden(k,values.get(k,''))for k in('csrf','company','permintaan','revisi','fingerprint'))
    if deleting or uncertain:headers+=''.join(hidden(k,values.get(k,''))for k in domain.FIELDS if k not in('csrf','company','permintaan','revisi','fingerprint'))
    accounts={k:options.get(k,dict(items=[],more=False))for k in('aset','beban','kas')}
    locked=bool(state and state.get('pernah_dicoba'))
    start=isian_tanggal.field('mulai','Pengakuan pertama',values.get('mulai',''),prefix=prefix,help_id=prefix+'-date-help')
    if locked:start=start.replace('name="mulai"','name="mulai" readonly').replace(' data-date-field','')
    if not deleting:
        fields=('<fieldset'+(' disabled'if readonly else '')+'><section class="panel"><h2>Pembayaran sekali</h2><p class="muted">Nomor: '+text(before['nomor']if before else 'Otomatis saat Simpan')+'</p><div class="form-grid">'
            +isian_tanggal.field('tanggal','Tanggal pembayaran',values.get('tanggal',''),prefix=prefix,help_id=prefix+'-date-help')
            +picker('rekening_bayar','Rekening pembayaran','kas',accounts['kas'],values.get('rekening_bayar',''),loading=loading)
            +'<div><label for="'+prefix+'-nilai">Nilai pembayaran (Rp)</label><input id="'+prefix+'-nilai" name="nilai" inputmode="decimal" required maxlength="30" placeholder="12000000" value="'+text(values.get('nilai',''))+'"><small>Tanpa pemisah ribuan; maksimal dua angka desimal.</small></div>'
            +'<div><label for="'+prefix+'-referensi">Referensi / uraian (opsional)</label><input id="'+prefix+'-referensi" name="referensi" maxlength="500" value="'+text(values.get('referensi',''))+'"></div></div></section>'
            +'<section class="panel"><h2>Pengakuan bulanan</h2><p class="muted">Pembayaran dicatat sebagai aset, lalu dipindahkan ke beban sesuai jadwal.</p><div class="form-grid">'
            +picker('akun_aset','Akun aset dibayar di muka','aset',accounts['aset'],values.get('akun_aset',''),loading=loading)
            +picker('akun_beban','Akun beban','beban',accounts['beban'],values.get('akun_beban',''),loading=loading)
            +start
            +'<div><label for="'+prefix+'-bulan">Jumlah bulan</label><input id="'+prefix+'-bulan" name="jumlah_bulan"'+(' readonly'if locked else '')+' type="number" min="1" max="120" step="1" required value="'+text(values.get('jumlah_bulan','12'))+'"></div></div><p id="'+prefix+'-date-help" class="muted">Format tanggal-bulan-tahun. Pengakuan pertama tidak boleh sebelum pembayaran. Tanggal akhir bulan mengikuti bulan masing-masing.</p></section></fieldset>')
    else:fields='<section class="panel"><h2>Hapus pencatatan salah</h2><p>'+text(before['nomor']if before else '')+'</p><p>Pembayaran tercatat '+money(before['nilai']if before else 0)+' akan dibalik pada tanggal asal '+tanggal_tampil(before['tanggal']if before else '')+'. Jadwal berhenti.</p><p>Gunakan bila pencatatan transaksinya salah. Ini bukan refund atau pengembalian uang dari bank.</p></section>'
    if locked and not deleting:fields+='<p class="notice">Pengakuan pertama dan jumlah bulan dikunci sejak percobaan pertama. Perbaiki akun atau pembayaran tanpa melompati kejadian yang tertahan.</p>'
    recovery=''
    if uncertain:recovery='<div data-engine-recovery><p role="status">Isian dikunci karena hasil Simpan belum diketahui. Periksa hasil sebelum mencoba lagi.</p><a href="'+BASE+'/status/'+text(values['permintaan'])+'" target="_blank" rel="noopener">Periksa hasil (tab baru)</a><button type="submit" data-retry>Coba simpan isian yang sama</button></div>'
    label='Hapus pencatatan salah'if deleting else 'Simpan perubahan'if kind=='ubah'else 'Simpan pembayaran & jadwal';cancel=BASE if kind=='buat'else BASE+'/'+str(root)
    return STYLE+isian_tanggal.STYLE+'<div class="prepaid"><p class="intro">Catat pembayaran yang sudah dilakukan sekali, lalu akui sebagai beban bulanan. Ini tidak mengirim pembayaran bank.</p>'+('<p class="error" role="alert" tabindex="-1" autofocus>'+text(error)+'</p>'if error else '')+f'<form class="prepaid-form" method="post" action="{BASE}/{root}/{kind}" data-kind="{kind}" data-loading="{int(loading)}" data-uncertain="{int(uncertain)}" data-writable="1">'+headers+fields+'<aside class="impact" data-impact aria-live="polite">'+(forecast_html(forecast,kind)if forecast else '<h2>Dampak sebelum Simpan</h2><p>'+('Menyiapkan akun dan jadwal…'if loading else 'Isi pembayaran, akun dan jadwal untuk melihat dampak.')+'</p>')+'</aside><div class="actions"><button type="submit" class="secondary" name="aksi" value="pratinjau" formnovalidate data-preview'+(' disabled'if readonly else '')+'>Hitung dampak</button><button type="submit" data-save'+(' class="danger"'if deleting else '')+(' disabled'if readonly else '')+'>'+label+'</button>'+cancel_control(cancel,uncertain=uncertain,deleting=deleting)+'</div>'+recovery+'<script type="application/json" data-choices>'+json_data({k:v['items']for k,v in accounts.items()})+'</script></form>'+CLIENT+isian_tanggal.SCRIPT+'</div>'

STATUS={'aktif':'Terjadwal','tertahan':'Tertahan','akses_dijeda':'Akses dijeda','selesai':'Selesai','dihapus':'Dihapus'}
REASON={'periode':'Periode tanggal pengakuan terkunci atau belum tersedia.','akun':'Periksa akun aset/beban yang aktif dan sesuai.','identitas':'Identitas kejadian sudah digunakan; perlu pemeriksaan admin.'}

def listing(rows,states,page,q='',*,loading=False):
    out=STYLE+'<div class="prepaid"><p class="intro">Pembayaran sekali, pengakuan beban bulanan, dan sisa aset per dokumen.</p><p><a class="action" href="'+BASE+'/baru">Tambah Biaya Dibayar di Muka</a></p><form method="get"><label>Cari nomor atau referensi<input name="q" value="'+text(q)+'" maxlength="160"></label><button>Cari</button></form><section class="panel"><div class="table-wrap"><table><thead><tr>'+''.join('<th scope="col">'+x+'</th>'for x in('Nomor / referensi','Tanggal bayar','Nilai pencatatan neto','Diakui','Sisa dokumen','Pengakuan berikut','Status'))+'</tr></thead><tbody>'
    for row in rows[:list_size()]:
        s=states[row['akar_id']];paid=0 if row['aksi']=='hapus'else row['nilai']
        out+='<tr><td><a href="'+BASE+'/'+str(row['akar_id'])+'">'+text(row['nomor'])+'</a><br><small>'+text(row['referensi'])+'</small></td><td class="day">'+tanggal_tampil(row['tanggal'])+'</td><td class="money">'+money(paid)+'</td><td class="money">'+money(s['diakui'])+'</td><td class="money">'+money(s['sisa'])+'</td><td class="day">'+(tanggal_tampil(s['berikutnya'])if s['berikutnya']else 'Tidak ada')+'</td><td><span class="flag">'+STATUS.get(s['status'],'Belum diketahui')+'</span></td></tr>'
    if not rows:out+='<tr><td colspan="7">'+('Memuat…'if loading else 'Tidak ada hasil untuk filter ini.'if q else 'Belum ada biaya dibayar di muka. Tambahkan pembayaran pertama untuk membuat jadwal.')+'</td></tr>'
    return out+'</tbody></table></div></section>'+controls(BASE,page,len(rows)>list_size(),query={'q':q},loading=loading)+'</div>'

def detail(row,state,events,versions,*,runner_enabled=False,hold=''):
    root=row['akar_id'];out=STYLE+'<div class="prepaid"><h2>'+text(row['nomor'])+'</h2><p>'+text(row['referensi'])+'</p>'
    if not runner_enabled and state['berikutnya']:out+='<p class="notice" role="status">Pemrosesan otomatis sedang dijeda. Jadwal dan jurnal yang sudah ada tetap tercatat.</p>'
    if state.get('terakhir_gagal'):
        fail=state['terakhir_gagal'];out+='<p class="notice">Pengakuan tanggal '+tanggal_tampil(fail['tanggal'])+' tertahan. '+REASON.get(fail['alasan'],'Periksa penyebabnya.')+' Kejadian berikut tidak dilompati.</p>'
    if state['status']=='akses_dijeda':out+='<p class="notice">Akses penanggung jawab dijeda. Pengakuan menunggu akses sah; pengalihan penanggung jawab belum tersedia.</p>'
    out+='<div class="summary">'+''.join('<div><p>'+label+'</p><strong>'+money(value)+'</strong></div>'for label,value in [('Nilai pencatatan neto',0 if row['aksi']=='hapus'else row['nilai']),('Beban sudah diakui',state['diakui']),('Sisa aset dokumen',state['sisa'])])+'</div><section class="panel"><h2>Pembayaran dan jadwal</h2><dl>'
    pairs=[('Status',STATUS.get(state['status'],state['status'])),('Tanggal pembayaran',tanggal_tampil(row['tanggal'])),('Rekening pembayaran',row['rekening_bayar']),('Akun aset',row['akun_aset']),('Akun beban',row['akun_beban']),('Pengakuan pertama',tanggal_tampil(row['mulai'])),('Jumlah bulan',str(row['jumlah_bulan'])),('Pengakuan berikut',tanggal_tampil(state['berikutnya'])if state['berikutnya']else 'Tidak ada — '+('dihapus'if row['aksi']=='hapus'else 'selesai'))]
    for label,value in pairs:out+='<dt>'+text(label)+'</dt><dd>'+text(value)+'</dd>'
    out+='</dl><p>Sisa ini milik dokumen ini, bukan saldo seluruh akun aset.</p>'
    if row['jurnal_bayar']:out+='<p><a href="/jurnal/'+str(row['jurnal_bayar'])+'">Jurnal pembayaran</a></p>'
    if row['pembalik_id']:out+='<p><a href="/jurnal/'+str(row['pembalik_id'])+'">Jurnal pembalik pembayaran</a></p>'
    if row['aksi']!='hapus':
        if hold:out+='<p class="notice">'+text(hold)+'</p>'
        else:out+='<div class="actions"><a class="action" href="'+BASE+'/'+str(root)+'/ubah">Ubah</a><a href="'+BASE+'/'+str(root)+'/hapus">Hapus pencatatan salah</a></div>'
    out+='</section>'
    if row['aksi']!='hapus' and state['berikutnya']:
        plan=domain.plan_from(row['payload']);out+='<details class="panel"><summary>Rencana berikut — belum dibukukan</summary><div class="table-wrap"><table class="plan"><thead><tr><th>Bulan</th><th>Tanggal</th><th>Rencana beban</th><th>Sisa rencana</th></tr></thead><tbody>'
        for e in plan.preview()[state['jumlah_berhasil']:]:out+='<tr><td>'+str(e.ordinal)+'</td><td class="day">'+tanggal_tampil(e.day)+'</td><td class="money">'+money(e.minor)+'</td><td class="money">'+money(e.remaining_minor)+'</td></tr>'
        out+='</tbody></table></div></details>'
    out+='<section class="panel"><h2>Riwayat pengakuan aktual</h2><p>Hanya kejadian berhasil yang menambah beban; percobaan gagal tidak mengubah saldo.</p><div class="table-wrap"><table><thead><tr>'+''.join('<th scope="col">'+x+'</th>'for x in('Bulan','Tanggal','Nilai','Hasil','Jurnal'))+'</tr></thead><tbody>'
    for e in events[:list_size()]:out+='<tr><td>'+str(e['ordinal'])+'</td><td class="day">'+tanggal_tampil(e['tanggal'])+'</td><td class="money">'+money(e['nilai'])+'</td><td>'+('Berhasil'if e['jenis']=='berhasil'else 'Tertahan — '+REASON.get(e['alasan'],e['alasan']))+'</td><td>'+('<a href="/jurnal/'+str(e['jurnal_id'])+'">Lihat jurnal</a>'if e['jurnal_id']else 'Tidak ada jurnal')+'</td></tr>'
    if not events:out+='<tr><td colspan="5">Belum ada pengakuan atau percobaan.</td></tr>'
    out+='</tbody></table></div>'+history_controls(events,'pengakuan_page','Pengakuan')+'</section><section class="panel"><h2>Riwayat versi</h2><div class="table-wrap"><table><thead><tr><th>Versi</th><th>Tindakan</th><th>Nilai</th><th>Jurnal</th></tr></thead><tbody>'
    for v in versions[:list_size()]:
        links=' · '.join('<a href="/jurnal/'+str(v[k])+'">'+label+'</a>'for k,label in [('jurnal_bayar','Pembayaran'),('pembalik_id','Pembalik')]if v[k])
        out+='<tr><td>'+str(v['versi'])+'</td><td>'+text(v['aksi'])+'</td><td class="money">'+money(v['nilai'])+'</td><td>'+links+'</td></tr>'
    return out+'</tbody></table></div>'+history_controls(versions,'versi_page','Versi')+'</section></div>'
