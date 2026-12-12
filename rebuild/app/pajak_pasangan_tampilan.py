"""Native presentation for the explicit VAT pair; never computes transaction tax."""
from decimal import Decimal,InvalidOperation
from html import escape
from uuid import uuid4
from . import pajak_tampilan as tax
from .produk_web import field
from .tampilan_tanggal import tanggal_tampil

STYLE='''<style>.ppn-pair{min-width:0}.ppn-pair .pair-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.ppn-pair label{display:flex;flex-direction:column;gap:6px}.ppn-pair :is(input,select,button){font:inherit;min-height:46px;max-width:100%}.ppn-pair summary{min-height:44px;padding:12px 0;cursor:pointer;font-weight:650}.ppn-pair .pair-effective{font-size:18px;font-weight:700}.ppn-pair .pair-note{padding:12px;background:var(--soft,#edf4ef);border-radius:8px;line-height:1.6}.ppn-pair .pair-alert{border-left:3px solid #a86f28;background:#fff6df;padding:14px;line-height:1.6}.ppn-pair .pair-actions{display:flex;gap:14px;align-items:center;justify-content:flex-end;flex-wrap:wrap;margin-top:20px}.ppn-pair .pair-check{flex-direction:row;align-items:start;margin:14px 0}.ppn-pair .pair-check input{flex:none;min-height:20px;width:20px;height:20px}.ppn-pair .pair-status{font-size:13px;padding:4px 8px;border-radius:6px;background:#e6f2e9}.ppn-pair .pair-summary{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}.ppn-pair .pair-dates{font-size:14px}.ppn-pair .pair-account-note{overflow-wrap:anywhere;font-weight:400}.ppn-pair input[readonly]{background:var(--soft,#f3f7f4)}.ppn-pair details .pair-fields{margin:12px 0}.ppn-pair small{display:block;line-height:1.6}.ppn-pair :is(button,input,select,summary,a):focus-visible{outline:3px solid #247ba4;outline-offset:3px}@media(max-width:760px){.ppn-pair .pair-fields{grid-template-columns:minmax(0,1fr)}.ppn-pair .pair-actions{display:grid;grid-template-columns:minmax(0,1fr)}.ppn-pair .pair-actions>*{min-height:44px}.ppn-pair .pair-summary{display:block}}</style>'''
SCRIPT=r'''<script>(()=>{for(const form of document.querySelectorAll('form[data-ppn-pair]')){if(form.dataset.bound)continue;form.dataset.bound='1';const rate=form.elements.namedItem('tarif'),out=form.querySelector('[data-pair-effective]'),confirm=form.elements.namedItem('pemetaan_dikonfirmasi');const show=()=>{const v=rate.value.trim().replace(',','.');out.textContent=/^\d{1,3}(\.\d{1,6})?$/.test(v)&&Number(v)>0&&Number(v)<=100?v.replace('.',',')+'%':'Periksa persentase';};rate.addEventListener('input',show);for(const name of ['akun_masukan','akun_keluaran'])form.elements.namedItem(name).addEventListener('change',()=>{confirm.checked=false;});form.addEventListener('invalid',e=>{const d=e.target.closest('details');if(d)d.open=true;},true);show();}})();</script>'''


def label(version):return tax.effective(version['tarif'],'umum',1,1)


def initial(model=None):
    latest=model['latest']if model else None
    return dict(id=str(model['id']if model else uuid4()),beli_id=str(model['beli_id']if model else uuid4()),jual_id=str(model['jual_id']if model else uuid4()),
      permintaan_id=str(uuid4()),beli_versi_id=str(uuid4()),jual_versi_id=str(uuid4()),revisi=str(model['revisi']if model else 0),
      nama=model['nama']if model else'',tarif=format(latest['tarif'],'f')if latest else'',mulai='',sampai='',
      akun_masukan=latest['akun_masukan']if latest else'',akun_keluaran=latest['akun_keluaran']if latest else'',
      referensi=latest['referensi']if latest else'',pasal=latest['pasal']if latest else'',gantikan_terbuka='',
      pemetaan_dikonfirmasi='1'if latest and latest['masukan_sesuai']and latest['keluaran_sesuai']else'')


