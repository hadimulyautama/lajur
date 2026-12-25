"""One payment and finite recognition; forecast is separate from posted actuals."""
from . import biaya_dimuka as domain,isian_tanggal
from . import biaya69_tampilan as ui69
from . import daftar_transaksi_mobile as mobile
from .jurnal_umum_tampilan import money
from .produk_web import text
from .persediaan_forms import picker,json_data,cancel_control
from .persediaan_form_client import script
from .list_paging import size as list_size,controls,history_controls
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
BASE=domain.BASE
STYLE='''<style>
.prepaid{min-width:0}.prepaid .intro{max-width:780px;color:var(--muted)}.prepaid fieldset{border:0;padding:0;margin:0;min-width:0}.prepaid .form-grid>div{min-width:0}.prepaid .picker-search{display:flex;gap:10px;flex-wrap:wrap;align-items:end}.prepaid .picker-search label{flex:1}.prepaid .pick-pages{display:flex;gap:10px;margin:12px 0}.prepaid small{color:var(--muted)}
.prepaid .impact p{overflow-wrap:anywhere}.prepaid .impact,.prepaid .notice{padding:18px 20px;border:1px solid var(--line);border-radius:12px;background:var(--soft);margin:20px 0}.prepaid .actions{display:flex;align-items:center;gap:16px;flex-wrap:wrap;margin-top:20px}.prepaid .secondary{background:var(--surface);color:var(--link);border:1px solid var(--line)}.prepaid .danger{background:#922929;color:white}
.prepaid .summary{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}.prepaid .summary>div{min-width:0;padding:18px;background:var(--soft);border:1px solid var(--line);border-radius:12px}.prepaid .summary p{margin:0;color:var(--muted)}.prepaid .summary strong{display:block;font-size:23px;margin-top:8px;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.prepaid table{min-width:760px}.prepaid table.plan{min-width:530px}.prepaid .plan td:first-child,.prepaid .plan th:first-child{min-width:60px}.prepaid .money,.prepaid .day{white-space:nowrap;font-variant-numeric:tabular-nums}.prepaid th,.prepaid td{min-width:100px}.prepaid td:first-child{min-width:170px}.prepaid .error{padding:16px;background:var(--alert-bg);color:var(--alert);border-left:4px solid var(--alert)}.prepaid .flag{font-size:13px;padding:4px 8px;background:var(--soft);border:1px solid var(--line);border-radius:8px;display:inline-block}.prepaid dl{display:grid;grid-template-columns:minmax(130px,1fr) minmax(0,2fr);gap:10px 20px}.prepaid dt{color:var(--muted)}.prepaid dd{margin:0;overflow-wrap:anywhere}.prepaid details{margin:16px 0}.prepaid summary{cursor:pointer;min-height:44px;padding:10px 0;font-weight:650}
@media(max-width:760px){.prepaid .summary{grid-template-columns:1fr}.prepaid dl{grid-template-columns:1fr;gap:4px}.prepaid dd{margin-bottom:12px}.prepaid .actions button{width:100%}.prepaid .impact{padding:16px}.prepaid table{min-width:840px}}
</style>'''
CLIENT=script(" const field=name=>form.elements.namedItem(name)?.value||'';\n const day=value=>/^\\d{4}-\\d{2}-\\d{2}$/.test(value)?value.split('-').reverse().join('-'):value;\n const line=(title,value)=>{const p=node('p');p.append(node('strong',title+' '),document.createTextNode(value));return p;};\n function table(title,headers,rows){\n  const details=node('details'),summary=node('summary',title),wrap=node('div',undefined,{class:'table-wrap'}),t=node('table',undefined,{class:'plan'}),head=node('thead'),tr=node('tr');\n  for(const label of headers)tr.append(node('th',label,{scope:'col'}));head.append(tr);t.append(head);const body=node('tbody');\n  for(const row of rows){const tr=node('tr');for(const [i,value]of row.entries())tr.append(node('td',value,{class:i===1?'day':i>1?'money':''}));body.append(tr)}\n  t.append(body);wrap.append(t);details.append(summary,wrap);return details;\n }\n initializeStockForm({\n  message:'Isi pembayaran, akun, dan jadwal untuk melihat dampak sebelum Simpan.',lookupURL:'/biaya-dibayar-di-muka/pilihan',statusURL:key=>'/biaya-dibayar-di-muka/status/'+encodeURIComponent(key),recoveryAtTop:true,\n  onFailure:data=>{const locked=data.locked_calendar;if(!locked)return;for(const name of ['tanggal','mulai','jumlah_bulan']){const input=form.elements.namedItem(name);if(!input||typeof locked[name]!=='string')continue;input.value=name==='jumlah_bulan'?locked[name]:day(locked[name]);input.readOnly=true;const group=input.closest('[data-date-field]');if(group){const picker=group.querySelector('[data-date-native]'),button=group.querySelector('[data-date-button]');if(picker)picker.disabled=true;if(button)button.hidden=true;}}form.dataset.calendarLocked='1';},\n  isReady:()=>['tanggal','mulai','jumlah_bulan','nilai','akun_aset','akun_beban','rekening_bayar'].every(name=>field(name).trim()),\n  render:data=>{\n   const s=data.snapshot,b=s.before,deleted=form.dataset.kind==='hapus',full=!!(b&&Object.hasOwn(b,'diakui'));\n   form.elements.namedItem('basis_pengakuan').value=JSON.stringify(data.basis_pengakuan||[]);\n   form.elements.namedItem('basis_penugasan').value=data.basis_penugasan||'';\n   impact.replaceChildren(node('h2',deleted?'Dampak Hapus pencatatan':'Dampak sebelum Simpan'));\n   if(full){\n    const n=b.jumlah_berhasil;\n    impact.append(node('p','Pembayaran dan pengakuan yang sudah tercatat akan dibalik lalu '+(deleted?'dinetralkan':'diganti')+' pada tanggal yang sama. Riwayat asal tetap tersimpan. Ini tidak mengirim atau mengembalikan uang bank.'),line('Nilai pencatatan:',money(b.nilai)+' → '+money(deleted?0:s.total)),line('Beban sudah diakui:',money(b.diakui)+' → '+money(s.diakui)),line('Sisa aset dokumen:',money(b.sisa)+' → '+money(s.sisa)),line('Dampak sekarang:','1 pembayaran dan '+n+' pengakuan '+(deleted?'dibalik; jadwal berhenti.':'diganti; tanggal dan urutan '+n+'/'+s.jumlah_bulan+' tetap.')));\n    for(const e of s.perubahan_akun)impact.append(line('Perubahan saldo tercatat '+e.label+':',(e.nilai>0?'+':'')+money(e.nilai)));\n    if(n)impact.append(table('Pengakuan yang '+(deleted?'dibalik':'diganti')+' sekarang',['Bulan','Tanggal asal','Beban asal',deleted?'Beban setelah Hapus':'Beban pengganti'],s.pengakuan_diganti.map(e=>[String(e.ordinal),day(e.tanggal),money(e.sebelum),money(e.sesudah)])));\n   }else if(b){\n    impact.append(line('Pencatatan asal dibalik:',money(b.nilai)+' · '+b.accounts.aset+' → '+b.accounts.kas+' · '+day(b.tanggal)),line('Jadwal asal:',b.accounts.beban+' · '+day(b.mulai)+' sampai '+day(b.terakhir)+' · '+b.jumlah_bulan+' bulan'));\n    if(!deleted)for(const e of s.perubahan_kas)impact.append(line('Perubahan neto pencatatan kas '+e.akun+':',money(e.nilai)));\n   }\n   if(deleted){\n    if(!full)impact.append(line('Pembayaran asal dibalik:',money(s.total)+' pada '+day(s.tanggal)),line('Akun yang dibalik:',s.accounts.aset+' → '+s.accounts.kas));\n    impact.append(node('p','Efek pencatatan dokumen menjadi nol dan jadwal berhenti. Ini bukan refund bank.'));document.dispatchEvent(new CustomEvent('lajur:tables-updated'));return;\n   }\n   impact.append(line(b?'Pembayaran pengganti tercatat:':'Kas keluar sekali:',money(s.total)+' · '+s.accounts.kas+' · '+day(s.tanggal)),line('Akun aset:',s.accounts.aset),line('Akun beban:',s.accounts.beban),line('Pengakuan bulan biasa:',money(s.bulanan)),line('Jadwal:',day(s.mulai)+' sampai '+day(s.terakhir)+' · '+s.jumlah_bulan+' bulan'),line('Pengakuan terakhir:',money(s.nilai_terakhir)+'; sisa akhir '+money(0)),node('p','Pengakuan bulanan tidak mengeluarkan kas lagi. Ini mencatat pembayaran yang sudah dilakukan, bukan transfer bank.'));\n   if(s.jatuh_tempo>0)impact.append(node('p',s.jatuh_tempo+' pengakuan tersisa sudah jatuh tempo dan dapat diproses setelah Simpan. '+(s.koreksi_pengakuan?'Koreksi berikutnya memerlukan seluruh periode terdampak terbuka.':'Setelah pengakuan pertama, Ubah/Hapus finansial dikunci.'),{class:'notice'}));\n   if(s.rencana.length)impact.append(table('Rencana berikut — belum dibukukan',['Bulan','Tanggal','Rencana beban','Sisa rencana'],s.rencana.map(e=>[String(e.ordinal),day(e.tanggal),money(e.nilai),money(e.sisa)])));\n   else impact.append(node('p','Seluruh pengakuan sudah selesai. Tidak ada jadwal berikutnya.'));\n   document.dispatchEvent(new CustomEvent('lajur:tables-updated'));\n  }\n });\n")

