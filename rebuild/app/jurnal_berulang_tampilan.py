"""Recurring document views; Save schedules, never pretends a journal has posted."""
from . import jurnal_berulang as domain,isian_tanggal
from .jurnal_umum_tampilan import e,money,hidden,STYLE,CLIENT,clear_pending
from .baris_jurnal_ui import controls
from .tampilan_tanggal import tanggal_tampil
BASE=domain.BASE
STYLE+='''<style>.repeat-end-choice{display:flex;gap:10px;align-items:center;min-height:44px}.repeat-end-choice input[type=checkbox]{display:inline-block;flex:0 0 22px;width:22px;height:22px;min-height:22px;margin:0}.journal-form input:disabled{background:#edf1ee;color:#596b60}</style>'''
LABEL={'aktif':'Aktif','selesai':'Selesai','dihapus':'Dihapus / dihentikan','akses_dijeda':'Dijeda: akses penanggung jawab'}
REASON={'periode':'Periode tanggal kejadian terkunci atau tidak tersedia.','akun':'Akun tidak aktif atau tidak dapat diposting.','identitas':'Identitas jurnal berbenturan. Hubungi admin; jurnal lain tidak diubah.'}
def lines(rows):
    out='<div class="table-wrap"><table class="journal-table"><thead><tr><th>Akun</th><th>Deskripsi</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>'
    for r in rows:out+='<tr><td>'+e(r['akun'])+'</td><td>'+e(r['deskripsi'])+'</td><td class="number">'+money(r['debit'])+'</td><td class="number">'+money(r['kredit'])+'</td></tr>'
    return out+'</tbody></table></div>'
def fields(values):
    out=''
    for name in ('csrf','company','permintaan','revisi','mulai','interval_bulan','selesai','tanpa_akhir','nomor','referensi'):out+=hidden(name,values[name])
    for row in values['baris']:
        for name in ('akun','deskripsi','debit','kredit'):out+=hidden(name,row[name])
    return out
def recovery(root,values,kind,error=''):
    out=STYLE+'<section class="panel"><h2>Periksa hasil Simpan jadwal</h2><p class="journal-error" role="alert">'+e(error or 'Hasil belum dapat dipastikan.')+'</p><p>Isian dan identitas permintaan tetap disimpan di halaman ini. Pemeriksaan hanya membaca riwayat, tidak mengirim ulang Simpan.</p>'
    out+='<dl><dt>Mulai</dt><dd>'+e(values['mulai'])+'</dd><dt>Ulang setiap</dt><dd>'+e(values['interval_bulan'])+' bulan</dd><dt>Selesai</dt><dd>'+e('Tanpa tanggal selesai' if values['tanpa_akhir']=='1' else values['selesai'])+'</dd><dt>Nomor</dt><dd>'+e(values['nomor'] or 'Otomatis')+'</dd><dt>Referensi</dt><dd>'+e(values['referensi'])+'</dd></dl>'
    out+='<div class="table-wrap"><table><thead><tr><th>Akun</th><th>Deskripsi</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>'
    for row in values['baris']:out+='<tr>'+''.join('<td>'+e(row[k])+'</td>' for k in ('akun','deskripsi','debit','kredit'))+'</tr>'
    return out+'</tbody></table></div><form method="post" action="'+BASE+'/'+str(root)+'/'+kind+'/periksa">'+fields(values)+'<button>Periksa hasil Simpan</button></form></section>'
