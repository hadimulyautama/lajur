"""Customer advances on an order: explicit liability, impact, and audit trail."""
from decimal import Decimal
import re
from . import dp_pemesanan as domain,isian_tanggal
from .komersial_tampilan import STYLE as COMMERCIAL_STYLE,money,hidden,field,select,_meta
from .produk_web import text,table
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
from .list_paging import controls
from .dp_pemesanan_client import SCRIPT
BASE=domain.BASE
STYLE=COMMERCIAL_STYLE+'''<style>
.dp-ui{min-width:0}#dp-form{scroll-margin-top:100px}.dp-ui h2,.dp-ui h3,.dp-ui h4{overflow-wrap:anywhere}.dp-ui .dp-summary{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:18px 0}.dp-ui .dp-summary>div{border:1px solid var(--line);border-radius:10px;padding:14px;min-width:0;background:var(--surface)}.dp-ui .dp-summary dt{color:var(--muted);font-size:14px}.dp-ui .dp-summary dd{margin:6px 0 0;font-weight:750;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}.dp-ui .dp-table,.dp-ui .dp-journal{max-width:100%;overflow-x:auto}.dp-ui .dp-table table{min-width:760px}.dp-ui .dp-journal table{min-width:500px}.dp-ui .dp-journal th:nth-child(n+2),.dp-ui .dp-journal td:nth-child(n+2){white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}.dp-ui .dp-cards{display:none}.dp-ui .dp-card{border:1px solid var(--line);border-radius:10px;padding:14px;margin:12px 0;min-width:0;background:var(--surface)}.dp-ui .dp-card h3{margin:0}.dp-ui .dp-card .quote-meta{margin-bottom:0}.dp-ui .dp-status{font-weight:650}.dp-ui .dp-readonly{padding:11px 12px;border:1px solid var(--line);border-radius:9px;min-height:44px;background:var(--soft);font-variant-numeric:tabular-nums}.dp-ui .dp-readonly-label{font-weight:650;display:block;margin-bottom:6px}.dp-ui .dp-source{border-left:3px solid var(--line);padding:4px 14px;margin:0 0 20px}.dp-ui .dp-source p{margin:6px 0}.dp-ui .dp-warning{border:1px solid var(--line);border-left:4px solid var(--alert);border-radius:8px;padding:14px;background:var(--soft)}.dp-ui .dp-impact .quote-meta dd{font-variant-numeric:tabular-nums}.dp-ui .quote-actions a,.dp-ui .quote-actions button{min-height:44px}.dp-ui .dp-card a{display:inline-flex;align-items:center;min-height:44px}
@media(max-width:760px){.dp-ui .dp-summary{grid-template-columns:minmax(0,1fr)}.dp-ui .dp-summary>div{display:flex;justify-content:space-between;align-items:center;gap:12px}.dp-ui .dp-summary dd{margin:0;text-align:right}.dp-ui .dp-table{display:none}.dp-ui .dp-cards{display:block}.dp-ui .dp-card .quote-meta{grid-template-columns:minmax(0,1fr)}.dp-ui .quote-actions [data-dp-save]{width:100%}}
</style>'''
NO_LEDGER_EFFECT='Stok, HPP, pendapatan, dan piutang tidak berubah.'

def _path(order,receipt=None):
    path=BASE+'/'+str(order['id'])+'/dp'
    return path+('/'+str(receipt)if receipt is not None else'')

def _source(order,snapshot=None):
    source=(snapshot or{}).get('pesanan')or{};customer=source.get('pelanggan')or order['snapshot'].get('pelanggan',{})
    return '<div class="dp-source"><p><strong>Pemesanan <a href="'+BASE+'/'+text(source.get('id',order['id']))+'">'+text(source.get('nomor',order['nomor']))+'</a></strong> · versi '+text(source.get('revisi',order['revisi']))+'</p><p>'+text(customer.get('nama',''))+'</p><p class="quote-note">Uang muka pelanggan dicatat terpisah dari pesanan dan tagihan.</p></div>'

