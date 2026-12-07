"""Read-only invoice list/detail presentation over the supplied sales DTO.

Availability, balances and history are determined by the reader/writer contract.
This module never nets customer credit against another item's receivable, makes a
posting, or invents a mutating route when action metadata is absent.
"""
from datetime import datetime
from decimal import Decimal, InvalidOperation
from urllib.parse import unquote, urlsplit
from uuid import UUID
from .penjualan_kontrak47 import BASE
from .produk_web import text, table
from .komersial_tampilan import money
from . import penjualan_navigasi as sales
from . import daftar_transaksi_mobile as mobile
from .tampilan_tanggal import tanggal_tampil, waktu_tampil

STYLE = sales.STYLE + '''<style>
.invoice47-detail,.invoice47-list{min-width:0}.invoice47-title{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.invoice47-title h2{margin:0}.invoice47-detail .invoice47-status-note{margin:10px 0;color:var(--muted)}.invoice47-detail .invoice47-balances{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:22px 0}.invoice47-balances>div{border:1px solid var(--line);border-radius:10px;padding:16px;background:var(--soft);min-width:0}.invoice47-balances dt{font-size:14px;color:var(--muted)}.invoice47-balances dd{margin:6px 0 0;font-size:21px;font-weight:750;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}.invoice47-detail .invoice47-settlement{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:20px 0}.invoice47-settlement>div{min-width:0}.invoice47-settlement dt{font-size:13px;color:var(--muted)}.invoice47-settlement dd{margin:4px 0 0;font-weight:650;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}.invoice47-detail .invoice47-actions{display:flex;align-items:center;gap:12px 20px;flex-wrap:wrap;margin:12px 0}.invoice47-actions a{display:inline-flex;align-items:center;gap:7px;min-height:44px}.invoice47-actions .invoice47-danger{color:var(--alert)}.invoice47-action-blocked{padding:10px 12px;border-left:3px solid var(--line);margin:10px 0;font-size:14px;color:var(--muted)}.invoice47-detail .invoice47-items table{min-width:1080px}.invoice47-items th:nth-child(n+2),.invoice47-items td:nth-child(n+2){white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}.invoice47-items td:first-child{min-width:200px;max-width:360px;overflow-wrap:anywhere}.invoice47-items small{display:block;color:var(--muted);white-space:normal;font-size:13px}.invoice47-items .invoice47-item-paid small{white-space:nowrap}.invoice47-detail .invoice47-item-cards,.invoice47-list .invoice47-list-cards{display:none}.invoice47-card{border:1px solid var(--line);border-radius:10px;padding:14px;margin:12px 0;min-width:0}.invoice47-card h3,.invoice47-card h4{margin:0 0 10px;overflow-wrap:anywhere}.invoice47-card>dl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:14px 0 0}.invoice47-card dl>div{min-width:0}.invoice47-card dt{font-size:13px;color:var(--muted)}.invoice47-card dd{margin:4px 0 0;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}.invoice47-card details dl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.invoice47-detail summary{min-height:44px;align-content:center;cursor:pointer;font-weight:650;color:var(--link)}.invoice47-detail .invoice47-history table{min-width:720px}.invoice47-history td:nth-child(7){white-space:nowrap;font-variant-numeric:tabular-nums;text-align:right}.invoice47-detail .invoice47-source-list{display:flex;gap:10px 20px;flex-wrap:wrap;list-style:none;padding:0}.invoice47-source-list a{display:inline-flex;align-items:center;min-height:44px}.invoice47-audit small,.invoice47-list small,.invoice47-history small{display:block;margin-top:4px;line-height:1.5;color:var(--muted);white-space:normal}.invoice47-history-actions{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px}.invoice47-history-actions a{display:inline-flex;align-items:center;min-height:44px;padding:0 4px}.invoice47-actor{display:inline-block;max-width:100%;overflow-wrap:anywhere}.invoice47-detail .invoice47-note{font-size:14px;max-width:85ch;color:var(--muted);overflow-wrap:anywhere}.invoice47-list .invoice47-list-table table{min-width:850px}.invoice47-list .invoice47-list-table td:nth-last-child(-n+3),.invoice47-list .invoice47-list-table th:nth-last-child(-n+3){white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}.invoice47-list .invoice47-list-table td:first-child a,.invoice47-list-cards h3 a{font-weight:750}.invoice47-list-cards a{display:inline-flex;align-items:center;min-height:44px}.invoice47-detail a:focus-visible,.invoice47-list a:focus-visible{outline:3px solid var(--focus);outline-offset:3px}
@media(max-width:960px){.invoice47-detail .invoice47-settlement{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:760px){.invoice47-detail .invoice47-balances{grid-template-columns:minmax(0,1fr);gap:8px}.invoice47-balances>div{display:flex;align-items:center;justify-content:space-between;gap:14px;padding:13px}.invoice47-balances dd{margin:0;font-size:19px;text-align:right}.invoice47-detail .invoice47-items,.invoice47-list .invoice47-list-table{display:none}.invoice47-detail .invoice47-item-cards,.invoice47-list .invoice47-list-cards{display:block}.invoice47-detail .invoice47-actions{gap:8px 16px}.invoice47-detail .invoice47-actions .action{width:100%;justify-content:center}.invoice47-detail .invoice47-title{gap:10px}.invoice47-detail .invoice47-settlement{gap:14px}}
</style>'''

