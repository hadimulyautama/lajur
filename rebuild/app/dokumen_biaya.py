"""Model murni untuk pratinjau biaya multibaris. Tidak menyimpan atau memposting."""
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date
from fractions import Fraction
import re
from typing import Mapping
from uuid import UUID

from .jurnal import Baris, JurnalTidakValid, MAX_MINOR, nilai_minor

MAX_ITEM = 40
HEADER = {'nomor', 'tanggal', 'referensi', 'items'}
FIELDS = {'penerima', 'uraian', 'akun_beban', 'mode_bayar', 'akun_kas',
          'jatuh_tempo', 'jumlah', 'tag', 'mode_pajak', 'versi_pajak'}
OPTIONAL_FIELDS = {'kredit_ppn'}


class DokumenTidakValid(ValueError):
    pass


@dataclass(frozen=True)
class PPNPembelian:
    """Nilai tepercaya hasil resolusi tenant/tanggal; bukan masukan formulir."""

    mulai: date
    sampai: date | None
    rasio: Fraction
    akun_masukan: str | None
    dapat_dikreditkan: bool


@dataclass(frozen=True)
class ReferensiBiaya:
    # Semua himpunan diambil server untuk perusahaan aktif. Penerima dengan
    # nilai None dapat menerima pembayaran langsung, tetapi belum dipetakan ke utang.
    penerima: Mapping[UUID, str | None]
    akun_beban: frozenset[str]
    akun_kas: frozenset[str]
    akun_utang: frozenset[str]
    akun_pajak: frozenset[str]
    pajak: Mapping[UUID, PPNPembelian]


@dataclass(frozen=True)
class ItemBiaya:
    penerima: UUID
    uraian: str
    akun_beban: str
    akun_lawan: str
    mode_bayar: str
    jatuh_tempo: date | None
    tag: tuple[str, ...]
    mode_pajak: str
    versi_pajak: UUID | None
    nilai_sebelum_pajak: int
    ppn: int
    total: int
    snapshot_ppn: PPNPembelian | None


@dataclass(frozen=True)
class PratinjauBiaya:
    nomor: str
    tanggal: date
    referensi: str
    items: tuple[ItemBiaya, ...]
    jurnal: tuple[Baris, ...]
    total: int
    dibayar: int
    terutang: int


def _teks(value, field, batas, *, wajib=True):
    if not isinstance(value, str) or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value):
        raise DokumenTidakValid(f'{field} harus berupa teks yang valid.')
    value = value.strip()
    if len(value) > batas or (wajib and not value):
        raise DokumenTidakValid(f'Periksa {field.lower()} (maksimum {batas} karakter).')
    return value


def _tanggal(value):
    if isinstance(value, str) and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise DokumenTidakValid('Tanggal tidak valid.')


def _uuid(value, field):
    try:
        if isinstance(value, str):
            parsed = UUID(value)
            if str(parsed) == value:
                return parsed
    except ValueError:
        pass
    raise DokumenTidakValid(f'{field} tidak valid.')


def _tags(values):
    if not isinstance(values, list) or len(values) > 8:
        raise DokumenTidakValid('Pilih paling banyak 8 tag per item.')
    labels = tuple(_teks(x, 'Tag', 40) for x in values)
    return labels


def _bulat_positif(value):
    # Pembulatan setengah ke atas untuk pratinjau nominal pada satu baris.
    return (value.numerator * 2 + value.denominator) // (2 * value.denominator)


def _nominal(raw):
    if not isinstance(raw, str) or not raw.isascii():
        raise DokumenTidakValid('Isi nominal rupiah dalam angka.')
    try:
        value = nilai_minor(raw)
    except JurnalTidakValid as exc:
        raise DokumenTidakValid(str(exc)) from exc
    if value <= 0:
        raise DokumenTidakValid('Nominal harus lebih besar dari nol.')
    return value


