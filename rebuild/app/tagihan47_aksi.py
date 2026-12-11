"""Native receipt/return forms with explicit attribution and preview-only reads.

No route, database call or accounting policy is selected by this presentation
module. The router supplies authorised action/preview/cancel/status URLs.
"""
from decimal import Decimal, InvalidOperation
import re
from . import penjualan_kontrak47 as domain, isian_tanggal
from .komersial_tampilan import STYLE as COMMERCIAL_STYLE, hidden, field, select, textarea, _meta
from .produk_web import text, table
from .persediaan_forms import json_data
from .tagihan47_detail import _url, _document_url, _minor
from .tampilan_tanggal import tanggal_tampil

CONTROL={'csrf','company','permintaan','revisi','fingerprint','aksi'}
RECEIPT_ROW={'item','jumlah'}
RETURN_ROW={'sumber','jumlah','gudang','kondisi'}


def _parse(data,kind):
    row_fields=RECEIPT_ROW if kind=='receipt' else RETURN_ROW
    group='alokasi' if kind=='receipt' else 'item'
    scalar=(domain.RECEIPT_FIELDS-{'alokasi_item'}) if kind=='receipt' else (domain.RETURN_FIELDS-{'item'})
    pairs=list(data.multi_items());names=[key for key,_ in pairs]
    if (len(pairs)>len(CONTROL|scalar)+domain.MAX_ITEMS*len(row_fields)
        or any(type(key)is not str or type(value)is not str for key,value in pairs)
        or len(set(names))!=len(names)):
        raise domain.Invalid('dokumen','Kolom berulang, terlalu banyak atau tidak sah.')
    values=dict(pairs);rows={}
    for key,value in pairs:
        if key in CONTROL|scalar:continue
        match=re.fullmatch(group+r'\.(0|[1-9][0-9]?)\.([a-z_]+)',key)
        if not match or int(match[1])>=domain.MAX_ITEMS or match[2]not in row_fields:
            raise domain.Invalid('dokumen','Kolom formulir tidak dikenal.')
        rows.setdefault(int(match[1]),{})[match[2]]=value
    optional={'dokumen_pajak_sah'} if kind=='return' else set()
    if not(CONTROL|scalar-optional)<=values.keys():
        raise domain.Invalid('dokumen','Isian formulir tidak lengkap.')
    if not rows or sorted(rows)!=list(range(len(rows)))or any(set(row)!=row_fields for row in rows.values()):
        raise domain.Invalid(group,'Baris tidak lengkap. Isian tidak boleh bergeser.')
    _transport(values)
    raw={key:values.get(key,'')for key in scalar}
    if kind=='return':
        if values.get('dokumen_pajak_sah','0')not in('0','1'):
            raise domain.Invalid('dokumen_pajak_sah','Periksa konfirmasi dokumen retur pajak.')
        raw['dokumen_pajak_sah']=values.get('dokumen_pajak_sah')=='1'
    raw['alokasi_item' if kind=='receipt' else 'item']=[rows[index]for index in range(len(rows))]
    return {**{key:values[key]for key in CONTROL},'raw':raw}


def _transport(values):
    for key in('company','permintaan'):domain.commercial.ident(values[key],key)
    if not re.fullmatch(r'(0|[1-9][0-9]{0,9})',values['revisi'])or int(values['revisi'])>2147483646:
        raise domain.Invalid('revisi','Versi transaksi tidak sah.')
    if not values['csrf']or len(values['csrf'])>512:raise domain.Invalid('csrf','Identitas formulir tidak sah.')
    if values['aksi']not in('hitung','simpan'):raise domain.Invalid('aksi','Tindakan formulir tidak sah.')
    if values['fingerprint']and not re.fullmatch('[0-9a-f]{64}',values['fingerprint']):
        raise domain.Invalid('fingerprint','Pratinjau tidak sah.')

def parse_receipt(data):return _parse(data,'receipt')

def parse_return(data):return _parse(data,'return')

def parse_advance(data):
    pairs=list(data.multi_items());extra={}
    for name in('pesanan','order_revisi','akun_uang_muka'):
        values=[value for key,value in pairs if key==name]
        if len(values)!=1 or type(values[0])is not str:
            raise domain.Invalid(name,'Sumber pesanan, versi dan akun uang muka wajib tepat satu.')
        extra[name]=values[0]
    extra['pesanan']=domain.commercial.ident(extra['pesanan'],'pesanan')
    if not re.fullmatch('[1-9][0-9]{0,9}',extra['order_revisi'])or int(extra['order_revisi'])>2147483646:
        raise domain.Invalid('order_revisi','Versi pesanan harus sah dan lebih dari nol.')
    from starlette.datastructures import FormData
    parsed=_parse(FormData([(key,value)for key,value in pairs if key not in extra]),'receipt')
    parsed['raw']['akun_uang_muka']=extra.pop('akun_uang_muka')
    return {**parsed,**extra}




def parse_allocation(data):
    pairs=list(data.multi_items());extra={}
    for name in('sumber_dana','versi_dana'):
        values=[value for key,value in pairs if key==name]
        if len(values)!=1:raise domain.Invalid(name,'Sumber dan versi DP wajib tepat satu.')
        extra[name]=domain.commercial.ident(values[0],name)
    adapted=[(key,value)for key,value in pairs if key not in extra]
    if any(key in('rekening','jumlah')for key,_ in adapted):
        raise domain.Invalid('dokumen','Perhitungan DP tidak menerima kas baru.')
    # Same paired item transport as receipts; these two adapter-only values never
    # leave the parser or enter a cash posting.
    from starlette.datastructures import FormData
    parsed=_parse(FormData(adapted+[('rekening','alokasi_internal'),('jumlah','1')]),'receipt')
    parsed['raw'].pop('rekening');parsed['raw'].pop('jumlah')
    return {**parsed,**extra}


def parse_refund(data):
    pairs=list(data.multi_items());names=[key for key,_ in pairs]
    fields=CONTROL|domain.REFUND_FIELDS|{'jenis_sumber'}
    if(len(pairs)!=len(fields)or any(type(key)is not str or type(value)is not str for key,value in pairs)
       or len(set(names))!=len(names)or set(names)!=fields):
        raise domain.Invalid('dokumen','Isian pengembalian uang tidak lengkap, berulang atau tidak dikenal.')
    values=dict(pairs);_transport(values)
    if values['jenis_sumber']not in('dp','retur'):
        raise domain.Invalid('jenis_sumber','Pilih kewajiban DP atau kredit retur yang sah.')
    return {**{key:values[key]for key in CONTROL},'jenis_sumber':values['jenis_sumber'],
            'raw':{key:values[key]for key in domain.REFUND_FIELDS}}

