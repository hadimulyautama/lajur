"""Normal signed-in HTTP entry, cancel, delete, replay and flag-off readers."""
import os,json,pathlib,time
from importlib import reload
from uuid import UUID,uuid4
from unittest.mock import patch
from fastapi.testclient import TestClient
from biaya_terutang_pg import settings,limited,fid
from kontak_pg import base,real,origin
from produk_pg import expect,submit
from koreksi_dokumen_pg import all_rows
from test_dokumen_biaya import item
from test_pajak_stream import Markup
from app import main


def same(before,admin):return {k:v for k,v in all_rows(admin).items() if k not in ('sesi','percobaan_login')}=={k:v for k,v in before.items() if k not in ('sesi','percobaan_login')}
def inputs(html,names):
 m=Markup(html);return {name:m.find('input',name=name)[-1]['value'] for name in names}


def checks():
 assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15441'
 log=pathlib.Path(os.environ['LAJUR_HAPUS_TEST_BASE'])/('entry-receipt-'+str(time.time_ns())+'.json');events=[]
 def record(value):events.append(value);log.write_text(json.dumps(events,indent=2,default=str))
 with settings(),real(**base,autocommit=True) as admin,limited('a') as a:
  client=TestClient(reload(main).app,base_url=origin);expect(client.get('/health'),200);expect(client.get('/login'),200)
  expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=client.cookies['lajur_login_csrf'])),303)
  new=expect(client.get('/biaya/dokumen/baru',follow_redirects=False),303).headers['location'];form=expect(client.get(new),200).text
  data=inputs(form,('csrf','company','request_key','revisi','nomor','tanggal','referensi'));data.update(tanggal='2026-07-12',referensi='ENTRY-HAPUS18',aksi='simpan_langsung')
  rows=[item(fid('pemasok-a'),jumlah='111000',akun_kas='1131'),item(fid('pemasok-a'),jumlah='75000',akun_kas='1132')]
  for no,row in enumerate(rows,1):data.update({f'item[{no}][{k}]':','.join(v) if k=='tag' else v for k,v in row.items()})
  path=expect(submit(client,new.split('?')[0],data),303).headers['location'];doc=UUID(path.rsplit('/',1)[-1]);record(dict(stage='created',doc=doc,path=path))
  before=all_rows(admin);detail=expect(client.get(path),200).text;assert path+'/hapus' in detail
  confirm=expect(client.get(path+'/hapus'),200).text;assert 'Catatan (opsional)' in confirm and '12-07-2026' in confirm
  values=inputs(confirm,('csrf','company','request_key','revisi','fingerprint'));values['catatan']='<script>contoh</script>'
  expect(client.get(path),200);expect(client.get('/biaya'),200);assert same(before,admin)
  bad=dict(values,company=str(uuid4()));expect(submit(client,path+'/hapus',bad),409);assert same(before,admin)
  bad=dict(values,csrf='salah');expect(submit(client,path+'/hapus',bad),403);assert same(before,admin)
  record(dict(stage='pending-delete',doc=doc,key=values['request_key']))
  response=expect(submit(client,path+'/hapus',values),303);record(dict(stage='deleted',status=303,location=response.headers['location']))
  after=all_rows(admin);assert expect(submit(client,path+'/hapus',values),303).headers['location']==response.headers['location'];assert all_rows(admin)==after
  listing=expect(client.get(response.headers['location']),200).text;assert 'Biaya berhasil dihapus.' in listing and ('href="'+path+'"') not in listing
  historical=expect(client.get(path),200).text;assert 'Biaya sudah dihapus.' in historical and path+'/ubah' not in historical and 'Catat pembayaran item' not in historical
  assert '&lt;script&gt;contoh&lt;/script&gt;' in historical and '<script>contoh</script>' not in historical
  audit=expect(client.get(path+'/hapus/riwayat'),200).text;assert 'Pencatatan asal' in audit and 'Pembatalan' in audit
  bank=expect(client.get('/kas-bank'),200).text
  source_j=a.execute('SELECT jurnal_id FROM lajur.posting_dokumen_biaya WHERE id=%s',(doc,)).fetchone()[0];assert '/jurnal/'+str(source_j) not in bank
  with patch.dict(os.environ,{'LAJUR_HAPUS_BIAYA_ENABLED':'0'}):
   expect(client.get('/health'),200);expect(client.get(path),200);expect(client.get(path+'/hapus'),404)
   hidden=expect(client.get('/biaya'),200).text;assert ('href="'+path+'"') not in hidden
   assert 'ENTRY-HAPUS18' not in expect(client.get('/biaya?q=ENTRY-HAPUS18'),200).text.split('<tbody>')[1].split('</tbody>')[0]
   expect(client.get('/biaya/riwayat-dihapus'),200);expect(client.get(path+'/hapus/riwayat'),200)
  print('PASS normal login→SaveBiaya→list/detail→Hapus/Cancel0→303/replay; CSRF/company, escaped optionalnote, active list/search/KasBank exclusion, audit links and flag-off readers',flush=True)

if __name__=='__main__':checks()
