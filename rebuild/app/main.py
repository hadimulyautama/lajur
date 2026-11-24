"""Proses web baru; rute bisnis tetap tertutup sampai autentikasi siap."""
import os
import psycopg
from fastapi import FastAPI
from fastapi.responses import PlainTextResponse, RedirectResponse
from .konfigurasi import database
from .web import router

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(router)


@app.middleware('http')
async def host_guard(request, call_next):
    # Railway health probes may use an infrastructure Host; no business route
    # receives that exception.
    if request.url.path != '/health':
        from .web import _settings
        try: host, _ = _settings()
        except Exception: return PlainTextResponse('Belum siap', status_code=503)
        if request.headers.get('host') != host:
            return PlainTextResponse('Tidak tersedia', status_code=400)
    return await call_next(request)


@app.get('/')
def index():
    return RedirectResponse('/login', status_code=303)


@app.get('/health')
def health():
    try:
        from .web import _settings
        _settings()
        config = database(dict(os.environ))
        with psycopg.connect(host=config.host, dbname=config.nama, user=config.pengguna,
                             password=config.sandi, sslmode='verify-full', sslrootcert=config.ca,
                             connect_timeout=3) as connection:
            if not connection.pgconn.ssl_in_use:
                raise ValueError
            check = connection.execute("""SELECT
                to_regclass('lajur.sesi') IS NOT NULL,
                to_regclass('lajur.pengguna') IS NOT NULL,
                to_regclass('lajur.prinsipal') IS NOT NULL,
                to_regclass('lajur.draf') IS NOT NULL,
                EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname=current_user
                        AND NOT rolsuper AND NOT rolbypassrls AND NOT rolcreaterole AND NOT rolcreatedb),
                current_database(),current_user""").fetchone()
            if check != (True, True, True, True, True, config.nama, config.pengguna):
                raise ValueError
    except Exception:
        return PlainTextResponse('Belum siap', status_code=503, headers={'Cache-Control': 'no-store'})
    return PlainTextResponse('ok', headers={'Cache-Control': 'no-store'})