def _entries(options,kind):
    value=(options or{}).get(kind)or[]
    return value.get('items',[]) if isinstance(value,dict)else value


def _choices(options,kind,value='',empty='Pilih data'):
    entries=list(_entries(options,kind))
    if value and not any(str(entry['value'])==str(value)for entry in entries):
        entries.insert(0,dict(value=value,label='Pilihan sebelumnya · '+str(value)))
    return [('',empty),*((str(entry['value']),entry['label'])for entry in entries)]


def _items(record):
    items=[]
    for index,item in enumerate((record or{}).get('item')or[]):
        snap=item.get('snapshot')or{};master=item.get('master')or snap.get('master')or snap
        cap=item.get('sisa_minor')
        try:
            amount=Decimal(str(cap));cap=str(int(amount)) if amount.is_finite()and amount==amount.to_integral_value()else None
        except (InvalidOperation,ValueError,TypeError):cap=None
        items.append(dict(value=str(item.get('id','')),label=str(master.get('nama')or item.get('nama')or'Item '+str(index+1)),
                          sisa_minor=cap))
    return items


def _receipt_row(row,index,items,*,scope='tagihan'):
    prefix='alokasi.'+str(index)+'.'
    return ('<fieldset class="action47-row" data-action47-row><legend>Alokasi '+str(index+1)+'</legend><div class="quote-fields">'
        +select(prefix+'item','Item '+scope,[('','Pilih item '+scope),*((entry['value'],entry['label'])for entry in items)],row.get('item',''),'required')
        +field(prefix+'jumlah','Jumlah dialokasikan (Rp)',row.get('jumlah',''),'required inputmode="decimal" maxlength="18" pattern="[0-9]+([.][0-9]{1,2})?"')
        +'</div><button type="button" class="secondary" data-action47-remove>Hapus alokasi</button></fieldset>')


def _return_row(row,index,options):
    prefix='item.'+str(index)+'.'
    return ('<fieldset class="action47-row" data-action47-row><legend>Barang kembali '+str(index+1)+'</legend><div class="quote-fields">'
        +select(prefix+'sumber','Barang dari penyerahan',_choices(options,'sumber',row.get('sumber',''),'Pilih sumber penyerahan'),row.get('sumber',''),'required')
        +field(prefix+'jumlah','Jumlah kembali (satuan sumber)',row.get('jumlah',''),'required inputmode="decimal" maxlength="24" pattern="[0-9]+([.][0-9]{1,6})?"')
        +select(prefix+'gudang','Gudang penerima',_choices(options,'gudang',row.get('gudang',''),'Pilih gudang tujuan'),row.get('gudang',''),'required')
        +select(prefix+'kondisi','Kondisi barang',[('','Pilih kondisi'),('layak_jual','Layak dijual kembali')],row.get('kondisi',''),'required')
        +'</div><p class="quote-note">Biaya berasal dari HPP barang yang dahulu diserahkan. Barang rusak memerlukan penilaian dan karantina tersendiri; tidak dimasukkan sebagai stok layak jual.</p>'
        +'<button type="button" class="secondary" data-action47-remove>Hapus baris</button></fieldset>')


def _journals(snapshot):
    sections=''
    for key,lines in(snapshot.get('expected_jurnal')or{}).items():
        if not isinstance(lines,list)or not lines:continue
        rows=''.join('<tr><td>'+text(line.get('akun',''))+' · '+text(line.get('nama',''))+'</td><td>'+_minor(line.get('debit'))+'</td><td>'+_minor(line.get('kredit'))+'</td></tr>'for line in lines)
        sections+='<div class="action47-journal">'+table({'balik':'Jurnal pembalik','catat':'Jurnal pencatatan','ganti':'Jurnal pengganti'}.get(key,key),('Akun','Debit','Kredit'),rows)+'</div>'
    return '<details><summary>Rincian jurnal</summary>'+sections+'</details>'if sections else''


def receipt_impact(snapshot=None):
    if not snapshot:return '<h3>Dampak sebelum simpan</h3><p class="quote-note">Pilih rekening dan isi penerimaan serta alokasinya untuk melihat dampak kas dan piutang.</p>'
    before=snapshot.get('sebelum')or{};after=snapshot.get('sesudah')or{};account=snapshot.get('rekening')or{}
    label=account.get('nama')or account.get('kode')or'Belum tersedia'if isinstance(account,dict)else str(account)
    pairs=[('Rekening penerimaan',label),('Penerimaan pada versi ini',_minor(snapshot.get('total_minor'))),
           ('Sisa piutang sebelum',_minor(before.get('sisa_minor'))),('Sisa piutang setelah',_minor(after.get('sisa_minor'))),
           ('Kredit pelanggan sebelum',_minor(before.get('kredit_minor'))),('Kredit pelanggan setelah',_minor(after.get('kredit_minor')))]
    return '<h3>Dampak setelah disimpan</h3>'+_meta(pairs)+'<p class="quote-note">Penerimaan tetap terikat pada item yang dialokasikan. Kredit pelanggan tidak dipindahkan diam-diam untuk membayar item lain.</p>'+_journals(snapshot)



def advance_impact(snapshot=None,record=None):
    if not snapshot:return '<h3>Dampak sebelum simpan</h3><p class="quote-note">Isi kas yang diterima dan pembagian ke item pesanan untuk melihat uang muka neto, PPN dan jurnal. Stok dan piutang belum berubah.</p>'
    body='<h3>Dampak setelah disimpan</h3>'+_meta([('Uang diterima (bruto)',_minor(snapshot.get('total_minor'))),
        ('Uang muka neto',_minor(snapshot.get('neto_minor'))),('PPN atas uang muka',_minor(snapshot.get('ppn_minor'))),
        ('Rekening penerimaan',snapshot.get('akun_kas')or'Belum tersedia'),('Akun uang muka pelanggan',snapshot.get('akun_uang_muka')or'Belum tersedia')])
    labels={entry['value']:entry['label']for entry in _items(record)}
    rows=''
    for item in snapshot.get('atribusi')or[]:
        rows+='<tr><td>'+text(labels.get(str(item.get('item')),item.get('label')or'Item pesanan'))+'</td><td>'+_minor(item.get('neto_minor'))+'</td><td>'+_minor(item.get('ppn_minor'))+'</td><td>'+_minor(item.get('total_minor'))+'</td></tr>'
    if rows:body+='<div class="action47-journal">'+table('Pembagian DP ke item pesanan',('Item pesanan','Uang muka neto','PPN','Bruto'),rows)+'</div>'
    return body+'<p class="quote-note">Uang muka adalah kewajiban perusahaan kepada pelanggan. Ini belum mengurangi stok atau membentuk pendapatan/piutang; perhitungan ke tagihan dicatat terpisah.</p>'+_journals(snapshot)

