"""Bounded, company-scoped settlement reads. No adoption or writes on GET."""
from copy import deepcopy
from decimal import Decimal
from uuid import uuid4
from . import tagihan47 as dispatch, tagihan47_read as invoices, penjualan47_api as api
from . import pemesanan_read as orders, dp_pemesanan_read as legacy_dp
from . import list_paging as paging
from .penjualan_kontrak47 import Invalid, BASE
from .tampilan_tanggal import hari_ini

KINDS={'penerimaan','uang_muka','alokasi','retur','refund'}
SLUG={'penerimaan':'penerimaan','uang_muka':'uang-muka','alokasi':'alokasi-dp','retur':'retur','refund':'refund'}
LABEL={'penerimaan':'Penerimaan Pembayaran','uang_muka':'Uang Muka','alokasi':'Perhitungan DP','retur':'Retur Barang','refund':'Pengembalian Uang'}


def source(conn,kind,root,revision=None):
    if kind not in KINDS:raise Invalid('jenis','Jenis transaksi tidak sah.')
    if revision is not None and dispatch.revision(revision)<1:raise Invalid('versi','Versi transaksi harus lebih dari nol.')
    return api.request(conn,'posisi_aksi_penjualan53',dict(jenis=kind,akar=dispatch.ident(root),versi=revision))


def fund(conn,root,version=None):
    return api.request(conn,'posisi_dana_penjualan53',dict(sumber=dispatch.ident(root,'sumber'),versi=dispatch.ident(version,'versi')if version else None))


def is_legacy_dp(conn,order,root):
    return conn.execute('SELECT EXISTS(SELECT FROM lajur.dp_pemesanan45 WHERE pesanan_id=%s AND id=%s)',(dispatch.ident(order),dispatch.ident(root))).fetchone()==(True,)


def order(conn,ident):
    record=orders.source(conn,dispatch.ident(ident,'pesanan'))
    if not record:raise Invalid('pesanan','Pesanan tidak tersedia di perusahaan ini.')
    record=deepcopy(record);snap=record.get('snapshot')or{}
    label=(snap.get('pelanggan')or{}).get('nama')or'Pelanggan belum tersedia'
    record.update(item=deepcopy(snap.get('item')or[]),pelanggan_label=label,
        order=dict(id=str(record['id']),revisi=record['revisi'],nomor=record['nomor'],pelanggan_label=label,url='/penjualan/pemesanan/'+str(record['id'])))
    # No gross capacity is invented from a tax-exclusive order estimate.
    # The locked DP preview supplies the exact remaining NET/GROSS budget.
    return record


def invoice(conn,root):
    value=invoices.source(conn,dispatch.ident(root,'tagihan'))
    if not value:raise Invalid('tagihan','Tagihan tidak tersedia di perusahaan ini.')
    return value


def parent(conn,kind,context):
    if kind=='uang_muka':return order(conn,context['pesanan'])
    if context.get('tagihan'):return invoice(conn,context['tagihan'])
    return {}


def funds(conn,invoice_id,page=1):
    rows=api.request(conn,'daftar_dana_tagihan53',dict(tagihan=dispatch.ident(invoice_id),page=page,limit=40))
    return dict(items=[dict(value=str(r['id']),label=str(r['nomor']),data=dict(versi=str(r['peristiwa_id']),tersedia_minor=r['tersedia_minor']))for r in rows[:40]],more=len(rows)>40,page=page)


def return_sources(conn,invoice_id):
    return api.request(conn,'sumber_retur_tagihan53',dict(tagihan=dispatch.ident(invoice_id)))


def options(conn,kind,values,context,record):
    result=legacy_dp.options(conn,values);result['kredit']=result['uang_muka']
    if kind=='alokasi':
        result['dp']=funds(conn,context['tagihan'])
        if values.get('sumber_dana'):
            chosen=fund(conn,values['sumber_dana'],values['versi_dana'])
            if str(chosen['pesanan_id'])!=str(record.get('pesanan_id'))or str(chosen['pelanggan_id'])!=str(record.get('pelanggan_id')):
                raise Invalid('sumber_dana','DP harus berasal dari pesanan dan pelanggan yang sama dengan tagihan.')
            if not any(x['value']==str(chosen['id'])for x in result['dp']['items']):
                result['dp']['items'].insert(0,dict(value=str(chosen['id']),label=chosen['nomor'],data=dict(versi=str(chosen['peristiwa_id']),tersedia_minor=chosen['tersedia_minor'])))
    if kind=='retur':
        sources=return_sources(conn,context['tagihan']);entries=[];tax_required=False
        for row in sources:
            master=(row.get('item_snapshot')or{}).get('master')or(row.get('snapshot')or{}).get('master')or{}
            name=master.get('nama')or'Barang sumber'
            entries.append(dict(value=str(row['value']),label=name+' · tersedia '+str(row['jumlah_tersisa'])+' '+str(row.get('satuan')or''),data=row))
            tax=row.get('pajak')or{}
            tax_required=tax_required or bool(tax and tax.get('perlakuan')!='tanpa_pajak')
        result['sumber']=entries;result['requires_tax_document']=tax_required
        warehouses=invoices.choices(conn,'gudang')['items']
        selected={str(row.get('gudang'))for row in values.get('raw',{}).get('item',[])if row.get('gudang')}
        known={str(row['value']):row for row in warehouses}
        for ident in selected:
            for row in invoices.choices(conn,'gudang',selected=(ident,))['items']:known[str(row['value'])]=row
        result['gudang']=list(known.values())
    return result