def editor(root,values,accounts,*,kind='buat',error='',uncertain=False,before=None,state=None,operator='Akun admin yang sedang masuk'):
    if uncertain:return recovery(root,values,kind,error)
    title={'buat':'Tambah Transaksi Berulang','ubah':'Ubah Transaksi Berulang','hapus':'Hapus Transaksi Berulang'}[kind]
    out=STYLE+isian_tanggal.STYLE+'<section class="panel"><h2>'+('Konfirmasi Hapus Jadwal' if kind=='hapus' else 'Template jurnal dan jadwal')+'</h2>'
    if error:out+='<p class="journal-error" role="alert" tabindex="-1">'+e(error)+'</p>'
    out+='<form class="journal-form" data-journal-form data-journal-actor="'+e(values.get('operator_id',''))+'" method="post" action="'+BASE+'/'+str(root)+'/'+kind+'">'
    if kind=='hapus':
        out+=fields(values)+'<section class="journal-impact"><h3>Dampak Hapus jadwal</h3><p>Pelaksanaan berikutnya dihentikan. Jurnal yang sudah terbentuk tetap tercatat beserta riwayatnya; tidak ada saldo yang dibalik oleh tindakan ini.</p>'
        if state:out+='<p>Sudah dibukukan '+str(state['jumlah_berhasil'])+' kejadian. Berikutnya: '+e(tanggal_tampil(state['berikutnya']) if state['berikutnya'] else 'Tidak ada')+'.</p>'
        return out+'</section><div class="journal-actions"><button name="aksi" value="simpan">Hapus Jadwal</button><a href="'+BASE+'/'+str(root)+'">Batal</a></div></form></section>'
    out+=''.join(hidden(k,values[k]) for k in ('csrf','company','permintaan','revisi'))
    locked=bool(state and state['pernah_dicoba'])
    date_field=isian_tanggal.field('mulai','Tanggal mulai',values['mulai'],prefix='repeat',help_id='repeat-note')
    if locked:date_field=date_field.replace('name="mulai"','name="mulai" readonly').replace(' data-date-field','')
    end_field=isian_tanggal.field('selesai','Tanggal selesai (inklusif)',values['selesai'],prefix='repeat',help_id='repeat-note').replace(' required','')
    out+='<p>Jurnal dibuat otomatis saat jatuh tempo dengan tanggal kejadian aslinya. Simpan di halaman ini menyimpan jadwal, belum membukukan jurnal.</p><div class="form-grid">'+date_field
    out+='<div><label>Ulang setiap<select'+(' disabled' if locked else ' name="interval_bulan"')+'>'
    for n in range(1,13):out+='<option value="'+str(n)+'"'+(' selected' if values['interval_bulan']==str(n) else '')+'>'+str(n)+' bulan</option>'
    out+='</select></label>'+ (hidden('interval_bulan',values['interval_bulan']) if locked else '')+'</div>'+end_field
    out+='<div><label class="repeat-end-choice"><input type="checkbox" name="tanpa_akhir" value="1"'+(' checked' if values['tanpa_akhir']=='1' else '')+'> Tanpa tanggal selesai</label><p>Jika dipilih, pengulangan berlangsung sampai jadwal dihapus.</p></div>'
    out+='<div><label>Nomor<input name="nomor" maxlength="80" value="'+e(values['nomor'])+'" placeholder="Otomatis saat Simpan"'+(' required' if kind=='ubah' else '')+'></label></div><div><label>Referensi<input name="referensi" maxlength="500" value="'+e(values['referensi'])+'"></label></div></div><p id="repeat-note">Tanggal-bulan-tahun. Tanggal akhir bulan mengikuti hari terakhir jika bulan lebih pendek, lalu kembali ke tanggal patokan awal. Nominal rupiah tanpa pemisah ribuan; titik untuk desimal.</p>'
    if locked:out+='<p>Tanggal mulai dan interval dikunci karena sudah ada percobaan. Untuk ritme berbeda, Hapus jadwal ini lalu buat yang baru; jurnal lama tetap tersimpan.</p>'
    out+=controls(values['baris'],accounts)
    if before:
        out+='<details><summary>Template sebelum perubahan</summary><p>'+e(before['nomor'])+' · '+e(before['referensi'])+' · '+money(sum(r['debit'] for r in before['baris']))+' per kejadian.</p><p>Mulai '+e(tanggal_tampil(before['mulai']))+' · setiap '+str(before['interval_bulan'])+' bulan · selesai '+e(tanggal_tampil(before['selesai']) if before['selesai'] else 'Tanpa akhir')+' · berikutnya sebelum perubahan '+e(tanggal_tampil(state['berikutnya']) if state and state['berikutnya'] else 'Tidak ada')+'.</p>'+lines(before['baris'])+'</details>'
    out+='<section class="journal-impact"><h3>Dampak sebelum Simpan</h3><p data-journal-total aria-live="polite">Debit dan kredit setiap kejadian harus seimbang.</p><p data-repeat-preview data-repeat-first="'+str(state['ordinal_berikutnya'] if locked else 1)+'" aria-live="polite">Isi tanggal mulai, interval, dan pilihan akhir untuk melihat jadwal.</p><p>Penanggung jawab pelaksanaan adalah akun admin yang menyimpan versi ini. Pencabutan akses menjeda pelaksanaan; admin lain harus mengubah jadwal secara eksplisit untuk mengambil tanggung jawab.</p>'
    if before:out+='<p>Penanggung jawab sebelum: '+e(state['penanggung_jawab']['email'] if state else 'Tidak diketahui')+'. Sesudah Simpan: '+e(operator)+'. Perubahan hanya memengaruhi kejadian yang belum dibukukan, termasuk kejadian tertunda. Jurnal lama tidak diubah.</p>'
    return out+'</section><div class="journal-actions"><button name="aksi" value="simpan" data-journal-save>Simpan Jadwal</button><a href="'+(BASE+'/'+str(root) if before else BASE)+'">Batal</a></div></form></section>'+isian_tanggal.SCRIPT+CLIENT+SCHEDULE_CLIENT