_ACTIONS = (('receive','Terima Pembayaran'),('allocate','Gunakan DP'),('edit','Ubah'),
            ('duplicate','Duplikat'),('return','Retur'),('delete','Hapus'))
_HISTORY_TYPES = {'penerimaan':'Penerimaan uang','alokasi_dp':'Alokasi DP',
                  'retur':'Retur barang','refund':'Pengembalian uang',
                  'pembatalan_alokasi':'Pembatalan alokasi DP','reklasifikasi_kredit':'Penyesuaian kredit'}


def _timestamp(value):
    """Format DB JSON timestamptz as WIB, without guessing an absent zone."""
    if isinstance(value,str) and ('T' in value or ' ' in value):
        try:value=datetime.fromisoformat(value.replace('Z','+00:00'))
        except ValueError:pass
    return waktu_tampil(value)


def _actor(value):
    """Keep supplied names; identify unresolved UUIDs without inventing names."""
    if value is None or value=='':return 'Pelaku belum tersedia'
    label=str(value)
    try:ident=str(UUID(label))
    except (ValueError,TypeError,AttributeError):return text(label)
    return '<span class="invoice47-actor" title="ID pengguna: '+text(ident)+'">ID pengguna '+text(ident[:8]+'…'+ident[-8:])+'</span>'


def _number(value):
    if isinstance(value,bool) or not isinstance(value,(str,int,Decimal)):
        return None
    try:
        amount=Decimal(str(value))
        return amount if amount.is_finite() else None
    except (InvalidOperation,ValueError):
        return None


def _minor(value):
    amount=_number(value)
    return money(amount) if amount is not None and amount==amount.to_integral_value() else 'Belum tersedia'


def _price(value):
    amount=_number(value)
    return money(amount*100) if amount is not None else 'Belum tersedia'


def _quantity(value,unit=''):
    amount=_number(value)
    if amount is None:return 'Belum tersedia'
    rendered=format(amount,'f')
    if '.' in rendered:rendered=rendered.rstrip('0').rstrip('.')
    return rendered.replace('.',',')+(' '+str(unit) if unit else '')


def _first(mapping,*keys):
    for key in keys:
        if key in mapping and mapping[key] is not None:return mapping[key]
    return None


