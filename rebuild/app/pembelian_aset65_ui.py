"""One procurement workspace; presentation only, with no financial policy."""
from . import purchasing_lifecycle226 as lifecycle
from html import escape
from urllib.parse import urlencode
from . import pembelian_aset65 as domain,pembelian_dokumen as documents,aset_ui_web as ui
from . import pembelian_dokumen_ui as editor
from .header_navigasi import icon
from .tampilan_tanggal import waktu_tampil
from .isian_tanggal import field as date_field,STYLE as DATE_STYLE,SCRIPT as DATE_SCRIPT
from . import pembelian_ppn_aset66_tampilan as tax_ui

def payments(record,writable,native=''):
    from . import purchase_payments_panel
    return purchase_payments_panel.markup('asset',record['id'],'',record['nomor'],writable=writable,native=native)

STYLE=ui.STYLE+'''<style>.purchase-workflow button[hidden]{display:none!important}.purchase-workflow{min-width:0}.purchase-tabs{display:flex;flex-wrap:wrap;gap:4px;overflow:visible;border-bottom:1px solid var(--line);margin:12px 0 22px;padding:0}.purchase-tabs a{display:inline-flex;align-items:center;min-height:44px;padding:9px 12px;box-sizing:border-box;border-bottom:2px solid transparent;border-radius:0;color:var(--link);text-decoration:none;line-height:1.4;overflow-wrap:anywhere}.purchase-tabs [aria-current=page]{background:transparent;font-weight:700;border-bottom-color:var(--link);color:var(--ink);box-shadow:none}.purchase-tabs a:hover{background:var(--soft)}.purchase-tabs a:focus-visible{outline:3px solid var(--focus,var(--link));outline-offset:-3px}.purchase-workflow .purchase-actions{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:18px 0}.purchase-workflow .purchase-actions a{display:inline-flex;gap:7px;align-items:center}.purchase-summary{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin:18px 0}.purchase-summary>div{padding:16px;border:1px solid var(--line);border-radius:10px;background:var(--surface)}.purchase-summary dt{color:var(--muted);font-size:13px}.purchase-summary dd{margin:8px 0 0;font-size:20px;font-weight:650;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}.purchase-workflow .purchase-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.purchase-workflow label{min-width:0}.purchase-workflow .purchase-line{border:1px solid var(--line);border-radius:10px;margin:16px 0;padding:16px}.purchase-workflow .purchase-line legend{padding:0 6px;font-weight:650}.purchase-workflow .impact{padding:16px;border:1px solid var(--line);border-radius:10px;background:var(--soft);margin:18px 0}.purchase-workflow .impact h2{margin-top:0}.purchase-workflow .muted{color:var(--muted)}.purchase-workflow .purchase-guard{padding:14px;border-left:3px solid var(--line);margin:16px 0}.purchase-workflow .record-id{overflow-wrap:anywhere}.purchase-workflow .secondary{background:var(--surface);color:var(--link);border:1px solid var(--line)}.purchase-workflow .danger{color:var(--alert)}@media(max-width:760px){.purchase-summary,.purchase-workflow .purchase-fields{grid-template-columns:minmax(0,1fr)}.purchase-tabs a{padding:9px 12px}.purchase-workflow .purchase-actions>*{flex:1;min-width:140px}.purchase-workflow input,.purchase-workflow select{font-size:16px}}</style>'''


def h(value):return escape(str(value),quote=True)
def hidden(key,value):return '<input type="hidden" name="'+h(key)+'" value="'+h(value)+'">'
def link(url,label,*,secondary=False):return '<a class="action'+(' secondary'if secondary else'')+'" href="'+h(url)+'">'+h(label)+'</a>'
def cancel(url):return link(url,'Batal',secondary=True).replace('<a ','<a data-nav-cancel ',1)
def path(record):return domain.DETAIL+str(record['id'])
def nav(stage,doc=None):
    base=domain.DETAIL+str(doc)if doc else domain.BASE
    return '<nav class="purchase-tabs" aria-label="Tahap Pembelian Aset">'+''.join('<a href="'+h(base+'?'+urlencode(dict(tab=key)))+'"'+(' aria-current="page"'if key==stage else'')+'>'+h(label)+'</a>'for key,label in domain.STAGES)+'</nav>'+TAB_SCRIPT


def field(name,label,value='',*,required=True,kind='text',limit=240,attrs=''):
    ident='purchase_'+name.replace('.','_')
    return '<label for="'+h(ident)+'">'+h(label)+'<input id="'+h(ident)+'" name="'+h(name)+'" type="'+kind+'" value="'+h(value)+'" maxlength="'+str(limit)+'"'+(' required'if required else'')+' '+attrs+'></label>'

