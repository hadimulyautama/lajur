"""Boleh masuk? Console yang memeriksa kata sandi dan aksesnya.

Lajur tak punya layar ganti sandi, dan tak bisa tahu apakah sandi yang
tersimpan di sini masih yang terbaru. Karena itu saat Console mati login baru
ditunda, bukan jatuh ke sandi lama: sandi yang sudah diganti atau akses yang
sudah dicabut tidak boleh hidup kembali.
"""
import logging

from ..persistence import console as mc

log = logging.getLogger('lajur.akun_console')
SALAH = 'Email atau kata sandi tidak cocok. Periksa isian dan coba lagi.'
CABUT = 'Akses Anda ke Lajur sudah dicabut. Hubungi Super Admin.'
TAHAN = 'Terlalu banyak percobaan pada akun ini. Coba lagi 5 menit lagi.'
PUTUS = 'Console sedang tidak terjangkau, jadi akun ini belum bisa diperiksa. Coba lagi sebentar.'


class Tolak(Exception):
    def __init__(self, status, pesan):
        super().__init__(pesan)
        self.status, self.pesan = status, pesan


def periksa(akun_id, sandi, cocok_lokal):
    """Akses Console, atau None bila akunnya belum dihubungkan (cara lama).

    `akun_id` None = email tak dikenal; Console tetap ditanya supaya waktunya
    tidak membocorkan email mana yang terdaftar.
    """
    try:
        try:
            return mc.periksa_sandi(akun_id or '0', sandi)
        except mc.ConsoleMenolak as e:
            if e.sebab == 'access':
                raise Tolak(403, CABUT) from None
            # Alasan lain hanya diberitahukan kepada orang yang sandinya terbukti.
            if akun_id is None or not cocok_lokal or e.sebab == 'password':
                raise Tolak(401, SALAH) from None
            if e.sebab == 'not_linked':
                return None
            if e.sebab != 'enroll':
                raise Tolak(403, CABUT) from None
        return mc.simpan_sandi(akun_id, sandi)
    except mc.ConsoleMenahan:
        raise (Tolak(429, TAHAN) if akun_id else Tolak(401, SALAH)) from None
    except mc.SandiTakDiterima:
        log.warning('Sandi akun %s tidak diterima Console.', akun_id)
        return None
    except mc.ConsoleMenolak:
        raise Tolak(403, CABUT) from None
    except mc.ConsolePutus as e:
        log.warning('Login ditunda: Console tidak menjawab (%s).', e)
        raise Tolak(503, PUTUS) from None
