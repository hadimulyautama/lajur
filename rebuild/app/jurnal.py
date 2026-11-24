"""Validasi jurnal sebelum writer database dipanggil."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import re

_AMOUNT = re.compile(r'\d{1,13}(?:\.\d{1,2})?\Z')
MAX_MINOR = 100_000_000_000_000


class JurnalTidakValid(ValueError):
    pass


def nilai_minor(value: str) -> int:
    if type(value) is not str or not _AMOUNT.fullmatch(value):
        raise JurnalTidakValid('Nilai harus berupa angka dengan maksimal dua desimal.')
    try:
        amount = Decimal(value) * 100
    except InvalidOperation:
        raise JurnalTidakValid('Nilai tidak valid.') from None
    if amount > MAX_MINOR:
        raise JurnalTidakValid('Nilai terlalu besar.')
    return int(amount)


@dataclass(frozen=True)
class Baris:
    akun: str
    debit: int
    kredit: int


def validasi_baris(data: object) -> tuple[Baris, ...]:
    if type(data) is not list or not 2 <= len(data) <= 50:
        raise JurnalTidakValid('Jurnal harus memiliki 2–50 baris.')
    result = []
    for row in data:
        if type(row) is not dict or set(row) != {'akun', 'debit', 'kredit'}:
            raise JurnalTidakValid('Baris jurnal tidak valid.')
        account = row['akun']
        if type(account) is not str or not account.strip() or len(account) > 200:
            raise JurnalTidakValid('Akun tidak valid.')
        debit, credit = nilai_minor(row['debit']), nilai_minor(row['kredit'])
        if (debit > 0) == (credit > 0):
            raise JurnalTidakValid('Setiap baris harus memiliki debit atau kredit.')
        result.append(Baris(account, debit, credit))
    total = sum(row.debit for row in result)
    if not 1 <= total <= MAX_MINOR or total != sum(row.kredit for row in result):
        raise JurnalTidakValid('Total debit dan kredit harus sama.')
    return tuple(result)