def _account(name,caption,items,value,disabled,*,id_prefix='pair-'):
    options='<option value="">Pilih akun yang sudah ditinjau admin</option>'
    for code,title in items:options+='<option value="'+escape(code,quote=True)+'"'+(' selected'if code==value else'')+'>'+escape(title)+'</option>'
    unavailable=value and value not in{code for code,_ in items}
    if unavailable:options+='<option value="'+escape(value,quote=True)+'" selected disabled>Akun tidak tersedia</option>'
    control=id_prefix+name;caption_id=control+'-caption';note_id=control+'-note'
    description=' aria-describedby="'+note_id+'"'if unavailable else''
    note='<small class="pair-account-note" id="'+note_id+'">Pemetaan lama '+escape(value)+' tidak tersedia; pilih akun aktif yang sesuai.</small>'if unavailable else''
    return '<label for="'+control+'"><span id="'+caption_id+'">'+caption+'</span><select id="'+control+'" name="'+name+'" aria-labelledby="'+caption_id+'"'+description+' required'+disabled+'>'+options+'</select>'+note+'</label>'


def form(session,csrf,values,*,model=None,accounts=None,loading=False,error=''):
    e=lambda s:escape(str(s or''),quote=True);disabled=' disabled'if loading else'';accounts=accounts or dict(beli=[],jual=[])
    new=values.get('revisi','0')=='0';warn=''
    if model and not model['synchronized']:warn='Perubahan satu arah terdeteksi. Tinjau kedua versi sebelum menyimpan pasangan.';disabled=' disabled'
    hidden=''.join('<input type="hidden" name="'+k+'" value="'+e(values.get(k))+'">'for k in('beli_id','jual_id','permintaan_id','beli_versi_id','jual_versi_id','revisi'))
    if model and model['latest']and(not model['latest']['masukan_sesuai']or not model['latest']['keluaran_sesuai']):warn='Akun PPN tersimpan tidak lagi memenuhi syarat. Admin perlu menetapkan akun yang benar; transaksi baru memeriksa akun kembali.'
    account_hint='Pemetaan PPN disiapkan sekali oleh admin. Pilih tujuan akun secara eksplisit; daftar ini tidak menebak fungsi akun dari nama atau kode.'if new else'Pemetaan tersimpan dipakai sebagai isian awal. Jika diubah, konfirmasi kembali; jurnal lama tetap memakai akun tersimpan.'
    alert='<p role="alert" class="pair-alert" tabindex="-1">'+e(error or warn)+'</p>'if error or warn else''
    identity=field('nama','Nama pajak',values,'maxlength="100" required'+(' readonly'if not new else''))+field('tarif','Tarif efektif (%)',values,'inputmode="decimal" maxlength="12" required')
    dates=field('mulai','Mulai berlaku',values,'type="date" required')+field('sampai','Sampai tanggal (opsional)',values,'type="date"')
    replace=''
    if (model and model['latest']and model['latest']['sampai']is None)or(model is None and values.get('gantikan_terbuka')=='1'):
        replace='<label class="pair-check"><input type="checkbox" name="gantikan_terbuka" value="1"'+(' checked'if values.get('gantikan_terbuka')=='1'else'')+'>Gantikan versi terbuka dengan versi baru yang mulai pada tanggal mendatang.</label>'
    return STYLE+'<div class="ppn-pair">'+alert+'<form data-ppn-pair method="post" action="/pajak/'+e(values['id'])+'/pasangan"><input type="hidden" name="csrf" value="'+e(csrf)+'"><input type="hidden" name="company" value="'+e(session[1])+'">'+hidden+'<section class="panel"><div class="pair-summary"><strong>PPN standar · Pembelian dan Penjualan</strong><span class="pair-status">'+('Penyiapan admin'if new else'Versi baru')+'</span></div><fieldset'+disabled+'><div class="pair-fields">'+identity+'</div><p class="pair-effective" data-pair-effective>Lengkapi persentase</p><p>Profil DPP umum (1/1), terutang. Tarif dan tanggal harus sesuai rujukan; tidak ada tarif universal yang diisikan otomatis.</p><details'+(' open'if new or error else'')+'><summary>Masa berlaku dan rujukan admin</summary><div class="pair-fields">'+dates+'</div>'+replace+'<div class="pair-fields">'+field('referensi','Tautan dokumen JDIH Kementerian Keuangan',values,'type="url" maxlength="512" required')+field('pasal','Pasal atau bagian aturan',values,'maxlength="240" required')+'</div></details><details'+(' open'if new or warn or error else'')+'><summary>Pemetaan akun perusahaan</summary><p class="pair-note">'+account_hint+'</p><div class="pair-fields">'+_account('akun_masukan','Pembelian → PPN Masukan',accounts['beli'],values.get('akun_masukan',''),disabled,id_prefix='pair-loading-'if loading else'pair-')+_account('akun_keluaran','Penjualan → PPN Keluaran',accounts['jual'],values.get('akun_keluaran',''),disabled,id_prefix='pair-loading-'if loading else'pair-')+'</div><label class="pair-check"><input type="checkbox" name="pemetaan_dikonfirmasi" value="1" required'+(' checked'if values.get('pemetaan_dikonfirmasi')=='1'else'')+'>Kedua akun sudah ditinjau untuk PPN perusahaan ini.</label></details></fieldset><div class="pair-actions"><a href="/pajak">Kembali ke katalog</a><button type="submit"'+disabled+'>Simpan PPN standar</button></div></section></form><p><a href="/pajak/baru?lanjutan=1">Pengaturan pajak nonstandar / satu arah</a></p><p><small>DPP nilai lain dan perlakuan khusus tetap memakai alur lanjutan yang didukung transaksi; tidak diubah otomatis menjadi DPP umum.</small></p></div>'+SCRIPT


