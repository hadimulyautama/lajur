"""Installable app metadata: public, static, no session or company data."""
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, JSONResponse

router = APIRouter()
ROOT = Path(__file__).resolve().parent / 'pwa_ikon'
ICONS = {'lajur-icon-180.png': 'image/png', 'lajur-icon-192.png': 'image/png',
         'lajur-icon-512.png': 'image/png', 'favicon.svg': 'image/svg+xml'}
# "/" opens Beranda with an active session and the login form without one.
MANIFEST = {
    'id': '/', 'name': 'Lajur', 'short_name': 'Lajur', 'description': 'Pembukuan multi-perusahaan',
    'lang': 'id', 'start_url': '/', 'scope': '/', 'display': 'standalone',
    'background_color': '#0f4744', 'theme_color': '#0f4744',
    'icons': [{'src': '/static/lajur-icon-%d.png' % size, 'sizes': '%dx%d' % (size, size), 'type': 'image/png'}
              for size in (192, 512)],
}
HEAD = ('<link rel="manifest" href="/static/manifest.webmanifest">'
        '<link rel="apple-touch-icon" href="/static/lajur-icon-180.png">'
        '<link rel="icon" href="/static/favicon.svg" type="image/svg+xml">'
        '<meta name="apple-mobile-web-app-title" content="Lajur">')
HEADERS = {'Cache-Control': 'public, max-age=3600', 'X-Content-Type-Options': 'nosniff'}


@router.get('/static/manifest.webmanifest')
def manifest():
    return JSONResponse(MANIFEST, media_type='application/manifest+json', headers=HEADERS)


@router.get('/static/{name}')
def icon(name: str):
    if name not in ICONS: raise HTTPException(404, 'Tidak tersedia.')
    return FileResponse(ROOT / name, media_type=ICONS[name], headers=HEADERS)