def return_impact(snapshot=None):
    if not snapshot:return '<h3>Dampak sebelum simpan</h3><p class="quote-note">Pilih barang sumber, jumlah dan gudang penerima untuk melihat stok, HPP, pengurangan piutang dan kredit pelanggan.</p>'
    pairs=[('Nilai barang yang diretur',_minor(snapshot.get('total_minor'))),('PPN retur',_minor(snapshot.get('ppn_minor'))),
           ('Biaya persediaan kembali',_minor(snapshot.get('total_hpp_minor'))),('Pengurangan piutang',_minor(snapshot.get('kurang_piutang_minor'))),
           ('Kredit pelanggan terbentuk',_minor(snapshot.get('kredit_pelanggan_minor')))]
    return '<h3>Dampak setelah disimpan</h3>'+_meta(pairs)+'<p class="quote-note">Barang kembali dan kredit pelanggan dicatat sesuai item sumber. Pengembalian uang adalah transaksi terpisah; retur ini tidak mengubah kas/bank.</p>'+_journals(snapshot)


STYLE=COMMERCIAL_STYLE+'''<style>
.action47-ui{min-width:0}.action47-ui .quote-fields>label:has(>select){overflow:hidden;padding:6px;margin:-6px}.action47-ui .action47-source{border-left:3px solid var(--line);padding:4px 14px;margin:0 0 18px;overflow-wrap:anywhere}.action47-source p{margin:6px 0}.action47-ui .action47-row{border:1px solid var(--line);border-radius:10px;padding:14px;margin:14px 0}.action47-row legend{font-weight:700;padding:0 6px}.action47-ui .action47-counter{padding:12px 14px;background:var(--soft);border:1px solid var(--line);border-radius:9px;margin:12px 0;overflow-wrap:anywhere}.action47-ui .action47-journal{max-width:100%;overflow-x:auto}.action47-journal table{min-width:440px}.action47-journal td:nth-child(n+2){text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}.action47-ui .action47-tax{padding:0 14px;border:1px solid var(--line);border-radius:10px;margin:18px 0}.action47-tax[open]{padding-bottom:14px}.action47-ui summary{min-height:44px;align-content:center;cursor:pointer;color:var(--link);font-weight:650}.action47-ui button{min-height:44px}.action47-ui .quote-actions [data-action47-save]{display:inline-flex;align-items:center;justify-content:center}.action47-ui .action47-hint{font-size:14px;color:var(--muted);max-width:82ch}
@media(max-width:760px){.action47-ui .quote-actions [data-action47-save]{width:100%}.action47-ui .action47-source{padding-inline:10px}}
</style>'''



def _action_url(value,*,advance=False):
    url=_url(value,document_action=not advance)
    if not advance or not url:return url
    from urllib.parse import unquote,urlsplit
    path=urlsplit(unquote(unquote(unquote(url)))).path
    return url if any(path==prefix or path.startswith(prefix+'/')for prefix in(domain.BASE,'/penjualan/pemesanan'))else''

