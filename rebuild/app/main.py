"""Proses web baru; rute bisnis tetap tertutup sampai autentikasi siap."""
import os
import psycopg
from fastapi import FastAPI
from fastapi.responses import PlainTextResponse
from .konfigurasi import database

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get('/health')
def health():
    try:
        config = database(dict(os.environ))
        with psycopg.connect(host=config.host, dbname=config.nama, user=config.pengguna,
                             password=config.sandi, sslmode='verify-full', sslrootcert=config.ca,
                             connect_timeout=3) as connection:
            if not connection.pgconn.ssl_in_use or connection.execute('SELECT 1').fetchone() != (1,):
                raise ValueError
    except Exception:
        return PlainTextResponse('Belum siap', status_code=503, headers={'Cache-Control': 'no-store'})
    return PlainTextResponse('ok', headers={'Cache-Control': 'no-store'})
