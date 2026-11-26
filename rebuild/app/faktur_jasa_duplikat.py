"""An invoice copy is an unsaved template, never a copy of ledger events."""
from copy import deepcopy
from html import escape


FIELDS={'produk','rev','qty','harga','mode_ppn','versi_ppn'}


def values(row,today):
    return dict(pelanggan=str(row[2]),tanggal=today.isoformat(),jatuh_tempo=today.isoformat(),ref='',
                items=[{k:deepcopy(v) for k,v in item.items() if k in FIELDS} for item in row[7]])


def actions(ident,*,draft=False,correction=False,reason='',historical=False):
    label='Duplikat versi tersimpan' if draft else 'Duplikat faktur'
    return (STYLE+'<div class="invoice-actions" role="group" aria-label="Aksi faktur">'
            +(f'<a class="invoice-primary" href="/penjualan/{ident}/koreksi">Koreksi faktur</a>' if correction else '')
            +f'<a class="invoice-outline" href="/penjualan/{ident}/duplikat">{label}</a>'
            +(f'<a href="/penjualan/{ident}#riwayat-penerimaan">Riwayat penerimaan</a>' if not draft else '')+'</div>'
            +('<p class="muted">Duplikat memakai versi tersimpan; perubahan yang belum disimpan tidak ikut disalin.</p>' if draft else
              '<p class="muted">'+escape(reason)+' Hapus faktur belum tersedia. Koreksi penerimaan dilakukan pada pembayaran terkait di riwayat.</p>' if reason else
              '<p class="muted">Hapus faktur belum tersedia. Koreksi penerimaan dilakukan pada pembayaran terkait di riwayat.</p>' if correction else
              '<p class="muted">Koreksi faktur dan Hapus faktur belum tersedia. Koreksi penerimaan dilakukan pada pembayaran terkait di riwayat.</p>'))


def notice(source,number=''):
    label=escape(number or 'faktur sumber')
    return (STYLE+'<section class="invoice-copy-notice" aria-label="Salinan faktur belum disimpan">'
            '<h2>Duplikat faktur jasa · belum disimpan</h2>'
            f'<p>Salinan dari <a href="/penjualan/{source}">{label}</a>. Periksa pelanggan, jasa, harga dan pajak untuk transaksi baru.</p>'
            '<p>Tanggal dan jatuh tempo memakai hari ini; referensi dikosongkan. Nomor baru dibuat saat Simpan draf. '
            'Pembayaran, status pelunasan dan jurnal sumber tidak disalin.</p></section>')


STYLE='''<style>
.invoice-actions{display:flex;align-items:center;flex-wrap:wrap;gap:12px;margin:16px 0}
.invoice-actions a,.invoice-cancel{display:inline-flex;align-items:center;min-height:44px}
.invoice-actions .invoice-outline{border:1px solid #a4bcaf;border-radius:9px;padding:9px 14px;text-decoration:none;font-weight:650}
.invoice-actions .invoice-primary{background:#244f37;color:#fff;border-radius:9px;padding:9px 14px;text-decoration:none;font-weight:650}
.invoice-copy-notice{background:#edf4ef;border:1px solid #d5e1d8;border-radius:12px;padding:18px 22px;margin:16px 0;overflow-wrap:anywhere}
.invoice-copy-notice h2{font-size:18px;margin:0 0 8px}.invoice-copy-notice p{margin:8px 0}
.invoice-summary{overflow-wrap:anywhere}
@media(max-width:480px){.invoice-copy-notice{padding:16px}.invoice-actions{align-items:flex-start}}
</style>'''
