"""Canonical P/L movements only. No inferred closing classification or posting."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import re

QUERY = """
SELECT r.kode,r.nama,r.kategori,r.aktif,r.induk_kode,
       sum(b.debit),sum(b.kredit),count(*)
FROM lajur.jurnal j
JOIN lajur.baris_jurnal b
  ON (b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)
JOIN lajur.rekening r
  ON (r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)
WHERE j.tanggal BETWEEN %(start)s AND %(end)s
  AND r.kategori IN ('pendapatan','beban')
GROUP BY r.kode,r.nama,r.kategori,r.aktif,r.induk_kode
ORDER BY CASE r.kategori WHEN 'pendapatan' THEN 0 ELSE 1 END,r.kode
"""

class InvalidRange(ValueError):
    def __init__(self, errors):
        super().__init__('Periksa tanggal laporan.')
        self.errors = errors

@dataclass(frozen=True)
class Period:
    start: date
    end: date

def period(values,today):
    if not values:
        return Period(today.replace(day=1),today)
    errors={};dates={}
    for key in ('awal','akhir'):
        try:
            value=values.get(key,'')
            if not isinstance(value,str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',value):raise ValueError
            dates[key]=date.fromisoformat(value)
        except ValueError:errors[key]='Isi tanggal kalender yang sah.'
    if not errors and dates['awal']>dates['akhir']:errors['akhir']='Tanggal akhir harus sama atau setelah tanggal awal.'
    if errors:raise InvalidRange(errors)
    return Period(dates['awal'],dates['akhir'])

def minor(value):
    if type(value) is int:return value
    if isinstance(value,Decimal) and value.is_finite() and value==value.to_integral_value():return int(value)
    raise ValueError('Nilai jurnal tidak utuh.')

@dataclass(frozen=True)
class Row:
    code: str
    name: str
    category: str
    active: bool
    parent: str | None
    debit: int
    credit: int
    activity_lines: int

    @property
    def amount(self):
        return self.credit-self.debit if self.category=='pendapatan' else self.debit-self.credit

@dataclass(frozen=True)
class Report:
    rows: tuple
    income: int
    expense: int
    activity_lines: int

    @property
    def canonical_difference(self):return self.income-self.expense

    @property
    def verified_profit(self):return None

    @property
    def has_activity(self):return self.activity_lines>0

def read(connection,selected):
    if type(selected) is not Period or type(selected.start) is not date or type(selected.end) is not date or selected.start>selected.end:raise ValueError('Rentang laporan tidak sah.')
    connection.execute("SET LOCAL statement_timeout = '3s'")
    connection.execute("SET LOCAL lock_timeout = '500ms'")
    records=connection.execute(QUERY,dict(start=selected.start,end=selected.end)).fetchall()
    rows=[];seen=set()
    for code,name,category,active,parent,debit,credit,lines in records:
        debit,credit,lines=map(minor,(debit,credit,lines))
        if category not in ('pendapatan','beban') or debit<0 or credit<0 or lines<=0 or not (debit or credit) or code in seen:raise ValueError('Rincian jurnal tidak sesuai.')
        seen.add(code);rows.append(Row(code,name,category,active,parent,debit,credit,lines))
    income=sum(row.amount for row in rows if row.category=='pendapatan')
    expense=sum(row.amount for row in rows if row.category=='beban')
    return Report(tuple(rows),income,expense,sum(row.activity_lines for row in rows))
