"""Formulir biaya multibaris: hanya aksi simpan eksplisit yang mengubah data."""
from .tampilan_tanggal import tanggal_tampil
import json
from html import escape
import re
from urllib.parse import parse_qsl

from .dokumen_biaya import DokumenTidakValid, FIELDS, MAX_ITEM, OPTIONAL_FIELDS
from .kas_bank import rupiah

MAX_BODY = 128 * 1024
ROW_FIELD = re.compile(r'item\[([1-9][0-9]{0,2})\]\[([a-z_]{1,20})\]')
DOC_FIELDS = {'nomor', 'tanggal', 'referensi'}
CONTEXT_FIELDS = {'csrf', 'company', 'request_key', 'revisi'}
ROW_ACTION = re.compile(r'(salin|hapus):([1-9][0-9]?)')
COPY_FIELDS = {'penerima', 'akun_beban', 'akun_kas', 'mode_bayar', 'jatuh_tempo', 'mode_pajak', 'versi_pajak', 'kredit_ppn', 'tag'}


def baca_form(body: bytes, *, koreksi=False):
    if not isinstance(body, bytes) or len(body) > MAX_BODY:
        raise DokumenTidakValid('Formulir biaya terlalu besar.')
    try:
        pairs = parse_qsl(body.decode('ascii'), keep_blank_values=True, strict_parsing=True,
                          errors='strict', max_num_fields=MAX_ITEM * len(FIELDS | OPTIONAL_FIELDS) + (12 if koreksi else 11))
    except (ValueError, UnicodeError):
        raise DokumenTidakValid('Format formulir biaya tidak valid.') from None
    if len({key for key, _ in pairs}) != len(pairs):
        raise DokumenTidakValid('Kolom formulir tidak boleh dikirim dua kali.')
    rows, values, context = {}, {}, {}
    for key, value in pairs:
        if key in DOC_FIELDS:
            values[key] = value
        elif key in CONTEXT_FIELDS or key in ('aksi', 'q', 'ui_pembayaran', 'salinan_dari') or (koreksi and key=='alasan'):
            context[key] = value
        else:
            matched = ROW_FIELD.fullmatch(key)
            if matched is None or matched[2] not in FIELDS | OPTIONAL_FIELDS or int(matched[1]) > MAX_ITEM:
                raise DokumenTidakValid('Kolom item biaya tidak valid.')
            rows.setdefault(int(matched[1]), {})[matched[2]] = value
    if set(values) != DOC_FIELDS or not CONTEXT_FIELDS <= set(context) or not rows:
        raise DokumenTidakValid('Kelengkapan dokumen dan identitas formulir perlu diperiksa.')
    if sorted(rows) != list(range(1, len(rows) + 1)) or any(not FIELDS <= set(row) for row in rows.values()):
        raise DokumenTidakValid('Isi semua kolom item dan periksa urutan baris.')
    values['items'] = [dict(rows[i], tag=[tag.strip() for tag in rows[i]['tag'].split(',') if tag.strip()])
                       for i in sorted(rows)]
    action = context.get('aksi', '')
    allowed = ('', 'tambah', 'periksa', 'cari', 'simpan_koreksi') if koreksi else ('', 'tambah', 'periksa', 'simpan', 'simpan_langsung', 'cari')
    if action not in allowed and not ROW_ACTION.fullmatch(action):
        raise DokumenTidakValid('Tindakan formulir biaya tidak valid.')
    return values, context


