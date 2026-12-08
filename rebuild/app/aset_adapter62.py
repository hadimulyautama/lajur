"""Select release RPCs without falling back to isolated fixture writers."""
import importlib
import os
import re

FLAG='LAJUR_ASET_TETAP_ENABLED'
WRITE_FLAG='LAJUR_ASET_TETAP_WRITE_ENABLED'
RPCS={
 'simpan_aset_register':'simpan_aset_register62',
 'buat_perolehan_nonstok_kandidat':'buat_perolehan_aset62',
 'saldo_nonstok_kandidat':'saldo_perolehan_aset62',
 'snapshot_nonstok_kandidat':'snapshot_perolehan_aset62',
 'simpan_nonstok_kandidat':'simpan_perolehan_aset62',
 'simpan_penawaran_aset_kandidat':'simpan_penawaran_aset62',
 'bukti_aktif_aset_kandidat':'bukti_aktif_aset62',
 'simpan_penerimaan_aset_kandidat':'simpan_penerimaan_aset62',
 'simpan_rencana_susut_kandidat':'simpan_rencana_susut62',
 'snapshot_review_susut_kandidat':'snapshot_review_susut62',
 'review_susut_fixture':'review_susut62',
 'snapshot_susut_posting_kandidat':'snapshot_posting_susut62',
 'posting_susut_fixture':'posting_susut62',
 'snapshot_koreksi_susut_kandidat':'snapshot_koreksi_susut62',
 'balik_susut_fixture':'balik_susut62',
}


def configured():return FLAG in os.environ

def enabled(legacy=False):return os.environ.get(FLAG)=='1'and os.environ.get('LAJUR_POSTING_ENABLED')=='1' if configured() else bool(legacy)

def writable(legacy=False):
    return enabled() and os.environ.get(WRITE_FLAG)=='1' if configured() else bool(legacy)


def gate():
    try:return importlib.import_module(__package__+'.aset_gate62')
    except ModuleNotFoundError as exc:
        if exc.name!=__package__+'.aset_gate62':raise
        return None


def formal(conn):
    release=gate()
    return bool(release is not None and release.installed(conn))


def readiness(conn):
    release=gate()
    if release is not None and release.installed(conn):return bool(release.automatic_ready(conn))
    return False if configured() else None


def sql(conn,statement):
    if formal(conn):
        return re.sub(r'\blajur\.([a-zA-Z_][a-zA-Z_0-9]*)(?=\()',
                      lambda match:'lajur.'+RPCS.get(match[1],match[1]),statement)
    if configured():raise RuntimeError('Aset Tetap belum terpasang lengkap; tidak ada perubahan disimpan.')
    return statement


def token(value,operational,legacy):
    """Legacy inputs remain reproducible only outside formal release mode."""
    return value==operational or not configured() and value==legacy