def _editor(kind,ident,values,record=None,options=None,*,snapshot=None,error='',loading=False,writable=False,uncertain=False):
    record=record or{};options=options or{};raw=values.get('raw')or{};items=_items(record)
    advance=kind=='advance';order=record.get('order')or{}
    editing=str(values.get('revisi','0'))!='0';title=('Ubah Penerimaan'if editing else'Terima Pembayaran')if kind in('receipt','advance')else('Ubah Retur Barang'if editing else'Retur Barang')
    if advance:title='Ubah Uang Muka'if editing else'Terima Uang Muka'
    cancel=(_url(values.get('cancel_url'))or _url(order.get('url'))or'/penjualan/pemesanan')if advance else(_url(values.get('cancel_url'))or _document_url(record.get('id'))or domain.BASE)
    action=_action_url(values.get('action_url'),advance=advance)
    preview=_action_url(values.get('preview_url'),advance=advance)
    ready=writable and bool(action and preview)and not uncertain
    if loading:
        labels=('Tanggal','Rekening penerimaan','Jumlah diterima','Alokasi per item')if kind in('receipt','advance')else('Tanggal retur','Barang dari penyerahan','Jumlah kembali','Gudang penerima')
        return STYLE+'<div class="quote-ui action47-ui"><section class="panel" data-action47-skeleton aria-busy="true"><h2>'+title+'</h2><fieldset disabled><div class="quote-fields">'+''.join('<label>'+label+'<input aria-label="'+label+'" placeholder="Memuat…"></label>'for label in labels)+'</div><button type="button" disabled>Simpan</button></fieldset><p><a href="'+text(cancel)+'">Batal</a></p></section></div>'
    controls=''.join(hidden(key,values.get(key,''))for key in('csrf','company','permintaan','revisi','fingerprint'))+hidden('aksi','simpan')
    if advance:controls+=hidden('pesanan',values.get('pesanan',order.get('id','')))+hidden('order_revisi',values.get('order_revisi',order.get('revisi','')))
    source='<div class="action47-source"><p><strong>Faktur '+text(record.get('nomor')or'Belum tersedia')+'</strong></p><p>'+text(record.get('pelanggan_label')or'Pelanggan belum tersedia')+'</p>'+_meta([('Sisa piutang',_minor(record.get('sisa_minor'))),('Kredit pelanggan',_minor(record.get('kredit_minor')))])+'</div>'
    if advance:source='<div class="action47-source"><p><strong>Pemesanan '+text(order.get('nomor')or record.get('nomor')or'Belum tersedia')+'</strong></p><p>'+text(order.get('pelanggan_label')or record.get('pelanggan_label')or'Pelanggan belum tersedia')+'</p><p class="quote-note">Pembagian DP menunjuk item pesanan asal, bukan item faktur. Kapasitas masing-masing item dihitung kembali oleh server.</p></div>'
    date_label='Tanggal penerimaan'if kind in('receipt','advance')else'Tanggal retur'
    fields=(hidden('tanggal',raw.get('tanggal',''))+'<div><span>'+date_label+'</span><p><strong>'+text(tanggal_tampil(raw.get('tanggal')))+'</strong></p></div>')if editing else isian_tanggal.field('tanggal',date_label,raw.get('tanggal',''),prefix='action47',help_id='action47-date-help')
    if kind in('receipt','advance'):
        fields+=select('rekening','Rekening penerimaan',_choices(options,'rekening',raw.get('rekening',''),'Pilih rekening penerimaan'),raw.get('rekening',''),'required')
        if advance:fields+=select('akun_uang_muka','Akun uang muka pelanggan',_choices(options,'uang_muka',raw.get('akun_uang_muka',''),'Pilih akun kewajiban uang muka'),raw.get('akun_uang_muka',''),'required')
        fields+=field('jumlah','Jumlah uang diterima (Rp)',raw.get('jumlah',''),'required inputmode="decimal" maxlength="18" pattern="[0-9]+([.][0-9]{1,2})?"')
        fields+=field('referensi','Referensi (opsional)',raw.get('referensi',''),'maxlength="160"')
        allocation=raw.get('alokasi_item')or[dict(item=items[0]['value']if len(items)==1 else'',jumlah='')]
        rows=''.join(_receipt_row(row,index,items,scope='pesanan'if advance else'tagihan')for index,row in enumerate(allocation));template=_receipt_row({},0,items,scope='pesanan'if advance else'tagihan')
        other='<h3>Alokasi penerimaan per item</h3><p class="action47-hint">Usulan ditampilkan sebelum simpan dan dapat disesuaikan. Ubah rekening tidak membagi ulang alokasi lama.</p><div data-action47-rows>'+rows+'</div><button type="button" class="secondary" data-action47-add>Tambah alokasi</button>'
        if advance:other=other.replace('Alokasi penerimaan per item','Pembagian DP per item pesanan').replace('Ubah rekening tidak membagi ulang alokasi lama.','Pembayaran lama tidak dibagi ulang saat koreksi rekening.')
        if not editing and len(items)>1:other+='<button type="button" class="secondary" data-action47-fill>Isi sisa berurutan</button><p class="action47-hint">Tombol ini mengisi jumlah diterima ke sisa piutang tiap item sesuai urutan. Tinjau hasilnya sebelum Simpan.</p>'
        other+='<p class="action47-counter" data-action47-counter role="status">Periksa jumlah dialokasikan dan sisa alokasi.</p>'
        if advance:other=other.replace('sisa piutang tiap item','kapasitas DP tiap item pesanan')
    else:
        fields+=select('akun_kredit','Akun kredit pelanggan',_choices(options,'kredit',raw.get('akun_kredit',''),'Pilih jika terbentuk kredit pelanggan'),raw.get('akun_kredit',''))
        fields+='<div class="quote-wide">'+textarea('alasan','Alasan retur',raw.get('alasan',''),1000)+'</div>'
        return_rows=raw.get('item')or[dict(sumber='',jumlah='',gudang='',kondisi='')]
        rows=''.join(_return_row(row,index,options)for index,row in enumerate(return_rows));template=_return_row({},0,options)
        other='<h3>Barang yang kembali</h3><div data-action47-rows>'+rows+'</div><button type="button" class="secondary" data-action47-add>Tambah barang kembali</button>'
        tax_required=options.get('requires_tax_document')is True or bool(raw.get('dokumen_pajak_sah')or raw.get('referensi_pajak'))
        other+='<details class="action47-tax"'+(' open'if tax_required else'')+'><summary>Dokumen retur pajak</summary><p class="action47-hint">Untuk sumber dengan instruksi PPN, konfirmasikan dokumen retur pajak eksternal yang sah pada tanggal retur ini. Pernyataan ini bukan verifikasi atau pengiriman ke DJP.</p>'+field('referensi_pajak','Referensi dokumen retur pajak',raw.get('referensi_pajak',''),'maxlength="160"')+hidden('tanggal_pajak',raw.get('tanggal_pajak',''))+'<label class="quote-check"><input type="checkbox" name="dokumen_pajak_sah" value="1"'+(' checked'if raw.get('dokumen_pajak_sah')else'')+'><span>Dokumen retur pajak sah untuk tanggal retur ini.</span></label><p class="action47-hint" data-action47-tax-date>Tanggal mengikuti tanggal retur yang dikonfirmasi.</p></details>'
    note='<p id="action47-date-help" class="quote-note">Format DD-MM-YYYY. Koreksi mengikuti tanggal asal yang masih terbuka; tanggal dan hak akses diperiksa kembali saat Simpan.</p>'
    error_data=error if isinstance(error,dict)else dict(message=error)
    alert=('<div class="quote-alert" role="alert" tabindex="-1" id="action47-error" data-action47-error-field="'+text(error_data.get('field',''))+'" data-action47-error-clearable="'+('1'if error_data.get('preview_clearable')is True else'0')+'">'+text(error_data['message'])+'</div>')if error_data.get('message')else''
    if not ready and not uncertain:alert+='<p class="quote-alert">'+text(values.get('blocked_reason')or'Penyimpanan untuk tindakan ini belum tersedia. Data tidak berubah.')+'</p>'
    recovery=''
    if uncertain:
        status=_action_url(values.get('status_url'),advance=advance)
        recovery='<div class="quote-submitted" role="status"><h3>Periksa hasil penyimpanan</h3><p>Hasil belum pasti. Isian dan identitas permintaan tetap. Periksa hasil sebelum mencoba lagi.</p>'+('<a href="'+text(status)+'" target="_blank" rel="noopener">Periksa hasil (tab baru)</a>'if status else'')+'</div>'
    impact=advance_impact(snapshot,record)if advance else receipt_impact(snapshot)if kind=='receipt'else return_impact(snapshot)
    valid_fp=bool(re.fullmatch('[0-9a-f]{64}',str(values.get('fingerprint',''))))and snapshot is not None
    label='Simpan Uang Muka'if advance else'Simpan Penerimaan'if kind=='receipt'else'Simpan Retur'
    body='<section class="panel"><h2>'+title+'</h2>'+source+alert+'<form method="post" action="'+text(action or'#')+'" data-action47-editor data-kind="'+kind+'" data-company="'+text(values.get('company',''))+'" data-new="'+('0'if editing else'1')+'" data-ready="'+('1'if ready else'0')+'" data-uncertain="'+('1'if uncertain else'0')+'" data-preview-url="'+text(preview)+'" data-item-caps="'+text(json_data(items))+'">'+controls+recovery+'<fieldset'+(' disabled'if not ready else'')+'><div class="quote-fields">'+fields+'</div>'+note+other+'<section class="quote-impact" data-action47-impact aria-live="polite">'+impact+'</section><div class="quote-actions"><button type="submit" data-action47-save'+(' disabled'if not ready or not valid_fp else'')+'>'+label+'</button><a href="'+text(cancel)+'" data-action47-cancel>Batal</a><span role="status" data-action47-state></span></div></fieldset><template data-action47-template>'+template+'</template></form></section>'
    return STYLE+isian_tanggal.STYLE+'<div class="quote-ui action47-ui">'+body+'</div>'+isian_tanggal.SCRIPT+SCRIPT


