"""Preview/writer rounding parity on disposable PostgreSQL; never targets hosted Beta."""
from datetime import date
from importlib import reload
from unittest.mock import patch
from uuid import uuid4
import os

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
from fastapi.testclient import TestClient
from app.faktur_jasa_preview import estimate,PratinjauFakturTidakValid
from app.faktur_jasa import DETAIL
from biaya_terutang_pg import fid,limited,settings
from kontak_pg import base,real
from produk_pg import submit,expect
import app.main as main
import kontak_pg

DAY=date(2026,5,12)
DUE=date(2026,5,28)


def digest(admin):
    result={}
    for (name,) in admin.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur' ORDER BY tablename"):
        result[name]=admin.execute(sql.SQL("SELECT count(*),md5(coalesce(string_agg(row_to_json(t)::text,'|' ORDER BY row_to_json(t)::text),'')) FROM lajur.{} t").format(sql.Identifier(name))).fetchone()
    result['sequences']=[(name,*admin.execute(sql.SQL('SELECT last_value,is_called FROM lajur.{}').format(sql.Identifier(name))).fetchone())
        for (name,) in admin.execute("SELECT sequencename FROM pg_sequences WHERE schemaname='lajur' ORDER BY sequencename")]
    return result


with settings(),patch.dict(os.environ,{'LAJUR_FAKTUR_JASA_ENABLED':'1','LAJUR_PPN_FAKTUR_JASA_ENABLED':'1',
        'LAJUR_DOKUMEN_BIAYA_ENABLED':'1','LAJUR_KOREKSI_ITEM_ENABLED':'1'}), \
        real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
    assert admin.execute("SELECT current_setting('server_version_num')").fetchone()==('180007',)
    service,rev=a.execute("SELECT id,revisi FROM lajur.produk WHERE sku='JASA-FJ-001'").fetchone()
    versions={}
    for rate,num,den in ((12,11,12),(100,1,1),(0,1,1)):
        cat,version=uuid4(),uuid4();versions[rate]=str(version)
        a.execute("""SELECT lajur.tambah_versi_pajak(%s,0,%s,'PPN fixture batas numerik','jual',%s,
            %s,NULL,%s,%s,%s,%s,%s,%s,
            'https://jdih.kemenkeu.go.id/dok/pmk-131-tahun-2024','SINTETIS: bukan tarif operasional',false)""",
            (cat,'SYN-FJBOUND-'+cat.hex[:8].upper(),version,date(2026,5,1),
             'nol' if rate==0 else 'terutang',rate,'nilai_lain' if (num,den)!=(1,1) else 'umum',num,den,None if rate==0 else '2291'))
    def item(qty='1',price='100',mode='tanpa',rate=12):
        return dict(produk=str(service),rev=str(rev),qty=qty,harga=price,mode_ppn=mode,
                    versi_ppn='' if mode=='tanpa' else versions[rate])
    def save(rows):
        ident=uuid4()
        a.execute('SELECT lajur.simpan_faktur_jasa(%s,0,%s,%s,%s,%s,%s,%s)',
                  (ident,uuid4(),fid('pelanggan-a'),DAY,DUE,'SYN-R4-'+ident.hex[:8],Jsonb(rows)))
        return ident
    def post(ident,key):
        return a.execute('SELECT lajur.posting_faktur_jasa(%s,1,%s)',(ident,key)).fetchone()[0]
    app=reload(main).app
    http=TestClient(app,base_url=kontak_pg.origin)
    expect(http.get('/login'),200)
    expect(submit(http,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',
        csrf=http.cookies['lajur_login_csrf'])),303)
    invalid=[item(qty='0'),item(price='0'),item(qty='0.004',price='1'),item(qty='0.001',price='0.01'),
             item(price='0.01',mode='termasuk',rate=100)]
    for bad in invalid:
        rows=[item(price='100'),bad,item(price='200')];ident=save(rows);before=digest(admin)
        with a.transaction():
            a.execute('SET TRANSACTION READ ONLY')
            try:estimate(a,rows,DAY)
            except PratinjauFakturTidakValid as error:assert 'Item 2:' in str(error)
            else:raise AssertionError('Zero item must not be hidden in positive invoice total')
        for flag in ('1','0') if bad['mode_ppn']=='tanpa' else ('1',):
            with patch.dict(os.environ,{'LAJUR_PPN_FAKTUR_JASA_ENABLED':flag}):
                review=expect(http.get(f'/penjualan/{ident}/posting'),200).text
                assert 'Item 2:' in review and 'Posting faktur jasa</button>' not in review
        try:post(ident,uuid4())
        except psycopg.errors.InvalidParameterValue:pass
        else:raise AssertionError('Canonical writer must reject zero/net-zero item')
        assert b.execute(DETAIL,(ident,)).fetchone() is None
        assert digest(admin)==before
    valid=[([item(qty='0.005',price='1')],(1,0)),
           ([item(qty='0.5',price='0.01'),item(qty='0.5',price='0.01')],(2,0)),
           ([item(price='1000000',mode='belum_termasuk')],(100000000,11000000)),
           ([item(price='1110000',mode='termasuk')],(100000000,11000000)),
           ([item(price='0.02',mode='termasuk',rate=100)],(1,1)),
           ([item(price='0.01',mode='belum_termasuk',rate=0)],(1,0))]
    for rows,oracle in valid:
        ident=save(rows);before=digest(admin)
        with a.transaction():
            a.execute('SET TRANSACTION READ ONLY')
            assert estimate(a,rows,DAY)==oracle
        assert 'Posting faktur jasa</button>' in expect(http.get(f'/penjualan/{ident}/posting'),200).text
        assert digest(admin)==before
        key=uuid4();journal=post(ident,key);after=digest(admin)
        assert post(ident,key)==journal and digest(admin)==after
        record=a.execute(DETAIL,(ident,)).fetchone()
        assert record[11]==sum(oracle)
        assert (sum(x['neto'] for x in record[8]),sum(x['ppn'] for x in record[8]))==oracle
        assert a.execute('SELECT sum(debit),sum(kredit) FROM lajur.baris_jurnal WHERE jurnal_id=%s',(journal,)).fetchone()==(sum(oracle),sum(oracle))
        assert b.execute(DETAIL,(ident,)).fetchone() is None
    before=digest(admin)
    try:estimate(b,[item(mode='termasuk')],DAY)
    except PratinjauFakturTidakValid:pass
    else:raise AssertionError('Foreign-company tax version must not resolve')
    assert digest(admin)==before
    print('PASS five invalid per-item/zero-net cases, nonVAT gate while paused, six preview/writer rounding oracles, read-only all-table/sequence hashes, replay, balanced journals and tenant isolation')
