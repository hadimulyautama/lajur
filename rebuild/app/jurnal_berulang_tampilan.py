"""Recurring document views; Save schedules, never pretends a journal has posted."""
from .list_paging import history_controls
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from . import jurnal_berulang as domain,isian_tanggal
from . import daftar_transaksi_mobile as mobile
from .jurnal_umum_tampilan import e,money,hidden,STYLE,CLIENT,ERROR_FOCUS,clear_pending
from .baris_jurnal_ui import controls
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
from datetime import datetime,timezone
BASE=domain.BASE
STYLE+='''<style>.repeat-end-choice{display:flex;gap:10px;align-items:center;min-height:44px}.repeat-end-choice input[type=checkbox]{display:inline-block;flex:0 0 22px;width:22px;height:22px;min-height:22px;margin:0}.journal-form input:disabled{background:#edf1ee;color:#596b60}</style>'''
LABEL={'tertahan':'Tertahan','aktif':'Terjadwal','selesai':'Selesai','dihapus':'Dihapus / dihentikan','akses_dijeda':'Versi pelaksanaan lama','sistem_belum_siap':'Sistem belum siap','worker_belum_dikonfirmasi':'Pelaksana belum terkonfirmasi'}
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
    return out+'</tbody></table></div><form method="post" action="'+BASE+'/'+str(root)+'/'+kind+'/periksa">'+fields(values)+'<button>Periksa hasil Simpan</button></form></section>'+ERROR_FOCUS
def editor(root,values,accounts,*,kind='buat',error='',uncertain=False,before=None,state=None,operator='Akun admin yang sedang masuk'):
    if uncertain:return recovery(root,values,kind,error)
    title={'buat':'Tambah Transaksi Berulang','ubah':'Ubah Transaksi Berulang','hapus':'Hapus Transaksi Berulang'}[kind]
    out=STYLE+isian_tanggal.STYLE+'<section class="panel"><h2>'+('Konfirmasi Hapus Jadwal' if kind=='hapus' else 'Template jurnal dan jadwal')+'</h2>'
    if error:out+='<p class="journal-error" role="alert" tabindex="-1">'+e(error)+'</p>'
    out+='<form class="journal-form" data-journal-form data-journal-actor="'+e(values.get('operator_id',''))+'" method="post" action="'+BASE+'/'+str(root)+'/'+kind+'">'
    if kind=='hapus':
        out+=fields(values)+'<section class="journal-impact"><h3>Dampak Hapus jadwal</h3><p>Pelaksanaan berikutnya dihentikan. Jurnal yang sudah terbentuk tetap tercatat beserta riwayatnya; tidak ada saldo yang dibalik oleh tindakan ini.</p>'
        if state:out+='<p>Sudah dibukukan '+str(state['jumlah_berhasil'])+' kejadian. Berikutnya: '+e(tanggal_tampil(state['berikutnya']) if state['berikutnya'] else 'Tidak ada')+'.</p>'
        return out+'</section><div class="journal-actions"><button name="aksi" value="simpan">Hapus Jadwal</button><a href="'+BASE+'/'+str(root)+'">Batal</a></div></form></section>'+(ERROR_FOCUS if error else '')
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
    out+='<section class="journal-impact"><h3>Dampak sebelum Simpan</h3><p data-journal-total aria-live="polite">Debit dan kredit setiap kejadian harus seimbang.</p><p data-repeat-preview data-repeat-first="'+str(state['ordinal_berikutnya'] if locked else 1)+'" aria-live="polite">Isi tanggal mulai, interval, dan pilihan akhir untuk melihat jadwal.</p><p>Jadwal milik perusahaan. Sistem membuat jurnal saat jatuh tempo meskipun pembuat atau pengubah jadwal tidak lagi aktif. Pelaku dan dasar setiap jurnal tetap tercatat.</p>'
    if before:out+='<p>Perubahan oleh '+e(operator)+'. Perubahan hanya memengaruhi kejadian yang belum dibukukan, termasuk kejadian tertunda. Pelaksana tetap Sistem perusahaan; jurnal lama tidak diubah.</p>'
    return out+'</section><div class="journal-actions"><button name="aksi" value="simpan" data-journal-save>Simpan Jadwal</button><a href="'+(BASE+'/'+str(root) if before else BASE)+'">Batal</a></div></form></section>'+isian_tanggal.SCRIPT+CLIENT+SCHEDULE_CLIENT+(ERROR_FOCUS if error else '')
