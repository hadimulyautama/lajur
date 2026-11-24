"""PostgreSQL khusus Lajur: tanpa SQLite atau koneksi jaringan publik."""
from dataclasses import dataclass, field
from pathlib import Path
import re


@dataclass(frozen=True)
class Database:
    host: str
    nama: str
    pengguna: str
    sandi: str = field(repr=False)
    ca: str


def database(values: dict[str, str]) -> Database:
    host = values.get('LAJUR_DB_HOST', '')
    name = values.get('LAJUR_DB_NAME', '')
    user = values.get('LAJUR_DB_USER', '')
    password = values.get('LAJUR_DB_PASSWORD', '')
    ca = values.get('LAJUR_DB_CA', '')
    if (not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.railway\.internal', host)
        or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', name)
        or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', user)
        or user in {'postgres', 'root'} or name in {'postgres', 'template0', 'template1'}
        or not password or any(c in password for c in '\x00\r\n')
        or not ca or not Path(ca).is_absolute()):
        raise ValueError('Konfigurasi database Lajur belum lengkap.')
    return Database(host, name, user, password, ca)