def card(model):
    if not model:return''
    current=model['current'];scheduled=model['scheduled'];name=escape(model['nama'])
    if current:status='Berlaku sekarang';rate=label(current)
    else:status='Belum ada versi yang berlaku sekarang';rate='—'
    if not model['synchronized']or not(model['beli_aktif']and model['jual_aktif']):status='Perlu tinjauan admin'
    if current and not(current['masukan_sesuai']and current['keluaran_sesuai']and current['dasar_sama']and current['profil_sesuai']):status='Akun atau profil perlu ditinjau'
    future=''.join('<p class="pair-dates">Dijadwalkan: '+escape(label(v))+' mulai '+escape(tanggal_tampil(v['mulai']))+'</p>'for v in scheduled)
    return STYLE+'<div class="ppn-pair"><section class="panel" aria-label="PPN standar"><div class="pair-summary"><a href="/pajak/standar"><strong>'+name+' '+escape(rate)+'</strong></a><span class="pair-status">'+status+'</span></div><p>Pembelian → PPN Masukan · Penjualan → PPN Keluaran</p>'+future+'</section></div>'


def history(model,session=None,csrf=''):
    rows=''
    for v in model['versions']:
        status='Dijadwalkan'if v['mulai']>model['today']else'Berlaku sekarang'if v is model['current']else'Riwayat'
        rows+='<tr><td>'+escape(tanggal_tampil(v['mulai']))+'<small>'+(escape(tanggal_tampil(v['sampai']))if v['sampai']else'Tanpa tanggal akhir')+'</small></td><td>'+escape(label(v))+'</td><td>'+status+'</td><td><details><summary>Rincian versi</summary><p>DPP umum (1/1), terutang. '+escape(v['nama_masukan']or'Pemetaan Masukan tidak tersedia')+' / '+escape(v['nama_keluaran']or'Pemetaan Keluaran tidak tersedia')+'</p><p>'+escape(v['referensi']or'')+' · '+escape(v['pasal']or'')+'</p></details></td></tr>'
    status_form=''
    if session and model['synchronized']:
        active=model['beli_aktif']and model['jual_aktif']
        status_form='<form method="post" action="/pajak/'+str(model['beli_id'])+'/status"><input type="hidden" name="csrf" value="'+escape(csrf,quote=True)+'"><input type="hidden" name="company" value="'+str(session[1])+'"><input type="hidden" name="revisi" value="'+str(model['revisi'])+'"><input type="hidden" name="aktif" value="'+('0'if active else'1')+'"><button type="submit">'+('Arsipkan PPN standar'if active else'Aktifkan PPN standar')+'</button></form>'
    return card(model)+status_form+'<section class="panel"><h2>Riwayat versi PPN standar</h2><p>Versi dan jurnal lama tidak diganti. Versi masa depan ditampilkan sebagai dijadwalkan.</p><div class="table-wrap"><table><caption>Masa berlaku kedua arah</caption><thead><tr><th>Masa berlaku</th><th>Tarif efektif</th><th>Status</th><th>Rincian admin</th></tr></thead><tbody>'+rows+'</tbody></table></div></section>'
