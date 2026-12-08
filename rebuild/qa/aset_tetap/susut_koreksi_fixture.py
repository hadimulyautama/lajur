from susut_posting_fixture import *
from app import aset_susut_koreksi as correction,aset_susut_koreksi_gate as correction_gate

def install_correction(connect,owner=OWNER,roles=(A,B,VIEWER,UNBOUND)):
 with connect(autocommit=True)as c:
  c.execute('SET ROLE '+owner);c.execute((Path(__file__).parent/'candidate/aset_susut_koreksi.sql').read_text());c.execute('RESET ROLE')
  for role in roles:
   c.execute('GRANT SELECT ON lajur.koreksi_susut_kandidat TO '+role)
   for sig in('snapshot_koreksi_susut_kandidat(uuid,uuid,jsonb)','balik_susut_fixture(uuid,uuid,uuid,uuid,jsonb,text)'):c.execute('GRANT EXECUTE ON FUNCTION lajur.'+sig+' TO '+role)

def seed_correction(connect):version=seed_posting(connect);install_correction(connect);return version
def correction_data(**changes):return dict(scope='balik_penuh_fixture',konfirmasi='ditinjau_fixture',referensi='SYNTHETIC-FINANCE-CORRECTION',alasan='Synthetic exact cancellation; replacement policy remains held')|changes
def reverse_preview(connect,asset,entry,role=A,data=None):
 with connect(role)as c:return correction.preview(c,asset,entry,data or correction_data())
def reverse(connect,asset,entry,role=A,*,data=None,event=None,key=None,fp=None):
 data=data or correction_data();fp=fp or reverse_preview(connect,asset,entry,role,data)[1];event,key=event or uuid4(),key or uuid4()
 with connect(role)as c:r=c.execute('SELECT lajur.balik_susut_fixture(%s,%s,%s,%s,%s,%s)',(asset,entry,event,key,Jsonb(data),fp)).fetchone()[0]
 return r,key,fp
@contextmanager
def environment_correction(connect):
 with environment_posting(connect),patch.dict(os.environ,{'LAJUR_ASET_SUSUT_KOREKSI_FIXTURE_ENABLED':'1','LAJUR_ASET_SUSUT_KOREKSI_FIXTURE_WRITE_ENABLED':'1'}):yield

def app_correction():
 from app import aset_susut_koreksi_web
 result=app_posting();result.include_router(aset_susut_koreksi_web.router);return result
