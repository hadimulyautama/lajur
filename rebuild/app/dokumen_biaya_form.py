"""Kontrak formulir dokumen biaya. Belum dirutekan ke runtime Beta."""
from html import escape
import re
from urllib.parse import parse_qsl

from .dokumen_biaya import DokumenTidakValid, FIELDS, MAX_ITEM

MAX_BODY = 128 * 1024
ROW_FIELD = re.compile(r'item\[([1-9][0-9]{0,2})\]\[([a-z_]{1,20})\]')
DOC_FIELDS = {'nomor', 'tanggal', 'referensi'}
CONTEXT_FIELDS = {'csrf', 'company', 'request_key', 'revisi'}


def baca_form(body: bytes):
    if not isinstance(body, bytes) or len(body) > MAX_BODY:
        raise DokumenTidakValid('Formulir biaya terlalu besar.')
    try:
        pairs = parse_qsl(body.decode('ascii'), keep_blank_values=True, strict_parsing=True,
                          errors='strict', max_num_fields=MAX_ITEM * len(FIELDS) + 7)
    except (ValueError, UnicodeError):
        raise DokumenTidakValid('Format formulir biaya tidak valid.') from None
    if len({key for key, _ in pairs}) != len(pairs):
        raise DokumenTidakValid('Kolom formulir tidak boleh dikirim dua kali.')
    rows, values, context = {}, {}, {}
    for key, value in pairs:
        if key in DOC_FIELDS:
            values[key] = value
        elif key in CONTEXT_FIELDS:
            context[key] = value
        else:
            matched = ROW_FIELD.fullmatch(key)
            if matched is None or matched[2] not in FIELDS or int(matched[1]) > MAX_ITEM:
                raise DokumenTidakValid('Kolom item biaya tidak valid.')
            rows.setdefault(int(matched[1]), {})[matched[2]] = value
    if set(values) != DOC_FIELDS or set(context) != CONTEXT_FIELDS or not rows:
        raise DokumenTidakValid('Kelengkapan dokumen dan identitas formulir perlu diperiksa.')
    if sorted(rows) != list(range(1, len(rows) + 1)) or any(set(row) != FIELDS for row in rows.values()):
        raise DokumenTidakValid('Isi semua kolom item dan periksa urutan baris.')
    values['items'] = [dict(rows[i], tag=[tag.strip() for tag in rows[i]['tag'].split(',') if tag.strip()])
                       for i in sorted(rows)]
    return values, context


def _text(value):
    return escape(str(value), quote=True)


def _input(name, label, value, settings=''):
    return (f'<label>{label}<input name="{_text(name)}" '
            f'value="{_text(value)}"{settings}></label>')


def _select(name, label, value, options):
    return (f'<label>{label}<select name="{_text(name)}">' + ''.join(
        f'<option value="{_text(key)}"' + (' selected' if str(key) == str(value) else '') +
        f'>{_text(title)}</option>' for key, title in options) + '</select></label>')


def rincian_item(index, row, pilihan):
    def input_(field, label, settings=''):
        return _input(f'item[{index}][{field}]', label, row.get(field, ''), settings)

    def select_(field, label, options):
        return _select(f'item[{index}][{field}]', label, row.get(field, ''), options)

    tags = ', '.join(row.get('tag', ()))
    return (f'<fieldset class="biaya-item"><legend>Item biaya {index}</legend><div class="form-grid">'
            + select_('penerima', 'Penerima item', [('', 'Pilih penerima'), *pilihan.get('penerima', [])])
            + input_('uraian', 'Uraian', ' maxlength="420" required')
            + select_('akun_beban', 'Akun beban', [('', 'Pilih akun beban'), *pilihan.get('akun_beban', [])])
            + input_('jumlah', 'Jumlah (Rp)', ' inputmode="decimal" maxlength="16" required')
            + select_('mode_bayar', 'Cara bayar item', [('langsung', 'Bayar sekarang'), ('terutang', 'Bayar nanti')])
            + select_('akun_kas', 'Rekening pembayaran item', [('', 'Pilih rekening'), *pilihan.get('akun_kas', [])])
            + input_('jatuh_tempo', 'Jatuh tempo (bayar nanti)', ' type="date"')
            + _input(f'item[{index}][tag]', 'Tag item (pisahkan dengan koma)', tags, ' maxlength="350"')
            + select_('mode_pajak', 'Pajak item', [('tanpa_pajak', 'Tanpa pajak'), ('termasuk', 'Harga termasuk pajak'),
                                                    ('belum_termasuk', 'Harga belum termasuk pajak')])
            + select_('versi_pajak', 'Versi pajak pembelian', [('', 'Pilih bila memakai pajak'), *pilihan.get('pajak', [])])
            + '</div></fieldset>')


def form_workspace(values, pilihan):
    """Markup yang dapat dirender ulang server tanpa menghilangkan nilai pengguna."""
    return ('<section class="panel"><h2>Identitas biaya</h2><div class="form-grid">'
            + _input('nomor', 'Nomor biaya', values.get('nomor', ''), ' maxlength="64" required')
            + _input('tanggal', 'Tanggal transaksi', values.get('tanggal', ''), ' type="date" required')
            + _input('referensi', 'Referensi', values.get('referensi', ''), ' maxlength="160"')
            + '</div></section><section class="panel" aria-label="Rincian item biaya">'
            + ''.join(rincian_item(i, row, pilihan) for i, row in enumerate(values.get('items') or [{}], 1))
            + '</section>')