SCHEDULE_CLIENT=r"""<script>(()=>{
const f=document.querySelector('[data-journal-form]');if(!f)return;
const start=f.elements.mulai,end=f.elements.selesai,unlimited=f.elements.tanpa_akhir,out=f.querySelector('[data-repeat-preview]');
const parse=v=>{const m=/^(\d{2})-(\d{2})-(\d{4})$/.exec(v);if(!m)return null;const d=new Date(0);d.setUTCFullYear(+m[3],+m[2]-1,+m[1]);d.setUTCHours(0,0,0,0);return d.getUTCFullYear()===+m[3]&&d.getUTCMonth()===+m[2]-1&&d.getUTCDate()===+m[1]?d:null;};
const fmt=d=>[d.getUTCDate(),d.getUTCMonth()+1,d.getUTCFullYear()].map((v,i)=>String(v).padStart(i===2?4:2,'0')).join('-');
const update=()=>{if(!out)return;end.disabled=unlimited.checked;end.required=!unlimited.checked;end.closest('[data-date-field]')?.querySelectorAll('button,input[type=date]').forEach(el=>el.disabled=unlimited.checked);const a=parse(start.value),b=unlimited.checked?null:parse(end.value),interval=Number(f.elements.interval_bulan.value);if(!a||(!unlimited.checked&&!b)||b&&b<a){out.textContent='Periksa tanggal mulai dan tanggal selesai, atau pilih tanpa tanggal selesai.';return;}const dates=[];const first=Number(out.dataset.repeatFirst||1);for(let i=0;i<3;i++){const d=new Date(0);d.setUTCFullYear(a.getUTCFullYear(),a.getUTCMonth()+(first+i-1)*interval+1,0);d.setUTCHours(0,0,0,0);d.setUTCDate(Math.min(a.getUTCDate(),d.getUTCDate()));if(d.getUTCFullYear()>9999||b&&d>b)break;dates.push(fmt(d));}out.textContent='Jadwal berikutnya: '+(dates.length?dates.join(' → '):'Tidak ada')+(unlimited.checked?' → berlanjut sampai dihapus.':'. Berhenti setelah '+fmt(b)+'.')+' Kejadian yang sudah dibukukan tidak dibuat ulang.';};
f.addEventListener('input',update);f.addEventListener('change',update);update();
})();</script>"""
def listing(rows,states,page):
    out=STYLE+mobile.STYLE+'<section class="panel"><div class="journal-actions"><a href="'+BASE+'/baru">Tambah Transaksi Berulang</a></div><p>Jadwal jurnal bulanan. Hapus jadwal menghentikan kejadian berikutnya dan mempertahankan jurnal yang sudah tercatat.</p><div class="table-wrap"><table class="journal-table" data-transaction-list data-list-primary><caption>Transaksi Berulang</caption><thead><tr><th>Nomor</th><th>Referensi</th><th>Ulang setiap</th><th>Transaksi berikutnya</th><th>Tanggal selesai</th><th>Total per kejadian</th><th>Status</th></tr></thead><tbody>'
    for r in rows[:list_size()]:
        state=states[r['akar_id']];next_day=tanggal_tampil(state['berikutnya'])if state['berikutnya']else'Tidak ada';end=tanggal_tampil(r['selesai'])if r['selesai']else'Tanpa akhir';total=money(sum(b['debit']for b in r['baris']))
        cells=['<a href="'+BASE+'/'+str(r['akar_id'])+'">'+e(r['nomor'])+'</a>',e(r['referensi']or'—'),str(r['interval_bulan'])+' bulan',e(next_day),e(end),(total,{'class':'number'}),e(status_text(state,r))]
        out+=mobile.row(cells,day=None,url=BASE+'/'+str(r['akar_id']),number=r['nomor'],party=r['referensi']or'Jadwal jurnal',amount=total,status=status_text(state,r),status_kind='warning'if state['status']=='tertahan'else'neutral',marker='Total debit per kejadian · Setiap '+str(r['interval_bulan'])+' bulan',balance='Berikutnya: '+next_day+' · Selesai: '+end)
    if not rows:out+='<tr><td colspan="7">Belum ada jadwal. Tambahkan template dan jadwal untuk membukukan jurnal secara berulang.</td></tr>'
    return out+'</tbody></table></div>'+mobile.SCRIPT+list_controls(BASE,page,len(rows)>list_size(),count=len(rows))+'</section>'


