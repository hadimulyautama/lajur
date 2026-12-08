"""Manual plan on a recognized synthetic asset; private PostgreSQL only."""
from penerimaan_fixture import *
from app import aset_susut,aset_susut_gate

def seed_susut(connect):
    version=seed_penawaran(connect)
    with connect(autocommit=True)as c:
        c.execute('SET ROLE '+OWNER);c.execute((Path(__file__).parent/'candidate/aset_susut.sql').read_text());c.execute('RESET ROLE')
        for role in(A,B,VIEWER,UNBOUND):
            c.execute('GRANT SELECT ON lajur.rencana_susut_aset_kandidat,lajur.audit_rencana_susut_kandidat TO '+role)
            c.execute('GRANT EXECUTE ON FUNCTION lajur.simpan_rencana_susut_kandidat(uuid,uuid,uuid,text,jsonb)TO '+role)
    return version

def recognized(connect,role=A,*,ready=True,amount='10000000000'):
    order,asset=acquisition(connect,role,arrived=True)
    event=post_event(connect,order,'akui',event_data('akui',jumlah=amount),role)[0]
    if ready:
        with connect(role)as c:
            rev=c.execute('SELECT revisi FROM lajur.aset_register WHERE id=%s',(asset,)).fetchone()[0]
            c.execute('SELECT lajur.simpan_aset_register(%s,%s,%s,%s,%s)',(asset,rev,uuid4(),'catat_siap',Jsonb(dict(tanggal='2026-02-20'))))
    return order,asset,event

def start_data(event,**changes):return dict(pengakuan_id=str(event),mulai='2026-03-01',metode='garis_lurus',umur_bulan='3',residu='100',prorata='bulan_penuh',kebijakan='fixture_buku_eksplisit',alasan='Explicit fixture inputs; not HMU Finance approval')|changes

def stop_data(**changes):return dict(efektif='2026-05-01',kejadian='pelepasan_terverifikasi_fixture',referensi='SYNTHETIC-DISPOSAL-REVIEW',alasan='Synthetic permanent disposal contract; no GL',prorata='batas_bulan')|changes

def plan_store(connect,asset,data,action='mulai',role=A,*,event=None,key=None):
    event,key=event or uuid4(),key or uuid4()
    with connect(role)as c:result=c.execute('SELECT lajur.simpan_rencana_susut_kandidat(%s,%s,%s,%s,%s)',(asset,event,key,action,Jsonb(data))).fetchone()[0]
    return result,key

@contextmanager
def environment_susut(connect):
    with environment_penawaran(connect),patch.dict(os.environ,{'LAJUR_ASET_SUSUT_CANDIDATE_ENABLED':'1','LAJUR_ASET_SUSUT_CANDIDATE_WRITE_ENABLED':'1'}):yield

def app_susut():
    from app import aset_susut_web
    result=app_penawaran();result.include_router(aset_susut_web.router);return result

def book_form(event,**changes):
    return dict(csrf=CSRF,company=str(TA),permintaan=str(uuid4()),event=str(uuid4()),**start_data(event,mulai='01-03-2026',residu='1'))|changes