SCHEDULE_CLIENT=r"""<script>(()=>{
const f=document.querySelector('[data-journal-form]');if(!f)return;
const start=f.elements.mulai,end=f.elements.selesai,unlimited=f.elements.tanpa_akhir,out=f.querySelector('[data-repeat-preview]');
const parse=v=>{const m=/^(\d{2})-(\d{2})-(\d{4})$/.exec(v);if(!m)return null;const d=new Date(0);d.setUTCFullYear(+m[3],+m[2]-1,+m[1]);d.setUTCHours(0,0,0,0);return d.getUTCFullYear()===+m[3]&&d.getUTCMonth()===+m[2]-1&&d.getUTCDate()===+m[1]?d:null;};
const fmt=d=>[d.getUTCDate(),d.getUTCMonth()+1,d.getUTCFullYear()].map((v,i)=>String(v).padStart(i===2?4:2,'0')).join('-');
const update=()=>{if(!out)return;end.disabled=unlimited.checked;end.required=!unlimited.checked;end.closest('[data-date-field]')?.querySelectorAll('button,input[type=date]').forEach(el=>el.disabled=unlimited.checked);const a=parse(start.value),b=unlimited.checked?null:parse(end.value),interval=Number(f.elements.interval_bulan.value);if(!a||(!unlimited.checked&&!b)||b&&b<a){out.textContent='Periksa tanggal mulai dan tanggal selesai, atau pilih tanpa tanggal selesai.';return;}const dates=[];const first=Number(out.dataset.repeatFirst||1);for(let i=0;i<3;i++){const d=new Date(0);d.setUTCFullYear(a.getUTCFullYear(),a.getUTCMonth()+(first+i-1)*interval+1,0);d.setUTCHours(0,0,0,0);d.setUTCDate(Math.min(a.getUTCDate(),d.getUTCDate()));if(d.getUTCFullYear()>9999||b&&d>b)break;dates.push(fmt(d));}out.textContent='Jadwal berikutnya: '+(dates.length?dates.join(' → '):'Tidak ada')+(unlimited.checked?' → berlanjut sampai dihapus.':'. Berhenti setelah '+fmt(b)+'.')+' Kejadian yang sudah dibukukan tidak dibuat ulang.';};
f.addEventListener('input',update);f.addEventListener('change',update);update();
})();</script>"""
def listing(rows,states,page):
    out=STYLE+'<section class="panel"><div class="journal-actions"><a href="'+BASE+'/baru">Tambah Transaksi Berulang</a><a href="/jurnal-manual">Jurnal Manual</a></div><p>Jadwal jurnal bulanan. Hapus jadwal menghentikan kejadian berikutnya dan mempertahankan jurnal yang sudah tercatat.</p><div class="table-wrap"><table class="journal-table"><caption>Transaksi Berulang</caption><thead><tr><th>Nomor</th><th>Referensi</th><th>Ulang setiap</th><th>Transaksi berikutnya</th><th>Tanggal selesai</th><th>Total per kejadian</th><th>Status</th></tr></thead><tbody>'
    for r in rows[:50]:
        state=states[r['akar_id']]
        out+='<tr><td><a href="'+BASE+'/'+str(r['akar_id'])+'">'+e(r['nomor'])+'</a></td><td>'+e(r['referensi'] or '—')+'</td><td>'+str(r['interval_bulan'])+' bulan</td><td>'+e(tanggal_tampil(state['berikutnya']) if state['berikutnya'] else 'Tidak ada')+'</td><td>'+e(tanggal_tampil(r['selesai']) if r['selesai'] else 'Tanpa akhir')+'</td><td class="number">'+money(sum(b['debit'] for b in r['baris']))+'</td><td>'+e(LABEL[state['status']])+'</td></tr>'
    if not rows:out+='<tr><td colspan="7">Belum ada jadwal. Tambahkan template dan jadwal untuk membukukan jurnal secara berulang.</td></tr>'
    out+='</tbody></table></div><nav aria-label="Halaman jadwal">'
    if page>1:out+='<a href="'+BASE+'?page='+str(page-1)+'">Sebelumnya</a> '
    if len(rows)>50:out+='<a href="'+BASE+'?page='+str(page+1)+'">Berikutnya</a>'
    return out+'</nav></section>'
