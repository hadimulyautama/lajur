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
    # Existing accounting service uses its dedicated default database. Permit
    # it only for this exact Railway project, environment, and referenced DB
    # service; web credentials must still be non-superuser and TLS verified.
    dedicated = (values.get('RAILWAY_PROJECT_ID') == '5518c07b-e1c9-4876-ae5c-89ac304ca476'
                 and values.get('RAILWAY_ENVIRONMENT_ID') == 'd88245f4-e0cc-4040-83ea-4ea6406ff50b'
                 and values.get('LAJUR_DB_SERVICE_ID') == '83038144-9a2f-47f7-9644-7346cea62ea6')
    if (not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.railway\.internal', host)
        or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', name)
        or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', user)
        or user in {'postgres', 'root'} or name in {'template0', 'template1'}
        or (name == 'postgres' and not dedicated)
        or not password or any(c in password for c in '\x00\r\n')
        or not ca or not Path(ca).is_absolute()):
        raise ValueError('Konfigurasi database Lajur belum lengkap.')
    return Database(host, name, user, password, ca)
