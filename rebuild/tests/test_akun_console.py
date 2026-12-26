"""Login Lajur diperiksa Console: jawaban, sesi, dan alamat antar-server."""
import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parents[1]))
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import sandi, web
from app.akun_console.business import masuk, sesi
from app.akun_console.persistence import akun, console
from app.akun_console.presentation import endpoints

A, KUNCI, SANDI, BARU = '5f1f4a7e-0000-4000-8000-000000000001', 'k' * 40, 'sandi-sintetis-lama', 'sandi-sintetis-baru'
ACAK = 'a' * 43


class Tiruan(BaseHTTPRequestHandler):
    def do_POST(self):
        s, isi = self.server, json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        s.catatan.append((self.path.rsplit('/', 1)[1], isi, self.headers['Authorization']))
        status, jawab = s.jawab(self.path.rsplit('/', 1)[1], isi)
        data = json.dumps(jawab).encode()
        self.send_response(status)
        if status == 302:
            self.send_header('Location', 'http://127.0.0.1:1/')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


def ya(akun_id=A, versi=2):
    return 200, dict(schema=console.SKEMA, audience='lajur', active=True, subject=7, auth_version=versi,
                     external_subject=akun_id, companies=[dict(company_id=2, external_company_id='x')])


def tidak(sebab):
    return 200, dict(schema=console.SKEMA, audience='lajur', active=False, reason=sebab)


class Dasar(unittest.TestCase):
    def setUp(self):
        self.s = HTTPServer(('127.0.0.1', 0), Tiruan)
        self.s.catatan, self.s.jawab = [], lambda j, i: ya()
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.addCleanup(self.s.server_close)
        self.addCleanup(self.s.shutdown)
        p = patch.dict(os.environ, {'LAJUR_CONSOLE_URL': f'http://127.0.0.1:{self.s.server_port}', 'LAJUR_CONSOLE_SECRET': KUNCI})
        p.start()
        self.addCleanup(p.stop)
        os.environ.pop('RAILWAY_ENVIRONMENT_ID', None)
        sesi.bersihkan()

    def tolak(self, status, pesan, *a):
        with self.assertRaises(masuk.Tolak) as e:
            masuk.periksa(*a)
        self.assertEqual((e.exception.status, e.exception.pesan), (status, pesan))


class Keputusan(Dasar):
    def test_console_menentukan_walau_sandi_lokal_berbeda(self):
        self.assertEqual(masuk.periksa(A, BARU, False), console.Akses(7, 2, A))
        self.assertEqual(self.s.catatan, [('verify', {'external_subject': A, 'password': BARU}, 'Bearer ' + KUNCI)])
        self.s.jawab = lambda j, i: tidak('password')
        self.tolak(401, masuk.SALAH, A, SANDI, True)

    def test_akses_dicabut(self):
        self.s.jawab = lambda j, i: tidak('access')
        self.tolak(403, masuk.CABUT, A, SANDI, False)
        self.s.jawab = lambda j, i: tidak('closed')
        self.tolak(403, masuk.CABUT, A, SANDI, True)
        self.tolak(401, masuk.SALAH, A, 'bukan-sandinya', False)

    def test_login_pertama_mendaftarkan_sandi_yang_terbukti(self):
        self.s.jawab = lambda j, i: tidak('enroll') if j == 'verify' else ya()
        self.assertEqual(masuk.periksa(A, SANDI, True), console.Akses(7, 2, A))
        self.assertEqual(self.s.catatan[1][:2], ('password', {'external_subject': A, 'password': SANDI, 'replace': False}))
        self.s.catatan.clear()
        self.tolak(401, masuk.SALAH, A, 'bukan-sandinya', False)
        self.assertEqual([c[0] for c in self.s.catatan], ['verify'])

    def test_belum_dihubungkan_memakai_cara_lama(self):
        self.s.jawab = lambda j, i: tidak('not_linked')
        self.assertIsNone(masuk.periksa(A, SANDI, True))
        self.tolak(401, masuk.SALAH, A, 'bukan-sandinya', False)
        self.tolak(401, masuk.SALAH, None, SANDI, False)
        self.assertEqual(self.s.catatan[-1][1]['external_subject'], '0')

    def test_gangguan_tidak_menghidupkan_sandi_lama(self):
        for jawab in ((500, {}), (302, {}), (200, {'schema': 'lain'}), ya('akun-lain'), (401, {})):
            self.s.jawab = lambda j, i, jawab=jawab: jawab
            self.tolak(503, masuk.PUTUS, A, SANDI, True)
        self.s.jawab = lambda j, i: tidak('enroll') if j == 'verify' else (409, {})
        self.tolak(503, masuk.PUTUS, A, SANDI, True)
        with patch.dict(os.environ, LAJUR_CONSOLE_URL='http://127.0.0.1:1'):
            self.tolak(503, masuk.PUTUS, A, SANDI, True)
        self.s.jawab = lambda j, i: (429, {})
        self.tolak(429, masuk.TAHAN, A, SANDI, True)

    def test_setelan_tidak_lengkap_berarti_belum_dipasang(self):
        self.assertTrue(console.aktif())
        for ubah in (dict(LAJUR_CONSOLE_SECRET='pendek'), dict(LAJUR_CONSOLE_URL=''), dict(LAJUR_CONSOLE_URL='http://console.example.test'),
                     dict(LAJUR_CONSOLE_URL='https://console.example.test/x'), dict(RAILWAY_ENVIRONMENT_ID='ada')):
            with patch.dict(os.environ, ubah):
                self.assertFalse(console.aktif(), ubah)