def receipt_editor(ident,values,record=None,options=None,*,snapshot=None,error='',loading=False,writable=False,uncertain=False):
    return _editor('receipt',ident,values,record,options,snapshot=snapshot,error=error,loading=loading,writable=writable,uncertain=uncertain)



def advance_editor(ident,values,record=None,options=None,*,snapshot=None,error='',loading=False,writable=False,uncertain=False):
    return _editor('advance',ident,values,record,options,snapshot=snapshot,error=error,loading=loading,writable=writable,uncertain=uncertain)

def return_editor(ident,values,record=None,options=None,*,snapshot=None,error='',loading=False,writable=False,uncertain=False):
    return _editor('return',ident,values,record,options,snapshot=snapshot,error=error,loading=loading,writable=writable,uncertain=uncertain)



def allocation_impact(snapshot=None):
    if not snapshot:return '<h3>Dampak sebelum simpan</h3><p class="quote-note">Pilih DP dan item tujuan untuk melihat perhitungan uang muka. Kas/bank tidak berubah.</p>'
    fund=snapshot.get('sumber')or{};after=snapshot.get('sesudah')or{}
    return '<h3>Dampak setelah disimpan</h3>'+_meta([('DP tersedia sebelum',_minor(fund.get('tersedia_minor'))),
        ('DP diperhitungkan',_minor(snapshot.get('total_minor'))),('DP tersedia setelah',_minor(after.get('tersedia_minor'))),
        ('Sisa piutang setelah',_minor(after.get('sisa_minor')))])+'<p class="quote-note">Ini memakai uang muka yang telah diterima sebelumnya, bukan penerimaan uang baru. Item tujuan tetap tercatat pada alokasi masing-masing.</p>'+_journals(snapshot)


def refund_impact(snapshot=None):
    if not snapshot:return '<h3>Dampak sebelum simpan</h3><p class="quote-note">Pilih rekening dan nominal untuk melihat kas keluar dan kewajiban sumber yang berkurang.</p>'
    before=snapshot.get('sebelum')or{};after=snapshot.get('sesudah')or{}
    return '<h3>Dampak setelah disimpan</h3>'+_meta([('Uang dikembalikan',_minor(snapshot.get('total_minor'))),
        ('Kewajiban tersedia sebelum',_minor(before.get('tersedia_minor'))),('Kewajiban tersedia setelah',_minor(after.get('tersedia_minor')))])+'<p class="quote-note">Pengembalian uang mengurangi kewajiban sumber. Tidak menerima stok atau membalik pendapatan/PPN untuk kedua kali.</p>'+_journals(snapshot)