def select(name,label,items,value='',*,required=True):
    options=list(items)
    if value and not any(str(x['value'])==str(value)for x in options):options.append(dict(value=value,label=str(value)+' · pilihan semula, periksa status'))
    return '<label>'+h(label)+'<select name="'+h(name)+'"'+(' required'if required else'')+'><option value="">Pilih '+h(label.lower())+'</option>'+''.join('<option value="'+h(x['value'])+'"'+(' selected'if str(x['value'])==str(value)else'')+'>'+h(x['label'])+'</option>'for x in options)+'</select></label>'


def account(record,code):
    name=record.get('sumber',{}).get('akun',{}).get(str(code))
    return h(code)+(' · '+h(name)if name else' (nama akun belum tersedia)')


def goods(record):
    rows=[]
    for n,row in enumerate(record['snapshot']['item']):
        item=row['isian'];label=item['nama'];extra=' · '.join(x for x in(item['jenis'],item['merek'],item['model'])if x)
        attributes=''.join('<p>'+h(label)+': '+h(item[key])+'</p>'for key,label in(('spesifikasi','Spesifikasi'),('deskripsi','Deskripsi'))if item.get(key))
        cells=[h(label)+('<br><small>'+h(extra)+'</small>'if extra else'')+attributes+'<p>Harga satuan dokumen '+h(item['harga'])+' rupiah</p>',h(item['jumlah']+' '+item['satuan']),ui.money(int(row['jumlah_minor']))]
        rows.append(ui.mobile.record_row(cells,labels=('Barang','Jumlah','Jumlah harga'),row_key=str(record['id'])+':goods:'+str(n)))
    return '<h3>Rincian barang pada dokumen komersial</h3><div class="table-wrap"><table data-record-list><thead><tr><th>Barang</th><th>Jumlah</th><th>Jumlah harga</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table></div>'+ui.mobile.SCRIPT