def detail(row,state,history,attempts,page=1,*,actor='',company='',company_label='Perusahaan ini',actor_names=None,created_by='Akun terdahulu',changed_by='Akun terdahulu'):
    actor_names=actor_names or{}
    root=str(row['akar_id']);out=STYLE+mobile.STYLE+'<section class="panel"><h2>'+e(row['nomor'])+'</h2><div class="journal-actions"><a href="'+BASE+'">Daftar Transaksi Berulang</a>'
    if row['aksi']!='hapus':out+='<a href="'+BASE+'/'+root+'/ubah">Ubah</a><a href="'+BASE+'/'+root+'/hapus">Hapus</a>'
    out+='</div><dl class="journal-summary"><div><dt>Status</dt><dd>'+e(status_text(state,row))+'</dd></div><div><dt>Berikutnya</dt><dd>'+e(tanggal_tampil(state['berikutnya']) if state['berikutnya'] else 'Tidak ada')+'</dd></div><div><dt>Sudah dibukukan</dt><dd>'+str(state['jumlah_berhasil'])+' kejadian</dd></div><div><dt>Mulai / interval</dt><dd>'+e(tanggal_tampil(row['mulai']))+' / '+str(row['interval_bulan'])+' bulan</dd></div><div><dt>Selesai</dt><dd>'+e(tanggal_tampil(row['selesai']) if row['selesai'] else 'Tanpa akhir')+'</dd></div><div><dt>Pelaksana</dt><dd>Sistem perusahaan</dd></div></dl><p>Referensi: '+e(row['referensi'] or '—')+'</p>'
    if state.get('pelaksana')=='sistem'and state['berikutnya']:
        from zoneinfo import ZoneInfo
        from datetime import date
        if date.fromisoformat(str(state['berikutnya']))<datetime.now(ZoneInfo('Asia/Jakarta')).date():
            out+='<p role="status">Belum diproses sejak '+e(tanggal_tampil(state['berikutnya']))+'. Tanggal efektif tidak digeser dan kejadian berikut tidak melompati urutan ini.</p>'
    if state['jumlah_berhasil']==0 and state['status']=='aktif':out+='<p role="status">Jadwal tersimpan, menunggu pelaksanaan otomatis saat jatuh tempo.</p>'
    out+='<dl class="journal-summary"><div><dt>Perusahaan</dt><dd>'+e(company_label)+'</dd></div><div><dt>Dibuat oleh</dt><dd>'+e(created_by)+'</dd></div><div><dt>Perubahan terakhir oleh</dt><dd>'+e(changed_by)+'</dd></div></dl>'
    out+='<p>Pelaksanaan otomatis mengikuti template perusahaan. Perubahan akses pembuat tidak menghentikan jadwal.</p>'
    if state['status']=='sistem_belum_siap':out+='<p role="alert">Sistem perusahaan belum siap. Jadwal tetap tersimpan; pemulihan konfigurasi diperlukan tanpa pengalihan pegawai.</p>'
    if state['status']=='worker_belum_dikonfirmasi':out+='<p role="status">Pelaksana otomatis belum terkonfirmasi baru-baru ini. Riwayat menunjukkan jurnal yang sudah tercatat; pemrosesan berikut belum terkonfirmasi.</p>'
    health=state.get('kesehatan_otomasi')
    if health and state['berikutnya']:
        reason={'transport':'Koneksi pelaksana terakhir gagal.','konfigurasi':'Konfigurasi pelaksana belum tersedia.','metadata':'Versi pelaksana belum sesuai.'}.get(health['alasan'],'Koneksi pelaksana terakhir terkonfirmasi; hasil posting ada pada riwayat.')
        out+='<p>'+e(reason)+' Pemeriksaan: '+e(audit_time(health['diperiksa_pada']))+'.</p>'
    if state['terakhir_gagal'] and state['status'] not in ('dihapus','selesai'):
        fail=state['terakhir_gagal']
        if str(fail['versi_id'])==str(row['id']):
            out+='<p class="journal-error" role="status">Kejadian '+e(tanggal_tampil(fail['tanggal']))+' tertunda: '+e(REASON[fail['alasan']])+' Tidak ada jurnal sebagian. Perbaiki penyebab; percobaan otomatis berikut dibatasi paling cepat lima menit setelah kegagalan pada versi yang sama.</p>'
        else:
            out+='<p role="status">Percobaan versi sebelumnya untuk '+e(tanggal_tampil(fail['tanggal']))+' gagal: '+e(REASON[fail['alasan']])+' Versi terbaru menunggu pemeriksaan otomatis. Waktu tunggu percobaan versi lama tidak berlaku; tidak ada jurnal sebagian.</p>'
    out+='<p><strong>Total per kejadian: '+money(sum(r['debit'] for r in row['baris']))+'</strong></p>'
    out+=lines(row['baris'])+'</section><section class="panel"><h2>Riwayat pelaksanaan</h2><p>Mengubah atau menghapus jurnal hasil tidak menjalankan ulang kejadiannya dan tidak mengubah template.</p><ol data-record-items data-list-items data-list-primary>'
    for a in attempts[:list_size()]:
        key=' data-row-key="'+e('pelaksanaan-jurnal:'+str(a['id']))+'"'if a.get('id')else''
        out+='<li data-record-row'+key+'>'+e(tanggal_tampil(a['tanggal']))+' · Kejadian '+str(a['ordinal'])+' · '+('Berhasil — <a href="/jurnal-manual/'+str(a['jurnal_akar_id'])+'">Buka jurnal</a>' if a['jenis']=='berhasil' else 'Gagal — '+e(REASON[a['alasan']]))+execution_audit(a,actor_names)+'</li>'
    if not attempts:out+='<li>Belum ada pelaksanaan.</li>'
    out+='</ol>'+list_controls(BASE+'/'+root,page,len(attempts)>list_size(),count=len(attempts),label='Pelaksanaan per halaman')+'</section><section class="panel"><h2>Riwayat perubahan jadwal</h2><ol data-record-items data-list-items data-list-primary>'
    for h in history[:list_size()]:out+='<li data-record-row data-row-key="'+e('jadwal-jurnal:'+root+':versi:'+str(h['versi']))+'">Versi '+str(h['versi'])+' · '+e({'buat':'Dibuat','ubah':'Diubah','hapus':'Dihapus, pelaksanaan dihentikan'}[h['aksi']])+' · '+money(sum(b['debit'] for b in h['baris']))+' per kejadian · '+e(h.get('aktor_label','Akun terdahulu'))+' · '+e(audit_time(h.get('waktu')))+'</li>'
    return out+'</ol>'+history_controls(history,'versi_page','Versi jadwal per halaman')+'</section>'+clear_pending(root,base=BASE,actor=actor,company=company)+mobile.SCRIPT

