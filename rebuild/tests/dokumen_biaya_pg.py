"""Draf multibaris: uji PostgreSQL privat yang dibuat oleh pipeline CI."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from biaya_terutang_pg import fid, limited
from kontak_pg import base, ledger_snapshot, real
from test_dokumen_biaya import item

DAY = date(2026, 1, 15)
FUNCTION = 'SELECT lajur.simpan_draf_dokumen_biaya(%s,%s,%s,%s,%s,%s,%s)'


def simpan(conn, ident, revision, request, rows, number='', ref='Uji dokumen'):
    return conn.execute(FUNCTION, (ident, revision, request, number, DAY, ref, Jsonb(rows))).fetchone()[0]


def ditolak(conn, ident, revision, request, rows, *, number='', state='P0003'):
    try:
        simpan(conn, ident, revision, request, rows, number)
    except psycopg.Error as exc:
        assert exc.sqlstate == state, exc
    else:
        raise AssertionError('Permintaan seharusnya tidak tersimpan')


def satu_as_a(rows):
    ident=uuid4()
    with limited('a') as conn:
        assert simpan(conn, ident, 0, uuid4(), rows)==1
        return conn.execute('SELECT nomor FROM lajur.draf_dokumen_biaya WHERE id=%s',(ident,)).fetchone()[0]


with real(**base, autocommit=True) as admin, limited('a') as a, limited('b') as b:
    assert admin.execute("SELECT current_database(),current_setting('server_version_num')").fetchone()==('postgres','180007')
    baseline=ledger_snapshot(admin)
    doc,key=uuid4(),uuid4()
    rows=[item(fid('pemasok-a'), akun_kas='1110'), item(fid('pelanggan-a'), akun_kas='1130', tag=['makan'])]
    assert simpan(a,doc,0,key,rows)==1
    assert simpan(a,doc,0,key,rows)==1
    assert a.execute('SELECT nomor,tanggal,referensi,item,revisi FROM lajur.draf_dokumen_biaya WHERE id=%s',(doc,)).fetchone()==(
        'BY-2026-1',DAY,'Uji dokumen',rows,1)
    ditolak(a,doc,0,key,[rows[0]])
    ditolak(a,uuid4(),0,uuid4(),[item(fid('pemasok-b'))],state='22023')
    assert simpan(a,doc,1,uuid4(),list(reversed(rows)),number='BY-2026-1')==2
    ditolak(a,doc,1,uuid4(),rows)
    assert b.execute('SELECT id FROM lajur.draf_dokumen_biaya WHERE id=%s',(doc,)).fetchone() is None
    ditolak(b,doc,1,uuid4(),[item(fid('pemasok-b'))])
    assert simpan(b,uuid4(),0,uuid4(),[item(fid('pemasok-b'))])==1
    assert b.execute('SELECT nomor FROM lajur.draf_dokumen_biaya').fetchall()==[('BY-2026-1',)]
    assert simpan(a,uuid4(),0,uuid4(),rows,'KAS-001')==1
    ditolak(a,uuid4(),0,uuid4(),rows,number='kas-001',state='23505')
    assert not a.execute("SELECT has_table_privilege(current_user,'lajur.draf_dokumen_biaya','INSERT,UPDATE,DELETE')").fetchone()[0]
    assert not a.execute("SELECT has_table_privilege(current_user,'lajur.audit_draf_dokumen_biaya','SELECT,INSERT,UPDATE,DELETE')").fetchone()[0]
    with ThreadPoolExecutor(max_workers=2) as pool:
        numbers=list(pool.map(satu_as_a,[rows,rows]))
    assert sorted(numbers)==['BY-2026-2','BY-2026-3']
    assert ledger_snapshot(admin)==baseline
    assert admin.execute('SELECT count(*) FROM lajur.audit_draf_dokumen_biaya WHERE id=%s',(doc,)).fetchone()==(2,)
    print('PASS multi-item draft create, recall, edit, replay, concurrent numbering, tenant scope, immutable audit and unchanged ledger')
