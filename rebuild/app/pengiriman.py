"""Delivered goods from an immutable sales-order item; never dispatch alone.

PostgreSQL owns remaining fulfilment, source-value allocation, stock cost and
canonical journals. A commercial order or customer advance is not recognition.
"""
from decimal import Decimal
import os
from .penawaran import Invalid,text,ident,number,normalized_number
from .isian_tanggal import parse as parse_date
from .dp_pemesanan import tax_blocked
BASE='/penjualan/pengiriman'
MAX_MINOR=100000000000000
FIELDS={'tanggal','jatuh_tempo','gudang','item','jumlah','akun_belum_tagih','akun_pendapatan','referensi','serah_terima'}
ACTIONS={'buat','ubah','hapus'}
SCOPE='Tahap ini hanya untuk barang yang sudah diterima pelanggan, kendali berpindah, dan hak tagih tanpa syarat timbul pada tanggal penyerahan yang sama. Barang yang masih milik perusahaan dalam perjalanan belum termasuk.'
TAX_BLOCKED='Pengiriman pesanan dengan instruksi pajak belum didukung pada tahap ini. Instruksi pajak sumber tetap disimpan.'

def enabled():return os.environ.get('LAJUR_PENGIRIMAN_ENABLED')=='1'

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
