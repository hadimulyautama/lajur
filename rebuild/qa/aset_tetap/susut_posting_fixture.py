"""Canonical journal reused ONLY within this task-owned disposable cluster."""
from susut_fixture import *
from app import aset_susut_posting as posting,aset_susut_posting_gate as post_gate

def install_posting(connect,owner=OWNER,roles=(A,B,VIEWER,UNBOUND),scope='fixture_garis_lurus_bulan_penuh'):
    with connect(autocommit=True)as c:
        c.execute('SET ROLE '+owner);c.execute((Path(__file__).parent/'candidate/aset_susut_posting.sql').read_text());c.execute('RESET ROLE')
        for role in roles:
            c.execute('GRANT SELECT ON lajur.profil_susut_posting_kandidat,lajur.review_susut_posting_kandidat,lajur.entry_susut_kandidat TO '+role)
            for sig in ('snapshot_review_susut_kandidat(uuid)','review_susut_fixture(uuid,uuid,uuid,jsonb)','snapshot_susut_posting_kandidat(uuid,date)','posting_susut_fixture(uuid,date,uuid,uuid,text)'):c.execute('GRANT EXECUTE ON FUNCTION lajur.'+sig+' TO '+role)
        for tenant in(TA,TB):
            c.execute("INSERT INTO lajur.rekening(perusahaan_id,kode,nama,kategori,saldo_normal)VALUES(%s,'6100','Beban Penyusutan Fixture','beban','debit'),(%s,'1590','Akumulasi Penyusutan Fixture','aset','kredit')",(tenant,tenant))
            c.execute("INSERT INTO lajur.profil_susut_posting_kandidat VALUES(%s,'6100','1590',%s,'Synthetic explicit policy only; not HMU approval')",(tenant,scope))

def seed_posting(connect):
    version=seed_susut(connect);install_posting(connect);return version

def planned(connect,role=A,**changes):
    o,a,e=recognized(connect,role);plan_store(connect,a,start_data(e,**changes),role=role);return o,a,e

def review_data(connect,asset,role=A,**changes):
    with connect(role)as c:snapshot=posting.review_preview(c,asset)
    return dict(alasan='Synthetic review covers readiness/start difference and late manual activation; not HMU policy',referensi='SYNTHETIC-FINANCE-REVIEW',kebijakan='fixture_garis_lurus_bulan_penuh',konfirmasi_tanggal='ditinjau_fixture',konfirmasi_aktivasi='ditinjau_fixture',revisi=str(snapshot['revisi']),fingerprint=snapshot['fingerprint'])|changes

def review_store(connect,asset,role=A,*,data=None,event=None,key=None):
    data=data or review_data(connect,asset,role);event,key=event or uuid4(),key or uuid4()
    with connect(role)as c:r=c.execute('SELECT lajur.review_susut_fixture(%s,%s,%s,%s)',(asset,event,key,Jsonb(data))).fetchone()[0]
    return r,key

def post_preview(connect,asset,month='2026-03',role=A):
    with connect(role)as c:return posting.posting_preview(c,asset,posting.period(month))

def book_post(connect,asset,month='2026-03',role=A,*,event=None,key=None,fp=None):
    fp=fp or post_preview(connect,asset,month,role)[1];event,key=event or uuid4(),key or uuid4()
    with connect(role)as c:r=c.execute('SELECT lajur.posting_susut_fixture(%s,%s,%s,%s,%s)',(asset,posting.period(month),event,key,fp)).fetchone()[0]
    return r,key,fp

@contextmanager
def environment_posting(connect):
    with environment_susut(connect),patch.dict(os.environ,{'LAJUR_ASET_SUSUT_POSTING_FIXTURE_ENABLED':'1','LAJUR_ASET_SUSUT_POSTING_FIXTURE_WRITE_ENABLED':'1'}):yield

def app_posting():
    from app import aset_susut_posting_web
    result=app_susut();result.include_router(aset_susut_posting_web.router);return result
