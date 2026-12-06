"""Customer advances are liabilities, separate from non-posting sales orders.

This first contract accepts only orders without any VAT instruction. It neither
classifies the company's tax status nor issues a fiscal invoice.
"""
from decimal import Decimal
import os
from .penawaran import Invalid, text, ident, number, normalized_number
from .isian_tanggal import parse as parse_date
BASE='/penjualan/pemesanan'
MAX_MINOR=100000000000000
FIELDS={'tanggal','rekening','akun_uang_muka','jumlah','referensi'}
ACTIONS={'terima','ubah','hapus'}
TAX_BLOCKED='DP untuk pesanan dengan instruksi pajak belum didukung. Instruksi pajak pesanan tetap disimpan.'

def enabled():return os.environ.get('LAJUR_DP_PEMESANAN_ENABLED')=='1'

def normalize_input(raw):
    if type(raw)is not dict or set(raw)!=FIELDS:
        raise Invalid('dokumen','Periksa kelengkapan isian DP.')
    if type(raw['tanggal'])is not str:raise Invalid('tanggal','Gunakan tanggal-bulan-tahun yang sah.')
    try:day=parse_date(raw['tanggal'])
    except(ValueError,TypeError):raise Invalid('tanggal','Gunakan tanggal-bulan-tahun yang sah.')from None
    amount=number(raw['jumlah'],'jumlah DP',2,Decimal(MAX_MINOR)/100,positive=True)
    return dict(tanggal=day.isoformat(),rekening=text(raw['rekening'],'rekening penerimaan',24,required=True),
        akun_uang_muka=text(raw['akun_uang_muka'],'akun uang muka pelanggan',24,required=True),
        jumlah=normalized_number(amount),referensi=text(raw['referensi'],'referensi',160))

def amount_minor(value):
    """No binary float, implicit rounding, or integer/rupiah ambiguity."""
    return int(number(value,'jumlah DP',2,Decimal(MAX_MINOR)/100,positive=True)*100)

def amount_input(minor):
    if type(minor)is bool or not isinstance(minor,(int,Decimal))or Decimal(minor)!=Decimal(minor).to_integral_value()or not 0<=minor<=MAX_MINOR:
        raise Invalid('jumlah','Nominal DP dalam unit terkecil tidak sah.')
    return normalized_number(Decimal(minor)/100)

def tax_blocked(order):
    snap=order.get('snapshot',{})
    raw=snap.get('isian')
    # Missing or contradictory commercial evidence is not permission to post a
    # supposedly untaxed advance. Backend SQL repeats this rule under lock.
    if type(raw)is not dict or type(raw.get('harga_termasuk_pajak'))is not bool or raw['harga_termasuk_pajak']:
        return True
    rows=raw.get('item');calculated=snap.get('item')
    if not isinstance(rows,list)or not rows or not isinstance(calculated,list)or len(rows)!=len(calculated):return True
    if any(type(row)is not dict or row.get('versi_ppn')!=''for row in rows):return True
    if any(type(row)is not dict or row.get('pajak','missing')is not None for row in calculated):return True
    return snap.get('ppn_minor')!=0