class Sesi(Dasar):
    def test_token_membawa_akses(self):
        t = sesi.token(ACAK, console.Akses(7, 2, A))
        self.assertEqual(t, ACAK + '-c7v2')
        self.assertRegex(sesi.token(ACAK, console.Akses(2**63 - 1, 2**31 - 1, A)), r'^[A-Za-z0-9_-]{40,100}$')
        self.assertEqual(sesi.token(ACAK, None), ACAK)
        self.assertTrue(sesi.masih_berlaku(t, A))
        self.assertTrue(sesi.masih_berlaku(t, A))
        self.assertEqual(len(self.s.catatan), 1)

    def test_versi_berubah_atau_dicabut_mengakhiri_sesi(self):
        t = sesi.token(ACAK, console.Akses(7, 1, A))
        self.assertFalse(sesi.masih_berlaku(t, A))
        for sebab in ('closed', 'not_linked', 'enroll'):
            sesi.bersihkan()
            self.s.jawab = lambda j, i, sebab=sebab: tidak(sebab)
            self.assertFalse(sesi.masih_berlaku(t, A))
            self.assertEqual(sesi.masih_berlaku(ACAK, A), sebab != 'closed')

    def test_dicabut_terasa_paling_lama_lima_menit(self):
        t, akses = ACAK + '-c7v2', console.Akses(7, 2, A)
        sesi.catat_berlaku(akses)
        self.s.jawab = lambda j, i: tidak('closed')
        self.assertTrue(sesi.masih_berlaku(t, A))
        kini = sesi.time.monotonic()
        with patch.object(sesi.time, 'monotonic', return_value=kini + 301):
            self.assertFalse(sesi.masih_berlaku(t, A))

    def test_console_mati_tidak_memutus_pekerjaan(self):
        self.s.jawab = lambda j, i: (503, {})
        for _ in range(3):
            self.assertTrue(sesi.masih_berlaku(ACAK + '-c7v2', A))
        self.assertEqual(len(self.s.catatan), 1)