def detail(record,stage,*,writable,ppn_ready=False,include_nav=True,receipt77_ready=False):
    root=path(record);kind=record['jenis'];balance=record['balance'];body=nav(stage,record['id'])if include_nav else''
    receipt_registered=any(x[6]for x in record['units']);receipt_improvement=record.get('receipt_improvement')is True
    receipt_recognition='/pembelian/penyelesaian/baru/asset_receipt/'+str(record['id'])
    # The list names the latest stage; approval itself stays in the history below.
    state=domain.STAGE_STATUSES['penawaran']['dipesan']if kind=='penawaran'and record['pesanan']else domain.STAGE_STATUSES['pemesanan']['disetujui']if kind=='pesanan'and record['status']=='disetujui'else documents.STATES[record['status']]
    body+='<section class="panel"><p><strong>'+h(record['nomor'])+'</strong><br>Status dokumen: '+h(state)+'</p><h2>'+h(record['snapshot']['pemasok']['nama'])+'</h2><p>'+h(ui.day(record['tanggal']))+'</p>'
    source=record['snapshot'].get('asal_penawaran')
    if source:body+='<p>Pesanan dari '+link(domain.DETAIL+source['id']+'?tab=penawaran','Penawaran sumber',secondary=True)+'. Data sumber tetap tercatat.</p>'
    raw=record['snapshot']['isian']
    body+='<dl class="asset-facts">'+''.join('<div><dt>'+h(label)+'</dt><dd>'+h(ui.day(raw[key])if key=='berlaku_sampai'else raw[key])+'</dd></div>'for key,label in(('nomor_pemasok','Nomor pemasok'),('berlaku_sampai','Berlaku sampai'),('termin','Termin'),('referensi','Referensi'),('pesan','Catatan'))if raw.get(key))+'</dl>'
    body+=goods(record)+'<div class="purchase-actions">'
    if writable and record['status']not in('dibatalkan','dihapus','ditolak')and(not record['receipt']or record['receipt']['status']=='dibatalkan')and not record.get('has_finance',bool(record['events']))and not record['pesanan']:
        body+=link(root+'/ubah','Ubah',secondary=True)
        if record['status']not in('dihapus','dibatalkan'):body+=link(root+'/tindakan/hapus','Hapus',secondary=True)
    body+=link(root+'/duplikat','Duplikat',secondary=True)+'</div></section>'
    if kind=='penawaran'and stage!='penawaran':
        if record['pesanan']:body+='<section class="panel"><p>Tahap ini dilanjutkan pada Pemesanan terkait.</p>'+link(domain.DETAIL+str(record['pesanan'])+'?tab='+stage,'Buka '+dict(domain.STAGES)[stage])+'</section>'
        elif record['status']=='disetujui':body+='<section class="panel"><p>Penawaran sudah disetujui. Buat Pemesanan untuk melanjutkan penerimaan dan Tagihan.</p>'+link(root+'/pesan','Buat Pemesanan')+'</section>'
        else:body+='<section class="panel"><p>Setujui Penawaran sebelum melanjutkan ke Pemesanan.</p>'+link(root+'?tab=penawaran','Buka Penawaran')+'</section>'
        return body
    if stage=='penawaran':
        body+='<section class="panel"><h2>Status Penawaran</h2>'
        if kind!='penawaran':body+='<p>Dokumen ini adalah '+h(kind)+'. Penawaran tidak wajib untuk Pembelian langsung.</p>'
        elif record['pesanan']:body+=link(domain.DETAIL+str(record['pesanan'])+'?tab=pemesanan','Buka Pemesanan terkait')
        elif writable and record['status']in('tercatat','disetujui'):
            body+='<div class="purchase-actions">'
            if record['status']=='tercatat':body+=link(root+'/tindakan/setujui','Tandai disetujui')+link(root+'/tindakan/tolak','Tolak',secondary=True)
            else:body+=link(root+'/pesan','Buat Pemesanan')
            body+='</div>'
        body+='<p class="muted">Penawaran belum menambah aset, persediaan, utang atau jurnal.</p></section>'
    elif stage=='pemesanan':
        body+='<section class="panel"><h2>Pemesanan</h2>'
        if kind=='penawaran':body+=link(root+'/pesan','Buat Pemesanan')if writable and record['status']=='disetujui'and not record['pesanan']else'<p>Setujui Penawaran sebelum membuat Pemesanan.</p>'
        else:body+='<p>'+('Pembelian langsung; tidak membutuhkan Pemesanan sebelumnya.'if kind=='pembelian'else'Barang pada Pemesanan belum diakui sebagai aset.')+'</p>'+link(root+'?tab=penerimaan','Lanjut ke Penerimaan')
        body+='<p class="muted">DP tidak membuat register aset.</p></section>'
        if kind!='penawaran':body+=payments(record,writable,link(root+'/keuangan/dp','Catat DP',secondary=True)if writable and record['status']=='disetujui'else'')
    elif stage=='penerimaan':
        body+='<section class="panel"><h2>Penerimaan barang</h2>'
        if kind=='penawaran':body+='<p>Buat Pemesanan dari Penawaran yang disetujui terlebih dahulu.</p>'
        elif not record['receipt']:
            if record['status']=='disetujui':body+='<p>Status penerimaan: <strong>Belum diterima</strong></p>'
            body+='<p>Catat unit yang diterima, nomor seri dan lokasi bila tersedia. Setelah data penerimaan tersimpan, lanjutkan verifikasi biaya dan akun untuk mengakui aset tanpa menunggu faktur.</p>'
            if writable and record['status']=='disetujui':body+=link(root+'/penerimaan','Catat Penerimaan')
        else:
            receipt=record['receipt'];body+='<p>Status penerimaan: <strong>'+h(receipt['status'].capitalize())+'</strong><br>'+h(ui.day(receipt['tanggal']))+' · '+h(receipt['nomor_bukti'])+'</p><div class="table-wrap"><table data-record-list><thead><tr><th>Unit</th><th>Nomor seri</th><th>Lokasi</th><th>Aset tercatat</th></tr></thead><tbody>'
            for n,(unit,item,qty,serial,location,snapshot,asset,number)in enumerate(record['units']):
                cells=[h(snapshot['sumber']['nama'])+'<br>'+h(qty),h(serial or'—'),h(location or'—'),link('/aset-tetap/'+str(asset),number,secondary=True)if asset else'Belum diakui']
                body+=ui.mobile.record_row(cells,labels=('Unit','Nomor seri','Lokasi','Aset tercatat'),row_key=str(unit))
            body+='</tbody></table></div>'
            state=record.get('paging',{}).get('unit_page')
            if state:
                from .list_paging import controls
                body+=controls(root,state['page'],state['more'],count=state['count'],label='Unit diterima',page_key='unit_page')
            body+='<div class="purchase-actions">'
            if writable and not balance['akui_aktif']and not receipt_registered:
                body+=link(root+'/penerimaan','Ubah Penerimaan'if receipt['status']=='diterima'else'Catat Penerimaan kembali',secondary=True)
                if receipt['status']=='diterima':body+=link(root+'/penerimaan/hapus','Hapus Penerimaan',secondary=True)
            recognition=lifecycle.asset_recognition_path(record,writable=writable)
            if recognition:
                if receipt77_ready and not receipt_registered:body+=link(receipt_recognition,'Akui aset saat serah terima')
                body+=link(recognition,'Catat Tagihan'if receipt_registered or receipt_improvement else'Catat Tagihan & Akui Aset',secondary=not receipt_registered)
            body+=link(root+'?tab=tagihan','Buka Tagihan'if balance['akui_aktif']else'Lanjut ke Tagihan')+'</div>'
            if recognition and receipt77_ready:body+='<p class="asset-note">Serah terima dapat diakui sebelum faktur melalui verifikasi dasar biaya dan akun. Aset yang sudah terdaftar dipakai kembali pada Tagihan; kas tidak berubah saat pengakuan. Penyusutan memerlukan aktivasi tersendiri.</p>'
            elif recognition and not receipt_registered:body+='<p class="asset-note">Penerimaan tersimpan. Lanjutkan melalui Catat Tagihan. Pengakuan awal hanya tersedia untuk pembelian aset baru yang memenuhi syarat; perbaikan tetap mengikuti sumber aset yang sudah ada.</p>'
        body+='</section>'
    else:
        if kind=='pembelian'and not balance['akui_aktif']:body+=lifecycle.direct_asset_pending_notice()
        panel=payments(record,writable,(link(root+'/keuangan/dp','Catat DP',secondary=True)+(link(root+'/keuangan/bayar','Catat Pembayaran')if balance['akui_aktif']and balance['utang']>0 else''))if writable and record['status']=='disetujui'else'')
        panel=panel if'lajur-purchase-payments'in panel else''
        if kind!='penawaran'and panel:body+=panel+'<section class="panel"><h2>Tagihan &amp; Pembayaran</h2>'
        else:body+=('<p>Status pembayaran: <strong>'+h(domain.payment_status(balance))+'</strong></p>'if balance['akui_aktif']else'')+'<dl class="purchase-summary">'+''.join('<div><dt>'+h(label)+'</dt><dd>'+ui.money(int(balance[key]))+'</dd></div>'for key,label in(('gross','Nilai Tagihan'),('dp','DP belum dialokasikan'),('utang','Sisa Utang')))+'</dl><section class="panel"><h2>Tagihan &amp; Pembayaran</h2>'
        body+=tax_ui.STYLE+'<p class="muted">'+('PPN dapat diatur per barang saat Catat Tagihan. Bunga dan biaya tambahan belum didukung.'if ppn_ready else'Pokok rupiah tanpa komponen PPN, bunga atau biaya tambahan. Komponen tersebut belum didukung di jalur ini.')+' Pencatatan Tagihan tidak mengaktifkan penyusutan.</p><div class="purchase-actions">'
        if writable and kind!='penawaran'and record['status']=='disetujui':
            if not panel:body+=link(root+'/keuangan/dp','Catat DP',secondary=True)
            if not balance['akui_aktif']:
                if record['receipt']and record['receipt']['status']=='diterima':body+=link(root+'/keuangan/akui','Catat Tagihan'if receipt_registered or receipt_improvement else'Catat Tagihan & Daftarkan Aset')
                else:body+=link(root+'?tab=penerimaan','Lengkapi Penerimaan')
            elif balance['utang']>0 and not panel:
                if balance['dp']>0:body+=link(root+'/keuangan/alokasi','Alokasikan DP',secondary=True)
                body+=link(root+'/keuangan/bayar','Catat Pembayaran')
            if balance['akui_aktif']:
                back=lifecycle.return_path(record['id'],root+'?tab=tagihan')
                if back:body+=link(back,'Catat retur',secondary=True)
        body+='</div><h3>Kejadian Tagihan dan DP</h3><div data-list-items data-record-items>'
        inverses=record.get('reversed_ids',set())
        for event,action,source,dp,day,amount,reference,journal,snapshot in record['events']:
            label={'dp':'DP','akui':'Pengakuan Tagihan','alokasi':'Alokasi DP','balik':'Pembalik'}[action]
            body+='<article class="asset-card"data-row-key="event:'+h(event)+'"><strong>'+h(label)+' · '+ui.money(int(amount))+'</strong><p>'+h(ui.day(day))+' · '+h(reference)+'</p>'
            if action=='akui':
                body+='<details><summary>Rincian Tagihan yang dibukukan</summary><p>Nomor pemasok '+h(snapshot.get('data',{}).get('nomor_tagihan',''))+'</p>'
                body+=tax_ui.details(snapshot,lambda code:account(record,code))
                for item in snapshot.get('data',{}).get('item',[]):
                    source=next((x for x in record['snapshot']['isian']['item']if x['id']==item['id']),None)
                    body+='<p>'+h(source['nama']if source else item['id'])+' · harga satuan Tagihan '+h(item['harga'])+' rupiah · akun '+account(record,item['akun_aset'])+'</p>'
                for unit in snapshot.get('basis_unit',[]):
                    asset=record.get('sumber',{}).get('aset',{}).get(str(unit['unit']))
                    body+='<p>'+('Aset <a href="/aset-tetap/'+h(asset[0])+'">'+h(asset[1])+' · '+h(asset[2])+'</a>'if asset else'Unit belum mempunyai nomor aset')+' · nilai aset '+ui.money(int(unit['basis']))+' · akun '+account(record,unit['akun_aset'])+'</p>'
                if snapshot.get('basis_unit'):body+='<details><summary>ID teknis unit</summary>'+''.join('<p>'+h(unit['unit'])+'</p>'for unit in snapshot['basis_unit'])+'</details>'
                body+='</details>'
            reversible=action!='balik'and str(event)not in inverses
            if action=='akui'and(record.get('settlement_history')or record.get('has_plan')):reversible=False
            if writable and reversible:body+=link(root+'/keuangan/balik?asal='+str(event),'Balik kejadian',secondary=True)
            body+='</article>'
        body+='</div>'
        state=record.get('paging',{}).get('event_page')
        if state:
            from .list_paging import controls
            body+=controls(root,state['page'],state['more'],count=state['count'],label='Kejadian keuangan',page_key='event_page')
        body+='<h3 id="riwayat-pembayaran">Pembayaran</h3><div data-list-items data-record-items>'
        for event,action,source,day,amount,reference,journal,snapshot in record['payments']:
            group=record.get('payment_groups',{}).get(str(event));payment_action=record.get('payment_actions',{}).get(str(event));single=record.get('payment_singles',{}).get(str(event))
            body+='<article class="asset-card"data-row-key="payment:'+h(event)+'"><strong>'+('Pembayaran'if action=='bayar'else'Pembalik pembayaran')+' · '+ui.money(int(amount))+'</strong><p>'+h(ui.day(day))+' · '+h(reference)+'</p>'
            if group:body+=link(group['detail_path'],group['number']+' · Pembayaran gabungan',secondary=True)
            if single:
                from .list_paging import size as list_size
                pay_page=record.get('paging',{}).get('pay_page',{}).get('page',1)
                suffix='?'+urlencode({'from':root+'?'+urlencode(dict(pay_page=pay_page,per_page=list_size()))+'#riwayat-pembayaran'})
                body+=link(single['detail_path']+suffix,'Buka pembayaran',secondary=True)
                if single['status']=='corrected':body+='<p>Dikoreksi · histori dan jurnal asal tetap.</p>'
                if writable and single['can_update']:body+=link(single['detail_path']+'/ubah'+suffix,'Ubah pembayaran',secondary=True)
                if writable and single['can_delete']:body+=link(single['detail_path']+'/hapus'+suffix,'Hapus pembayaran',secondary=True)
            if writable and not single and not group and action=='bayar'and str(event)not in inverses and(payment_action is None or payment_action['can_delete']):body+=link(root+'/keuangan/balik?asal='+str(event),'Balik pembayaran',secondary=True)
            if payment_action and not payment_action['can_delete']and payment_action.get('hold_reason'):body+='<p>'+h(payment_action['hold_reason'])+'</p>'
            body+='</article>'
        body+='</div>'
        state=record.get('paging',{}).get('pay_page')
        if state:
            from .list_paging import controls
            body+=controls(root,state['page'],state['more'],count=state['count'],label='Pembayaran',page_key='pay_page')
        if not record['events']and not record['payments']:body+='<p>Belum ada kejadian keuangan.</p>'
        body+='<p class="purchase-guard">Koreksi Tagihan yang memiliki riwayat alokasi, pembayaran atau rencana penyusutan belum didukung. Riwayat dan jurnal asal tetap tersimpan.</p></section>'
    body+='<section class="panel"><h2>Riwayat dokumen</h2><div data-list-items data-record-items>'
    for revision,action,status,actor,when,payload in record.get('versions',[]):
        body+='<article class="asset-card"data-row-key="version:'+str(revision)+'"><strong>Versi '+str(revision)+' · '+h(editor.ACTIONS.get(action,action))+'</strong><p>'+h(documents.STATES[status])+' · '+h(waktu_tampil(when))+' · oleh '+h(record.get('nama_pelaku',{}).get(actor,'Pengguna terdahulu'))+'</p></article>'
    body+='</div>'
    state=record.get('paging',{}).get('version_page')
    if state:
        from .list_paging import controls
        body+=controls(root,state['page'],state['more'],count=state['count'],label='Versi dokumen',page_key='version_page')
    return body+'</section>'