def hidden(name,value):return '<input type="hidden" name="'+text(name)+'" value="'+text(value)+'">'
def forecast_html(s,kind):
    out='<h2>Dampak sebelum Simpan</h2>';b=s.get('before');deleted=kind=='hapus';full=bool(b and 'diakui'in b)
    def line(label,value):return '<p><strong>'+text(label)+': </strong>'+value+'</p>'
    if full:
        out+='<p>Pembayaran dan pengakuan yang sudah tercatat dibalik lalu '+('dinetralkan'if deleted else 'diganti')+' pada tanggal yang sama. Riwayat tetap tersimpan. Ini tidak mengirim atau mengembalikan uang bank.</p>'
        for label,before,after in [('Nilai pencatatan',b['nilai'],0 if deleted else s['total']),('Beban sudah diakui',b['diakui'],s['diakui']),('Sisa aset dokumen',b['sisa'],s['sisa'])]:out+=line(label,money(before)+' → '+money(after))
        out+=line('Dampak sekarang','1 pembayaran dan '+str(b['jumlah_berhasil'])+' pengakuan '+('dibalik; jadwal berhenti.'if deleted else 'diganti; tanggal dan urutan tetap.'))
        for e in s['perubahan_akun']:out+=line('Perubahan saldo tercatat '+e['label'],('+'if e['nilai']>0 else '')+money(e['nilai']))
    elif b:
        out+=line('Pencatatan asal dibalik',money(b['nilai'])+' · '+text(b['accounts']['aset'])+' → '+text(b['accounts']['kas'])+' · '+tanggal_tampil(b['tanggal']))
        out+=line('Jadwal asal',tanggal_tampil(b['mulai'])+' sampai '+tanggal_tampil(b['terakhir'])+' ('+str(b['jumlah_bulan'])+' bulan), beban '+text(b['accounts']['beban']))
        if not deleted:
            for e in s['perubahan_kas']:out+=line('Perubahan neto pencatatan kas '+e['akun'],money(e['nilai']))
    if deleted:return out+line('Pembayaran asal dibalik',money(s['total'])+' · '+text(s['accounts']['aset'])+' → '+text(s['accounts']['kas']))+'<p>Efek pencatatan dokumen menjadi nol; jadwal berhenti. Tidak ada refund bank.</p>'
    out+=line('Pembayaran pengganti tercatat'if b else 'Kas keluar sekali',money(s['total'])+' · '+text(s['accounts']['kas'])+' · '+tanggal_tampil(s['tanggal']))
    out+=line('Akun aset',text(s['accounts']['aset']))+line('Akun beban',text(s['accounts']['beban']))
    out+=line('Pengakuan bulan biasa',money(s['bulanan']))+line('Pengakuan terakhir',money(s['nilai_terakhir']))
    out+=line('Jadwal',tanggal_tampil(s['mulai'])+' sampai '+tanggal_tampil(s['terakhir'])+' ('+str(s['jumlah_bulan'])+' bulan); sisa akhir '+money(0))
    if s['jatuh_tempo']:out+='<p>'+str(s['jatuh_tempo'])+' pengakuan tersisa sudah jatuh tempo dan dapat diproses setelah Simpan.</p>'
    return out+'<p>Pengakuan tidak mengeluarkan kas lagi. Ini mencatat pembayaran yang sudah dilakukan, bukan transfer bank.</p>'