def _choices(opts,kind,current):
    rows=[(str(row['value']),row['label'])for row in(opts or{}).get(kind,[])]
    if current and not any(value==str(current)for value,label in rows):
        rows.insert(0,(str(current),'Pilihan sebelumnya · '+str(current)))
    return [('','Pilih rekening penerimaan'if kind=='rekening'else'Pilih akun uang muka pelanggan'),*rows]

def _journal(lines):
    if not lines:return ''
    rows=''.join('<tr><td>'+text(line.get('akun',''))+' · '+text(line.get('nama',''))+'</td><td>'+money(line.get('debit',0))+'</td><td>'+money(line.get('kredit',0))+'</td></tr>'for line in lines)
    return '<div class="dp-journal">'+table('Pratinjau jurnal DP',('Akun','Debit','Kredit'),rows)+'</div>'

def impact(snap=None,*,editing=False,posted=False,deleting=False):
    if not snap:
        return '<h3>Dampak sebelum simpan</h3><p class="quote-note">Lengkapi tanggal, rekening, akun uang muka pelanggan, dan nominal DP untuk melihat dampaknya.</p><p class="quote-note">Kas/bank dan kewajiban uang muka pelanggan bertambah. '+NO_LEDGER_EFFECT+'</p>'
    before=snap.get('sebelum')or{};after=snap.get('sesudah')or{}
    body='<h3>'+('Dampak versi DP ini saat dicatat'if posted else'Dampak setelah disimpan')+'</h3>'
    body+=_meta([('DP ini',money(after.get('jumlah_minor',0))),('Total DP diterima',money(after.get('total_dp_minor',0))),('Sisa nilai pesanan',money(after.get('sisa_minor',0))),('Rekening penerimaan',after.get('rekening_nama')or'Belum tersedia'),('Akun uang muka pelanggan',after.get('akun_uang_muka_nama')or'Belum tersedia')])
    if editing:
        body+='<h4>Sebelum perubahan</h4>'+_meta([('DP ini sebelumnya',money(before.get('jumlah_minor',0))),('Total DP sebelumnya',money(before.get('total_dp_minor',0))),('Rekening semula',before.get('rekening_nama')or'Belum tersedia'),('Akun uang muka semula',before.get('akun_uang_muka_nama')or'Belum tersedia')])
    body+=_journal(snap.get('jurnal'))
    body+='<p class="quote-note">'+('Penghapusan salah catat hanya membalik DP asal; tidak membuat DP pengganti. 'if deleting else'Perubahan DP menggunakan pembalik dan pengganti; jurnal semula tetap tercatat. 'if editing else'DP menambah kas/bank dan kewajiban uang muka pelanggan. ')+NO_LEDGER_EFFECT+'</p>'
    return body

