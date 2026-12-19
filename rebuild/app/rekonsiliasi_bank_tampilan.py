"""Bank evidence and journal projections; neither renders nor GETs post journals."""
from html import escape
from urllib.parse import urlencode
from . import daftar_transaksi_mobile as mobile,rekonsiliasi_bank as domain
from .kas_bank import rupiah
from .list_paging import controls,size as list_size
from .tampilan_tanggal import tanggal_tampil,waktu_tampil

def render(data=None,history=(),*,prototype=True,history_page=1):
    e=lambda v:escape(str(v),quote=True)
    data=data or dict(akun='',nama='Rekening',aktif=True,revisi=0,side='bank',status='semua',page=1,size=list_size(),more=False,rows=None)
    path='/kas-bank/'+e(data['akun'])+'/rekonsiliasi'
    header=('<p role="note">Pratinjau kandidat lokal · belum tersedia di Beta. Tombol perubahan belum dihubungkan ke aplikasi.</p>'if prototype else'')
    header+='<p>Rekening '+e(data['akun'])+' · '+e(data['nama'])+(' · Nonaktif'if data['rows']is not None and not data['aktif']else'')+'</p><p>Bukti rekening koran bank dan jurnal buku ditampilkan terpisah. Memasukkan atau mencocokkan bukti tidak membukukan jurnal.</p>'
    header+='<nav aria-label="Bukti rekonsiliasi">'+''.join('<a'+(' aria-current="page"'if side==data['side']else'')+' href="'+path+'?'+urlencode(dict(sisi=side,status=data['status'],per_page=data['size'],history_page=history_page))+'">'+label+'</a> 'for side,label in(('bank','Bukti bank'),('jurnal','Mutasi buku')))+'</nav>'
    opts=''.join('<option value="'+k+'"'+(' selected'if k==data['status']else'')+'>'+v+'</option>'for k,v in domain.STATUSES.items())
    header+='<form method="get"><input type="hidden" name="sisi" value="'+e(data['side'])+'"><label>Status rekonsiliasi<select name="status">'+opts+'</select></label><label>Baris per halaman<select name="per_page">'+''.join('<option'+(' selected'if n==data['size']else'')+'>'+str(n)+'</option>'for n in(10,20,50,100))+'</select></label><button'+(' disabled'if prototype else'')+'>Tampilkan</button></form>'
    body=''
    for r in data['rows']or():
        url='/jurnal/'+str(r['jurnal_id'])if r['jurnal_id']else''
        desc='<a href="'+e(url)+'">'+e(r['deskripsi'])+'</a>'if url else e(r['deskripsi'])
        for relation in r.get('relasi_sumber')or():
            desc+='<p>'+e(relation['keluarga'])+' · '+e(relation['peran'])+': <a href="/jurnal/'+e(relation['asal'])+'">Asal</a> → <a href="/jurnal/'+e(relation['pembalik'])+'">Pembalik</a>'
            if relation.get('pengganti'):desc+=' → <a href="/jurnal/'+e(relation['pengganti'])+'">Pengganti</a>'
            desc+='</p>'
        reconciliation=e(domain.STATUSES[r['status']])
        if r['status']=='perlu_tinjau':reconciliation+='<p role="note">Alokasi historis: '+e(domain.STATUSES[r['status_alokasi']])+'. Sumber telah dibalik/dikoreksi. Tinjau bukti; pasangan tidak dipindahkan otomatis.</p>'
        if not r.get('cakupan_sumber',True):reconciliation+='<p>Sebagian hubungan sumber/pengganti belum dapat diverifikasi dengan izin ini.</p>'
        if r.get('nomor_bukti'):desc='<strong>'+e(r['nomor_bukti'])+'</strong><br>'+desc
        if data['side']=='bank':
            desc+='<p><a href="'+path+'/bukti/'+e(r['id'])+'">Rincian · Ubah / Hapus bukti</a></p>'
            trace=r.get('bukti_jejak')or{}
            for key,label in(('asal','Bukti asal'),('pengganti','Bukti pengganti')):
                if trace.get(key):desc+='<p><a href="'+path+'/bukti/'+e(trace[key])+'">'+label+'</a></p>'
            if not r.get('bukti_aktif',True):desc+='<p>'+e(trace.get('alasan')or'')+' · bukti lama tetap tersimpan; tidak masuk pilihan aktif.</p>'
        cells=[tanggal_tampil(r['tanggal']),desc,e(r['referensi']or'—'),rupiah(r['jumlah_minor']),rupiah(r['teralokasi']),rupiah(r['sisa']),reconciliation]
        body+=mobile.record_row(cells,labels=('Tanggal','Bukti / jurnal','Referensi','Nilai','Dialokasikan','Sisa','Rekonsiliasi'),row_key='bank-proof:'+str(r['id'])+':'+str(r['urutan']or 0))
    if not body:body='<tr><td colspan="7">'+('Memuat bukti…'if data['rows']is None else'Belum ada bukti sesuai filter.')+'</td></tr>'
    table='<section class="panel"><h2>'+('Bukti rekening koran bank'if data['side']=='bank'else'Mutasi buku')+'</h2><div class="table-wrap"><table data-record-list data-list-primary><thead><tr>'+''.join('<th>'+x+'</th>'for x in('Tanggal','Bukti / jurnal','Referensi','Nilai','Dialokasikan','Sisa','Rekonsiliasi'))+'</tr></thead><tbody>'+body+'</tbody></table></div></section>'
    pager='<div class="list-paging"><label>Baris per halaman<select name="per_page"'+(' disabled'if prototype else'')+'>'+''.join('<option'+(' selected'if n==data['size']else'')+'>'+str(n)+'</option>'for n in(10,20,50,100))+'</select></label><span>Halaman '+str(data['page'])+'</span><span aria-disabled="true">Sebelumnya</span><span aria-disabled="true">Berikutnya</span></div>'
    if not prototype:
        pager=controls(path,data['page'],data['more'],dict(sisi=data['side'],status=data['status'],history_page=history_page),count=len(data['rows']or()),label='Bukti per halaman',loading=data['rows']is None)
    journal_note='<p>Jurnal lama tanpa bukti pasangan tetap Belum diverifikasi. Pencocokan sebagian memperlihatkan sisa; pembatalan menyimpan jejak sebelumnya.</p>'
    steps='<section class="panel"><h2>Tambahkan bukti bank manual</h2><p>Pilih akun, tanggal, arah masuk/keluar dan nominal IDR; isi referensi sumber lalu konfirmasi bahwa sumbernya rekening koran bank. Kas fisik menggunakan pemeriksaan tersendiri.</p><button disabled>Tambah bukti bank</button></section><section class="panel"><h2>Pilih pasangan</h2><p>Pilih baris bank dan baris jurnal yang sesuai. Periksa nominal yang dialokasikan dan sisa kedua sisi sebelum konfirmasi. Saran tidak menandai cocok otomatis.</p><button disabled>Periksa pencocokan</button></section>'
    if not prototype:steps=''
    audit='<section class="panel"><h2>Jejak cocok dan batal</h2>'
    for h in history:
        audit+='<details><summary>'+e(h.get('nomor')or h['aksi'].title())+' · '+e(h['aksi'].title())+' · versi '+str(h['versi'])+' · '+rupiah(h['jumlah_minor'])+'</summary><p>'+e(waktu_tampil(h['waktu']))+' · '+e(h['prinsipal'])+' · pengguna '+e(h['pengguna'])+'</p><p>'+e(h['alasan']or'Konfirmasi pasangan')+'</p>'
        for pair in h.get('pasangan')or():
            if not pair.get('cakupan_sumber',True):audit+='<p>Sebagian hubungan sumber/pengganti belum dapat diverifikasi dengan izin ini.</p>'
            for relation in pair.get('relasi_sumber')or():
                audit+='<p>Hubungan sumber '+e(relation['peran'])+': <a href="/jurnal/'+e(relation['asal'])+'">Asal</a> → <a href="/jurnal/'+e(relation['pembalik'])+'">Pembalik</a>'+(' → <a href="/jurnal/'+e(relation['pengganti'])+'">Pengganti</a>'if relation.get('pengganti')else'')+'</p>'
            audit+='<p>'+e(pair['referensi_bank'])+' → <a href="/jurnal/'+e(pair['jurnal'])+'">'+e(pair['deskripsi_jurnal'])+'</a> · baris '+str(pair['urutan'])+' · '+rupiah(pair['jumlah_minor'])+'</p>'
        audit+='</details>'
    audit+='</section>'
    return mobile.STYLE+'<style>.recon-proof nav{display:flex;gap:16px;margin:16px 0}.recon-proof nav [aria-current=page]{font-weight:750;text-decoration:underline;text-decoration-thickness:3px;text-underline-offset:5px}.recon-proof table td:first-child{white-space:nowrap}.recon-proof details p{overflow-wrap:anywhere}</style><div class="recon-proof">'+header+table+pager+journal_note+steps+audit+'</div>'+mobile.SCRIPT
