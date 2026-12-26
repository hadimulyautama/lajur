"""Daftar akun manusia untuk Console. Sidik sandi tidak pernah ikut dibaca."""
import os

from ... import db

_DARI = """FROM lajur.pengguna u JOIN lajur.keanggotaan m ON m.pengguna_id=u.id
 WHERE m.perusahaan_id=%(p)s AND coalesce(to_jsonb(u)->>'jenis_subjek','manusia')='manusia'"""
_KOLOM = "SELECT u.id,u.email,m.peran,(u.aktif AND m.aktif) "


def _perusahaan(c):
    """Perusahaan yang dihubungkan ke Console. Bila ada beberapa, pemilik
    layanan memilihnya lewat LAJUR_CONSOLE_COMPANY; tidak ditebak."""
    rows = c.execute("""SELECT DISTINCT p.id,p.nama FROM lajur.perusahaan p JOIN lajur.keanggotaan m ON m.perusahaan_id=p.id
      JOIN lajur.pengguna u ON u.id=m.pengguna_id WHERE p.aktif AND m.aktif AND u.aktif
      AND coalesce(to_jsonb(u)->>'jenis_subjek','manusia')='manusia' ORDER BY p.id""").fetchall()
    pilihan = os.environ.get('LAJUR_CONSOLE_COMPANY', '')
    if pilihan:
        rows = [r for r in rows if str(r[0]) == pilihan]
    return (rows[0] if len(rows) == 1 else None), rows


def _akun(r):
    return dict(akun_id=str(r[0]), username=r[1], nama=r[1], peran=r[2], aktif=r[3])


def daftar(cari, halaman, ukuran):
    with db.identitas() as c:
        p, pilihan = _perusahaan(c)
        if p is None:
            return dict(perusahaan=None, akun=[], jumlah=0, pilihan=[dict(id=str(i), nama=n) for i, n in pilihan])
        nilai = dict(p=p[0], cari=cari.lower(), n=ukuran, lewat=(halaman - 1) * ukuran)
        saring = _DARI + ' AND strpos(lower(u.email),%(cari)s)>0'
        jumlah = c.execute('SELECT count(*) ' + saring, nilai).fetchone()[0]
        rows = c.execute(_KOLOM + saring + ' ORDER BY lower(u.email),u.id LIMIT %(n)s OFFSET %(lewat)s', nilai).fetchall()
    return dict(perusahaan=dict(id=str(p[0]), nama=p[1]), akun=[_akun(r) for r in rows], jumlah=jumlah)


def satu(akun_id):
    with db.identitas() as c:
        p, _ = _perusahaan(c)
        r = p and c.execute(_KOLOM + _DARI + ' AND u.id=%(u)s', dict(p=p[0], u=akun_id)).fetchone()
    return dict(perusahaan=dict(id=str(p[0]), nama=p[1]), akun=_akun(r)) if r else None