def _settlement_editor(kind,ident,values,record=None,options=None,*,snapshot=None,error='',loading=False,writable=False,uncertain=False):
    record=record or{};options=options or{};raw=values.get('raw')or{};items=_items(record)
    editing=str(values.get('revisi','0'))!='0';allocation=kind=='allocation'
    title=('Ubah Perhitungan DP'if editing else'Perhitungkan DP')if allocation else('Ubah Pengembalian Uang'if editing else'Kembalikan Uang')
    cancel=_url(values.get('cancel_url'))or _document_url(record.get('id'))or domain.BASE
    action=_url(values.get('action_url'),document_action=True);preview=_url(values.get('preview_url'),document_action=True)
    ready=writable and bool(action and preview)and not uncertain
    if loading:
        return STYLE+'<div class="quote-ui action47-ui"><section class="panel" data-action47-skeleton aria-busy="true"><h2>'+title+'</h2><fieldset disabled><label>Tanggal<input placeholder="Memuat…"></label><label>Sumber kewajiban<input placeholder="Memuat…"></label><button type="button" disabled>Simpan</button></fieldset><p><a href="'+text(cancel)+'">Batal</a></p></section></div>'
    transport=''.join(hidden(key,values.get(key,''))for key in('csrf','company','permintaan','revisi','fingerprint'))+hidden('aksi','simpan')
    fields=(hidden('tanggal',raw.get('tanggal',''))+'<div><span>Tanggal transaksi</span><p><strong>'+text(tanggal_tampil(raw.get('tanggal')))+'</strong></p></div>')if editing else isian_tanggal.field('tanggal','Tanggal transaksi',raw.get('tanggal',''),prefix='action47',help_id='action47-date-help')
    fields+=field('referensi','Referensi (opsional)',raw.get('referensi',''),'maxlength="160"')
    source_label=record.get('source_label')or values.get('source_label')or'Sumber belum tersedia'
    if allocation:
        transport+=hidden('versi_dana',values.get('versi_dana',''))
        if editing:
            fields+=hidden('sumber_dana',values.get('sumber_dana',''))+'<div><span>DP sumber</span><p><strong>'+text(source_label)+'</strong></p></div>'
        else:
            entries=list(_entries(options,'dp'));current=values.get('sumber_dana','')
            if current and not any(str(entry['value'])==str(current)for entry in entries):entries.insert(0,dict(value=current,label=source_label))
            fields+='<label>DP sumber<select name="sumber_dana" data-action47-fund required><option value="">Pilih DP sumber</option>'+''.join('<option value="'+text(entry['value'])+'"'+(' selected'if str(entry['value'])==str(current)else'')+' data-choice="'+text(json_data(entry.get('data')or{}))+'">'+text(entry['label'])+'</option>'for entry in entries)+'</select></label>'
        allocations=raw.get('alokasi_item')or[dict(item='',jumlah='')]
        rows=''.join(_receipt_row(row,index,items)for index,row in enumerate(allocations));template=_receipt_row({},0,items)
        other='<h3>Item yang dilunasi dengan DP</h3><p class="action47-hint">DP hanya untuk tagihan dari pesanan dan pelanggan yang sama. Tidak menerima kas baru dan tidak membagi ulang pembayaran lama.</p><div data-action47-rows>'+rows+'</div><button type="button" class="secondary" data-action47-add>Tambah alokasi</button><p class="action47-counter" data-action47-counter role="status">Tinjau jumlah DP per item.</p>'
        label='Simpan Perhitungan DP';impact=allocation_impact(snapshot)
    else:
        transport+=hidden('jenis_sumber',values.get('jenis_sumber',''))+hidden('sumber',raw.get('sumber',''))+hidden('versi',raw.get('versi',''))
        fields+='<div><span>Kewajiban sumber</span><p><strong>'+text(source_label)+'</strong></p><p class="quote-note">'+('Sisa uang muka pelanggan.'if values.get('jenis_sumber')=='dp'else'Kredit dari retur barang.'if values.get('jenis_sumber')=='retur'else'Jenis sumber belum tersedia.')+'</p></div>'
        fields+=select('rekening','Rekening pengembalian',_choices(options,'rekening',raw.get('rekening',''),'Pilih rekening kas/bank'),raw.get('rekening',''),'required')
        fields+=field('jumlah','Jumlah uang dikembalikan (Rp)',raw.get('jumlah',''),'required inputmode="decimal" maxlength="18" pattern="[0-9]+([.][0-9]{1,2})?"')
        other='<div data-action47-rows></div><p class="action47-hint">Pengembalian dibatasi kewajiban sumber yang masih tersedia. Penerimaan uang dan retur sebelumnya tetap tercatat.</p>';template='';label='Simpan Pengembalian Uang';impact=refund_impact(snapshot)
    error_data=error if isinstance(error,dict)else dict(message=error)
    alert=('<div class="quote-alert" id="action47-error" role="alert" tabindex="-1" data-action47-error-clearable="'+('1'if error_data.get('preview_clearable')is True else'0')+'">'+text(error_data['message'])+'</div>')if error_data.get('message')else''
    if not ready and not uncertain:alert+='<p class="quote-alert">'+text(values.get('blocked_reason')or'Penyimpanan untuk tindakan ini belum tersedia. Data tidak berubah.')+'</p>'
    recovery=''
    if uncertain:
        status=_url(values.get('status_url'),document_action=True)
        recovery='<div class="quote-submitted" role="status"><h3>Periksa hasil penyimpanan</h3><p>Isian dan identitas permintaan tetap. Periksa hasil sebelum mencoba lagi.</p>'+('<a href="'+text(status)+'" target="_blank" rel="noopener">Periksa hasil (tab baru)</a>'if status else'')+'</div>'
    valid_fp=bool(re.fullmatch('[0-9a-f]{64}',str(values.get('fingerprint',''))))and snapshot is not None
    body='<section class="panel"><h2>'+title+'</h2><p>'+text(record.get('nomor')or source_label)+'</p>'+alert+'<form method="post" action="'+text(action or'#')+'" data-action47-editor data-kind="'+kind+'" data-company="'+text(values.get('company',''))+'" data-new="'+('0'if editing else'1')+'" data-ready="'+('1'if ready else'0')+'" data-uncertain="'+('1'if uncertain else'0')+'" data-preview-url="'+text(preview)+'" data-item-caps="'+text(json_data(items))+'">'+transport+recovery+'<fieldset'+(' disabled'if not ready else'')+'><div class="quote-fields">'+fields+'</div><p id="action47-date-help" class="quote-note">Tanggal DD-MM-YYYY. Koreksi mengikuti tanggal asal yang masih terbuka.</p>'+other+'<section class="quote-impact" data-action47-impact aria-live="polite">'+impact+'</section><div class="quote-actions"><button type="submit" data-action47-save'+(' disabled'if not ready or not valid_fp else'')+'>'+label+'</button><a href="'+text(cancel)+'" data-action47-cancel>Batal</a><span data-action47-state role="status"></span></div></fieldset><template data-action47-template>'+template+'</template></form></section>'
    return STYLE+isian_tanggal.STYLE+'<div class="quote-ui action47-ui">'+body+'</div>'+isian_tanggal.SCRIPT+SCRIPT


def allocation_editor(ident,values,record=None,options=None,*,snapshot=None,error='',loading=False,writable=False,uncertain=False):
    return _settlement_editor('allocation',ident,values,record,options,snapshot=snapshot,error=error,loading=loading,writable=writable,uncertain=uncertain)


def refund_editor(ident,values,record=None,options=None,*,snapshot=None,error='',loading=False,writable=False,uncertain=False):
    return _settlement_editor('refund',ident,values,record,options,snapshot=snapshot,error=error,loading=loading,writable=writable,uncertain=uncertain)