def editor(root,values,options=None,*,kind='buat',before=None,state=None,error='',loading=False,uncertain=False,forecast=None):
    options=options or {};prefix='prepaid-loading'if loading else 'prepaid';deleting=kind=='hapus';readonly=loading or uncertain
    headers=''.join(hidden(k,values.get(k,'[]'if k=='basis_pengakuan'else ''))for k in('csrf','company','permintaan','revisi','fingerprint','basis_pengakuan','basis_penugasan'))
    if deleting or uncertain:headers+=''.join(hidden(k,values.get(k,''))for k in domain.FIELDS if k not in('csrf','company','permintaan','revisi','fingerprint','basis_pengakuan','basis_penugasan'))
    accounts={k:options.get(k,dict(items=[],more=False))for k in('aset','beban','kas')}
    locked=bool(state and state.get('pernah_dicoba'))
    paid_date=isian_tanggal.field('tanggal','Tanggal pembayaran',values.get('tanggal',''),prefix=prefix,help_id=prefix+'-date-help')
    if locked:paid_date=paid_date.replace('name="tanggal"','name="tanggal" readonly').replace(' data-date-field','')
    start=isian_tanggal.field('mulai','Pengakuan pertama',values.get('mulai',''),prefix=prefix,help_id=prefix+'-date-help')
    if locked:start=start.replace('name="mulai"','name="mulai" readonly').replace(' data-date-field','')
    if not deleting:
        fields=('<fieldset'+(' disabled'if readonly else '')+'><section class="panel"><h2>Pembayaran sekali</h2><p class="muted">Nomor: '+text(before['nomor']if before else 'Otomatis saat Simpan')+'</p><div class="form-grid">'
            +paid_date
            +picker('rekening_bayar','Rekening pembayaran','kas',accounts['kas'],values.get('rekening_bayar',''),loading=loading)
            +'<div><label for="'+prefix+'-nilai">Nilai pembayaran (Rp)</label><input id="'+prefix+'-nilai" name="nilai" inputmode="decimal" required maxlength="30" placeholder="12000000" value="'+text(values.get('nilai',''))+'"><small>Tanpa pemisah ribuan; maksimal dua angka desimal.</small></div>'
            +'<div><label for="'+prefix+'-referensi">Referensi / uraian (opsional)</label><input id="'+prefix+'-referensi" name="referensi" maxlength="500" value="'+text(values.get('referensi',''))+'"></div></div></section>'
            +'<section class="panel"><h2>Pengakuan bulanan</h2><p class="muted">Pembayaran dicatat sebagai aset, lalu dipindahkan ke beban sesuai jadwal.</p><div class="form-grid">'
            +picker('akun_aset','Akun aset dibayar di muka','aset',accounts['aset'],values.get('akun_aset',''),loading=loading)
            +picker('akun_beban','Akun beban','beban',accounts['beban'],values.get('akun_beban',''),loading=loading)
            +start
            +'<div><label for="'+prefix+'-bulan">Jumlah bulan</label><input id="'+prefix+'-bulan" name="jumlah_bulan"'+(' readonly'if locked else '')+' type="number" min="1" max="120" step="1" required value="'+text(values.get('jumlah_bulan','12'))+'"></div></div><p id="'+prefix+'-date-help" class="muted">Format tanggal-bulan-tahun. Pengakuan pertama tidak boleh sebelum pembayaran. Tanggal akhir bulan mengikuti bulan masing-masing.</p></section></fieldset>')
    else:fields='<section class="panel"><h2>Hapus pencatatan salah</h2><p>'+text(before['nomor']if before else '')+'</p><p>Pembayaran tercatat '+money(before['nilai']if before else 0)+' akan dibalik pada tanggal asal '+tanggal_tampil(before['tanggal']if before else '')+'. Jadwal berhenti.</p><p>Gunakan bila pencatatan transaksinya salah. Ini bukan refund atau pengembalian uang dari bank.</p></section>'
    if locked and not deleting:fields+='<p class="notice">Tanggal pembayaran, pengakuan pertama dan jumlah bulan dikunci sejak percobaan pertama. Perbaiki akun atau pembayaran tanpa melompati kejadian yang tertahan.</p>'
    if before and state and state.get('jumlah_berhasil'):fields+='<p class="notice">Perbaikan salah pencatatan sejak tanggal asal: pembayaran dan seluruh pengakuan efektif '+('dibalik tanpa pengganti; jadwal berhenti dan efek dokumen menjadi nol.'if deleting else 'dibalik lalu diganti pada tanggal yang sama.')+' Riwayat tetap. Ini tidak mengirim atau mengembalikan uang bank; perubahan estimasi untuk bulan mendatang belum termasuk.</p>'
    recovery=''
    if uncertain:recovery='<div data-engine-recovery><p role="status">Isian dikunci karena hasil Simpan belum diketahui. Periksa hasil sebelum mencoba lagi.</p><a href="'+BASE+'/status/'+text(values['permintaan'])+'" target="_blank" rel="noopener">Periksa hasil (tab baru)</a><button type="submit" data-retry>Coba simpan isian yang sama</button></div>'
    label='Hapus pencatatan salah'if deleting else 'Simpan perubahan'if kind=='ubah'else 'Simpan pembayaran & jadwal';cancel=BASE if kind=='buat'else BASE+'/'+str(root)
    return ui69.STYLES+ui69.tabs('dimuka')+STYLE+isian_tanggal.STYLE+'<div class="prepaid"><p class="intro">Catat pembayaran yang sudah dilakukan sekali, lalu akui sebagai beban bulanan. Ini tidak mengirim pembayaran bank.</p>'+('<p class="error" role="alert" tabindex="-1" autofocus>'+text(error)+'</p>'if error else '')+f'<form class="prepaid-form" method="post" action="{BASE}/{root}/{kind}" data-kind="{kind}" data-loading="{int(loading)}" data-uncertain="{int(uncertain)}" data-writable="1">'+headers+fields+'<aside class="impact" data-impact aria-live="polite">'+(forecast_html(forecast,kind)if forecast else '<h2>Dampak sebelum Simpan</h2><p>'+('Menyiapkan akun dan jadwal…'if loading else 'Isi pembayaran, akun dan jadwal untuk melihat dampak.')+'</p>')+'</aside><div class="actions"><button type="submit" class="secondary" name="aksi" value="pratinjau" formnovalidate data-preview'+(' disabled'if readonly else '')+'>Hitung dampak</button><button type="submit" data-save'+(' class="danger"'if deleting else '')+(' disabled'if readonly else '')+'>'+label+'</button>'+cancel_control(cancel,uncertain=uncertain,deleting=deleting)+'</div>'+recovery+'<script type="application/json" data-choices>'+json_data({k:v['items']for k,v in accounts.items()})+'</script></form>'+CLIENT+isian_tanggal.SCRIPT+'</div>'

