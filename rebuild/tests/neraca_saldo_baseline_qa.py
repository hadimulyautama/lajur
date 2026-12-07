"""Read-only trial balance from canonical journals; amounts remain integer minor."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from app.isian_tanggal import parse as parse_date

QUERY = """
WITH amounts AS (
 SELECT b.akun,
   coalesce(sum(b.debit-b.kredit) FILTER (WHERE j.tanggal < %(start)s),0) AS opening,
   coalesce(sum(b.debit) FILTER (WHERE j.tanggal BETWEEN %(start)s AND %(end)s),0) AS debit,
   coalesce(sum(b.kredit) FILTER (WHERE j.tanggal BETWEEN %(start)s AND %(end)s),0) AS credit
 FROM lajur.baris_jurnal b JOIN lajur.jurnal j
   ON (j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id)
 WHERE j.tanggal <= %(end)s
 GROUP BY b.akun
), results AS (
 SELECT r.kode,r.nama,r.aktif,r.induk_kode,
   coalesce(a.opening,0) AS opening, coalesce(a.debit,0) AS debit,
   coalesce(a.credit,0) AS credit,
   coalesce(a.opening,0)+coalesce(a.debit,0)-coalesce(a.credit,0) AS closing
 FROM lajur.rekening r LEFT JOIN amounts a ON a.akun=r.kode
)
SELECT * FROM results
WHERE opening<>0 OR debit<>0 OR credit<>0 OR (%(zero)s AND aktif)
ORDER BY kode
"""


class InvalidRange(ValueError):
    def __init__(self, errors):
        super().__init__('Periksa rentang laporan.')
        self.errors = errors


@dataclass(frozen=True)
class Period:
    start: date
    end: date
    zero: bool = False


def period(values, today):
    if not values:
        return Period(date(today.year, 1, 1), today)
    errors = {}
    dates = {}
    for key in ('awal', 'akhir'):
        value = values.get(key, '')
        try:
            dates[key] = parse_date(value)
        except ValueError:
            errors[key] = 'Isi tanggal yang sah (DD-MM-YYYY).'
    if not errors and dates['awal'] > dates['akhir']:
        errors['akhir'] = 'Tanggal akhir harus sama atau setelah tanggal awal.'
    if values.get('nol', '') not in ('', '1'):
        errors['form'] = 'Pilihan akun nol tidak sah.'
    if errors:
        raise InvalidRange(errors)
    return Period(dates['awal'], dates['akhir'], values.get('nol') == '1')


def minor(value):
    if type(value) is int:
        return value
    if isinstance(value, Decimal) and value.is_finite() and value == value.to_integral_value():
        return int(value)
    raise ValueError('Nilai jurnal tidak utuh.')


def sides(value):
    return max(value, 0), max(-value, 0)


@dataclass(frozen=True)
class Row:
    code: str
    name: str
    active: bool
    parent: str | None
    opening: int
    debit: int
    credit: int
    closing: int

    @property
    def columns(self):
        return (*sides(self.opening), self.debit, self.credit, *sides(self.closing))


@dataclass(frozen=True)
class Report:
    rows: tuple
    totals: tuple


def read(connection, selected):
    if type(selected) is not Period or selected.start > selected.end:
        raise ValueError('Rentang laporan tidak sah.')
    # Both are transaction-local. The caller must use the company principal
    # and REPEATABLE READ READ ONLY, never an owner or a shared tenant session.
    connection.execute("SET LOCAL statement_timeout = '3s'")
    connection.execute("SET LOCAL lock_timeout = '500ms'")
    result = connection.execute(QUERY, {
        'start': selected.start, 'end': selected.end, 'zero': selected.zero,
    }).fetchall()
    rows = []
    for code, name, active, parent, opening, debit, credit, closing in result:
        opening, debit, credit, closing = map(minor, (opening, debit, credit, closing))
        if debit < 0 or credit < 0 or closing != opening + debit - credit:
            raise ValueError('Rekonsiliasi laporan tidak sesuai.')
        rows.append(Row(code, name, active, parent, opening, debit, credit, closing))
    totals = tuple(sum(row.columns[i] for row in rows) for i in range(6))
    if any(totals[i] != totals[i + 1] for i in (0, 2, 4)):
        raise ValueError('Total jurnal tidak seimbang.')
    return Report(tuple(rows), totals)
