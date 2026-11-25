"""Focused stale-confirmation retention and terminal stale-draft browser API."""
import os
from importlib import reload
from unittest.mock import patch
from uuid import UUID,uuid4
from fastapi import HTTPException
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real,origin
from koreksi_dokumen_pg import ap,DAY,all_rows
from produk_pg import expect,submit
from hapus_entry_pg import inputs,same
from app import main,dokumen_biaya_hapus_web as ui


def checks():
 assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15441'
 with settings(),real(**base,autocommit=True) as admin,limited('a') as a:
  client=TestClient(reload(main).app,base_url=origin);expect(client.get('/login'),200)
  expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=client.cookies['lajur_login_csrf'])),303)
  doc=uuid4();a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'STALE18',%s)",(doc,uuid4(),DAY,Jsonb([ap(111000),ap(111000)])))
  a.execute('SELECT lajur.posting_multibaris_biaya(%s,1,%s)',(doc,uuid4()));path='/biaya/dokumen/'+str(doc)
  old=inputs(expect(client.get(path+'/hapus'),200).text,('csrf','company','request_key','revisi','fingerprint'));old['catatan']='Catatan tersimpan < & '
  a.execute("SELECT lajur.bayar_item_biaya(%s,1::smallint,%s,%s,'1131',3000000)",(doc,uuid4(),DAY))
  before=all_rows(admin);response=expect(submit(client,path+'/hapus',old),409)
  assert same(before,admin) and 'Tinjau rincian terbaru' in response.text
  fresh=inputs(response.text,('request_key','fingerprint','catatan'));assert fresh['fingerprint']!=old['fingerprint'] and fresh['request_key']!=old['request_key'] and fresh['catatan']==old['catatan']
  assert 'Catatan tersimpan &lt; &amp; ' in response.text
  with patch.object(ui,'_fresh',side_effect=HTTPException(409,'Akses berubah')):
   blocked=client.get(path+'/hapus').text;assert 'name="fingerprint"' not in blocked
  assert same(before,admin)
  # A tab retaining a real draft must stop offering preview/save after deletion.
  draft=uuid4();a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'DRAFT18',%s)",(draft,uuid4(),DAY,Jsonb([ap(100)])))
  dpath='/biaya/dokumen/'+str(draft);draft_html=expect(client.get(dpath),200).text
  form=inputs(draft_html,('csrf','company','request_key','revisi','nomor','tanggal','referensi'));form['aksi']='periksa'
  for name,value in ap(100).items():form[f'item[1][{name}]']=','.join(value) if name=='tag' else value
  confirmation=inputs(expect(client.get(dpath+'/hapus'),200).text,('csrf','company','request_key','revisi','fingerprint'));confirmation['catatan']=''
  expect(submit(client,dpath+'/hapus',confirmation),303);before=all_rows(admin)
  preview=expect(submit(client,dpath+'/pratinjau',form),409);assert preview.json()['state']=='blocked' and preview.headers['X-Lajur-Recovery']=='document'
  response=expect(submit(client,dpath,form),409);assert 'Biaya sudah dihapus.' in response.text and 'name="item[1][jumlah]"' not in response.text
  assert 'name="request_key"' not in expect(client.get(dpath+'/posting'),200).text
  assert same(before,admin)
  print('PASS stale PAY confirmation409 preserves escaped note/new snapshot/new key without write; fresh-access fence and deleted draft preview/editor/posting terminal',flush=True)

if __name__=='__main__':checks()
