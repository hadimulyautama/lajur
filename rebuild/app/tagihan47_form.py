"""Strict native-form transport for goods invoices; no posting or draft step.

The commercial item columns remain shared with quotes/orders. Additional paired
columns retain the exact shipment version and revenue account on each row.
"""
from copy import deepcopy
from datetime import timedelta
import re
from uuid import uuid4
from starlette.datastructures import FormData
from . import penawaran_form as commercial_form
from . import penjualan_kontrak47 as domain
from .isian_tanggal import parse as parse_date
from .tampilan_tanggal import hari_ini

CONTROL = {'csrf', 'company', 'permintaan', 'revisi', 'fingerprint', 'aksi', 'mode_aksi', 'alasan_koreksi'}
OPTIONAL_CREATE_CONTROL = {'mode_aksi', 'alasan_koreksi'}
HEADER = domain.commercial.HEADER - {'item'} | {
    'mode', 'gudang', 'akun_piutang', 'alasan_penyesuaian',
    'tanggal_pajak', 'kejadian_pajak'}
ITEM = domain.commercial.ITEM | {'akun_pendapatan', 'pengiriman'}
DP = {'sumber', 'versi', 'item', 'jumlah'}
MAX_CONTROLS = len(CONTROL | HEADER) + domain.MAX_ITEMS * (len(ITEM) + len(DP))


def _blank(active, request):
    values = commercial_form.initial(active, request)
    raw = deepcopy(values['raw'])
    raw.update(mode='langsung', gudang='', akun_piutang='', akun_pendapatan=[],
               sumber=[], alokasi_dp=[], alasan_penyesuaian='',
               tanggal_pajak=raw['tanggal'], kejadian_pajak='penyerahan')
    raw['akun_pendapatan'] = [dict(item=raw['item'][0]['id'], akun='')]
    return raw


def _duplicate(raw):
    """Copy only editable content, without source quotas or settled identity."""
    value = {key: deepcopy(raw[key]) for key in domain.commercial.HEADER}
    old_accounts = {entry['item']: entry['akun'] for entry in raw['akun_pendapatan']}
    accounts = []
    for row in value['item']:
        account = old_accounts.get(row['id'], '')
        row['id'] = str(uuid4())
        accounts.append(dict(item=row['id'], akun=account))
    today = hari_ini()
    try:
        old_day = parse_date(raw['tanggal']); old_due = parse_date(raw['jatuh_tempo'])
        due = today + timedelta(days=max(0, (old_due-old_day).days))
        value['jatuh_tempo'] = due.isoformat()
    except (ValueError, TypeError, OverflowError):
        value['jatuh_tempo'] = ''
    value.update(tanggal=today.isoformat(), mode='langsung',
                 gudang=raw['gudang'] if raw['mode']=='langsung' else '',
                 akun_piutang=raw['akun_piutang'], akun_pendapatan=accounts,
                 sumber=[], alokasi_dp=[], alasan_penyesuaian='',
                 tanggal_pajak=today.isoformat(), kejadian_pajak='penyerahan')
    return value


def initial(active, request, record=None, *, duplicate=False):
    """Build an editor model only. Caller owns GET routing and the Save action.

    ``ident`` is a view/route value, never an accepted browser control. Existing
    records supply the stable root in ``id`` and the current version in ``revisi``.
    A duplicate creates both a fresh root and a fresh request; no writer is called.
    """
    if record:
        raw = {key: deepcopy(record['snapshot']['isian'][key])
               for key in domain.INVOICE_FIELDS}
        if duplicate:
            raw = _duplicate(raw)
    else:
        raw = _blank(active, request)
    return dict(ident=str(uuid4()) if not record or duplicate else str(record['id']),
                csrf=request.cookies.get('lajur_csrf', ''), company=str(active[1]),
                permintaan=str(uuid4()), revisi='0' if not record or duplicate else str(record['revisi']),
                fingerprint='', aksi='simpan', mode_aksi='ubah' if record and not duplicate else 'buat',
                alasan_koreksi='', raw=raw)


