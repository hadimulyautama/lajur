"""Human-readable Indonesian dates; machine fields and parsers keep ISO values."""
from datetime import date,datetime
from zoneinfo import ZoneInfo


def hari_ini():
    """Tanggal kerja pengguna. Server berjalan UTC, tertinggal sampai pukul 07.00 WIB."""
    return datetime.now(ZoneInfo('Asia/Jakarta')).date()


def tanggal_tampil(value):
    if value is None or value=='':return '—'
    if isinstance(value,datetime):
        value=value.astimezone(ZoneInfo('Asia/Jakarta')).date() if value.tzinfo else value.date()
    elif isinstance(value,str):
        try:value=date.fromisoformat(value)
        except ValueError:return value
    if not isinstance(value,date):return str(value)
    return f'{value.day:02d}-{value.month:02d}-{value.year:04d}'


def waktu_tampil(value):
    if not isinstance(value,datetime):return tanggal_tampil(value)
    local=value.astimezone(ZoneInfo('Asia/Jakarta')) if value.tzinfo else value
    return tanggal_tampil(local)+f' {local.hour:02d}:{local.minute:02d}'+(' WIB' if value.tzinfo else '')
