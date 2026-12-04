"""Fixed identity and server-selected tenant principals; no SQLite fallback."""
import json
import os
import re
import psycopg
from .konfigurasi import database


def _connect(user, password):
    config = database(dict(os.environ))
    connection = psycopg.connect(host=config.host, dbname=config.nama, user=user, password=password,
                                 sslmode='verify-full', sslrootcert=config.ca, connect_timeout=3)
    if not connection.pgconn.ssl_in_use:
        connection.close()
        raise ValueError('Koneksi privat tidak tersedia.')
    return connection


def identitas():
    config = database(dict(os.environ))
    return _connect(config.pengguna, config.sandi)


def role_password(role):
    if type(role) is not str or not re.fullmatch(r'lajur_[a-z0-9_]{1,55}', role):
        raise ValueError('Akses perusahaan tidak tersedia.')
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result: raise ValueError
            result[key] = value
        return result
    secrets = json.loads(os.environ.get('LAJUR_ROLE_PASSWORDS_JSON', ''), object_pairs_hook=unique)
    if type(secrets) is not dict or role not in secrets or type(secrets[role]) is not str or not secrets[role]:
        raise ValueError('Akses perusahaan tidak tersedia.')
    return secrets[role]


def perusahaan(role):
    return _connect(role, role_password(role))