SCRIPT=r'''<script>(()=>{
'use strict';
const node=(tag,copy,attrs={})=>{const item=document.createElement(tag);if(copy!==undefined)item.textContent=copy;for(const[key,value]of Object.entries(attrs))item.setAttribute(key,value);return item;};
const money=value=>{if(value===null||value===undefined)return'Belum tersedia';try{const number=BigInt(String(value)),a=number<0n?-number:number;return(number<0n?'-':'')+'Rp '+(a/100n).toString().replace(/\B(?=(\d{3})+(?!\d))/g,'.')+','+(a%100n).toString().padStart(2,'0');}catch{return'Belum tersedia';}};
const minor=value=>{if(!/^[0-9]{1,16}(?:[.][0-9]{1,2})?$/.test(value))return null;const parts=value.split('.');return BigInt(parts[0])*100n+BigInt((parts[1]||'').padEnd(2,'0'));};
const rupiah=value=>(value/100n).toString()+'.'+(value%100n).toString().padStart(2,'0');
const meta=pairs=>{const list=node('dl',undefined,{class:'quote-meta'});for(const[label,value]of pairs){const item=node('div');item.append(node('dt',label),node('dd',value));list.append(item);}return list;};
const main=document.querySelector('main[data-company]');
for(const form of document.querySelectorAll('form[data-action47-editor]')){
 if(form.dataset.bound)continue;form.dataset.bound='1';const banner=form.parentElement.querySelector('#action47-error');banner?.focus();if(form.dataset.ready!=='1'||form.dataset.uncertain==='1')continue;
 const company=form.elements.namedItem('company').value,kind=form.dataset.kind,rows=form.querySelector('[data-action47-rows]'),state=form.querySelector('[data-action47-state]'),impact=form.querySelector('[data-action47-impact]'),save=form.querySelector('[data-action47-save]'),cancel=form.querySelector('[data-action47-cancel]'),fp=form.elements.namedItem('fingerprint'),saveLabel=save.textContent;
 let caps=[];try{caps=JSON.parse(form.dataset.itemCaps||'[]');}catch{}
 let generation=0,timer,controller,sent=false;const context=()=>form.isConnected&&form.elements.namedItem('company').value===company&&(!main||main.dataset.company===company);
 const field=(row,key)=>row.querySelector('[name$=".'+key+'"]');
 const syncTax=()=>{if(kind!=='return')return;const checked=form.elements.namedItem('dokumen_pajak_sah').checked;form.elements.namedItem('tanggal_pajak').value=checked?form.elements.namedItem('tanggal').value:'';form.querySelector('[data-action47-tax-date]').textContent=checked?'Tanggal dokumen retur pajak: '+form.elements.namedItem('tanggal').value:'Tanggal dokumen retur pajak belum dikonfirmasi.';};
 const signature=()=>JSON.stringify([...new FormData(form)].filter(([key])=>!['csrf','company','permintaan','revisi','fingerprint','aksi'].includes(key)));
 function counter(){if(!['receipt','advance','allocation'].includes(kind))return;const total=kind==='allocation'?null:minor(form.elements.namedItem('jumlah').value);let allocated=0n;for(const row of rows.querySelectorAll('[data-action47-row]')){const amount=minor(field(row,'jumlah').value);if(amount===null){form.querySelector('[data-action47-counter]').textContent='Periksa jumlah alokasi per item.';return;}allocated+=amount;}const note=form.querySelector('[data-action47-counter]');note.textContent='Jumlah dialokasikan: '+money(allocated)+'. '+(kind==='allocation'?'Tinjau sebelum Simpan.':total===null?'Periksa jumlah diterima.':total>=allocated?'Belum dialokasikan: '+money(total-allocated)+'.':'Alokasi melebihi penerimaan: '+money(allocated-total)+'.');}
 function refresh(){save.disabled=sent||!context()||!form.checkValidity()||!/^([0-9a-f]{64})$/.test(fp.value);}
 if(['receipt','advance'].includes(kind)&&form.dataset.new==='1'&&caps.length===1&&rows.children.length===1){const row=rows.firstElementChild;if(!field(row,'jumlah').value&&form.elements.namedItem('jumlah').value){field(row,'item').value=caps[0].value;field(row,'jumlah').value=form.elements.namedItem('jumlah').value;}}
 syncTax();let inputSignature=signature();
 function invalidate(force=false){if(sent)return;syncTax();counter();const next=signature();if(!force&&next===inputSignature&&context())return;inputSignature=next;generation++;clearTimeout(timer);controller?.abort();fp.value='';state.textContent='';impact.replaceChildren(node('h3','Dampak sebelum simpan'),node('p','Dampak diperbarui setelah isian lengkap.',{class:'quote-note'}));refresh();timer=setTimeout(preview,450);}
 function render(snapshot){const parts=[node('h3','Dampak setelah disimpan')];if(kind==='receipt'){const before=snapshot.sebelum||{},after=snapshot.sesudah||{},account=snapshot.rekening||{};parts.push(meta([['Rekening penerimaan',account.nama||account.kode||'Belum tersedia'],['Penerimaan pada versi ini',money(snapshot.total_minor)],['Sisa piutang sebelum',money(before.sisa_minor)],['Sisa piutang setelah',money(after.sisa_minor)],['Kredit pelanggan sebelum',money(before.kredit_minor)],['Kredit pelanggan setelah',money(after.kredit_minor)]]),node('p','Penerimaan tetap terikat item alokasi. Kredit pelanggan tidak dipindahkan diam-diam untuk membayar item lain.',{class:'quote-note'}));}else if(kind==='advance'){parts.push(meta([['Uang diterima (bruto)',money(snapshot.total_minor)],['Uang muka neto',money(snapshot.neto_minor)],['PPN atas uang muka',money(snapshot.ppn_minor)],['Rekening penerimaan',snapshot.akun_kas||'Belum tersedia'],['Akun uang muka pelanggan',snapshot.akun_uang_muka||'Belum tersedia']]),node('p','Uang muka adalah kewajiban perusahaan; stok, pendapatan dan piutang belum berubah. Perhitungan ke tagihan dicatat terpisah.',{class:'quote-note'}));}else if(kind==='allocation'){const fund=snapshot.sumber||{},after=snapshot.sesudah||{};parts.push(meta([['DP tersedia sebelum',money(fund.tersedia_minor)],['DP diperhitungkan',money(snapshot.total_minor)],['DP tersedia setelah',money(after.tersedia_minor)],['Sisa piutang setelah',money(after.sisa_minor)]]),node('p','Perhitungan DP tidak menerima uang baru.',{class:'quote-note'}));}else if(kind==='refund'){const before=snapshot.sebelum||{},after=snapshot.sesudah||{};parts.push(meta([['Uang dikembalikan',money(snapshot.total_minor)],['Kewajiban tersedia sebelum',money(before.tersedia_minor)],['Kewajiban tersedia setelah',money(after.tersedia_minor)]]),node('p','Pengembalian uang terpisah dari retur dan tidak menerima stok kembali untuk kedua kali.',{class:'quote-note'}));}else parts.push(meta([['Nilai barang yang diretur',money(snapshot.total_minor)],['PPN retur',money(snapshot.ppn_minor)],['Biaya persediaan kembali',money(snapshot.total_hpp_minor)],['Pengurangan piutang',money(snapshot.kurang_piutang_minor)],['Kredit pelanggan terbentuk',money(snapshot.kredit_pelanggan_minor)]]),node('p','Pengembalian uang terpisah; retur ini tidak mengubah kas/bank.',{class:'quote-note'}));
  if(kind==='advance'&&Array.isArray(snapshot.atribusi)&&snapshot.atribusi.length){const section=node('section');section.append(node('h4','Pembagian DP ke item pesanan'));for(const item of snapshot.atribusi){section.append(node('h5',caps.find(entry=>entry.value===String(item.item))?.label||item.label||'Item pesanan'),meta([['Uang muka neto',money(item.neto_minor)],['PPN',money(item.ppn_minor)],['Bruto',money(item.total_minor)]]));}parts.push(section);}
  const details=node('details');details.append(node('summary','Rincian jurnal'));let count=0;for(const[key,lines]of Object.entries(snapshot.expected_jurnal||{})){if(!Array.isArray(lines)||!lines.length)continue;const wrap=node('div',undefined,{class:'action47-journal'}),table=node('table'),head=node('thead'),header=node('tr'),body=node('tbody');for(const label of['Akun','Debit','Kredit'])header.append(node('th',label,{scope:'col'}));head.append(header);for(const line of lines){const row=node('tr');row.append(node('td',String(line.akun||'')+' · '+String(line.nama||'')),node('td',money(line.debit)),node('td',money(line.kredit)));body.append(row);}table.append(node('caption',({balik:'Jurnal pembalik',catat:'Jurnal pencatatan',ganti:'Jurnal pengganti'})[key]||key),head,body);wrap.append(table);details.append(wrap);count++;}if(count)parts.push(details);impact.replaceChildren(...parts);
 }
 async function preview(){if(sent||!context()||!form.checkValidity()){refresh();return;}const current=++generation;controller?.abort();controller=new AbortController();state.textContent='Menghitung dampak…';try{const response=await fetch(form.dataset.previewUrl,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams(new FormData(form)),signal:controller.signal});const result=await response.json();if(current!==generation||sent||!context())return;if(!response.ok||!result.snapshot||typeof result.snapshot!=='object'||Array.isArray(result.snapshot)||!/^([0-9a-f]{64})$/.test(result.fingerprint||''))throw Error(result.error||'Periksa isian. Dampak belum dapat dihitung.');render(result.snapshot);fp.value=result.fingerprint;if(banner?.dataset.action47ErrorClearable==='1'){if(document.activeElement===banner)form.querySelector('input:not([type=hidden]),select,textarea')?.focus();banner.hidden=true;}state.textContent='Dampak diperbarui. Siap disimpan.';refresh();}catch(error){if(error.name==='AbortError'||current!==generation||sent||!context())return;fp.value='';state.textContent=error.message||'Dampak belum dapat dihitung. Isian tetap.';refresh();}}
 function rename(){const all=[...rows.querySelectorAll('[data-action47-row]')];all.forEach((row,index)=>{row.querySelector('legend').textContent=(['receipt','advance','allocation'].includes(kind)?'Alokasi ':'Barang kembali ')+(index+1);for(const input of row.querySelectorAll('[name]'))input.name=input.name.replace(/^(alokasi|item)\.\d+\./,(['receipt','advance','allocation'].includes(kind)?'alokasi.':'item.')+index+'.');row.querySelector('[data-action47-remove]').disabled=all.length===1;});const add=form.querySelector('[data-action47-add]');if(add)add.disabled=all.length>=40;}
 const addRow=()=>{const row=form.querySelector('[data-action47-template]').content.firstElementChild.cloneNode(true);rows.append(row);return row;};
 form.querySelector('[data-action47-add]')?.addEventListener('click',()=>{if(sent||rows.children.length>=40)return;const row=addRow();rename();invalidate();row.querySelector('select')?.focus();});
 rows.addEventListener('click',event=>{const button=event.target.closest('[data-action47-remove]');if(!button||sent||rows.children.length<=1)return;button.closest('[data-action47-row]').remove();rename();invalidate();form.querySelector('[data-action47-add]').focus();});
 form.querySelector('[data-action47-fill]')?.addEventListener('click',()=>{if(sent||form.dataset.new!=='1')return;let amount=minor(form.elements.namedItem('jumlah').value);if(amount===null||amount<=0n){state.textContent='Isi jumlah diterima yang sah terlebih dahulu.';form.elements.namedItem('jumlah').focus();return;}const proposed=[];for(const entry of caps){let available;try{available=BigInt(String(entry.sisa_minor));}catch{continue;}if(available<=0n||amount<=0n)continue;const take=amount<available?amount:available;proposed.push({item:entry.value,jumlah:rupiah(take)});amount-=take;}if(!proposed.length){state.textContent='Tidak ada sisa item yang tersedia. Alokasi lama tetap.';return;}rows.replaceChildren();for(const item of proposed){const row=addRow();field(row,'item').value=item.item;field(row,'jumlah').value=item.jumlah;}rename();invalidate();state.textContent=amount>0n?'Jumlah diterima melebihi sisa item; periksa nominal dan alokasi.':'Usulan alokasi terisi. Tinjau sebelum Simpan.';});
 form.querySelector('[data-action47-fund]')?.addEventListener('change',event=>{let data={};try{data=JSON.parse(event.target.selectedOptions[0]?.dataset.choice||'{}');}catch{}form.elements.namedItem('versi_dana').value=String(data.versi||'');invalidate();});
 form.addEventListener('input',event=>{if(['receipt','advance'].includes(kind)&&form.dataset.new==='1'&&caps.length===1&&event.target.name==='jumlah'&&rows.children.length===1){const row=rows.firstElementChild;field(row,'item').value=caps[0].value;field(row,'jumlah').value=event.target.value;}invalidate();});form.addEventListener('change',()=>invalidate());
 form.addEventListener('submit',event=>{if(sent){event.preventDefault();return;}if(!context()){event.preventDefault();state.textContent='Perusahaan berubah. Buka kembali halaman sebelum menyimpan.';return;}if(!form.checkValidity()||!/^([0-9a-f]{64})$/.test(fp.value)){event.preventDefault();state.textContent='Tunggu dampak yang valid sebelum Simpan.';form.reportValidity();clearTimeout(timer);timer=setTimeout(preview,0);return;}sent=true;clearTimeout(timer);controller?.abort();save.disabled=true;save.textContent='Menyimpan…';cancel?.setAttribute('aria-disabled','true');state.textContent='Penyimpanan sedang dikirim. Tunggu hasilnya.';});cancel?.addEventListener('click',event=>{if(sent)event.preventDefault();});
 window.addEventListener('pageshow',event=>{if(event.persisted){sent=false;save.textContent=saveLabel;cancel?.removeAttribute('aria-disabled');fp.value='';invalidate(true);state.textContent='Periksa versi terbaru sebelum menyimpan kembali.';}});
 rename();counter();refresh();if(!fp.value)timer=setTimeout(preview,50);
}
})();</script>'''