def susun_item(values, action):
    """Ubah hanya susunan di respons formulir; tidak mengakses database."""
    rows = values['items']
    matched = ROW_ACTION.fullmatch(action) if isinstance(action, str) else None
    if action == 'tambah':
        if len(rows) >= MAX_ITEM:
            raise DokumenTidakValid(f'Maksimal {MAX_ITEM} item.')
        return dict(values, items=[*rows, {}]), len(rows) + 1
    if matched is None or not 1 <= int(matched[2]) <= len(rows):
        raise DokumenTidakValid('Item yang dipilih tidak tersedia.')
    i = int(matched[2]) - 1
    if matched[1] == 'hapus':
        if len(rows) == 1:
            raise DokumenTidakValid('Pertahankan minimal satu item.')
        return dict(values, items=[*rows[:i], *rows[i+1:]]), min(i + 1, len(rows) - 1)
    if len(rows) >= MAX_ITEM:
        raise DokumenTidakValid(f'Maksimal {MAX_ITEM} item.')
    # Nominal dan uraian sengaja tidak disalin agar biaya tidak ganda.
    copied = {key: rows[i][key] for key in COPY_FIELDS if key in rows[i]}
    if 'tag' in copied:
        copied['tag'] = list(copied['tag'])
    return dict(values, items=[*rows[:i+1], copied, *rows[i+1:]]), i + 2


def pembayaran_ui(raw, rows):
    """Untrusted UI hints never change the canonical financial item fields."""
    default = all(row.get('mode_bayar') == 'terutang' for row in rows)
    fallback = {'later': default, 'rows': [dict(custom=row.get('mode_bayar', 'langsung') != ('terutang' if default else 'langsung'),
                    cash=row.get('akun_kas', ''), due=row.get('jatuh_tempo', '')) for row in rows]}
    try:
        if not isinstance(raw, str) or len(raw) > 12000:
            return fallback
        data = json.loads(raw)
        if set(data) != {'later', 'rows'} or type(data['later']) is not bool or len(data['rows']) != len(rows):
            return fallback
        for meta in data['rows']:
            if set(meta) != {'custom', 'cash', 'due'} or type(meta['custom']) is not bool:
                return fallback
            if any(not isinstance(meta[k], str) or len(meta[k]) > 64 or any(ord(c) < 32 for c in meta[k]) for k in ('cash', 'due')):
                return fallback
        for row, meta in zip(rows,data['rows'],strict=True):
            if row.get('mode_bayar','langsung') != ('terutang' if data['later'] else 'langsung'):
                meta['custom'] = True
        return data
    except (ValueError, TypeError, KeyError, RecursionError):
        return fallback


def susun_pembayaran(ui, action, old_rows):
    rows = [dict(row) for row in ui['rows']]
    matched = ROW_ACTION.fullmatch(action)
    if action == 'tambah':
        rows.append(dict(custom=False, cash='', due=''))
    elif matched:
        i = int(matched[2]) - 1
        if matched[1] == 'hapus':
            rows.pop(i)
        else:
            rows.insert(i + 1, dict(rows[i]))
    return dict(ui, rows=rows)


def _text(value):
    return escape(str(value), quote=True)


def _input(name, label, value, settings=''):
    return (f'<label>{label}<input name="{_text(name)}" '
            f'value="{_text(value)}"{settings}></label>')


def _select(name, label, value, options, *, scope='form'):
    options = list(options)
    if value and str(value) not in {str(key) for key, _ in options}:
        options.append((value, str(value) + ' · pilihan tersimpan, perlu diperiksa'))
    ident = 'biaya-' + scope + '-' + re.sub(r'[^a-zA-Z0-9_-]', '-', name)
    recipient = ' data-picker data-expense-recipient data-kind="penerima" data-lajur-choice-hint="Ketik nama penerima untuk mencari."' if name.endswith('[penerima]') else ''
    return (f'<div class="biaya-field"{recipient}><label for="{_text(ident)}">{label}</label>'
            f'<select id="{_text(ident)}" name="{_text(name)}">' + ''.join(
        f'<option value="{_text(key)}"' + (' selected' if str(key) == str(value) else '') +
        f'>{_text(title)}</option>' for key, title in options) + '</select></div>')