def _url(value,*,document_action=False):
    """Only supplied same-origin relative paths in the application domains."""
    if type(value) is not str or not value.startswith('/') or value.startswith('//') or len(value)>4096:return ''
    decoded=value
    for _ in range(3):
        try:decoded=unquote(decoded,errors='strict')
        except (UnicodeError,ValueError):return ''
    if any(ord(char)<32 or 127<=ord(char)<=159 for char in decoded) or '\\' in decoded:return ''
    try:parts=urlsplit(decoded)
    except ValueError:return ''
    if parts.scheme or parts.netloc or not parts.path.startswith('/') or parts.path.startswith('//'):return ''
    if any(segment in ('.','..') for segment in parts.path.split('/')):return ''
    prefixes=(BASE,) if document_action else ('/penjualan','/jurnal','/persediaan','/pembelian','/manufaktur')
    if not any(parts.path==prefix or parts.path.startswith(prefix+'/') for prefix in prefixes):return ''
    return value


def _document_url(ident):
    try:return BASE+'/'+str(UUID(str(ident)))
    except (ValueError,TypeError,AttributeError):return ''


def _link(label,url,*,document_action=False,attrs=''):
    valid=_url(url,document_action=document_action)
    return '<a href="'+text(valid)+'"'+attrs+'>'+text(label)+'</a>' if valid else text(label)


def _deleted(record):return record.get('aksi') in ('hapus','dihapus')


def _readonly(record):return bool(record.get('historical')) or _deleted(record)


def _state(record):
    if _deleted(record):return 'Dihapus'
    if record.get('historical'):return 'Versi historis'
    state=record.get('status')
    if isinstance(state,str) and state:
        return {'belum_dibayar':'Belum dibayar','sebagian':'Sebagian dibayar','lunas':'Lunas','kredit_pelanggan':'Kredit pelanggan'}.get(state,state)
    remaining=_number(record.get('sisa_minor'))
    if remaining is None:return 'Status belum tersedia'
    return 'Piutang tersisa' if remaining>0 else 'Tanpa sisa piutang'


def _list_number(record):
    label=record.get('nomor') or 'Nomor belum tersedia'
    return _link(label,_document_url(record.get('id')))


def listing(records,paging_html='',filters_html=''):
    """One primary table for desktop/mobile; server order and filters stay intact."""
    from . import daftar_transaksi_mobile as mobile
    rows='';previous=None
    for record in records:
        number=_list_number(record);day=record.get('tanggal')
        customer=record.get('pelanggan_label')or'Pelanggan belum tersedia'
        state=_state(record)
        cells=[number+'<small>'+text(tanggal_tampil(day))+'</small>',text(customer),sales.badge(state),_minor(record.get('total_minor')),_minor(record.get('sisa_minor')),_minor(record.get('kredit_minor'))]
        key,label=mobile.month(day)
        if key!=previous:rows+=mobile.heading(day,6)
        previous=key
        balance='Sisa piutang '+_minor(record.get('sisa_minor'))+' · Kredit pelanggan '+_minor(record.get('kredit_minor'))
        rows+=mobile.row(cells,day=day,url=_document_url(record.get('id')),number=record.get('nomor')or'Nomor belum tersedia',party=customer,amount=_minor(record.get('total_minor')),status=state,status_kind='danger'if _deleted(record)else'success'if state=='Lunas'else'neutral',balance=balance)
    if not records:rows='<tr><td colspan="6">Belum ada Faktur Barang sesuai filter.</td></tr>'
    listing_table=table('Faktur Barang',('Nomor / tanggal','Pelanggan','Status','Total tagihan','Sisa piutang','Kredit pelanggan'),rows).replace('<table','<table data-transaction-list data-list-primary',1)
    return(STYLE+mobile.STYLE+'<div class="invoice47-list sales-list"><section class="panel">'+filters_html
           +'<p class="sales-note">Sisa piutang dan kredit pelanggan ditampilkan terpisah. Kredit tidak otomatis digunakan untuk melunasi item atau tagihan lain.</p>'
           +'<div class="invoice47-list-table" data-transaction-container>'+listing_table+'</div>'+paging_html+'</section></div>'+mobile.SCRIPT)


