"""Administrative form: unchanged accounting impact, one explicit save."""
from zoneinfo import ZoneInfo
from .biaya_dimuka_tampilan import STYLE,hidden
from .biaya_dimuka import BASE
from .biaya_dimuka_penanggung import FIELDS
from .produk_web import text
from .jurnal_umum_tampilan import money
from .tampilan_tanggal import tanggal_tampil
from .persediaan_forms import picker,cancel_control,json_data
from .persediaan_form_client import script
from .list_paging import history_controls,size

CLIENT=script(r'''
 initializeStockForm({message:'Pilih penanggung jawab baru dan isi alasan untuk melihat ringkasan.',lookupURL:'/biaya-dibayar-di-muka/penanggung/pilihan',statusURL:key=>'/biaya-dibayar-di-muka/penanggung/status/'+encodeURIComponent(key),recoveryAtTop:true,
  isReady:()=>['target','alasan'].every(n=>form.elements.namedItem(n)?.value.trim()),
  render:data=>{const s=data.snapshot;impact.replaceChildren(node('h2','Ringkasan pengalihan'));
   for(const [label,value]of [['Penanggung jawab',s.dari+' → '+s.ke],['Nilai pencatatan tetap',money(s.nilai)],['Beban diakui tetap',money(s.diakui)],['Sisa aset tetap',money(s.sisa)],['Pengakuan berikut tetap','Bulan '+s.ordinal+' · '+s.tanggal.split('-').reverse().join('-')],['Alasan',s.alasan]]){
    const p=node('p');p.append(node('strong',label+': '),document.createTextNode(value));impact.append(p);
   }
   impact.append(node('p','Pengalihan ini tidak membuat pembayaran atau jurnal. Tanggal dan urutan tetap. Setelah disimpan, pengakuan dapat berjalan dari tanggal tertua yang tertahan jika hak, akun, periode dan pemrosesan tersedia.'));
  }
 });
''')

def summary(s):
    if not s:return '<h2>Ringkasan sebelum Simpan</h2><p>Pilih penanggung jawab baru dan isi alasan.</p>'
    out='<h2>Ringkasan pengalihan</h2>'
    for label,value in [('Penanggung jawab',s['dari']+' → '+s['ke']),('Nilai pencatatan tetap',money(s['nilai'])),('Beban diakui tetap',money(s['diakui'])),('Sisa aset tetap',money(s['sisa'])),('Pengakuan berikut tetap','Bulan '+str(s['ordinal'])+' · '+tanggal_tampil(s['tanggal'])),('Alasan',s['alasan'])]:out+='<p><strong>'+text(label)+': </strong>'+text(value)+'</p>'
    return out+'<p>Pengalihan ini tidak membuat pembayaran atau jurnal. Tanggal dan urutan tetap. Setelah disimpan, pengakuan dapat berjalan dari tanggal tertua yang tertahan jika hak, akun, periode dan pemrosesan tersedia.</p>'

def editor(root,values,targets=None,*,loading=False,uncertain=False,error='',forecast=None,context=None):
    readonly=loading or uncertain;targets=targets or dict(items=[],more=False);prefix='prepaid-owner-loading'if loading else 'prepaid-owner'
    headers=''.join(hidden(k,values.get(k,''))for k in FIELDS if k not in('target','alasan'))
    if uncertain:headers+=''.join(hidden(k,values.get(k,''))for k in('target','alasan'))
    fields='<fieldset'+(' disabled'if readonly else '')+'>'+picker('target','Penanggung jawab baru','penanggung',targets,values.get('target',''),loading=loading)+'<p><label for="'+prefix+'-alasan">Alasan pengalihan</label><input id="'+prefix+'-alasan" name="alasan" required maxlength="240" value="'+text(values.get('alasan',''))+'"></p></fieldset>'
    recovery=''
    if uncertain:recovery='<div data-engine-recovery><p role="status">Hasil Simpan belum diketahui. Isian dikunci agar pengalihan tidak tercatat ganda.</p><a href="'+BASE+'/penanggung/status/'+text(values['permintaan'])+'" target="_blank" rel="noopener">Periksa hasil (tab baru)</a><button type="submit" data-retry>Coba simpan isian yang sama</button></div>'
    context=context or forecast
    identity=('<section class="panel"><h2>'+text(context['nomor'])+'</h2><dl>'+''.join('<dt>'+text(k)+'</dt><dd>'+text(value)+'</dd>'for k,value in [('Perusahaan',context['perusahaan']),('Referensi',context['referensi']or'—'),('Penanggung jawab sebelum permintaan'if uncertain else 'Penanggung jawab sekarang',context['dari'])])+'</dl></section>')if context else '<p role="status">'+('Memuat identitas dokumen…'if loading else 'Identitas dokumen belum dapat dimuat; buka detail sebelum mencoba lagi.')+'</p>'
    missing='<p class="notice" role="status">Daftar penanggung jawab belum dapat dimuat. Pilihan sebelumnya dipertahankan; coba pencarian lagi.</p>'if targets.get('load_error')else ''if loading or uncertain or targets['items']else '<p class="notice" role="status">Belum ada penanggung jawab aktif dengan akses aplikasi yang dapat dipilih. Tidak ada pengalihan disimpan.</p>'
    return STYLE+'<div class="prepaid"><p class="intro">Pulihkan jadwal yang akses penanggung jawabnya dijeda. Pilih admin aktif dalam perusahaan ini; saldo dan jurnal tetap.</p>'+('<p class="error" role="alert" tabindex="-1" autofocus>'+text(error)+'</p>'if error else '')+f'<form method="post" action="{BASE}/{root}/penanggung-jawab" data-loading="{int(loading)}" data-uncertain="{int(uncertain)}" data-writable="1">'+headers+identity+fields+missing+'<aside class="impact" data-impact aria-live="polite">'+summary(forecast)+'</aside><div class="actions"><button type="submit" class="secondary" name="aksi" value="pratinjau" formnovalidate data-preview'+(' disabled'if readonly else '')+'>Hitung dampak</button><button type="submit" data-save'+(' disabled'if readonly or not forecast else '')+'>Simpan pengalihan</button>'+cancel_control(BASE+'/'+str(root),uncertain=uncertain)+'</div>'+recovery+'<script type="application/json" data-choices>'+json_data({'penanggung':targets['items']})+'</script></form>'+CLIENT+'</div>'

def history(info):
    from . import daftar_transaksi_mobile as mobile
    events=info['events'];out=mobile.STYLE+'<section class="panel"><h2>Riwayat penanggung jawab</h2><p>Pengalihan tidak mengubah atribusi jurnal atau pembayaran terdahulu.</p><div data-record-items data-list-items data-list-primary>'
    for e in events[:size()]:
        moment=e['waktu'].astimezone(ZoneInfo('Asia/Jakarta'))
        key=' data-row-key="'+text('penugasan:'+str(e['id']))+'"'if e.get('id')else''
        out+='<article data-record-row'+key+'><p><strong>'+text(e['dari'])+' → '+text(e['ke'])+'</strong></p><p>'+text(e['alasan'])+'</p><p class="muted">Oleh '+text(e['pengalih'])+' · '+tanggal_tampil(moment.date())+' '+moment.strftime('%H:%M')+' WIB</p></article>'
    if not events:out+='<p>Belum ada pengalihan penanggung jawab.</p>'
    return out+'</div>'+history_controls(events,'penanggung_page','Pengalihan')+mobile.SCRIPT+'</section>'