def _item(raw, tanggal, ref):
    if not isinstance(raw, dict) or not FIELDS <= set(raw) <= FIELDS | OPTIONAL_FIELDS:
        raise DokumenTidakValid('Kolom item tidak lengkap atau tidak dikenali.')
    penerima = _uuid(raw['penerima'], 'Penerima')
    if penerima not in ref.penerima:
        raise DokumenTidakValid('Pilih penerima aktif dari perusahaan ini.')
    beban = _teks(raw['akun_beban'], 'Akun beban', 200)
    if beban not in ref.akun_beban:
        raise DokumenTidakValid('Pilih akun beban aktif yang dapat diposting.')
    bayar = raw['mode_bayar']
    jatuh = None
    if bayar == 'langsung':
        lawan = _teks(raw['akun_kas'], 'Rekening pembayaran', 200)
        if lawan not in ref.akun_kas or raw['jatuh_tempo'] != '':
            raise DokumenTidakValid('Pilih rekening pembayaran dan kosongkan jatuh tempo.')
    elif bayar == 'terutang':
        lawan = ref.penerima[penerima]
        jatuh = _tanggal(raw['jatuh_tempo'])
        if raw['akun_kas'] != '' or not lawan or lawan not in ref.akun_utang or jatuh < tanggal:
            raise DokumenTidakValid('Periksa akun utang penerima dan jatuh tempo; jangan pilih rekening sebelum membayar.')
    else:
        raise DokumenTidakValid('Pilih bayar sekarang atau bayar nanti.')

    input_nilai = _nominal(raw['jumlah'])
    mode = raw['mode_pajak']
    count = 0
    ppn = None
    versi = None
    if mode == 'tanpa_pajak':
        if raw['versi_pajak'] != '' or raw.get('kredit_ppn','')!='':
            raise DokumenTidakValid('Kosongkan versi pajak pada baris tanpa pajak.')
    elif mode in ('termasuk', 'belum_termasuk'):
        versi = _uuid(raw['versi_pajak'], 'Versi pajak')
        ppn = ref.pajak.get(versi)
        if ppn is not None and 'kredit_ppn' in raw:
            if raw['kredit_ppn'] not in ('masukan', 'beban'):
                raise DokumenTidakValid('Pilih PPN Masukan atau bagian dari biaya.')
            ppn = replace(ppn, dapat_dikreditkan=raw['kredit_ppn'] == 'masukan')
        if (ppn is None or tanggal < ppn.mulai or (ppn.sampai and tanggal > ppn.sampai)
                or not 0 <= ppn.rasio <= 1
                or (ppn.dapat_dikreditkan and ppn.akun_masukan not in ref.akun_pajak)):
            raise DokumenTidakValid('Pilih versi PPN pembelian yang efektif dan siap digunakan.')
        expected = 'masukan' if ppn.dapat_dikreditkan else 'beban'
        if 'kredit_ppn' in raw and raw['kredit_ppn'] != expected:
            raise DokumenTidakValid('Pencatatan PPN belum tersedia untuk perlakuan yang dipilih.')
        rasio = ppn.rasio if mode == 'belum_termasuk' else ppn.rasio / (1 + ppn.rasio)
        count = _bulat_positif(input_nilai * rasio)
    else:
        raise DokumenTidakValid('Pilih tanpa pajak, termasuk, atau belum termasuk pajak.')
    netto = input_nilai - count if mode == 'termasuk' else input_nilai
    if netto < 1 or netto + count < 1:
        raise DokumenTidakValid('Nilai sebelum PPN harus minimal satu sen rupiah.')
    return ItemBiaya(penerima, _teks(raw['uraian'], 'Uraian', 420), beban, lawan, bayar, jatuh,
                     _tags(raw['tag']), mode, versi, netto, count, netto + count, ppn)


def pratinjau(raw, referensi):
    if not isinstance(raw, dict) or set(raw) != HEADER:
        raise DokumenTidakValid('Kolom dokumen tidak lengkap atau tidak dikenali.')
    nomor = _teks(raw['nomor'], 'Nomor biaya', 64)
    tanggal = _tanggal(raw['tanggal'])
    acuan = _teks(raw['referensi'], 'Referensi', 160, wajib=False)
    values = raw['items']
    if not isinstance(values, list) or not 1 <= len(values) <= MAX_ITEM:
        raise DokumenTidakValid(f'Isi 1–{MAX_ITEM} item biaya.')
    if any(row.get('mode_pajak', 'tanpa_pajak') != 'tanpa_pajak' for row in values if isinstance(row, dict)) and not acuan:
        raise DokumenTidakValid('Isi referensi bukti untuk item berpajak.')
    items = []
    debit, kredit = defaultdict(int), defaultdict(int)
    for index, data in enumerate(values, 1):
        try:
            item = _item(data, tanggal, referensi)
        except DokumenTidakValid as exc:
            raise DokumenTidakValid(f'Item {index}: {exc}') from exc
        items.append(item)
        ppn = item.snapshot_ppn
        if item.ppn and ppn and ppn.dapat_dikreditkan:
            debit[item.akun_beban] += item.nilai_sebelum_pajak
            debit[ppn.akun_masukan] += item.ppn
        else:
            debit[item.akun_beban] += item.total
        kredit[item.akun_lawan] += item.total
    total = sum(item.total for item in items)
    baris = tuple(Baris(k, a, 0) for k, a in sorted(debit.items()) if a) + tuple(
        Baris(k, 0, a) for k, a in sorted(kredit.items()) if a)
    if total > MAX_MINOR or len(baris) > 50:
        raise DokumenTidakValid('Dokumen melebihi batas nilai atau jumlah baris jurnal.')
    if sum(x.debit for x in baris) != total or sum(x.kredit for x in baris) != total:
        raise DokumenTidakValid('Pratinjau jurnal tidak berimbang.')
    dibayar = sum(x.total for x in items if x.mode_bayar == 'langsung')
    return PratinjauBiaya(nomor, tanggal, acuan, tuple(items), baris, total, dibayar, total - dibayar)