def finance_form(record,action,values,options,*,error='',snapshot=None,uncertain=False):
    blocked=bool(options.get('defaults_error'))and not uncertain
    root=path(record);labels=dict(dp='Catat DP',akui='Catat Tagihan',alokasi='Alokasikan DP',bayar='Catat Pembayaran',balik='Balik kejadian')
    body=nav('tagihan',record['id'])+'<section class="panel purchase-workflow"><h2>'+labels[action]+' · '+h(record['nomor'])+'</h2>'
    if error:body+='<p role="alert">'+h(error)+'</p>'
    if uncertain:body+=ui.recovery(domain.BASE+'/status/'+values['permintaan'])
    if action=='balik'and record.get('reversal_source'):
        source=record['reversal_source']
        body+='<div class="asset-readonly"><strong>Koreksi pencatatan: '+h(source['label'])+'</strong><p>'+h(source['reference'])+' · '+h(ui.day(source['date']))+' · '+ui.money(int(source['amount']))+'</p><p>Jurnal sumber tetap tercatat; pembalik memakai tanggal asal. Ini bukan pencatatan refund uang yang benar-benar terjadi pada tanggal lain.</p></div>'
    body+=DATE_STYLE+tax_ui.STYLE+ui.form_open(root+'/keuangan/'+action,uncertain).replace('<form ', '<form data-purchase-finance data-default-blocked="'+('1'if blocked else'0')+'" data-action="'+h(action)+'" ',1)
    for key in domain.CONTROL:body+=hidden(key,values.get(key,''))
    body+='<fieldset'+(' disabled'if uncertain or blocked else'')+'><div class="purchase-fields">'
    names=dict(tanggal='Tanggal kejadian',tanggal_tagihan='Tanggal faktur pemasok',nomor_tagihan='Nomor faktur pemasok',jumlah='Jumlah (Rp)',bukti='Referensi / bukti')
    for key in domain.FINANCE_FIELDS[action]:
        if key=='konfirmasi_ppn':continue
        value=values.get(key,'')
        if key in('tanggal','tanggal_tagihan'):body+=date_field(key,names[key],value,prefix='purchase-'+key,help_id='purchase-date-help')
        elif key=='penerimaan':body+=hidden(key,value)
        elif key in('akun_dp','akun_utang'):
            label={'akun_dp':'Akun uang muka pemasok','akun_utang':'Akun utang pemasok'}[key]
            choices=options.get('dp'if key=='akun_dp'else'utang',[])
            description=next((x['label']for x in choices if x['value']==value),value or'Belum ditetapkan')
            body+=hidden(key,value)+'<div class="purchase-default"><span>'+h(label)+'</span><p>'+h(description)+'</p><small>Default perusahaan · tidak diubah pada transaksi ini</small></div>'
        elif key.startswith('akun_'):body+=select(key,{'akun_dp':'Akun uang muka pemasok','akun_utang':'Akun utang pemasok','akun_kas':'Rekening pembayaran'}[key],options[key.removeprefix('akun_')if key!='akun_utang'else'utang'],value)
        elif key=='dp_sumber':
            picker=ui.lookup(key,'Sumber DP',options[key]['items'],value).replace('data-kind="dp_sumber"','data-kind="dp_sumber" data-document="'+h(record['id'])+'"')
            picker=picker.replace('>Sebelumnya<','>Pilihan DP sebelumnya<').replace('>Berikutnya<','>Pilihan DP berikutnya<')
            if not options[key]['more']:picker=picker.replace('data-lookup-next>','data-lookup-next disabled>')
            body+=picker
        else:body+=field(key,names[key],value,attrs='inputmode="decimal"'if key=='jumlah'else'')
    body+='</div><p id="purchase-date-help">Tanggal, bulan, tahun. Tanggal sumber tidak digeser otomatis.</p>'
    if action=='akui':
        body+='<h3>Harga Tagihan dan akun setiap barang</h3><p>Pilih akun aset yang berbeda dari akun uang muka dan utang. Setiap unit yang diakui akan memiliki identitas aset sendiri saat Simpan berhasil. Harga di bawah mengikuti faktur pemasok; rincian komersial asal tetap tersimpan.</p>'
        for n,row in enumerate(record['snapshot']['isian']['item']):
            given=values.get('items',[])[n]if n<len(values.get('items',[]))else dict(id=row['id'],harga=row['harga'],akun_aset='')
            body+='<fieldset class="purchase-line"><legend>'+h(row['nama'])+' · '+h(row['jumlah']+' '+row['satuan'])+'</legend>'+hidden('item.'+str(n)+'.id',given['id'])+'<div class="purchase-fields">'+field('item.'+str(n)+'.harga','Harga satuan Tagihan (Rp)',given['harga'],attrs='inputmode="decimal"')+select('item.'+str(n)+'.akun_aset','Akun aset tetap',options['aset'],given['akun_aset'])+'</div>'+tax_ui.item_fields(n,given,options.get('taxes',{}),ready=options.get('ppn_ready',False))+'</fieldset>'
        if options.get('ppn_ready')or any(x.get('mode_pajak','tanpa_pajak')!='tanpa_pajak'for x in values.get('items',[])):
            body+=tax_ui.confirmation(values.get('konfirmasi_ppn',''),required=any(x.get('mode_pajak','tanpa_pajak')!='tanpa_pajak'for x in values.get('items',[])))
        body+='<p class="purchase-guard">Untuk Tagihan ber-PPN, tanggal faktur pemasok harus sama dengan tanggal pengakuan. Penerimaan boleh lebih awal; isi tanggal kejadian sebenarnya. Tagihan tanpa PPN tetap mengikuti aturan yang sudah ada.</p>'
    body+='</fieldset><section class="impact" aria-live="polite"><h2>Dampak sebelum Simpan</h2>'
    if snapshot:
        body+='<p>Jumlah '+ui.money(int(snapshot['jumlah']))+' · '+h(ui.day(snapshot['tanggal']))+'</p>'
        if action=='akui'and tax_ui.has_snapshot(snapshot):body+=tax_ui.details(snapshot)
        elif action=='bayar'or snapshot.get('akun_utang'):
            body+='<p>Sisa utang '+ui.money(int(snapshot['sisa_sebelum']))+' → '+ui.money(int(snapshot['sisa_sesudah']))+'</p>'
        elif action=='akui':body+='<p>Mendaftarkan '+str(len(snapshot['basis_unit']))+' unit aset. Nilai aset dan utang bertambah '+ui.money(int(snapshot['jumlah']))+'. Kas tidak berubah.</p>'
        elif snapshot.get('debit')and snapshot.get('kredit'):body+='<p>Debit '+h(snapshot['debit'])+' / Kredit '+h(snapshot['kredit'])+'</p>'
        else:body+='<p>Membalik pengakuan dan jurnal unit terkait; jurnal asal tetap tercatat. Tidak mengubah kas.</p>'
    else:body+='<p>Lengkapi isian untuk menampilkan dampak. Simpan memvalidasi saldo, tanggal dan akun sebelum membukukan satu kali.</p>'
    body+='</section>'
    if not uncertain:body+='<noscript><button class="secondary"type="submit"name="tindakan"value="pratinjau"'+(' disabled'if blocked else'')+'>Periksa dampak tanpa menyimpan</button></noscript>'
    body+='<div class="purchase-actions"><button type="submit"name="tindakan"value="simpan"'+(' disabled'if blocked else'')+'>'+('Kirim ulang permintaan yang sama'if uncertain else'Simpan')+'</button>'+cancel(root+'?tab=tagihan')+'</div>'
    if uncertain:
        keys=tuple(dict.fromkeys((*domain.FINANCE_FIELDS[action],'konfirmasi_ppn')))if action=='akui'else domain.FINANCE_FIELDS[action]
        for key in keys:body+=hidden(key,values.get(key,''))
        for n,row in enumerate(values.get('items',[])):
            for key,value in row.items():body+=hidden('item.'+str(n)+'.'+key,value)
    return body+'</form></section>'+DATE_SCRIPT+FINANCE_SCRIPT+(ui.LOOKUP_SCRIPT if not uncertain else'')