def _actions(record):
    supplied=record.get('actions') or {};links=[];blocked=[]
    for key,label in _ACTIONS:
        if key not in supplied and 'can_'+key not in record and not record.get(key+'_blocked_reason'):continue
        url=_url(supplied.get(key),document_action=True)
        if not _readonly(record) and record.get('can_'+key) is True and url:
            attrs=' class="action"' if key=='receive' else ' class="invoice47-danger"' if key=='delete' else ''
            links.append(_link(label,url,document_action=True,attrs=attrs))
        else:
            reason=('Versi ini hanya dapat dibaca.' if record.get('historical') else 'Dokumen sudah dihapus.' if _deleted(record) else record.get(key+'_blocked_reason') or 'Aksi belum tersedia untuk keadaan ini.')
            blocked.append('<p class="invoice47-action-blocked"><strong>'+label+'</strong> — '+text(reason)+'</p>')
    if not links and not blocked:return ''
    return '<section class="sales-document-actions" aria-label="Aksi faktur"><h3>Aksi faktur</h3><div class="invoice47-actions">'+''.join(links)+'</div>'+''.join(blocked)+'</section>'


def _item_data(record):
    snap=record.get('snapshot') or {};raw=(snap.get('isian') or {}).get('item') or []
    raw_by_id={str(row.get('id')):row for row in raw if isinstance(row,dict)}
    values=[]
    for item in record.get('item') or snap.get('item') or []:
        if not isinstance(item,dict):continue
        evidence=item.get('snapshot') or {};master=item.get('master') or evidence.get('master') or evidence
        original=raw_by_id.get(str(item.get('id')),{})
        label=master.get('nama') or item.get('nama') or 'Produk belum tersedia'
        sku=master.get('sku') or item.get('sku') or ''
        description=item.get('deskripsi',original.get('deskripsi',''))
        quantity=_quantity(item.get('jumlah',original.get('jumlah')),_first(item,'satuan') or original.get('satuan',''))
        price=_price(_first(item,'harga') if item.get('harga') is not None else original.get('harga'))
        discount=_minor(item.get('diskon_minor')) if item.get('diskon_minor') is not None else (
            _quantity(item.get('diskon',original.get('diskon'))) + '%' if item.get('diskon_jenis',original.get('diskon_jenis'))=='persen'
            else _price(item.get('diskon',original.get('diskon'))))
        if discount=='Belum tersedia%':discount='Belum tersedia'
        source=item.get('sumber_penyerahan') or evidence.get('sumber_penyerahan') or item.get('source_penyerahan') or {}
        source_html=_link(source.get('label') or source.get('nomor') or 'Sumber penyerahan',source.get('url')) if isinstance(source,dict) and (source.get('label') or source.get('nomor') or source.get('url')) else ''
        values.append(dict(label=label,sku=sku,description=description,quantity=quantity,price=price,discount=discount,source_html=source_html,
            vat=_minor(item.get('ppn_minor')),total=_minor(item.get('total_minor')),
            cash=_minor(item.get('penerimaan_minor')),advance=_minor(item.get('dp_minor')),
            returned=_minor(item.get('retur_minor')),refund=_minor(item.get('refund_minor')),
            remaining=_minor(item.get('sisa_minor')),credit=_minor(item.get('kredit_minor'))))
    return values