class Halaman(Dasar):
    def koneksi(self, percobaan=1):
        c = MagicMock()
        c.__enter__.return_value = c
        c.jejak = []

        def jalankan(sql, p=None):
            c.jejak.append((sql, p))
            r = MagicMock()
            if 'count(*)' in sql: r.fetchone.return_value = (0,)
            elif 'INSERT INTO lajur.percobaan_login' in sql: r.fetchone.return_value = (percobaan,)
            elif 'sandi_hash' in sql: r.fetchone.return_value = (A, sandi.buat(SANDI))
            elif 'FROM lajur.perusahaan c' in sql: r.fetchall.return_value = [('p1',)]
            return r
        c.execute.side_effect = jalankan
        c.commit.side_effect = lambda: c.jejak.append(('COMMIT', None))
        return c

    def masuk(self, kata, percobaan=1):
        c = self.koneksi(percobaan)
        req = MagicMock(headers={'accept': 'application/json'})
        with patch.object(web, '_login_csrf'), patch.object(web.db, 'identitas', return_value=c):
            return web.login(req, 'a@contoh.invalid', kata, 'x'), c

    def test_token_tersimpan_dan_hitungan_disimpan_sebelum_bertanya(self):
        r, c = self.masuk(BARU)
        self.assertEqual((r.status_code, r.headers['location']), (303, '/beranda'))
        kue = [v for k, v in r.raw_headers if k == b'set-cookie' and v.startswith(b'lajur_session=')][0].decode().split('=', 1)[1].split(';')[0]
        self.assertTrue(kue.endswith('-c7v2'))
        sql = [s for s, _ in c.jejak]
        self.assertLess(sql.index('COMMIT'), next(i for i, s in enumerate(sql) if 'INSERT INTO lajur.sesi' in s))
        self.assertEqual(next(p for s, p in c.jejak if 'INSERT INTO lajur.sesi' in s)[0], web._hash(kue))

    def test_ditolak_tidak_membuat_sesi(self):
        self.s.jawab = lambda j, i: tidak('access')
        with self.assertRaises(web.HTTPException) as e:
            self.masuk(SANDI)
        self.assertEqual((e.exception.status_code, e.exception.detail), (403, masuk.CABUT))

    def test_lebih_dari_lima_percobaan_tidak_bertanya(self):
        with self.assertRaises(web.HTTPException) as e:
            self.masuk(BARU, percobaan=6)
        self.assertEqual((e.exception.status_code, self.s.catatan), (401, []))

    def test_tanpa_setelan_sama_seperti_dulu(self):
        with patch.dict(os.environ, LAJUR_CONSOLE_SECRET=''):
            r, c = self.masuk(SANDI)
            self.assertEqual(r.status_code, 303)
            self.assertNotIn('COMMIT', [s for s, _ in c.jejak])
            with self.assertRaises(web.HTTPException):
                self.masuk(BARU)
        self.assertEqual(self.s.catatan, [])


class AntarServer(Dasar):
    def test_perusahaan_tidak_ditebak(self):
        c = MagicMock()
        c.__enter__.return_value = c
        c.execute.return_value.fetchall.return_value = [('a', 'PT A'), ('b', 'PT B')]
        with patch.object(akun.db, 'identitas', return_value=c):
            self.assertEqual(akun.daftar('', 1, 20), dict(perusahaan=None, akun=[], jumlah=0, pilihan=[dict(id='a', nama='PT A'), dict(id='b', nama='PT B')]))
            self.assertIsNone(akun.satu(A))
            with patch.dict(os.environ, LAJUR_CONSOLE_COMPANY='b'):
                self.assertEqual(akun._perusahaan(c)[0], ('b', 'PT B'))

    def test_perlu_kunci_dan_masukan_sah(self):
        app = FastAPI()
        app.include_router(endpoints.router)
        k, h = TestClient(app), {'Authorization': 'Bearer ' + KUNCI}
        with patch.object(akun, 'daftar', return_value=dict(perusahaan=None, akun=[], jumlah=0)) as d, patch.object(akun, 'satu', return_value=None):
            alamat = '/internal/console/v2/akun'
            self.assertEqual(k.get(alamat).status_code, 403)
            self.assertEqual(k.get(alamat, headers={'Authorization': 'Bearer salah'}).status_code, 403)
            d.assert_not_called()
            r = k.get(alamat, params=dict(cari='a', halaman=2, ukuran=50), headers=h)
            self.assertEqual((r.status_code, r.headers['cache-control'], d.call_args.args), (200, 'no-store, private', ('a', 2, 50)))
            self.assertEqual(k.get(alamat + '?ukuran=7', headers=h).status_code, 422)
            self.assertEqual(k.get(alamat + '/bukan-uuid', headers=h).status_code, 422)
            self.assertEqual(k.get(alamat + '/' + A, headers=h).status_code, 404)
            with patch.dict(os.environ, LAJUR_CONSOLE_SECRET=''):
                self.assertEqual(k.get(alamat, headers=h).status_code, 503)


if __name__ == '__main__':
    unittest.main()