def editor(order,receiptid,values,opts,*,error='',error_field='',snap=None,loading=False,uncertain=False):
    revision=int(values.get('revisi')or 0);raw=values.get('raw')or{};cancel=BASE+'/'+str(order['id'])if not revision else _path(order,receiptid)
    title='Ubah DP'if revision else'Terima DP'
    if loading:
        labels=('Tanggal penerimaan','Rekening penerimaan','Akun uang muka pelanggan','Jumlah DP (Rp)','Referensi (opsional)')
        body='<section class="panel" data-dp-skeleton aria-busy="true"><h2>'+title+'</h2>'+_source(order)+'<fieldset disabled><div class="quote-fields">'+''.join('<label>'+label+'<input aria-label="'+label+'" placeholder="Memuat…"></label>'for label in labels)+'</div><section class="quote-impact">'+impact()+'</section><div class="quote-actions"><button type="button" disabled>Simpan DP</button></div></fieldset><p><a href="'+text(cancel)+'">Batal</a></p></section>'
        return STYLE+'<div class="quote-ui dp-ui">'+body+'</div>'
    transport=''.join(hidden(key,values.get(key,''))for key in('csrf','company','permintaan','revisi','order_revisi','fingerprint'))+hidden('aksi','simpan')
    if revision:
        date_field='<div>'+hidden('tanggal',raw.get('tanggal',''))+'<span class="dp-readonly-label">Tanggal penerimaan</span><div class="dp-readonly">'+text(tanggal_tampil(raw.get('tanggal')))+'</div><p class="quote-note">Tanggal DP tetap. Koreksi memerlukan periode tanggal asal yang masih terbuka.</p></div>'
    else:
        date_field=isian_tanggal.field('tanggal','Tanggal penerimaan',raw.get('tanggal',''),prefix='dp',help_id='dp-date-help')
    fields=date_field+select('rekening','Rekening penerimaan',_choices(opts,'rekening',raw.get('rekening','')),raw.get('rekening',''),'required')
    fields+=select('akun_uang_muka','Akun uang muka pelanggan',_choices(opts,'uang_muka',raw.get('akun_uang_muka','')),raw.get('akun_uang_muka',''),'required')
    fields+='<p class="quote-note">Gunakan akun kewajiban khusus Uang Muka Pelanggan. Jika belum ada, buat terlebih dahulu melalui menu Daftar Akun.</p>'
    fields+=field('jumlah','Jumlah DP (Rp)',raw.get('jumlah',''),'required inputmode="decimal" maxlength="18" pattern="[0-9]+([.][0-9]{1,2})?"')
    fields+=field('referensi','Referensi (opsional)',raw.get('referensi',''),'maxlength="160"')
    alert=''
    canonical='jumlah'if error_field=='jumlah DP'else error_field
    if error:
        alert='<div class="quote-alert" role="alert" tabindex="-1" id="dp-error" data-dp-error-field="'+text(canonical)+'">'+text(error)+'</div><script>document.getElementById("dp-error").focus()</script>'
    recovery=''
    if uncertain:
        recovery='<div class="quote-submitted" role="status"><h3>Periksa hasil penyimpanan</h3><p>Hasil belum pasti. Isian dan identitas permintaan tetap disimpan di formulir ini. Periksa hasil sebelum mencoba kembali.</p><a href="'+_path(order)+'/status/'+text(values.get('permintaan',''))+'" target="_blank" rel="noopener">Periksa hasil (tab baru)</a></div>'
    form='<form method="post" action="'+_path(order,receiptid)+'/simpan" data-dp-editor data-loading="0" data-revision="'+str(revision)+'" data-uncertain="'+('1'if uncertain else'0')+'" data-company="'+text(values.get('company',''))+'">'+transport+recovery+'<fieldset'+(' disabled'if uncertain else'')+'><div class="quote-fields">'+fields+'</div><p id="dp-date-help" class="quote-note">Format tanggal DD-MM-YYYY. Nominal memakai titik untuk desimal, tanpa pemisah ribuan.</p><section class="quote-impact dp-impact" data-dp-impact aria-live="polite">'+impact(snap,editing=bool(revision))+'</section><div class="quote-actions"><button type="submit" data-dp-save>Simpan DP</button><a href="'+text(cancel)+'" data-dp-cancel>Batal</a><span data-dp-state role="status"></span></div></fieldset></form>'
    if canonical in domain.FIELDS:
        pattern=r'<(?:input|select)\b[^>]*\bname="'+re.escape(text(canonical))+r'"[^>]*>'
        def mark(match):
            tag=match[0]
            if 'type="hidden"'in tag:return tag
            if 'aria-describedby="'in tag:tag=re.sub(r'aria-describedby="([^"]*)"',lambda m:'aria-describedby="'+m[1]+' dp-error"',tag)
            else:tag=tag[:-1]+' aria-describedby="dp-error">'
            return tag[:-1]+' aria-invalid="true" data-dp-invalid>'
        if error:form=re.sub(pattern,mark,form,count=1)
    return STYLE+isian_tanggal.STYLE+'<div class="quote-ui dp-ui"><section class="panel" id="dp-form" tabindex="-1" aria-labelledby="dp-form-title"><h2 id="dp-form-title">'+title+'</h2>'+_source(order)+alert+form+'</section></div>'+isian_tanggal.SCRIPT+SCRIPT

