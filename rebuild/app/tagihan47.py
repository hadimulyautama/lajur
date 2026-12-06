"""Trusted SQL dispatch for invoice and settlement actions.

All arithmetic/eligibility is recomputed by the locked writer. Operation names
are chosen from this module's closed dispatch, never interpolated from a URL or
browser field into SQL. A write owns one fresh transaction supplied by the web
layer; a successful result is not reported until that context has committed.
"""
import re
from uuid import UUID
from . import penjualan_kontrak47 as contract, penjualan47_api as api


def ident(value, field='dokumen'):
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise contract.Invalid(field, 'Identitas tidak sah.') from None


def revision(value):
    if type(value) not in (str, int) or not re.fullmatch(r'0|[1-9][0-9]{0,9}', str(value)) or int(value)>2147483646:
        raise contract.Invalid('revisi', 'Versi dokumen tidak sah.')
    return int(value)


def fingerprint(value):
    if type(value) is not str or not re.fullmatch('[0-9a-f]{64}', value):
        raise contract.Invalid('fingerprint', 'Tunggu pratinjau dampak terbaru sebelum menyimpan.')
    return value


def _request(conn, operation, args):
    fields = tuple(field for field, _ in api.OPERATIONS[operation][1])
    return api.request(conn, operation, dict(zip(fields, args, strict=True)))


def _preview(conn, operation, args):
    value = _request(conn, operation, args)
    return value['snapshot'], value['fingerprint']


def _invoice(values):
    mode = values.get('mode_aksi', 'buat')
    if mode not in ('buat', 'ubah'):
        raise contract.Invalid('mode_aksi', 'Tindakan Tagihan tidak sah.')
    rev = revision(values['revisi'])
    if mode == 'buat' and rev != 0:
        raise contract.Invalid('revisi', 'Tagihan baru tidak mempunyai versi lama.')
    raw = contract.normalize_invoice(values['raw'])
    reason = contract.commercial.text(values.get('alasan_koreksi', ''), 'alasan_koreksi', 1000,
                                      required=mode=='ubah', multiline=True)
    if mode == 'buat' and reason:
        raise contract.Invalid('alasan_koreksi', 'Catatan koreksi hanya untuk perubahan dokumen yang sudah tercatat.')
    return mode, rev, raw, reason


def preview_invoice(conn, root, values):
    root = ident(root); mode, rev, raw, reason = _invoice(values)
    if mode == 'buat':
        return _preview(conn, 'pratinjau_tagihan47', (root, rev, raw))
    return _preview(conn, 'pratinjau_koreksi_tagihan47',
                    (root, rev, raw, reason))


def save_invoice(conn, root, values):
    root = ident(root); mode, rev, raw, reason = _invoice(values)
    key = ident(values['permintaan'], 'permintaan'); fp = fingerprint(values['fingerprint'])
    if mode == 'buat':
        return _request(conn, 'simpan_tagihan47', (root, rev, key, raw, fp))
    else:
        return _request(conn, 'simpan_koreksi_tagihan47', (root, rev, key, raw, reason, fp))


def preview_delete_invoice(conn, root, rev, reason):
    reason = contract.commercial.text(reason, 'alasan', 1000, required=True, multiline=True)
    return _preview(conn, 'pratinjau_hapus_tagihan47',
                    (ident(root), revision(rev), reason))


def delete_invoice(conn, root, rev, key, reason, fp):
    reason = contract.commercial.text(reason, 'alasan', 1000, required=True, multiline=True)
    return _request(conn, 'hapus_tagihan47',
                    (ident(root), revision(rev), ident(key, 'permintaan'), reason, fingerprint(fp)))


def _action(kind, root, rev, action, raw, context):
    root = ident(root); rev = revision(rev)
    if action not in ('buat', 'ubah', 'hapus') or (action == 'buat' and rev != 0):
        raise contract.Invalid('aksi', 'Tindakan atau versi transaksi tidak sah.')
    if kind == 'penerimaan':
        raw = contract.normalize_receipt(raw)
        return ('pratinjau_penerimaan47', 'simpan_penerimaan47',
                (ident(context['tagihan']), root, rev, action, raw), 3)
    if kind == 'alokasi':
        raw = contract.normalize_allocation(raw)
        return ('pratinjau_alokasi_dp47', 'simpan_alokasi_dp47',
                (ident(context['sumber_dana']), ident(context['versi_dana']), ident(context['tagihan']), root, rev, action, raw), 5)
    if kind == 'uang_muka':
        raw = contract.normalize_advance(raw)
        return ('pratinjau_dp_penjualan47', 'simpan_dp_penjualan47',
                (ident(context['pesanan']), revision(context['versi_pesanan']), root, rev, action, raw), 4)
    if kind == 'retur':
        raw = contract.normalize_return(raw)
        if action == 'buat':
            return ('pratinjau_retur47', 'simpan_retur47', (ident(context['tagihan']), root, raw), 2)
        return ('pratinjau_koreksi_retur47', 'simpan_koreksi_retur47',
                (ident(context['tagihan']), root, rev, action, raw), 3)
    if kind == 'refund':
        source_kind = context.get('jenis_sumber')
        if source_kind not in ('dp', 'retur'):
            raise contract.Invalid('jenis_sumber', 'Pilih kredit retur atau DP sumber yang benar.')
        raw = contract.normalize_refund(raw)
        return ('pratinjau_refund47', 'simpan_refund47', (root, rev, action, source_kind, raw), 2)
    raise contract.Invalid('jenis', 'Jenis transaksi tidak tersedia.')


def preview_action(conn, kind, root, rev, action, raw, context):
    preview, _, args, _ = _action(kind, root, rev, action, raw, context)
    return _preview(conn, preview, args)


def save_action(conn, kind, root, rev, key, action, raw, fp, context):
    _, writer, args, index = _action(kind, root, rev, action, raw, context)
    args = args[:index]+(ident(key, 'permintaan'),)+args[index:]+(fingerprint(fp),)
    return _request(conn, writer, args)