def receipt_form(record,values,*,error='',uncertain=False):
    root=path(record);body=nav('penerimaan',record['id'])+'<section class="panel purchase-workflow"><h2>Penerimaan · '+h(record['nomor'])+'</h2>'
    if error:body+='<p role="alert">'+h(error)+'</p>'
    if uncertain:body+=ui.recovery(domain.BASE+'/status/'+values['permintaan'])
    body+=DATE_STYLE+ui.form_open(root+'/penerimaan',uncertain)
    for key in domain.CONTROL+('tindakan_penerimaan','revisi_dokumen','revisi_penerimaan'):body+=hidden(key,values.get(key,''))
    body+='<button type="submit" name="aksi" value="simpan" hidden aria-hidden="true" tabindex="-1">Simpan</button>'
    body+='<fieldset'+(' disabled'if uncertain else'')+'><div class="purchase-fields">'
    for key,label in(('tanggal','Tanggal diterima'),('tanggal_penguasaan','Tanggal mulai dikuasai')):body+=date_field(key,label,values.get(key,''),prefix='receipt-'+key,help_id='receipt-date-help')
    body+=field('nomor_bukti','Nomor bukti penerimaan',values.get('nomor_bukti',''),limit=120)+field('referensi','Referensi (opsional)',values.get('referensi',''),required=False)
    body+='</div><p id="receipt-date-help">Tanggal, bulan, tahun. Isi tanggal kejadian yang sebenarnya.</p><p>Rincian ini adalah rencana unit yang diterima. Setelah penerimaan tersimpan, verifikasi dasar biaya dan akun untuk mengakui aset saat serah terima. Faktur tidak dibuat otomatis.</p>'
    for n,unit in enumerate(values['items']):
        source=next((x for x in record['snapshot']['isian']['item']if x['id']==unit['item']),None)
        body+='<fieldset class="purchase-line"><legend>Unit '+str(n+1)+' · '+h(source['nama']if source else'Periksa sumber barang')+'</legend>'+hidden('item.'+str(n)+'.id',unit['id'])+hidden('item.'+str(n)+'.item',unit['item'])+'<div class="purchase-fields">'
        for key,label,required,limit in(('jumlah','Jumlah pada dokumen sumber',True,24),('serial','Nomor seri (opsional)',False,160),('lokasi','Lokasi (opsional)',False,240)):
            body+=field('item.'+str(n)+'.'+key,label,unit.get(key,''),required=required,limit=limit,attrs='inputmode="decimal"'if key=='jumlah'else'')
        body+='</div><button class="secondary"type="submit"name="aksi"value="hapus_unit.'+str(n)+'"formnovalidate'+(' disabled'if len(values['items'])==1 else'')+'>Hapus unit '+str(n+1)+'</button></fieldset>'
    body+='<div class="purchase-actions">'+''.join('<button class="secondary"type="submit"name="aksi"value="tambah_unit.'+h(x['id'])+'"formnovalidate>Tambah unit '+h(x['nama'])+'</button>'for x in record['snapshot']['isian']['item'])+'</div><p>Jumlah dan satuan dokumen tetap. Atur rincian unit fisik di sini; total jumlah unit pada setiap barang harus sama dengan dokumen sumber.</p>'
    body+='<label><input style="width:auto;min-height:20px"type="checkbox"name="penguasaan"value="terverifikasi"required'+(' checked'if values.get('penguasaan')=='terverifikasi'else'')+'> Saya mengonfirmasi barang diterima dan penguasaan sesuai bukti.</label><p class="purchase-guard">Saat ini penerimaan harus mencakup seluruh jumlah dokumen. Penerimaan sebagian ditahan dan tidak akan dibulatkan menjadi seluruh jumlah.</p></fieldset><div class="purchase-actions"><button type="submit"name="aksi"value="simpan">'+('Kirim ulang permintaan yang sama'if uncertain else'Simpan Penerimaan')+'</button>'+cancel(root+'?tab=penerimaan')+'</div>'
    if uncertain:
        for key in('tanggal','tanggal_penguasaan','nomor_bukti','referensi','penguasaan'):body+=hidden(key,values.get(key,''))
        for n,row in enumerate(values['items']):
            for key,value in row.items():body+=hidden('item.'+str(n)+'.'+key,value)
    return body+'</form></section>'+DATE_SCRIPT


