"""Nonposting extension on the same disposable nonstock fixture."""
from nonstok_fixture import *
from app import aset_penawaran as quote

def seed_penawaran(connect):
    version=seed_nonstok(connect)
    with connect(autocommit=True)as c:
        c.execute('SET ROLE '+OWNER)
        c.execute((Path(__file__).parent/'candidate/aset_penawaran.sql').read_text())
        c.execute('RESET ROLE')
        for role in (A,B,VIEWER,UNBOUND):
            c.execute('GRANT SELECT ON lajur.penawaran_aset_kandidat,lajur.audit_penawaran_aset_kandidat,lajur.asal_pesanan_aset_kandidat TO '+role)
            c.execute('GRANT EXECUTE ON FUNCTION lajur.simpan_penawaran_aset_kandidat(uuid,uuid,uuid,integer,text,jsonb)TO '+role)
    return version

@contextmanager
def environment_penawaran(connect):
    with environment_nonstok(connect),patch.dict(os.environ,{'LAJUR_ASET_PENAWARAN_CANDIDATE_ENABLED':'1','LAJUR_ASET_PENAWARAN_CANDIDATE_WRITE_ENABLED':'1'}):yield

def app_penawaran():
    from app import aset_penawaran_web
    result=app_nonstok();result.include_router(aset_penawaran_web.router);return result

def asset_only(connect,role=A):
    ident=uuid4()
    with connect(role)as c:c.execute('SELECT lajur.simpan_aset_register(%s,0,%s,%s,%s)',(ident,uuid4(),'tambah',Jsonb(dict(nomor='AST-'+ident.hex,nama='Mesin Penawaran Sintetis',kategori='Mesin',catatan='No real data',mode='dengan'))))
    return ident

def quote_data(connect,role=A,**change):return dict(aset=str(asset_only(connect,role)),pemasok=str(SUPA if role==A else SUPB),nomor='QUO-'+str(uuid4()),tanggal='2026-01-05',berlaku_sampai='2026-02-01',uraian='Satu mesin; nominal dokumen sintetis, bukan basis kapitalisasi',nilai='10000000000',mata_uang='IDR',alasan='REF-SUPPLIER-'+str(uuid4()))|change

def quote_store(connect,ident,action,data,revision=0,role=A,event=None,key=None):
    event,key=event or uuid4(),key or uuid4()
    with connect(role)as c:result=c.execute('SELECT lajur.simpan_penawaran_aset_kandidat(%s,%s,%s,%s,%s,%s)',(ident,event,key,revision,action,Jsonb(data))).fetchone()[0]
    return result,key