def rincian_item(index, row, pilihan, *, count, focus, scope='form', payable_only=False, immediate_only=False, pending_payment=False, cash_lock=None, paid_lock=None, retained_count=0):
    def input_(field, label, settings=''):
        return _input(f'item[{index}][{field}]', label, row.get(field, ''), settings)

    def select_(field, label, options):
        return _select(f'item[{index}][{field}]', label, row.get(field, ''), options, scope=scope)

    tags = ', '.join(row.get('tag', ()))
    keypad = ('<div class="biaya-item-actions">'
              + (f'<button type="submit" name="aksi" value="salin:{index}" formnovalidate>Salin pengaturan item {index}</button>' if count < MAX_ITEM and index>retained_count else '')
              + (f'<button class="biaya-item-delete" style="color:#9b2929;background:#fff3f1;border:1px solid #be6660" type="submit" name="aksi" value="hapus:{index}" formnovalidate>Hapus item {index}</button>' if count > 1 and index>retained_count else '')
              + '</div>')
    fixed_recipient=cash_lock or paid_lock
    if fixed_recipient:
        recipient=('<div class="biaya-fixed-field"><strong>Penerima item (tetap)</strong><p>'+_text(fixed_recipient['nama'])+'</p>'
            +'<input type="hidden" name="item['+str(index)+'][penerima]" value="'+_text(fixed_recipient['penerima'])+'"></div>')
    else:recipient=select_('penerima', 'Penerima item', [('', 'Pilih penerima'), *pilihan.get('penerima', [])])
    active = ' autofocus' if focus == index else ''
    return (f'<fieldset class="biaya-item" id="biaya-{scope}-item-{index}" tabindex="-1"><legend>Item biaya {index}</legend><div class="form-grid biaya-item-main">'
            + recipient
            + input_('uraian', 'Uraian', ' maxlength="420" required' + active)
            + select_('akun_beban', 'Akun beban', [('', 'Pilih akun beban'), *pilihan.get('akun_beban', [])])
            + input_('jumlah', 'Jumlah (Rp)', ' inputmode="decimal" maxlength="16" required')
            + '</div><div class="form-grid biaya-item-meta">'
            + ('<p class="biaya-fixed-field">Pembayaran tetap pada item asal: '+rupiah(paid_lock['dibayar'])+' tercatat. Jumlah minimum item ini: '+rupiah(paid_lock['minimum'])+'. Penerima dan akun utang '+_text(paid_lock['rekening'])+' tetap.</p>' if paid_lock else '')
            + ('<span hidden><input type="checkbox" data-item-custom></span><p class="muted" data-item-payment-note>Bayar langsung · rekening dapat diperbaiki</p>'
               + '<div class="biaya-field" hidden><input type="hidden" name="item['+str(index)+'][mode_bayar]" value="langsung"></div>'
               + select_('akun_kas', 'Rekening pembayaran item', [('', 'Pilih rekening'), *pilihan.get('akun_kas', [])])
               if immediate_only else ('<span hidden><input type="checkbox" data-item-custom></span><p class="muted" data-item-payment-note>'+('Menyiapkan cara bayar' if pending_payment else 'Dibayar langsung · pembayaran asal tetap' if cash_lock else 'Terutang · pembayaran dicatat terpisah')+'</p>'
               + '<div class="biaya-field" hidden><input type="hidden" name="item['+str(index)+'][mode_bayar]" value="'+('langsung' if cash_lock else 'terutang')+'"></div>'
               + '<div class="biaya-field" hidden><input type="hidden" name="item['+str(index)+'][akun_kas]" value="'+_text(cash_lock['rekening'] if cash_lock else '')+'"></div>'
               + ('<p class="biaya-fixed-field">Rekening tetap: '+_text(cash_lock['rekening'])+'<br>Jumlah dan pajak dapat disesuaikan selama total pembayaran asal tetap <span class="biaya-fixed-amount">'+rupiah(cash_lock['bruto'])+'</span>.</p>' if cash_lock else '')
               if payable_only else '<label class="biaya-js-only" hidden><input type="checkbox" data-item-custom>Atur pembayaran khusus item ini</label><p class="muted biaya-js-only" data-item-payment-note hidden></p>'
               + select_('mode_bayar', 'Cara bayar item', [('langsung', 'Bayar sekarang'), ('terutang', 'Bayar nanti')])
               + select_('akun_kas', 'Rekening pembayaran item', [('', 'Pilih rekening'), *pilihan.get('akun_kas', [])])))
            + ('<div class="biaya-field" hidden><input type="hidden" name="item['+str(index)+'][jatuh_tempo]" value=""></div>' if cash_lock or immediate_only else input_('jatuh_tempo', 'Jatuh tempo (bayar nanti)', ' type="date"'))
            + _input(f'item[{index}][tag]', 'Tag item (pisahkan dengan koma)', tags, ' maxlength="350"')
            + select_('mode_pajak', 'Pajak item', [('tanpa_pajak', 'Tanpa pajak'), ('termasuk', 'Harga termasuk pajak'),
                                                    ('belum_termasuk', 'Harga belum termasuk pajak')])
            + select_('versi_pajak', 'Pajak pembelian', [('', 'Pilih bila memakai pajak'), *pilihan.get('pajak', [])])
            + select_('kredit_ppn', 'Perlakuan PPN', [('', 'Pilih bila memakai pajak'),
                    ('beban','Bagian dari biaya'),('masukan','Catat sebagai PPN Masukan')])
            + '</div>' + keypad + '</fieldset>')