def _items(record):
    rows='';cards=''
    for item in _item_data(record):
        title=text(item['label'])+('<small>'+text(item['sku'])+'</small>' if item['sku'] else '')
        if item['description']:title+='<small>'+text(item['description'])+'</small>'
        if item['source_html']:title+='<small>'+item['source_html']+'</small>'
        paid='<span>Penerimaan '+item['cash']+'</span><small>DP '+item['advance']+'</small>'
        rows+='<tr><td>'+title+'</td><td>'+text(item['quantity'])+'</td><td>'+item['price']+'</td><td>'+text(item['discount'])+'</td><td>'+item['vat']+'</td><td>'+item['total']+'</td><td class="invoice47-item-paid">'+paid+'</td><td>'+item['remaining']+'</td><td>'+item['credit']+'<small>Retur '+item['returned']+'<br>Refund '+item['refund']+'</small></td></tr>'
        cards+='<article class="invoice47-card"><h4>'+text(item['label'])+'</h4>'+('<p class="sales-note">'+text(item['sku'])+'</p>' if item['sku'] else '')+('<p>'+text(item['description'])+'</p>' if item['description'] else '')+('<p>'+item['source_html']+'</p>' if item['source_html'] else '')+sales.metadata([('Jumlah',item['quantity']),('Harga per satuan',item['price']),('Total item',item['total']),('Sisa piutang item',item['remaining']),('Kredit item',item['credit'])])+'<details><summary>Pajak dan pelunasan item</summary>'+sales.metadata([('Diskon',item['discount']),('PPN',item['vat']),('Penerimaan uang',item['cash']),('DP diperhitungkan',item['advance']),('Retur',item['returned']),('Refund',item['refund'])])+'</details></article>'
    if not rows:return '<section><h3>Rincian barang</h3><p>Rincian barang belum tersedia.</p></section>'
    return '<section><h3>Rincian barang</h3><div class="invoice47-items">'+table('Barang pada faktur',('Produk / deskripsi','Jumlah','Harga per satuan','Diskon','PPN','Total','Penerimaan / DP','Sisa piutang','Kredit / retur'),rows)+'</div><div class="invoice47-item-cards" aria-label="Barang pada faktur">'+cards+'</div></section>'


def _sources(record):
    sources=record.get('sources') or []
    if not sources:return ''
    rows=''.join('<li>'+_link(source.get('label') or 'Dokumen sumber',source.get('url'))+'</li>' for source in sources if isinstance(source,dict))
    return '<section><h3>Dokumen sumber</h3><ul class="invoice47-source-list">'+rows+'</ul></section>' if rows else ''