def audit_time(value):
    if isinstance(value,str):
        try:value=datetime.fromisoformat(value.replace('Z','+00:00'))
        except ValueError:pass
    return waktu_tampil(value)

def execution_audit(event,actor_names=None):
    names=actor_names or{};snap=event.get('snapshot')or{}
    if not(snap.get('mesin')==42 and snap.get('pelaksana')=='sistem'and snap.get('asal_pelaksanaan')=='otomatis'):
        return '<p><small>Pelaksana historis: '+e(names.get(str(event.get('pengguna_id')),'identitas asli pada jurnal'))+' · '+e(audit_time(event.get('waktu')))+'</small></p>'
    facts=[('Pelaksana','Sistem'),('Dasar','Template Transaksi Berulang perusahaan'),('Nomor jadwal',snap['nomor_jadwal']),('Versi template',snap['versi']),
        ('Pembuat versi sumber',names.get(str(snap['pembuat_versi']),'Akun terdahulu')),('Tanggal efektif',tanggal_tampil(event['tanggal'])),('Urutan kejadian',event['ordinal']),
        ('Total debit / kredit',money(sum(b['debit']for b in snap['baris']))+' / '+money(sum(b['kredit']for b in snap['baris']))),
        ('Waktu pencatatan',audit_time(event.get('waktu'))),('Identitas kejadian',str(event['id']))]
    return '<details><summary>Dasar pelaksanaan</summary><dl>'+''.join('<dt>'+e(k)+'</dt><dd>'+e(v)+'</dd>'for k,v in facts)+'</dl>'+lines(snap['baris'])+'</details>'

def status_text(state,row):
    label=LABEL.get(state['status'],'Status belum diketahui')
    fail=state.get('terakhir_gagal')
    if state['status']in('selesai','dihapus')or not fail or str(fail['versi_id'])!=str(row['id']):return label
    prefix=label+' · 'if state['status']not in('aktif','tertahan')else ''
    deadline=state.get('coba_lagi_setelah')
    if isinstance(deadline,str):
        try:deadline=datetime.fromisoformat(deadline.replace('Z','+00:00'))
        except ValueError:deadline=None
    reason=REASON.get(fail['alasan'],'Periksa riwayat pelaksanaan.')
    if isinstance(deadline,datetime)and deadline.tzinfo and deadline>datetime.now(timezone.utc):
        return prefix+'Menunggu coba ulang sampai '+audit_time(deadline)+' — '+reason
    return prefix+'Menunggu pemrosesan — '+reason