def form_workspace(values, pilihan, *, focus=None, scope='form', locked=False, identity_extra='', payable_only=False, immediate_only=False, pending_payment=False, cash_locks=None, paid_locks=None, retained_count=0):
    """Markup yang dapat dirender ulang server tanpa menghilangkan nilai pengguna."""
    rows = values.get('items') or [{}]
    add = '<button type="submit" name="aksi" value="tambah" formnovalidate>Tambah item</button>' if len(rows) < MAX_ITEM else ''
    return ('<section class="panel"><h2>Informasi transaksi</h2><div class="form-grid">'
            + ('<div><strong>Nomor biaya</strong><p>'+_text(values.get('nomor',''))+'</p><input type="hidden" name="nomor" value="'+_text(values.get('nomor',''))+'"></div>'
               + '<div><strong>Tanggal asal (tetap)</strong><p>'+_text(tanggal_tampil(values.get('tanggal','')))+'</p><input type="hidden" name="tanggal" value="'+_text(values.get('tanggal',''))+'"></div>'
               if locked else _input('nomor', 'Nomor biaya (otomatis)', values.get('nomor', ''), ' maxlength="64" placeholder="Otomatis jika dikosongkan"')
               + _input('tanggal', 'Tanggal transaksi', values.get('tanggal', ''), ' type="date" required'))
            + _input('referensi', 'Referensi', values.get('referensi', ''), ' maxlength="160"')
            + '</div>'+identity_extra+'</section><section class="panel" aria-label="Rincian item biaya">'
            + ('<p>Item asal tetap dipertahankan. Tambah item hanya untuk biaya terutang baru.</p>' if retained_count else '')
            + ''.join(rincian_item(i, row, pilihan, count=len(rows), focus=focus, scope=scope, payable_only=payable_only, immediate_only=immediate_only, pending_payment=pending_payment, cash_lock=(cash_locks or {}).get(i), paid_lock=(paid_locks or {}).get(i), retained_count=retained_count) for i, row in enumerate(rows, 1))
            + add + '<p>Salin pilihan menyalin penerima, rekening, akun, tag dan pajak, tanpa menyalin nominal atau uraian.</p>'
            + '</section>')


def error_markup(message, scope='loaded'):
    if not message:return ''
    matched=re.search(r'Item\s+([1-9][0-9]?)',str(message),re.I)
    link=(' <a href="#biaya-'+_text(scope)+'-item-'+matched[1]+'">Periksa item '+matched[1]+'</a>')if matched else ''
    return '<div class="biaya-validation" role="alert" tabindex="-1" autofocus><strong>Periksa isian</strong><p>'+_text(message)+link+'</p></div>'


from .dokumen_biaya_interaksi import FORM_BEHAVIOR