def _history(record):
    events=record.get('history') or [];rows=''
    columns=('Tanggal / waktu pencatatan','Transaksi','Nomor','Versi / keadaan','Tag','Referensi','Jumlah versi','Sumber','Aksi')
    for entry in events:
        if not isinstance(entry,dict):continue
        kind=entry.get('jenis',entry.get('type',''));label=_HISTORY_TYPES.get(kind,kind or 'Jenis belum tersedia')
        number=_link(entry.get('nomor') or 'Nomor belum tersedia',entry.get('url'))
        source=_link(entry.get('source_label') or '—',entry.get('source_url'))
        effective=entry.get('efektif');action=entry.get('aksi')
        removed=action in ('hapus','balik','dihapus')
        if effective is True:
            version_state='Dihapus' if removed else 'Aktif'
            amount_note='Versi penghapusan; tidak menerima uang baru.' if removed else 'Nilai versi efektif.'
        elif effective is False:
            version_state='Diganti'
            amount_note='Nilai historis; tidak ditambahkan sebagai transaksi baru.'
        else:
            version_state='Status versi belum tersedia'
            amount_note='Nilai versi ini; bukan tambahan saldo yang dapat dijumlahkan.'
        version='Versi '+str(entry.get('revisi') if entry.get('revisi') is not None else '—')
        version_html=text(version)+'<small>'+text(version_state)+'</small>'
        if action:version_html+='<small>'+text({'buat':'Dicatat','ubah':'Dikoreksi','hapus':'Dihapus','balik':'Dibatalkan'}.get(action,action))+'</small>'
        amount=_minor(_first(entry,'jumlah_minor','total_minor','amount_minor'))+'<small>'+text(amount_note)+'</small>'
        date_html=text(tanggal_tampil(entry.get('tanggal')))+'<small>Dicatat '+text(_timestamp(entry.get('waktu')) if entry.get('waktu') is not None else 'waktu belum tersedia')+'</small>'
        actions=''
        if not _readonly(record) and effective is True and not removed:
            for key,title in (('edit','Ubah'),('delete','Hapus')):
                url=_url((entry.get('actions') or {}).get(key),document_action=True)
                if entry.get('can_'+key) is True and url:actions+=_link(title,url,document_action=True)+' '
                elif entry.get(key+'_blocked_reason'):actions+='<small>'+title+': '+text(entry[key+'_blocked_reason'])+'</small>'
        tag=entry.get('tag_label') or entry.get('tag') or '—'
        reference=entry.get('referensi') or '—'
        cells=[date_html,text(label),number,version_html,text(tag),text(reference),amount,source,'<div class="invoice47-history-actions">'+actions+'</div>']
        key='penyelesaian:'+str(entry['id']) if entry.get('id') else ''
        rendered=mobile.record_row(cells,labels=columns,row_key=key) if key else '<tr data-record-row>'+mobile.record_cells(cells,labels=columns)+'</tr>'
        rows+=rendered.replace('<tr ','<tr data-history-effective="'+('1' if effective is True else '0' if effective is False else 'unknown')+'" data-history-revision="'+text(entry.get('revisi',''))+'" ',1)
    body='<p>Belum ada riwayat penerimaan, alokasi DP, retur atau refund yang dimuat.</p>' if not rows else '<div class="invoice47-history">'+table('Riwayat seluruh waktu dan seluruh versi',columns,rows).replace('<table','<table data-record-list data-list-primary',1)+'</div>'
    return '<section><h3>Riwayat pembayaran dan penyelesaian — seluruh waktu</h3><p class="invoice47-note">Halaman riwayat ini menampilkan versi aktif, diganti dan dihapus dari seluruh waktu; tidak dibatasi tanggal versi faktur yang sedang dibuka. Nilai antarversi tidak dijumlahkan sebagai kas masuk baru. Saldo utama mengikuti posisi tagihan yang dipilih.</p><p class="invoice47-note">Alokasi DP memakai uang yang sudah diterima sebelumnya; bukan penerimaan kas baru. Retur barang dan pengembalian uang dicatat sebagai peristiwa terpisah.</p>'+body+(record.get('history_paging_html') or '')+'</section>'


def _audit(record):
    journals='';journal_columns=('Nomor jurnal','Peristiwa','Tanggal')
    for journal in record.get('journals') or []:
        if not isinstance(journal,dict):continue
        cells=[_link(journal.get('nomor') or 'Nomor jurnal belum tersedia',journal.get('url')),text(journal.get('kaki') or '—'),text(tanggal_tampil(journal.get('tanggal')))]
        key='jurnal:'+str(journal['id'])+':'+str(journal.get('kaki') or '') if journal.get('id') else ''
        journals+=mobile.record_row(cells,labels=journal_columns,row_key=key) if key else '<tr data-record-row>'+mobile.record_cells(cells,labels=journal_columns)+'</tr>'
    versions='';version_columns=('Versi','Tindakan','Tanggal','Pelaku / waktu')
    for version in record.get('versions') or []:
        if not isinstance(version,dict):continue
        cells=[_link('Versi '+str(version.get('revisi','—')),version.get('url'),document_action=True),text(version.get('aksi') or '—'),text(tanggal_tampil(version.get('tanggal'))),_actor(version.get('actor') or version.get('pengguna_id'))+'<small>'+text(_timestamp(version.get('waktu')))+'</small>']
        key='tagihan:'+str(record['id'])+':versi:'+str(version['revisi']) if record.get('id') and version.get('revisi') is not None else ''
        versions+=mobile.record_row(cells,labels=version_columns,row_key=key) if key else '<tr data-record-row>'+mobile.record_cells(cells,labels=version_columns)+'</tr>'
    if not journals and not versions:return ''
    journal_table=table('Jurnal terkait',journal_columns,journals).replace('<table','<table data-record-list data-list-primary',1) if journals else '<p>Rincian jurnal belum dimuat.</p>'
    version_table=table('Riwayat versi',version_columns,versions).replace('<table','<table data-record-list data-list-primary',1) if versions else '<p>Riwayat versi belum dimuat.</p>'
    return '<details class="sales-evidence invoice47-audit"><summary>Jurnal dan jejak perubahan</summary>'+journal_table+(record.get('journals_paging_html') or '')+version_table+(record.get('versions_paging_html') or '')+'</details>'