STATUS={'aktif':'Terjadwal','tertahan':'Tertahan','akses_dijeda':'Akses dijeda','sistem_belum_siap':'Sistem belum siap','worker_belum_dikonfirmasi':'Menunggu pemrosesan','selesai':'Selesai','dihapus':'Dihapus'}
REASON={'periode':'Periode tanggal pengakuan terkunci atau belum tersedia.','akun':'Periksa akun aset/beban yang aktif dan sesuai.','identitas':'Identitas kejadian sudah digunakan; perlu pemeriksaan admin.'}

def listing(rows,states,page,q='',*,loading=False):
    out=ui69.STYLES+ui69.tabs('dimuka')+STYLE+mobile.STYLE+'<div class="prepaid"><p class="intro">Pembayaran sekali, pengakuan beban bulanan, dan sisa aset per dokumen.</p><p><a class="action" aria-label="Tambah Biaya Dibayar di Muka" href="'+BASE+'/baru">Tambah Biaya</a></p><form method="get"><label>Cari nomor atau referensi<input name="q" value="'+text(q)+'" maxlength="160"></label><button>Cari</button></form><section class="panel"><div class="table-wrap"><table data-transaction-list data-list-primary><thead><tr>'+''.join('<th scope="col">'+x+'</th>'for x in('Nomor / referensi','Tanggal bayar','Nilai pencatatan neto','Diakui','Sisa dokumen','Pengakuan berikut','Status'))+'</tr></thead><tbody>'
    for row in rows[:list_size()]:
        s=states[row['akar_id']];paid=0 if row['aksi']=='hapus'else row['nilai']
        next_day=tanggal_tampil(s['berikutnya'])if s['berikutnya']else'Tidak ada'
        overdue=bool(s.get('pelaksana')=='sistem'and s['berikutnya']and domain.parse(str(s['berikutnya']))<domain.today())
        cells=['<a href="'+BASE+'/'+str(row['akar_id'])+'">'+text(row['nomor'])+'</a><br><small>'+text(row['referensi'])+'</small>',(tanggal_tampil(row['tanggal']),{'class':'day'}),(money(paid),{'class':'money'}),(money(s['diakui']),{'class':'money'}),(money(s['sisa']),{'class':'money'}),(next_day+('<br><small>Belum diproses sejak tanggal ini</small>'if overdue else''),{'class':'day'}),'<span class="flag">'+text(status_text(s))+'</span>']
        summary='Nilai neto '+money(paid)+' · Diakui '+money(s['diakui'])+' · Berikutnya: '+next_day+(' (belum diproses)'if overdue else'')
        out+=mobile.row(cells,day=None,url=BASE+'/'+str(row['akar_id']),number=row['nomor'],party=row['referensi']or'Biaya Dibayar di Muka',amount=money(s['sisa']),status=status_text(s),status_kind='warning'if s['status']=='tertahan'else'neutral',marker='Sisa aset dokumen',balance=summary)
    if not rows:out+='<tr><td colspan="7">'+('Memuat…'if loading else 'Tidak ada hasil untuk filter ini.'if q else 'Belum ada biaya dibayar di muka. Tambahkan pembayaran pertama untuk membuat jadwal.')+'</td></tr>'
    return out+'</tbody></table></div>'+mobile.SCRIPT+'</section>'+controls(BASE,page,len(rows)>list_size(),query={'q':q},loading=loading)+'</div>'