def _status(record):
    return 'Dihapus'if record.get('aksi')=='hapus'or record.get('status')=='dihapus'else'Tercatat'

def _account(record):
    snap=record.get('snapshot')or{};after=snap.get('sesudah')or{};before=snap.get('sebelum')or{}
    return after.get('rekening_nama')or before.get('rekening_nama')or'—'

def section(order,summary,records,values,opts,*,enabled=True,blocked_reason='',page=1,more=False):
    total=order.get('snapshot',{}).get('total_minor',order.get('total_minor',0));summary=summary or{}
    totals=[('Nilai pesanan',total),('DP diterima',summary.get('total_dp_minor',0)),('Sisa nilai pesanan',summary.get('sisa_minor',total))]
    body='<h2>Uang Muka (DP)</h2><p class="quote-note">DP adalah kewajiban kepada pelanggan sampai diperhitungkan melalui alur yang sah. Sisa nilai pesanan bukan saldo piutang.</p><dl class="dp-summary">'+''.join('<div><dt>'+text(label)+'</dt><dd>'+money(amount)+'</dd></div>'for label,amount in totals)+'</dl>'
    rows='';cards=''
    for record in records:
        link=_path(order,record['id']);amount=record.get('jumlah_minor',0);state=_status(record)
        rows+='<tr><td><a href="'+link+'">'+text(record['nomor'])+'</a></td><td class="quote-nowrap">'+text(tanggal_tampil(record.get('tanggal')))+'</td><td>'+text(_account(record))+'</td><td class="quote-nowrap">'+money(amount)+'</td><td>'+text(record.get('referensi')or'—')+'</td><td>'+state+'</td></tr>'
        cards+='<article class="dp-card"><h3><a href="'+link+'">'+text(record['nomor'])+'</a></h3>'+_meta([('Tanggal',tanggal_tampil(record.get('tanggal'))),('Rekening',_account(record)),('Jumlah DP',money(amount)),('Referensi',record.get('referensi')or'—'),('Status',state)])+'</article>'
    if not rows:
        rows='<tr><td colspan="6">Belum ada DP tercatat untuk pesanan ini.</td></tr>';cards='<p>Belum ada DP tercatat untuk pesanan ini.</p>'
    body+='<div class="dp-table">'+table('Riwayat DP Pemesanan',('Nomor','Tanggal','Rekening','Jumlah','Referensi','Status'),rows)+'</div><div class="dp-cards">'+cards+'</div>'
    body+=controls(BASE+'/'+str(order['id']),page,more,count=len(records),label='DP per halaman',page_key='dp_page')
    if blocked_reason:body+='<p class="dp-warning">'+text(blocked_reason)+'</p>'
    elif not enabled:body+='<p class="quote-note">Pencatatan DP belum tersedia saat ini.</p>'
    out=STYLE+'<div class="quote-ui dp-ui"><section class="panel">'+body+'</section></div>'
    if enabled and not blocked_reason and values and values.get('id'):
        out+=editor(order,values['id'],values,opts)
    return out

DPsection=section