def detail(record):
    snapshot=record.get('snapshot') or {};raw=snapshot.get('isian') or {}
    number=record.get('nomor') or 'Nomor belum tersedia'
    mode=record.get('mode',raw.get('mode'))
    mode_label={'langsung':'Tagihan mandiri','dari_pengiriman':'Tagihan dari Pengiriman'}.get(mode,'Jenis sumber belum tersedia')
    title='<div class="invoice47-title"><h2>'+text(number)+'</h2>'+sales.badge(_state(record))+'</div>'
    if _readonly(record):
        title+='<p class="invoice47-status-note">'+('Dokumen ini sudah dihapus; transaksi dan jejak jurnal asal tetap dapat ditelusuri.' if _deleted(record) else 'Versi historis · hanya baca.')+'</p>'
    pairs=[('Pelanggan',record.get('pelanggan_label') or (snapshot.get('pelanggan') or {}).get('nama') or 'Belum tersedia'),
           ('Tanggal tagihan',tanggal_tampil(record.get('tanggal'))),('Jatuh tempo',tanggal_tampil(record.get('jatuh_tempo'))),
           ('Referensi',record.get('referensi',raw.get('referensi')) or '—'),('Termin',record.get('termin',raw.get('termin')) or '—'),
           ('Sumber',mode_label),('Akun piutang',record.get('akun_piutang_label') or record.get('akun_piutang') or 'Belum tersedia')]
    if record.get('gudang_label'):pairs.append(('Gudang',record['gudang_label']))
    balances='<dl class="invoice47-balances">'+''.join('<div><dt>'+label+'</dt><dd>'+_minor(record.get(key))+'</dd></div>' for label,key in [('Total tagihan','total_minor'),('Sisa piutang','sisa_minor'),('Kredit pelanggan','kredit_minor')])+'</dl>'
    settlement='<dl class="invoice47-settlement">'+''.join('<div><dt>'+label+'</dt><dd>'+_minor(record.get(key))+'</dd></div>' for label,key in [('Penerimaan uang','penerimaan_minor'),('DP diperhitungkan','dp_minor'),('Retur','retur_minor'),('Pengembalian uang','refund_minor')])+'</dl>'
    credit_note='<p class="invoice47-note">Kredit pelanggan adalah kewajiban yang masih harus diselesaikan. Kredit suatu item tidak otomatis dipindahkan untuk membayar item atau tagihan lain.</p>'
    if record.get('saldo_bersih_minor') is not None:
        credit_note+='<p class="invoice47-note">Posisi neto: '+_minor(record['saldo_bersih_minor'])+'. Angka pembanding ini tidak menggantikan sisa piutang dan kredit pelanggan di atas.</p>'
    edit_note='<p class="invoice47-note">'+text(record['edit_discovery_note'])+'</p>' if record.get('edit_discovery_note') else ''
    body=title+balances+credit_note+sales.metadata(pairs)+settlement+_actions(record)+edit_note+_items(record)+_sources(record)+_history(record)
    if raw.get('pesan'):body+='<section><h3>Pesan</h3><p>'+text(raw['pesan'])+'</p></section>'
    body+=_audit(record)
    return STYLE+mobile.STYLE+'<div class="invoice47-detail sales-document"><section class="panel">'+body+'</section></div>'+mobile.SCRIPT