def detail(row,state,events,versions,*,runner_enabled=False,hold='',ownership=None):
    root=row['akar_id'];out=ui69.STYLES+ui69.tabs('dimuka')+STYLE+mobile.STYLE+'<div class="prepaid"><h2>'+text(row['nomor'])+'</h2><p>'+text(row['referensi'])+'</p>'
    if not runner_enabled and state['berikutnya']:out+='<p class="notice" role="status">Pemrosesan otomatis sedang dijeda. Jadwal dan jurnal yang sudah ada tetap tercatat.</p>'
    if state.get('terakhir_gagal'):
        fail=state['terakhir_gagal'];out+='<p class="notice">Pengakuan tanggal '+tanggal_tampil(fail['tanggal'])+' tertahan. '+REASON.get(fail['alasan'],'Periksa penyebabnya.')+' Kejadian berikut tidak dilompati.</p>'
    if state['status']=='akses_dijeda':out+='<p class="notice">Akses penanggung jawab dijeda. Pengakuan tertunda sampai ada penanggung jawab aktif yang sah.</p>'
    if state.get('pelaksana')=='sistem':
        out+='<p class="notice">Pengakuan dijalankan Sistem sesuai jadwal perusahaan. Perubahan akses pembuat tidak menghentikan jadwal.</p>'
        if state['berikutnya'] and domain.parse(str(state['berikutnya']))<domain.today():out+='<p class="notice">Belum diproses sejak '+tanggal_tampil(state['berikutnya'])+'. Periksa status dan riwayat percobaan; tanggal efektif tidak digeser.</p>'
        if state['status']=='sistem_belum_siap':out+='<p class="notice">Eksekutor perusahaan belum siap. Jadwal tetap tersimpan tanpa memerlukan pengalihan pegawai.</p>'
    health=state.get('kesehatan_otomasi')
    if state.get('pelaksana')=='sistem'and state['berikutnya']:
        if state['status']=='worker_belum_dikonfirmasi':out+='<p class="notice">Pelaksana otomatis belum terkonfirmasi baru-baru ini. Pengakuan yang sudah tercatat tetap terlihat pada riwayat; pemrosesan jadwal berikut belum terkonfirmasi.</p>'
        if health:
            reason={'transport':'Percobaan koneksi terakhir gagal; dicoba kembali ketika pemrosesan otomatis aktif.','konfigurasi':'Konfigurasi eksekutor belum tersedia; perlu dipulihkan pada sistem.','metadata':'Versi pelaksana belum sesuai.'}.get(health['alasan'],'Koneksi eksekutor terakhir terkonfirmasi; hasil pengakuan terlihat pada riwayat.')
            out+='<p class="notice">'+text(reason)+' Pemeriksaan: '+text(audit_time(health['diperiksa_pada']))+'.</p>'
    out+='<div class="summary">'+''.join('<div><p>'+label+'</p><strong>'+money(value)+'</strong></div>'for label,value in [('Nilai pencatatan neto',0 if row['aksi']=='hapus'else row['nilai']),('Beban sudah diakui',state['diakui']),('Sisa aset dokumen',state['sisa'])])+'</div><section class="panel"><h2>Pembayaran dan jadwal</h2><dl>'
    pairs=([('Perusahaan',ownership['company']),('Pelaksana pengakuan','Sistem'),('Dibuat oleh',ownership['created_by']),('Perubahan terakhir oleh',ownership['changed_by'])]if ownership and ownership.get('company_owned')else [('Penanggung jawab',ownership['label'])]if ownership else [])+[('Status',status_text(state)),('Tanggal pembayaran',tanggal_tampil(row['tanggal'])),('Rekening pembayaran',row['rekening_bayar']),('Akun aset',row['akun_aset']),('Akun beban',row['akun_beban']),('Pengakuan pertama',tanggal_tampil(row['mulai'])),('Jumlah bulan',str(row['jumlah_bulan'])),('Pengakuan berikut',tanggal_tampil(state['berikutnya'])if state['berikutnya']else 'Tidak ada — '+('dihapus'if row['aksi']=='hapus'else 'selesai'))]
    for label,value in pairs:out+='<dt>'+text(label)+'</dt><dd>'+text(value)+'</dd>'
    out+='</dl><p>Sisa ini milik dokumen ini, bukan saldo seluruh akun aset.</p>'
    if row['jurnal_bayar']:out+='<p><a href="/jurnal/'+str(row['jurnal_bayar'])+'">Jurnal pembayaran</a></p>'
    if row['pembalik_id']:out+='<p><a href="/jurnal/'+str(row['pembalik_id'])+'">Jurnal pembalik pembayaran</a></p>'
    if row['aksi']!='hapus':
        if hold:out+='<p class="notice">'+text(hold)+'</p>'
        else:out+='<div class="actions"><a class="action" href="'+BASE+'/'+str(root)+'/ubah">Ubah</a><a href="'+BASE+'/'+str(root)+'/hapus">Hapus pencatatan salah</a></div>'
    if ownership and ownership['can_assign']:out+='<p><a class="action" href="'+BASE+'/'+str(root)+'/penanggung-jawab">Alihkan penanggung jawab</a></p>'
    out+='</section>'
    if ownership and not ownership.get('company_owned'):
        from .biaya_dimuka_penanggung_tampilan import history as ownership_history
        out+=ownership_history(ownership)
    elif ownership and ownership.get('events'):
        from .biaya_dimuka_penanggung_tampilan import history as ownership_history
        out+='<details class="panel"><summary>Riwayat administrasi terdahulu</summary><p>Pengalihan lama tetap menjadi fakta audit; tidak menentukan pelaksana pengakuan sekarang.</p>'+ownership_history(ownership)+'</details>'
    if row['aksi']!='hapus' and state['berikutnya']:
        plan=domain.plan_from(row['payload']);out+='<details class="panel"><summary>Rencana berikut — belum dibukukan</summary><div class="table-wrap"><table class="plan" data-record-list><thead><tr><th>Bulan</th><th>Tanggal</th><th>Rencana beban</th><th>Sisa rencana</th></tr></thead><tbody>'
        for e in plan.preview()[state['jumlah_berhasil']:]:
            cells=[str(e.ordinal),(tanggal_tampil(e.day),{'class':'day'}),(money(e.minor),{'class':'money'}),(money(e.remaining_minor),{'class':'money'})]
            out+=mobile.record_row(cells,labels=('Bulan','Tanggal','Rencana beban','Sisa rencana'),row_key='rencana:'+str(root)+':versi:'+str(row['id'])+':bulan:'+str(e.ordinal))
        out+='</tbody></table></div></details>'
    out+='<section class="panel"><h2>Riwayat pengakuan aktual</h2><p>Ringkasan beban mengikuti pengakuan aktif. Asal yang sudah dibalik tetap tampil sebagai histori dan tidak dihitung lagi. Percobaan gagal tidak mengubah saldo.</p><div class="table-wrap"><table data-record-list data-list-primary><thead><tr>'+''.join('<th scope="col">'+x+'</th>'for x in('Bulan','Tanggal','Nilai','Hasil','Jurnal'))+'</tr></thead><tbody>'
    for e in events[:list_size()]:
        label=('Asal — dibalik'if e.get('pembalik_jurnal')else 'Pengganti aktif'if e['versi_id']==row['id']and e['ordinal']<=e.get('jumlah_pengganti',0) else 'Berhasil')if e['jenis']=='berhasil'else ('Percobaan versi terdahulu'if e['versi_id']!=row['id']else 'Tertahan')+' — '+REASON.get(e['alasan'],e['alasan'])
        links='<a href="/jurnal/'+str(e['jurnal_id'])+'">'+('Jurnal pengganti'if label=='Pengganti aktif'else 'Jurnal asal'if e.get('pembalik_jurnal')else 'Lihat jurnal')+'</a>'if e['jurnal_id']else 'Tidak ada jurnal'
        if e.get('pembalik_jurnal'):links+=' · <a href="/jurnal/'+str(e['pembalik_jurnal'])+'">Pembalik</a>'
        cells=[str(e['ordinal']),(tanggal_tampil(e['tanggal']),{'class':'day'}),(money(e['nilai']),{'class':'money'}),text(label)+execution_audit(e,(ownership or{}).get('actor_names',{}).get(str(e.get('pengguna_id')))),links]
        out+=(mobile.record_row(cells,labels=('Bulan','Tanggal','Nilai','Hasil','Jurnal'),row_key='pengakuan:'+str(e['id']))if e.get('id')else'<tr data-record-row>'+mobile.record_cells(cells,labels=('Bulan','Tanggal','Nilai','Hasil','Jurnal'))+'</tr>')
    if not events:out+='<tr><td colspan="5">Belum ada pengakuan atau percobaan.</td></tr>'
    out+='</tbody></table></div>'+history_controls(events,'pengakuan_page','Pengakuan')+'</section><section class="panel"><h2>Riwayat versi</h2><div class="table-wrap"><table data-record-list data-list-primary><thead><tr><th>Versi</th><th>Tindakan</th><th>Pelaku</th><th>Waktu</th><th>Nilai</th><th>Jurnal</th></tr></thead><tbody>'
    for v in versions[:list_size()]:
        links=' · '.join('<a href="/jurnal/'+str(v[k])+'">'+label+'</a>'for k,label in [('jurnal_bayar','Pembayaran'),('pembalik_id','Pembalik')]if v[k])
        cells=[str(v['versi']),text(v['aksi']),text((ownership or{}).get('actor_names',{}).get(str(v.get('pengguna_id')),'Pengguna terdahulu')),text(audit_time(v.get('waktu'))),(money(v['nilai']),{'class':'money'}),links]
        out+=mobile.record_row(cells,labels=('Versi','Tindakan','Pelaku','Waktu','Nilai','Jurnal'),row_key='biaya-dimuka:'+str(root)+':versi:'+str(v['versi']))
    return out+'</tbody></table></div>'+history_controls(versions,'versi_page','Versi')+'</section></div>'+mobile.SCRIPT


