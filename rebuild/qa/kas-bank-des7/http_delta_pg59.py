"""Postreview HTTP delta only; no repeat of completed random-key writer suite."""
from http_fixture import factory,socket
from http_pg59 import Inputs
import json,secrets
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import web,rekonsiliasi_bank_api as api
from pg59_fixture import connect,OUT
from reader_pg59 import all_old
checks=[]
def ok(value,label):
 if not value:raise AssertionError(label)
 checks.append(label)
def main():
 if (OUT/'http-delta-result.json').exists()or (OUT/'http-delta-intent.json').exists():raise RuntimeError('Proof exists; inspect before retry')
 app=factory();base='https://kas-bank-fixture.up.railway.app';path='/kas-bank/1130/rekonsiliasi';origin={'origin':base}
 with connect()as admin:
  actor,company=admin.execute("SELECT pengguna_id,perusahaan_id FROM lajur.prinsipal WHERE role_name='lajur_pilot_a'").fetchone();token,csrf=secrets.token_urlsafe(36),secrets.token_urlsafe(36)
  admin.execute("INSERT INTO lajur.sesi VALUES(%s,%s,%s,%s,now()+interval '1hour')",(web._hash(token),actor,company,web._hash(csrf)))
  a=TestClient(app,base_url=base,follow_redirects=False);a.cookies.set('lajur_session',token);a.cookies.set('lajur_csrf',csrf);auth=dict(company=str(company),csrf=csrf)
  bank=admin.execute("SELECT id FROM lajur.kas_bank_baris_bank WHERE perusahaan_id=%s AND referensi='HTTP-A-12345'",(company,)).fetchone()[0]
  journal,ordinal=admin.execute('SELECT jurnal_id,urutan FROM lajur.kas_bank_alokasi WHERE perusahaan_id=%s AND baris_bank_id=%s LIMIT 1',(company,bank)).fetchone()
  def rev():return admin.execute("SELECT revisi FROM lajur.kas_bank_revisi WHERE perusahaan_id=%s AND akun='1130'",(company,)).fetchone()[0]
  form=dict(auth,key=str(uuid4()),revision=rev(),bank=str(bank),journal=str(journal)+':'+str(ordinal),amount='1',catatan='Delta sintetis')
  def preview(data=form):return a.post(path+'/periksa',data=data,headers=origin)
  old=all_old(admin)
  period=admin.execute('SELECT id FROM lajur.periode WHERE perusahaan_id=%s AND awal<=%s AND akhir>=%s',(company,'2026-12-07','2026-12-07')).fetchone()[0]
  try:
   admin.execute('UPDATE lajur.periode SET terbuka=false WHERE id=%s',(period,));r=preview();ok(r.status_code==409 and 'Konfirmasi pencocokan'not in r.text,'closed_period_preview_has_no_confirmation')
  finally:admin.execute('UPDATE lajur.periode SET terbuka=true WHERE id=%s',(period,))
  overlap=uuid4()
  try:
   admin.execute("INSERT INTO lajur.periode(id,perusahaan_id,awal,akhir)VALUES(%s,%s,'2026-12-07','2026-12-07')",(overlap,company));r=preview();ok(r.status_code==409,'overlapping_period_preview_rejected')
  finally:admin.execute('DELETE FROM lajur.periode WHERE id=%s',(overlap,))
  for value in ['1000000000000.01','0','-1','1e3','1.001']:
   try:api.minor(value)
   except ValueError:checks.append('invalid_minor_'+value)
   else:raise AssertionError(value)
  ok(api.minor('1000000000000')==api.MAX_MINOR,'minor_max_boundary')
  original=api.review
  def revoke(*args,**kwargs):
   admin.execute('UPDATE lajur.keanggotaan SET aktif=false WHERE pengguna_id=%s AND perusahaan_id=%s',(actor,company));raise ValueError('synthetic after revoke')
  try:
   with patch.object(api,'review',revoke):r=preview()
   ok(r.status_code==403 and csrf not in r.text and 'name="company"'not in r.text,'error_after_revoke_has_no_old_context')
  finally:admin.execute('UPDATE lajur.keanggotaan SET aktif=true WHERE pengguna_id=%s AND perusahaan_id=%s',(actor,company))
  # Commit the request, then change selected company before issuing response.
  req=dict(auth,key=str(uuid4()),revision=rev(),tanggal='2026-12-07',arah='masuk',jumlah='1',referensi='HTTP-context-switch',deskripsi='',konfirmasi='rekening_koran_bank');original_write=api.write
  def switched(*args,**kwargs):
   result=original_write(*args,**kwargs);args[0].commit();admin.execute('UPDATE lajur.sesi SET perusahaan_id=NULL WHERE id_hash=%s',(web._hash(token),));return result
  (OUT/'http-delta-intent.json').write_text(json.dumps(dict(key=req['key'],scope='synthetic_manual_context_switch')))
  try:
   with patch.object(api,'write',switched):r=a.post(path+'/manual',data=req,headers=origin)
   ok(r.status_code==409 and 'belum tersimpan'not in r.text and 'location'not in r.headers,'postcommit_company_switch_no_misleading_redirect')
  finally:admin.execute('UPDATE lajur.sesi SET perusahaan_id=%s WHERE id_hash=%s',(company,web._hash(token)))
  ok(a.post(path+'/manual',data=req,headers=origin).status_code==303,'postcommit_context_retry_same_receipt')
  ok(admin.execute("SELECT count(*)FROM lajur.kas_bank_baris_bank WHERE perusahaan_id=%s AND referensi='HTTP-context-switch'",(company,)).fetchone()==(1,),'postcommit_context_no_duplicate')
  ok(old==all_old(admin),'delta_all_old_facts_and_sequences_preserved')
  (OUT/'http-delta-result.json').write_text(json.dumps(dict(status='PASS_HTTP_REVIEW_DELTA',checks=len(checks),details=checks),indent=2));print(json.dumps(dict(status='PASS_HTTP_REVIEW_DELTA',checks=len(checks))))
if __name__=='__main__':main()
