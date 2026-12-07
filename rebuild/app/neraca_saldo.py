"""Read-only trial balance from canonical journals; amounts remain integer minor."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from .isian_tanggal import parse as parse_date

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
    totals = [0] * 6
    for code, name, active, parent, opening, debit, credit, closing in result:
        opening, debit, credit, closing = map(minor, (opening, debit, credit, closing))
        if debit < 0 or credit < 0 or closing != opening + debit - credit:
            raise ValueError('Rekonsiliasi laporan tidak sesuai.')
        row = Row(code, name, active, parent, opening, debit, credit, closing)
        rows.append(row)
        for i, amount in enumerate(row.columns):
            totals[i] += amount
    totals = tuple(totals)
    if any(totals[i] != totals[i + 1] for i in (0, 2, 4)):
        raise ValueError('Total jurnal tidak seimbang.')
    return Report(tuple(rows), totals)


@dataclass(frozen=True)
class PageReport:
    rows: tuple
    totals: tuple
    count: int
    page: int
    per_page: int


def read_page(connection, selected, page=1, per_page=20):
    """Aggregate the entire authorized period in SQL; transfer one account page."""
    if type(selected) is not Period or selected.start > selected.end:
        raise ValueError('Rentang laporan tidak sah.')
    if type(page) is not int or not 1 <= page <= 100000 or type(per_page) is not int or per_page not in (10,20,50,100):
        raise ValueError('Halaman laporan tidak sah.')
    connection.execute("SET LOCAL statement_timeout = '3s'")
    connection.execute("SET LOCAL lock_timeout = '500ms'")
    filtered = QUERY.rsplit('ORDER BY kode', 1)[0]
    params = dict(start=selected.start, end=selected.end, zero=selected.zero)
    summary = connection.execute("WITH filtered AS ("+filtered+""" )
        SELECT count(*), coalesce(sum(greatest(opening,0)),0),
        coalesce(sum(greatest(-opening,0)),0), coalesce(sum(debit),0),
        coalesce(sum(credit),0), coalesce(sum(greatest(closing,0)),0),
        coalesce(sum(greatest(-closing,0)),0),
        coalesce(bool_and(debit>=0 AND credit>=0 AND closing=opening+debit-credit),true)
        FROM filtered""",params).fetchone()
    count, *values, consistent = summary
    totals = tuple(map(minor, values))
    if not consistent or any(totals[i] != totals[i+1] for i in (0,2,4)):
        raise ValueError('Total jurnal tidak seimbang.')
    effective = min(page,max(1,(count+per_page-1)//per_page))
    rows=[]
    for code,name,active,parent,o,d,k,c in connection.execute(filtered+' ORDER BY kode LIMIT %(limit)s OFFSET %(offset)s',
            dict(params,limit=per_page,offset=(effective-1)*per_page)).fetchall():
        o,d,k,c=map(minor,(o,d,k,c))
        if d<0 or k<0 or c!=o+d-k:raise ValueError('Rekonsiliasi laporan tidak sesuai.')
        rows.append(Row(code,name,active,parent,o,d,k,c))
    return PageReport(tuple(rows),totals,count,effective,per_page)