def parse(data):
    """Validate transport only; keep user text for redisplay after any failure.

    Business validation is performed separately by ``normalize_invoice`` and by
    the SQL writer under lock. No source amount, HPP or tax total is accepted.
    """
    pairs = list(data.multi_items())
    names = [key for key, _ in pairs]
    if (len(pairs) > MAX_CONTROLS or any(type(key) is not str or type(value) is not str for key, value in pairs)
            or len(set(names)) != len(names)):
        raise domain.Invalid('dokumen', 'Kolom formulir berulang, terlalu banyak, atau tidak sah.')
    values = dict(pairs); items = {}; advances = {}
    for key, value in pairs:
        if key in CONTROL | HEADER:
            continue
        match = re.fullmatch(r'(item|dp)\.(0|[1-9][0-9]?)\.([a-z_]+)', key)
        if not match:
            raise domain.Invalid('dokumen', 'Kolom formulir tidak dikenal.')
        group, index, field = match[1], int(match[2]), match[3]
        allowed = ITEM if group == 'item' else DP
        if index >= domain.MAX_ITEMS or field not in allowed:
            raise domain.Invalid(group, 'Kolom atau jumlah baris tidak sah.')
        (items if group == 'item' else advances).setdefault(index, {})[field] = value
    if (not CONTROL - OPTIONAL_CREATE_CONTROL <= values.keys()
            or not HEADER - {'harga_termasuk_pajak'} <= values.keys()
            or values.get('harga_termasuk_pajak', '0') not in ('0', '1')):
        raise domain.Invalid('dokumen', 'Isian tagihan tidak lengkap.')
    values.setdefault('mode_aksi', 'buat')
    values.setdefault('alasan_koreksi', '')
    if values['mode_aksi'] not in ('buat', 'ubah'):
        raise domain.Invalid('mode_aksi', 'Pilih tindakan Tambah atau Ubah yang sah.')
    reason = domain.commercial.text(values['alasan_koreksi'], 'alasan_koreksi', 1000,
                                    required=values['mode_aksi']=='ubah', multiline=True)
    if values['mode_aksi']=='buat' and reason:
        raise domain.Invalid('alasan_koreksi', 'Alasan koreksi hanya untuk perubahan transaksi yang sudah ada.')
    if (not items or sorted(items) != list(range(len(items)))
            or any(set(row) != ITEM for row in items.values())):
        raise domain.Invalid('item', 'Baris produk tidak lengkap. Isian tidak boleh bergeser.')
    if sorted(advances) != list(range(len(advances))) or any(set(row) != DP for row in advances.values()):
        raise domain.Invalid('alokasi_dp', 'Baris DP tidak lengkap. Isian tidak boleh bergeser.')
    for key in ('company', 'permintaan'):
        domain.commercial.ident(values[key], key)
    if (not re.fullmatch(r'(0|[1-9][0-9]{0,9})', values['revisi'])
            or int(values['revisi']) > 2147483646):
        raise domain.Invalid('revisi', 'Versi tagihan tidak sah.')
    if values['aksi'] not in ('simpan', 'hitung'):
        raise domain.Invalid('aksi', 'Tindakan tagihan tidak sah.')
    if values['fingerprint'] and not re.fullmatch('[0-9a-f]{64}', values['fingerprint']):
        raise domain.Invalid('fingerprint', 'Pratinjau tagihan tidak sah.')
    if not values['csrf'] or len(values['csrf']) > 512:
        raise domain.Invalid('csrf', 'Identitas formulir tidak sah.')
    # Feed only the established commercial columns through the existing strict
    # parser. Its internal draft constant is an adapter detail, never a form step,
    # a returned status or an instruction to store a draft.
    commercial_pairs = [(key, values[key]) for key in commercial_form.CONTROL - {'status'}]
    commercial_pairs.append(('status', 'draf'))
    commercial_pairs += [(key, values[key]) for key in commercial_form.HEADER if key in values]
    commercial_pairs += [('item.'+str(index)+'.'+field, row[field])
                         for index, row in sorted(items.items()) for field in domain.commercial.ITEM]
    raw = commercial_form.parse(FormData(commercial_pairs))['raw']
    raw.update({key: values[key] for key in HEADER - domain.commercial.HEADER})
    raw['akun_pendapatan'] = [dict(item=row['id'], akun=row['akun_pendapatan'])
                              for _, row in sorted(items.items())]
    raw['sumber'] = [dict(item=row['id'], pengiriman=row['pengiriman'], jumlah=row['jumlah'])
                     for _, row in sorted(items.items()) if row['pengiriman']]
    raw['alokasi_dp'] = [row.copy() for _, row in sorted(advances.items())]
    return {**{key: values[key] for key in CONTROL}, 'raw': raw}
