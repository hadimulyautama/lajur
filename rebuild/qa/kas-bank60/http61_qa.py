"""Targeted lifecycle HTTP against real tenant/session/CSRF and native DB."""
from local_http61 import factory,socket
from app import web,rekonsiliasi_bank_api as api
from fastapi.testclient import TestClient
from uuid import uuid4
from pathlib import Path
from psycopg.types.json import Jsonb
import json,secrets,re
OUT=Path('/tmp/kasbank60/http61');OUT.mkdir(exist_ok=False);checks=[]
def ok(v,label):assert v,label;checks.append(label);(OUT/'progress.json').write_text(json.dumps(checks))
app=factory();base='https://kas-bank-fixture.up.railway.app';path='/kas-bank/1130/rekonsiliasi';clients={};auth={}
with socket('postgres')as admin:
 for role in('lajur_pilot_a','lajur_pilot_b'):
  actor,company=admin.execute('SELECT pengguna_id,perusahaan_id FROM lajur.prinsipal WHERE role_name=%s',(role,)).fetchone();token,csrf=secrets.token_urlsafe(36),secrets.token_urlsafe(36)
  admin.execute("INSERT INTO lajur.sesi VALUES(%s,%s,%s,%s,now()+interval '2hour')",(web._hash(token),actor,company,web._hash(csrf)))
  c=TestClient(app,base_url=base,follow_redirects=False);c.cookies.set('lajur_session',token);c.cookies.set('lajur_csrf',csrf);clients[role]=c;auth[role]=dict(company=str(company),csrf=csrf,actor=str(actor))
 admin.commit()
a=clients['lajur_pilot_a'];b=clients['lajur_pilot_b'];origin={'origin':base};common={k:v for k,v in auth['lajur_pilot_a'].items()if k!='actor'}
def revision():
 with socket('lajur_pilot_a')as c:return c.execute("SELECT revisi FROM lajur.kas_bank_revisi WHERE akun='1130'").fetchone()[0]
def marker():
 with socket('postgres')as c:return c.execute('SELECT(SELECT count(*)FROM lajur.kas_bank_baris_bank),(SELECT count(*)FROM lajur.kas_bank_bukti_peristiwa),(SELECT count(*)FROM lajur.kas_bank_permintaan),(SELECT count(*)FROM lajur.jurnal)').fetchone()
ok(TestClient(app,base_url=base).get(path).status_code==401,'Anonymous HTTP denied')
page=a.get(path);ok(page.status_code==200 and 'BB-2026-'in page.text and 'RC-2026-'in page.text,'Real bank page displays internal BB and RC numbers')
ok('Perlu tinjau sumber'in a.get(path+'?status=perlu_tinjau').text,'Bank review filter rendered with warning')
req=dict(common,key=str(uuid4()),revision=revision(),tanggal='2026-12-07',arah='keluar',jumlah='123,45',referensi='HTTP61-EVIDENCE',deskripsi='Fixture input',konfirmasi='rekening_koran_bank')
for label,delta,headers in [('wrongcsrf',dict(csrf='x'*48),origin),('nonascii',dict(csrf='é'*48),origin),('foreigncompany',dict(company=auth['lajur_pilot_b']['company']),origin),('origin',{},dict(origin='https://wrong.invalid'))]:
 before=marker();response=a.post(path+'/manual',data=dict(req,**delta),headers=headers);ok(response.status_code in(403,409)and marker()==before,'HTTP security rejection '+label)
response=a.post(path+'/manual',data=req,headers=origin);ok(response.status_code==303,'Manual evidence POST commits and redirects')
with socket('lajur_pilot_a')as c:ident,number=c.execute("SELECT id,nomor FROM lajur.kas_bank_baris_bank WHERE referensi='HTTP61-EVIDENCE'").fetchone()
detail=path+'/bukti/'+str(ident);page=a.get(detail);ok(page.status_code==200 and number in page.text and 'Konfirmasi perubahan bukti'in page.text,'Statement detail shows number and correction form')
ok(b.get(detail).status_code==404,'Statement deep link fenced from second tenant')
before=marker();ok(a.post(path+'/manual',data=req,headers=origin).status_code==303 and marker()==before,'HTTP exact manual retry does not allocate another number')
change=dict(common,key=str(uuid4()),revision=revision(),bukti_aksi='koreksi',alasan='Nominal dan tanggal benar',tanggal='2026-12-06',arah='keluar',jumlah='120',referensi='HTTP61-REPLACEMENT',deskripsi='Corrected synthetic',konfirmasi='bukti')
response=a.post(detail,data=change,headers=origin);ok(response.status_code==303,'HTTP replacement commits atomically')
page=a.get(detail);ok('Bukti pengganti'in page.text and 'Nominal dan tanggal benar'in page.text and 'Konfirmasi perubahan bukti'not in page.text,'Retired source detail keeps reason and successor link; no mutation form')
before=marker();ok(a.post(detail,data=change,headers=origin).status_code==303 and marker()==before,'HTTP replacement retry no duplicate row/event/journal')
with socket('lajur_pilot_a')as c:rid=c.execute("SELECT id FROM lajur.kas_bank_baris_bank WHERE referensi='HTTP61-REPLACEMENT'").fetchone()[0]
reqbad=dict(change,key=str(uuid4()),revision=revision(),jumlah='0')
before=marker();error=a.post(path+'/bukti/'+str(rid),data=reqbad,headers=origin);ok(error.status_code==409 and 'Ulangi permintaan yang sama'in error.text and reqbad['key']in error.text and marker()==before,'Error retains retry key without partial replacement')
app.state.matching_writes=False
page=a.get(path+'/bukti/'+str(rid));ok(page.status_code==200 and 'Konfirmasi perubahan bukti'not in page.text,'Read rollback preserves detail but hides controls')
before=marker();ok(a.post(path+'/bukti/'+str(rid),data=change,headers=origin).status_code==503 and marker()==before,'Write-disabled rollback rejects lifecycle POST')
app.state.matching_writes=True
with socket('postgres')as c:
 try:
  c.execute("UPDATE lajur.keanggotaan SET peran='viewer'WHERE pengguna_id=%s AND perusahaan_id=%s",(auth['lajur_pilot_a']['actor'],common['company']));c.commit()
  ok(a.get(detail).status_code==403,'Viewer cannot read or mutate admin matching route')
 finally:c.execute("UPDATE lajur.keanggotaan SET peran='admin'WHERE pengguna_id=%s AND perusahaan_id=%s",(auth['lajur_pilot_a']['actor'],common['company']));c.commit()
ok(a.get(detail).status_code==200,'Restored role reads original evidence')
result=dict(status='PASS_NATIVE_HTTP61_P1',count=len(checks),checks=checks,scope='QA router with actual middleware/session/principal/CSRF; not production wiring',hosted=False,full_ci=False)
(OUT/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
