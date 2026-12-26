"""Bolehkah sesi yang sudah berjalan diteruskan?

- ditanyakan ulang ke Console paling lama tiap SEGAR detik;
- jawaban "tidak" (dicabut, dilepas, sandinya diganti) memutusnya;
- Console yang tak terjangkau BUKAN jawaban "tidak": pekerjaan yang sedang
  berjalan diteruskan, dan pemeriksaan akun Lajur tetap berlaku.

Akses Console ikut di dalam token sesi. Yang disimpan database adalah sidik
seluruh token, jadi bagian itu tidak bisa diubah atau dibuang dari peramban.
"""
import logging
import re
import threading
import time

from ..persistence import console as mc

log = logging.getLogger('lajur.akun_console')
SEGAR, INGAT_TOLAK, JEDA_PUTUS, MAKS_INGATAN = 300.0, 15.0, 30.0, 2048
_KLAIM = re.compile(r'[A-Za-z0-9_-]{43}-c([1-9][0-9]{0,18})v([0-9]{1,10})')

_putus_sampai = 0.0
_ingatan = {}
_kunci = threading.Lock()


def bersihkan():
    global _putus_sampai
    _putus_sampai = 0.0
    _ingatan.clear()


def token(acak, akses):
    """`acak` = 43 huruf dari token_urlsafe(32)."""
    return acak if akses is None else f'{acak}-c{akses.subjek}v{akses.versi}'


def _baca_klaim(nilai):
    m = _KLAIM.fullmatch(nilai)
    return (int(m[1]), int(m[2])) if m else None


def _ingat(kunci, detik, boleh):
    with _kunci:
        if len(_ingatan) >= MAKS_INGATAN:
            _ingatan.clear()
        _ingatan[kunci] = (time.monotonic() + detik, boleh)
    return boleh


def catat_berlaku(akses):
    """Baru saja dibuktikan saat masuk; tak perlu ditanyakan lagi."""
    if akses is not None:
        _ingat((akses.akun_id, (akses.subjek, akses.versi)), SEGAR, True)


def masih_berlaku(nilai, akun_id):
    global _putus_sampai
    if not mc.aktif():
        return True
    akun_id = str(akun_id)
    klaim = _baca_klaim(nilai)
    kunci = (akun_id, klaim)
    ada = _ingatan.get(kunci)
    if ada and ada[0] > time.monotonic():
        return ada[1]
    if _putus_sampai > time.monotonic():
        return True
    try:
        akses = mc.status_akun(akun_id)
        # Sesi tanpa klaim dibuat sebelum akunnya dihubungkan.
        boleh = klaim is None or klaim == (akses.subjek, akses.versi)
    except mc.ConsoleMenolak as e:
        boleh = klaim is None and e.sebab in ('enroll', 'not_linked')
    except (mc.ConsolePutus, mc.ConsoleMenahan) as e:
        log.warning('Sesi belum bisa diperiksa ke Console (%s); sesi diteruskan.', e)
        _putus_sampai = time.monotonic() + JEDA_PUTUS
        return True
    return _ingat(kunci, SEGAR if boleh else INGAT_TOLAK, boleh)