def detail(row,state,history,attempts,page=1,*,actor='',company=''):
    root=str(row['akar_id']);out=STYLE+'<section class="panel"><h2>'+e(row['nomor'])+'</h2><div class="journal-actions"><a href="'+BASE+'">Daftar Transaksi Berulang</a>'
    if row['aksi']!='hapus':out+='<a href="'+BASE+'/'+root+'/ubah">Ubah</a><a href="'+BASE+'/'+root+'/hapus">Hapus</a>'
    out+='</div><dl class="journal-summary"><div><dt>Status</dt><dd>'+e(LABEL[state['status']])+'</dd></div><div><dt>Berikutnya</dt><dd>'+e(tanggal_tampil(state['berikutnya']) if state['berikutnya'] else 'Tidak ada')+'</dd></div><div><dt>Sudah dibukukan</dt><dd>'+str(state['jumlah_berhasil'])+' kejadian</dd></div><div><dt>Mulai / interval</dt><dd>'+e(tanggal_tampil(row['mulai']))+' / '+str(row['interval_bulan'])+' bulan</dd></div><div><dt>Selesai</dt><dd>'+e(tanggal_tampil(row['selesai']) if row['selesai'] else 'Tanpa akhir')+'</dd></div><div><dt>Penanggung jawab</dt><dd>'+e(state['penanggung_jawab']['email'])+' (admin)</dd></div></dl><p>Referensi: '+e(row['referensi'] or '—')+'</p>'
    if state['jumlah_berhasil']==0 and state['status']=='aktif':out+='<p role="status">Jadwal tersimpan, menunggu pelaksanaan otomatis saat jatuh tempo.</p>'
    if state['status']=='akses_dijeda':out+='<p role="alert">Akses penanggung jawab tidak aktif. Admin yang sah dapat Ubah untuk mengambil tanggung jawab; jurnal tidak dibuat dengan akun pengganti otomatis.</p>'
    if state['terakhir_gagal'] and state['status'] not in ('dihapus','selesai'):
        fail=state['terakhir_gagal']
        if str(fail['versi_id'])==str(row['id']):
            out+='<p class="journal-error" role="status">Kejadian '+e(tanggal_tampil(fail['tanggal']))+' tertunda: '+e(REASON[fail['alasan']])+' Tidak ada jurnal sebagian. Perbaiki penyebab; percobaan otomatis berikut dibatasi paling cepat lima menit setelah kegagalan pada versi yang sama.</p>'
        else:
            out+='<p role="status">Percobaan versi sebelumnya untuk '+e(tanggal_tampil(fail['tanggal']))+' gagal: '+e(REASON[fail['alasan']])+' Versi terbaru menunggu pemeriksaan otomatis. Waktu tunggu percobaan versi lama tidak berlaku; tidak ada jurnal sebagian.</p>'
    out+='<p><strong>Total per kejadian: '+money(sum(r['debit'] for r in row['baris']))+'</strong></p>'
    out+=lines(row['baris'])+'</section><section class="panel"><h2>Riwayat pelaksanaan</h2><p>Mengubah atau menghapus jurnal hasil tidak menjalankan ulang kejadiannya dan tidak mengubah template.</p><ol>'
    for a in attempts[:50]:
        out+='<li>'+e(tanggal_tampil(a['tanggal']))+' · Kejadian '+str(a['ordinal'])+' · '+('Berhasil — <a href="/jurnal-manual/'+str(a['jurnal_akar_id'])+'">Buka jurnal</a>' if a['jenis']=='berhasil' else 'Gagal — '+e(REASON[a['alasan']]))+'</li>'
    if not attempts:out+='<li>Belum ada pelaksanaan.</li>'
    out+='</ol><nav aria-label="Halaman pelaksanaan">'
    if page>1:out+='<a href="'+BASE+'/'+root+'?page='+str(page-1)+'">Sebelumnya</a> '
    if len(attempts)>50:out+='<a href="'+BASE+'/'+root+'?page='+str(page+1)+'">Berikutnya</a>'
    out+='</nav></section><section class="panel"><h2>Riwayat perubahan jadwal</h2><ol>'
    for h in history:out+='<li>Versi '+str(h['versi'])+' · '+e({'buat':'Dibuat','ubah':'Diubah / diotorisasi ulang','hapus':'Dihapus, pelaksanaan dihentikan'}[h['aksi']])+' · '+money(sum(b['debit'] for b in h['baris']))+' per kejadian · '+e(h.get('aktor_label','Akun terdahulu'))+'</li>'
    return out+'</ol></section>'+clear_pending(root,base=BASE,actor=actor,company=company)