def detail(order,record,history):
    snap=record.get('snapshot')or{};raw=snap.get('isian')or{};deleted=_status(record)=='Dihapus';ident=record['id']
    body='<h2>'+text(record['nomor'])+'</h2><p class="dp-status">'+_status(record)+' · versi '+text(record['revisi'])+'</p>'+_source(order,snap)
    if not deleted and not record.get('historical'):
        if record.get('can_edit'):
            body+='<section class="quote-evidence"><h3>Tindakan DP</h3><div class="quote-actions"><a href="'+_path(order,ident)+'/ubah">Ubah DP</a><a class="quote-danger" href="'+_path(order,ident)+'/hapus">Hapus DP</a></div></section>'
        else:body+='<p class="dp-warning">'+text(record.get('blocked_reason')or'DP ini belum dapat diubah atau dihapus pada keadaan sekarang.')+'</p>'
    if deleted:body+=_meta([('Jumlah DP asal yang dibalik',money((snap.get('sebelum')or{}).get('jumlah_minor',0)))])
    body+=_meta([('Tanggal penerimaan',tanggal_tampil(record.get('tanggal')or raw.get('tanggal'))),('DP efektif'if deleted else'Jumlah DP',money(record.get('jumlah_minor',0))),('Rekening',_account(record)),('Referensi',record.get('referensi')or raw.get('referensi')or'—'),('Dicatat oleh',record.get('pengguna_nama')or'Pengguna perusahaan'),('Waktu pencatatan',waktu_tampil(record.get('waktu')))])
    body+='<section class="quote-impact dp-impact">'+impact(snap,editing=int(record['revisi'])>1,posted=True,deleting=deleted)+'</section>'
    links=[]
    for key,label in(('jurnal_id','Jurnal DP'),('pembalik_id','Jurnal pembalik')):
        if record.get(key):links.append('<a href="/jurnal/'+text(record[key])+'">'+label+' · '+text(record.get(key+'_nomor','Jurnal'))+'</a>')
    if links:body+='<div class="quote-actions">'+''.join(links)+'</div>'
    rows=''
    for row in history:
        journals=' · '.join('<a href="/jurnal/'+text(row[key])+'">'+label+' · '+text(row.get(key+'_nomor','Jurnal'))+'</a>'for key,label in(('jurnal_id','Jurnal'),('pembalik_id','Pembalik'))if row.get(key))
        rows+='<tr><td>'+text(row.get('revisi',''))+'</td><td>'+text({'terima':'Diterima','buat':'Diterima','ubah':'Diubah','hapus':'Dihapus'}.get(row.get('aksi'),row.get('aksi','')))+'</td><td>'+money(row.get('jumlah_minor',0))+'</td><td>'+text(row.get('pengguna_nama')or'Pengguna perusahaan')+'</td><td>'+text(waktu_tampil(row.get('waktu')))+'</td><td>'+journals+'</td></tr>'
    if rows:body+='<details class="quote-evidence"><summary>Riwayat perubahan DP</summary><div class="dp-journal">'+table('Audit DP',('Versi','Tindakan','Jumlah','Oleh','Waktu','Jurnal'),rows)+'</div></details>'
    return STYLE+'<div class="quote-ui dp-ui"><section class="panel">'+body+'</section></div>'

def confirm_delete(order,record,csrf,company,key):
    path=_path(order,record['id']);body='<h2>Hapus '+text(record['nomor'])+'?</h2>'+_source(order,record.get('snapshot'))
    body+='<p>Gunakan Hapus untuk DP yang salah dicatat dan transaksinya tidak terjadi. Ini bukan pengembalian uang kepada pelanggan.</p>'
    body+=_meta([('Tanggal DP',tanggal_tampil(record.get('tanggal'))),('Jumlah yang dibalik',money(record.get('jumlah_minor',0))),('Rekening asal',_account(record)),('Referensi',record.get('referensi')or'—')])
    body+='<p class="dp-warning">Kas/bank dan kewajiban uang muka pelanggan dari DP ini akan dibalik. Jurnal semula tetap tercatat dan terhubung ke pembalik. '+NO_LEDGER_EFFECT+'</p>'
    if not record.get('can_edit')or _status(record)=='Dihapus':
        body+='<p>'+text(record.get('blocked_reason')or'DP ini tidak dapat dihapus pada keadaan sekarang.')+'</p><p><a href="'+path+'">Kembali ke DP</a></p>'
    else:
        hidden_fields=''.join(hidden(name,value)for name,value in(('csrf',csrf),('company',company),('permintaan',key),('revisi',record['revisi']),('order_revisi',order['revisi'])))
        body+='<form method="post" action="'+path+'/hapus" data-dp-delete>'+hidden_fields+'<div class="quote-actions"><button type="submit" class="quote-delete">Hapus DP</button><a href="'+path+'" data-dp-cancel>Batal</a><span data-dp-state role="status"></span></div></form>'
    return STYLE+'<div class="quote-ui dp-ui"><section class="panel">'+body+'</section></div>'+SCRIPT
