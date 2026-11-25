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

# Mount the editor only in this disposable test process. The Beta app never
# includes this router at this stage.
from fastapi.testclient import TestClient
from app.dokumen_biaya_draf_web import router, URL
from app.main import app
from biaya_terutang_pg import settings
from kontak_pg import login, origin
from test_pajak_stream import Markup

def hidden(raw, name):
    fields = Markup(raw).find('input', name=name, type='hidden')
    assert len(fields)==1, name
    return fields[0]['value']

def editor_submit(client, url, row_values, html, action):
    data={name:hidden(html,name) for name in ('csrf','company','request_key','revisi')}
    data.update(nomor='',tanggal='2026-01-16',referensi='Browser fixture',aksi=action,q='')
    for index,row in enumerate(row_values,1):
        for k,v in row.items():
            data[f'item[{index}][{k}]']=', '.join(v) if k=='tag' else v
    return client.post(url,data=data,headers={'Origin':origin},follow_redirects=False)

app.include_router(router)
with settings(), real(**base, autocommit=True) as admin:
    baseline=ledger_snapshot(admin)
    before=admin.execute('SELECT count(*) FROM lajur.draf_dokumen_biaya').fetchone()[0]
    client=login('a')
    response=client.get(URL+'/baru',follow_redirects=False)
    assert response.status_code==303
    url=response.headers['location'].split('?',1)[0]
    page=client.get(response.headers['location'])
    assert page.status_code==200 and 'Simpan draf' in page.text
    # Once streaming ends, the scaffold nodes are still present but hidden.
    loaded=page.text[page.text.index('#loading-state,#page-scaffold{display:none}'):]
    plus=editor_submit(client,url,[rows[0]],loaded,'tambah')
    assert plus.status_code==200 and 'Item biaya 2' in plus.text and 'autofocus' in plus.text
    assert admin.execute('SELECT count(*) FROM lajur.draf_dokumen_biaya').fetchone()[0]==before
    saved=editor_submit(client,url,rows,plus.text,'simpan')
    assert (saved.status_code,saved.headers.get('location'))==(303,url), saved.text
    reopened=client.get(url)
    assert reopened.status_code==200 and 'value="BY-2026-4"' in reopened.text
    assert 'value="1130" selected' in reopened.text and 'value="makan"' in reopened.text
    anonymous=TestClient(app,base_url=origin)
    assert anonymous.get(url).status_code==401
    assert ledger_snapshot(admin)==baseline
    print('PASS authenticated draft editor, add retains fields with no write, explicit save and browser reopen')

    # Exercise only fixture-mounted HTTP posting of the saved document.
    confirm=client.get(url+'/posting')
    assert confirm.status_code==200 and 'Posting draf Biaya' in confirm.text
    payload={name:hidden(confirm.text,name) for name in ('csrf','company','request_key','revisi')}
    posted=client.post(url+'/posting',data=payload,headers={'Origin':origin},follow_redirects=False)
    assert (posted.status_code,posted.headers.get('location'))==(303,url),posted.text
    receipt=client.get(url)
    assert receipt.status_code==200 and 'Sudah diposting' in receipt.text and 'Lihat jurnal' in receipt.text
    assert client.get(URL+'/laporan?sampai=2026-01-16').status_code==200
    assert ledger_snapshot(admin)==[x+y for x,y in zip(baseline,(1,1,3,1),strict=True)]
    print('PASS explicit HTTP confirmation, saved-version posting and uneditable receipt')
