"""A duplicate is an unsaved input template; it is never a ledger/payment copy."""
from .tampilan_tanggal import tanggal_tampil
from copy import deepcopy
from html import escape
from uuid import UUID
from .dokumen_biaya import FIELDS, OPTIONAL_FIELDS


def salin_isian(row, today):
    items = [{key: deepcopy(value) for key,value in item.items() if key in FIELDS | OPTIONAL_FIELDS}
             for item in row[3]]
    for item in items:
        # Fresh payment/billing instructions must be chosen for the new expense.
        item['akun_kas'] = ''
        item['jatuh_tempo'] = ''
    return dict(nomor='',tanggal=today.isoformat(),referensi='',items=items)


def sumber_id(raw):
    try:
        return UUID(raw) if isinstance(raw,str) and len(raw)<=36 else None
    except ValueError:
        return None


def actions(ident=None, *, draft=False, historical=False):
    clone = (f'<a class="biaya-outline" href="/biaya/dokumen/{ident}/duplikat">'
             + ('Duplikat versi tersimpan' if draft else 'Duplikat versi ini' if historical else 'Duplikat biaya') + '</a>') if ident else ''
    help_ = '<p class="muted">Duplikat menyalin versi tersimpan; perubahan layar yang belum disimpan tidak ikut disalin.</p>' if ident and draft else ''
    if ident and not draft:
        help_='<p class="muted">Duplikat membuka formulir biaya baru; tidak mengubah transaksi ini.</p>'
    return STYLES+'<div class="biaya-doc-actions"><a href="/biaya">Kembali ke Biaya</a>'+clone+'</div>'+help_


def notice(row=None, ident=None, *, meta=None):
    if row is None:
        source = '<p>Sumber salinan tidak tersedia di perusahaan aktif. Periksa kembali isian biaya baru ini.</p>'
    else:
        posted=row[5] is not None
        number=meta['nomor_akar'] if meta and posted else row[0]
        state=('versi dokumen '+str(meta['versi']) if meta and posted else 'dokumen terposting' if posted
               else 'draf · revisi tersimpan '+str(row[4]))
        source=(f'<p>Rujukan sumber saat ini: <a href="/biaya/dokumen/{ident}">{escape(number)}</a>'
                f' · {tanggal_tampil(row[1])} · {state}.</p>')
        if meta and posted and meta['pengganti']:
            source+='<p>Versi sumber sudah diganti; salinan tetap memakai versi ini. <a href="/biaya/dokumen/'+str(meta['terbaru'])+'">Buka versi terbaru</a>.</p>'
        if meta and posted and meta['nomor_fisik']!=number:
            source+='<details><summary>Identitas fisik sumber</summary><p>'+escape(meta['nomor_fisik'])+'</p></details>'
    return (STYLES+'<section class="biaya-copy-notice" aria-label="Formulir salinan biaya">'
            '<h2>Salinan biaya · belum disimpan</h2>'+source+
            '<p>Isian awal memakai tanggal hari ini; nomor baru otomatis bila dikosongkan. Pilih rekening atau jatuh tempo serta isi referensi bukti '
            'untuk transaksi baru. Periksa nominal dan pajak sebelum menyimpan.</p>'
            '<p>Pembayaran, status pelunasan, dan jurnal asal tidak disalin. Perubahan pada sumber tidak memperbarui isian salinan ini.</p></section>')


STYLES = '''<style>
.biaya-doc-actions{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;margin:16px 0}
.biaya-doc-actions>a{display:inline-flex;align-items:center;min-height:44px}
.biaya-doc-actions .biaya-outline{border:1px solid #a4bcaf;border-radius:9px;padding:9px 14px;text-decoration:none;font-weight:650}
.biaya-copy-notice{background:#edf4ef;border:1px solid #d5e1d8;border-radius:12px;padding:18px 22px;margin:16px 0 22px;overflow-wrap:anywhere}
.biaya-copy-notice h2{font-size:18px;margin:0 0 8px}.biaya-copy-notice p{margin:8px 0}
@media(max-width:480px){.biaya-doc-actions{align-items:flex-start}.biaya-copy-notice{padding:16px}}
</style>'''
