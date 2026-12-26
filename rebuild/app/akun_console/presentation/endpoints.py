"""Alamat antar-server untuk Console: siapa saja yang punya akun di Lajur."""
import hmac
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import JSONResponse

from ..persistence import akun
from ..persistence.console import aktif, kunci

_KEPALA = {'Cache-Control': 'no-store, private'}


def _server_console(authorization: str = Header('')):
    if not aktif():
        raise HTTPException(503, 'Belum dipasang.')
    if not hmac.compare_digest(('Bearer ' + kunci()).encode(), authorization.encode()):
        raise HTTPException(403, 'Permintaan tidak sah.')


router = APIRouter(prefix='/internal/console/v2/akun', dependencies=[Depends(_server_console)])


@router.get('')
def daftar(cari: str = Query('', max_length=100), halaman: int = Query(1, ge=1, le=100000), ukuran: int = Query(20)):
    if ukuran not in (10, 20, 50, 100):
        raise HTTPException(422, 'Ukuran halaman tidak tersedia.')
    return JSONResponse(akun.daftar(cari, halaman, ukuran), headers=_KEPALA)


@router.get('/{akun_id}')
def satu(akun_id: UUID):
    isi = akun.satu(akun_id)
    if isi is None:
        raise HTTPException(404, 'Akun tidak ditemukan.')
    return JSONResponse(isi, headers=_KEPALA)