FINANCE_SCRIPT=r'''<script>(()=>{for(const form of document.querySelectorAll('[data-purchase-finance]')){
 if(form.dataset.ready||form.dataset.uncertain==='1'||form.dataset.defaultBlocked==='1')continue;form.dataset.ready='1';
 const target=form.querySelector('.impact'),fingerprint=form.elements.fingerprint;let timer,controller,version=0;
 function text(tag,value){const e=document.createElement(tag);e.textContent=value;return e;}
 function money(v){const n=BigInt(String(v)),a=n<0n?-n:n;return(n<0n?'−':'')+'Rp'+new Intl.NumberFormat('id-ID').format(a/100n)+(a%100n?','+String(a%100n).padStart(2,'0'):'');}
 async function calculate(token){controller?.abort();controller=new AbortController();const body=new URLSearchParams(new FormData(form));body.set('fingerprint','');
  try{const r=await fetch(form.action+'/pratinjau',{method:'POST',body,credentials:'same-origin',cache:'no-store',signal:controller.signal,headers:{Accept:'application/json'}}),data=await r.json();if(token!==version)return;
   target.replaceChildren(text('h2','Dampak sebelum Simpan'));if(!r.ok){fingerprint.value='';target.append(text('p',data.error||'Periksa isian untuk menampilkan dampak.'));return;}
   const s=data.snapshot;if(typeof data.fingerprint!=='string'||!/^[a-f0-9]{64}$/.test(data.fingerprint))throw Error('shape');fingerprint.value=data.fingerprint;
   target.append(text('p','Jumlah '+money(s.jumlah)));
   if(form.dataset.action==='akui'&&appendAssetTaxSummary(s)){}
   else if(s.sisa_sebelum!==undefined)target.append(text('p','Sisa utang '+money(s.sisa_sebelum)+' → '+money(s.sisa_sesudah)));
   else if(form.dataset.action==='akui')target.append(text('p','Mendaftarkan '+s.basis_unit.length+' unit aset. Nilai aset dan utang bertambah '+money(s.jumlah)+'. Kas tidak berubah.'));
   else if(s.debit&&s.kredit)target.append(text('p','Debit '+s.debit+' / Kredit '+s.kredit));
   else target.append(text('p','Membalik kejadian sumber; jurnal asal tetap tercatat.'));
  }catch(e){if(token===version&&!controller.signal.aborted){fingerprint.value='';target.replaceChildren(text('h2','Dampak sebelum Simpan'),text('p','Dampak belum dapat dimuat. Isian tetap; Simpan tetap melakukan validasi lengkap.'));}}
 }
 function schedule(event){if(event?.target?.matches('[data-asset-tax-mode]'))syncAssetTax(true);fingerprint.value='';controller?.abort();clearTimeout(timer);const token=++version;target.replaceChildren(text('h2','Dampak sebelum Simpan'),text('p','Menghitung dampak isian terbaru…'));timer=setTimeout(()=>calculate(token),300);}
 form.addEventListener('input',schedule);form.addEventListener('change',schedule);form.addEventListener('submit',()=>{controller?.abort();clearTimeout(timer);version++;});
 addEventListener('pagehide',()=>{controller?.abort();clearTimeout(timer);version++;});syncAssetTax();schedule();
__ASSET_TAX_HELPERS__
}})();</script>'''.replace('__ASSET_TAX_HELPERS__',tax_ui.JS)


TAB_SCRIPT=r'''<script>(()=>{for(const n of document.querySelectorAll('.purchase-tabs')){
 if(n.dataset.activeVisible)continue;n.dataset.activeVisible='1';
 const show=()=>{const a=n.querySelector('[aria-current=page]');if(!a||n.scrollWidth<=n.clientWidth)return;const box=n.getBoundingClientRect(),r=a.getBoundingClientRect();if(r.left<box.left||r.right>box.right)n.scrollLeft+=r.left-box.left-(n.clientWidth-r.width)/2;};
 requestAnimationFrame(show);addEventListener('resize',show);
}})();</script>'''
