"""Navigation between the two legacy expense entry pages."""
from .navigasi_halaman import halaman

HOME = '/biaya'
NEW = HOME + '/baru'
PAY_LATER = '/biaya-terutang/baru'


def choice(active, later_available):
    if not later_available:
        return ''
    return halaman('Halaman biaya format sebelumnya',[
        ('sekarang', NEW, 'Tambah biaya dibayar'),
        ('nanti', PAY_LATER, 'Tambah biaya terutang'),
    ],active,show_title=False)
