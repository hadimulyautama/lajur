"""Pertanyaan Lajur kepada Console, antar-server.

Kontrak: contracts/openapi/console-identity-v2.json di repo website. Akun
dikenali dari UUID pengguna Lajur yang dihubungkan pemilik di Console.
"""
import http.client
import json
import os
import ssl
from dataclasses import dataclass
from urllib.parse import urlsplit

APP, SKEMA, BATAS = 'lajur', 'hmu.console.app-access.v1', 16384


class ConsolePutus(Exception):
    """Tak ada jawaban yang bisa dipegang dari Console."""


class ConsoleMenolak(Exception):
    """Console menjawab "tidak", dengan `sebab`:

    password    kata sandinya salah
    access      kata sandinya benar, aksesnya dicabut
    closed      aksesnya dicabut atau dilepas; kata sandi belum terbukti
    enroll      boleh masuk, Console belum menyimpan kata sandinya
    not_linked  belum pernah dihubungkan ke Console
    owner       sandi pemilik Console tak bisa disetel dari aplikasi
    """

    def __init__(self, sebab):
        super().__init__(sebab)
        self.sebab = sebab


class ConsoleMenahan(Exception):
    """Terlalu banyak percobaan pada akun ini."""


class SandiTakDiterima(Exception):
    """Console menolak menyimpan kata sandi ini."""


@dataclass(frozen=True)
class Akses:
    subjek: int
    versi: int
    akun_id: str


def kunci():
    return os.environ.get('LAJUR_CONSOLE_SECRET', '')


def _alamat():
    """(aman, host, port), atau None bila belum dipasang dengan benar."""
    try:
        u = urlsplit(os.environ.get('LAJUR_CONSOLE_URL', ''))
        lokal = u.scheme == 'http' and u.hostname in ('127.0.0.1', 'localhost') and not os.environ.get('RAILWAY_ENVIRONMENT_ID')
        if (u.scheme != 'https' and not lokal) or not u.hostname or u.path or u.query or u.fragment or u.username or len(kunci()) < 32:
            return None
        return u.scheme == 'https', u.hostname, u.port
    except ValueError:
        return None


def aktif():
    return _alamat() is not None


def _kirim(jalur, isi):
    """Satu permintaan tanpa mengikuti pengalihan. -> (status, isi)."""
    aman, host, port = _alamat()
    c = (http.client.HTTPSConnection(host, port, timeout=3, context=ssl.create_default_context()) if aman
         else http.client.HTTPConnection(host, port, timeout=3))
    try:
        c.request('POST', f'/api/console/v2/apps/{APP}/login/{jalur}', body=json.dumps(isi).encode(),
                  headers={'Authorization': 'Bearer ' + kunci(), 'Content-Type': 'application/json', 'Accept': 'application/json'})
        r = c.getresponse()
        return r.status, r.read(BATAS + 1)
    finally:
        c.close()


def _minta(jalur, isi):
    try:
        return _kirim(jalur, isi)
    except (OSError, http.client.HTTPException) as e:
        raise ConsolePutus(type(e).__name__) from None


def _baca(jawab, akun_id):
    status, isi = jawab
    if status == 429:
        raise ConsoleMenahan
    if status != 200 or len(isi) > BATAS:
        raise ConsolePutus(f'HTTP {status}')
    try:
        d = json.loads(isi)
        if d['schema'] != SKEMA or d['audience'] != APP or type(d['active']) is not bool:
            raise ValueError
        if not d['active']:
            raise ConsoleMenolak(str(d.get('reason') or 'closed'))
        akses = Akses(int(d['subject']), int(d['auth_version']), str(d['external_subject']))
    except (ValueError, KeyError, TypeError):
        raise ConsolePutus('jawaban tak dikenal') from None
    if akses.akun_id != akun_id:
        raise ConsolePutus('akun lain')
    return akses


def periksa_sandi(akun_id, sandi):
    return _baca(_minta('verify', {'external_subject': akun_id, 'password': sandi}), akun_id)


def status_akun(akun_id):
    return _baca(_minta('status', {'external_subject': akun_id}), akun_id)


def simpan_sandi(akun_id, sandi):
    """Console membuat hash-nya sendiri dari sandi yang baru terbukti benar.
    Sandi yang sudah ada di Console tidak pernah ditimpa dari sini."""
    jawab = _minta('password', {'external_subject': akun_id, 'password': sandi, 'replace': False})
    if jawab[0] == 400:
        raise SandiTakDiterima
    if jawab[0] == 403:
        raise ConsoleMenolak('owner')
    return _baca(jawab, akun_id)