def initial(active,request,kind,context,record,*,old=None,refund_source=None):
    day=hari_ini().isoformat();raw={}
    if old:
        raw=deepcopy(old['isian'])
    elif kind in('penerimaan','uang_muka'):
        raw=dict(tanggal=day,referensi='',rekening='',jumlah='',alokasi_item=[dict(item=str(record['item'][0]['id'])if len(record.get('item')or[])==1 else'',jumlah='')])
        if kind=='uang_muka':raw['akun_uang_muka']=''
    elif kind=='alokasi':raw=dict(tanggal=day,referensi='',alokasi_item=[dict(item='',jumlah='')])
    elif kind=='retur':raw=dict(tanggal=day,alasan='',akun_kredit='',referensi_pajak='',tanggal_pajak='',dokumen_pajak_sah=False,item=[dict(sumber='',jumlah='',gudang='',kondisi='layak_jual')])
    elif kind=='refund':raw=dict(tanggal=day,referensi='',rekening='',jumlah='',sumber=str(refund_source['id']),versi=str(refund_source['peristiwa_id']))
    values=dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),revisi=str(old['revisi'])if old else'0',fingerprint='',aksi='simpan',raw=raw)
    if kind=='uang_muka':values.update(pesanan=str(context['pesanan']),order_revisi=str(context['versi_pesanan']))
    if kind=='alokasi':values.update(sumber_dana=str(context.get('sumber_dana')or''),versi_dana=str(context.get('versi_dana')or''))
    if kind=='refund':values['jenis_sumber']=context['jenis_sumber']
    return values


def versions(conn,root,page=1):
    rows=conn.execute('SELECT id,revisi,aksi,tanggal,waktu,pengguna_id FROM lajur.peristiwa_penjualan47 WHERE akar_id=%s ORDER BY revisi DESC LIMIT %s OFFSET %s',(dispatch.ident(root),paging.size()+1,paging.offset(page))).fetchall()
    return[dict(zip(('id','revisi','aksi','tanggal','waktu','pengguna_id'),r,strict=True))for r in rows]


def journals(conn,event,page=1):
    rows=conn.execute("SELECT j.id,n.nomor,k.kaki,j.tanggal,k.asal_jurnal_id FROM lajur.kaki_jurnal_penjualan47 k JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(k.perusahaan_id,k.jurnal_id)LEFT JOIN lajur.nomor_jurnal37 n ON(n.perusahaan_id,n.jurnal_id)=(j.perusahaan_id,j.id)WHERE k.peristiwa_id=%s ORDER BY k.kaki,j.id LIMIT %s OFFSET %s",(dispatch.ident(event),paging.size()+1,paging.offset(page))).fetchall()
    return[dict(zip(('id','nomor','kaki','tanggal','asal_jurnal_id'),r,strict=True))for r in rows]


def impact(kind,snapshot,*,old=None,record=None,fund_before=None):
    """Display aliases over canonical values; never used as writer input/hash."""
    value=deepcopy(snapshot);record=record or{};old_amount=(old or{}).get('rincian',{}).get('total_minor',0)
    if kind=='alokasi':
        current=fund_before or value.get('sumber')or{}
        if current.get('tersedia_minor')is not None:
            value['sesudah']=dict(tersedia_minor=int(current['tersedia_minor'])+int(old_amount)-int(value['total_minor']))
            if record.get('sisa_minor')is not None:value['sesudah']['sisa_minor']=int(record['sisa_minor'])+int(old_amount)-int(value['total_minor'])
            value['sumber']=current
    if kind=='refund'and fund_before and fund_before.get('tersedia_minor')is not None:
        value['sebelum']=dict(tersedia_minor=fund_before['tersedia_minor'])
        value['sesudah']=dict(tersedia_minor=int(fund_before['tersedia_minor'])+int(old_amount)-int(value['total_minor']))
    return value