def execution_audit(event,actor=None):
    snap=event.get('snapshot')or{}
    origin=snap.get('asal_pelaksanaan')
    if origin not in('otomatis','koreksi'):return '<p><small>Pelaksana historis: '+text(actor or 'identitas asli pada jurnal')+' · '+text(audit_time(event.get('waktu')))+'</small></p>'
    who='Sistem'if origin=='otomatis'else actor or 'Pengguna yang melakukan koreksi'
    facts=[('Pelaksana',who),('Dasar','Jadwal perusahaan'if origin=='otomatis'else 'Koreksi dokumen'),('Sumber',snap.get('nomor','')),('Versi',snap.get('versi','')),('Bulan',event['ordinal']),('Perhitungan',money(snap.get('total',0))+' / '+str(snap.get('jumlah_bulan',''))+' bulan; sisa pembulatan pada bulan terakhir'),('Waktu pencatatan',audit_time(event.get('waktu'))),('Identitas kejadian',str(event['id']))]
    return '<details><summary>Dasar pengakuan</summary><dl>'+''.join('<dt>'+text(k)+'</dt><dd>'+text(v)+'</dd>'for k,v in facts)+'</dl></details>'


def audit_time(value):
    from datetime import datetime
    if isinstance(value,str):
        try:value=datetime.fromisoformat(value.replace('Z','+00:00'))
        except ValueError:pass
    return waktu_tampil(value)


def status_text(state):
    fail=state.get('terakhir_gagal')
    if fail and state['status']not in('dihapus','selesai'):
        deadline=retry_deadline(state)
        if deadline:return 'Menunggu coba ulang sampai '+audit_time(deadline)+' — '+REASON.get(fail['alasan'],'Periksa penyebabnya pada riwayat.')
        return 'Menunggu pemrosesan — '+REASON.get(fail['alasan'],'Periksa penyebabnya pada riwayat.')
    return STATUS.get(state['status'],'Belum diketahui')


def retry_deadline(state):
    from datetime import datetime,timezone
    value=state.get('coba_lagi_setelah')
    if isinstance(value,str):
        try:value=datetime.fromisoformat(value.replace('Z','+00:00'))
        except ValueError:return None
    if not isinstance(value,datetime)or not value.tzinfo:return None
    return value if value>datetime.now(timezone.utc)else None
