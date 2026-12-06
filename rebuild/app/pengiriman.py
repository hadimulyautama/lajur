"""Delivered goods from an immutable sales-order item; never dispatch alone.

PostgreSQL owns remaining fulfilment, source-value allocation, stock cost and
canonical journals. A commercial order or customer advance is not recognition.
"""
from decimal import Decimal
import os
from .penawaran import Invalid,text,ident,number,normalized_number
from .isian_tanggal import parse as parse_date
from .dp_pemesanan import tax_blocked as _legacy_tax_blocked
BASE='/penjualan/pengiriman'
MAX_MINOR=100000000000000
FIELDS={'tanggal','jatuh_tempo','gudang','item','jumlah','akun_belum_tagih','akun_pendapatan','referensi','serah_terima'}
ACTIONS={'buat','ubah','hapus'}
SCOPE='Tahap ini hanya untuk barang yang sudah diterima pelanggan, kendali berpindah, dan hak tagih tanpa syarat timbul pada tanggal penyerahan yang sama. Barang yang masih milik perusahaan dalam perjalanan belum termasuk.'
TAX_BLOCKED='Pengiriman pesanan dengan instruksi pajak belum didukung pada tahap ini. Instruksi pajak sumber tetap disimpan.'
TAX_SOURCE_INVALID='Instruksi pajak sumber belum lengkap atau tidak cocok dengan item pesanan. Buka kembali versi pesanan yang sah; tidak ada perubahan disimpan.'

def enabled():return os.environ.get('LAJUR_PENGIRIMAN_ENABLED')=='1'


def tax_blocked(order,*,successor_ready=False):
    """Only a server-verified complete package can remove the legacy tax block.

    This is a form-availability check, not a tax classification or a posting
    authorisation. SQL54 recalculates legal/current catalogue data under lock.
    A flag copied into a document cannot substitute for the verified argument.
    """
    if type(order)is not dict:return True
    if successor_ready is not True:return _legacy_tax_blocked(order)
    snapshot=order.get('snapshot');raw=snapshot.get('isian')if type(snapshot)is dict else None
    if type(raw)is not dict or type(raw.get('harga_termasuk_pajak'))is not bool:return True
    rows=raw.get('item');calculated=snapshot.get('item')
    if type(rows)is not list or type(calculated)is not list or not 1<=len(rows)<=40 or len(rows)!=len(calculated):return True
    if any(type(row)is not dict or type(row.get('id'))is not str for row in rows+calculated):return True
    ids=[row['id']for row in rows];computed={row['id']:row for row in calculated}
    if len(set(ids))!=len(ids)or len(computed)!=len(ids)or set(ids)!=set(computed):return True
    for row in rows:
        version=row.get('versi_ppn');tax=computed[row['id']].get('pajak','missing')
        if type(version)is not str or(version==''and tax is not None)or(version!=''and type(tax)is not dict):return True
    return False

def _day(value,field):
    try:
        if type(value)is not str:raise ValueError()
        return parse_date(value)
    except(ValueError,TypeError):raise Invalid(field,'Isi tanggal-bulan-tahun yang sah.')from None

def normalize_input(raw):
    if type(raw)is not dict or set(raw)!=FIELDS:
        raise Invalid('dokumen','Periksa kelengkapan isian Pengiriman.')
    day=_day(raw['tanggal'],'tanggal');due=_day(raw['jatuh_tempo'],'jatuh_tempo')
    if due<day:raise Invalid('jatuh_tempo','Jatuh tempo tidak boleh sebelum tanggal penyerahan.')
    if raw['serah_terima']!='ya':
        raise Invalid('serah_terima','Pastikan barang sudah diterima pelanggan, kendali berpindah dan hak tagih tanpa syarat telah timbul. Pengiriman dalam perjalanan belum termasuk.')
    try:quantity=number(raw['jumlah'],'jumlah kirim',6,Decimal('1000000000'),positive=True)
    except Invalid as exc:raise Invalid('jumlah',str(exc))from None
    return dict(tanggal=day.isoformat(),jatuh_tempo=due.isoformat(),gudang=ident(raw['gudang'],'gudang'),
        item=ident(raw['item'],'item'),jumlah=normalized_number(quantity),
        akun_belum_tagih=text(raw['akun_belum_tagih'],'akun piutang belum ditagih',24,required=True),
        akun_pendapatan=text(raw['akun_pendapatan'],'akun pendapatan',24,required=True),
        referensi=text(raw['referensi'],'referensi',160),serah_terima='ya')

def quantity_text(value):
    amount=number(str(value),'jumlah',6,Decimal('1000000000'))
    return normalized_number(amount)
