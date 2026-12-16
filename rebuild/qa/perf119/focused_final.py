"""New personal session lifetime on owned PG18.7; no hosted cookies or network."""
import hashlib,json,secrets,time,sys
sys.path[:0]=["/app","/qa108/src/rebuild"]
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
from contextlib import ExitStack
from fastapi import FastAPI,Request
from starlette.testclient import TestClient
from app import web,db,sandi,identity_pool118,startup76,migration_ownership_core as core
def run(ctx):
 checks=[]
 def check(name,condition):
  assert condition,name
  checks.append(name)
 def connect(role):
  c=ctx['connect'](role);c.autocommit=False;return c
 app=FastAPI();app.include_router(web.router)
 @app.get('/__qa_session')
 def protected(request:Request):
  session=web._session(request)
  with web._principal(session,read_snapshot=True)as c:
   actor,company=c.execute('SELECT *FROM lajur.konteks()').fetchone()
  return dict(actor=str(actor),company=str(company))
 digest=lambda v:hashlib.sha256(v.encode()).hexdigest()
 user=ctx['read'](ctx['role'],'SELECT pengguna_id FROM lajur.konteks()')[0]
 with ctx['setup'].admin()as c:
  email,old_hash,old_active=c.execute('SELECT email,sandi_hash,aktif FROM lajur.pengguna WHERE id=%s',(user,)).fetchone()
  before=startup76.facts(core,c,time.monotonic()+90)
  anchor=c.execute('SELECT clock_timestamp()').fetchone()[0].replace(microsecond=0)
 password=secrets.token_urlsafe(30);owned=[]
 class Clock(datetime):
  @classmethod
  def now(cls,tz=None):return anchor if tz else anchor.replace(tzinfo=None)
 def row(token):
  with ctx['setup'].admin()as c:return c.execute('SELECT berakhir_pada,perusahaan_id FROM lajur.sesi WHERE id_hash=%s',(digest(token),)).fetchone()
 def login(client,password_value):
  form=client.get('/login')
  csrf=client.cookies.get('lajur_login_csrf')
  assert form.status_code==200 and csrf
  return client.post('/login',data=dict(email=email,password=password_value,csrf=csrf),headers={'origin':'https://fixture.invalid'})
 def clone(app,client):
  out=TestClient(app,base_url='https://fixture.invalid',follow_redirects=False)
  out.cookies.update(client.cookies)
  return out
 with ExitStack()as stack:
  stack.enter_context(patch.object(db,'identitas',side_effect=lambda:connect('lajur_pilot_identity')))
  stack.enter_context(patch.object(db,'perusahaan',side_effect=connect))
  stack.enter_context(patch.object(identity_pool118,'_config_key',return_value=b'owned-session122-identity'))
  stack.enter_context(patch.object(web,'_settings',return_value=('fixture.invalid',secrets.token_bytes(40))))
  stack.enter_context(patch.object(web,'datetime',Clock))
  try:
   with ctx['setup'].admin()as c:c.execute('UPDATE lajur.pengguna SET sandi_hash=%s WHERE id=%s',(sandi.buat(password),user))
   client=TestClient(app,base_url='https://fixture.invalid',follow_redirects=False)
   bad=login(client,password+'wrong')
   check('wrong password remains rejected',bad.status_code==401 and not client.cookies.get('lajur_session'))
   r=login(client,password);token=client.cookies.get('lajur_session');csrf=client.cookies.get('lajur_csrf');owned.append(token)
   check('new login server expiry exactly 30 days',r.status_code==303 and row(token)[0]==anchor+timedelta(days=30))
   cookies=r.headers.get_list('set-cookie')
   check('both persistent cookies retain security flags',sum('Max-Age=2592000'in s and'Secure'in s and'HttpOnly'in s and'SameSite=strict'in s for s in cookies)==2)
   check('authenticated request reads actual tenant principal',client.get('/__qa_session').json()==dict(actor=str(user),company=str(ctx['company'])))
   r=client.get('/login');check('valid login page redirects without extending expiry',r.status_code==303 and r.headers['location']=='/draf'and not r.headers.get_list('set-cookie')and row(token)[0]==anchor+timedelta(days=30))
   reopened=clone(app,client)
   check('browser reopen and replacement ASGI client retain DB session',reopened.get('/__qa_session').status_code==200)
   old_token=secrets.token_urlsafe(32);owned.append(old_token)
   with ctx['setup'].admin()as c:c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,%s)",(digest(old_token),user,ctx['company'],digest(csrf),anchor+timedelta(hours=8)))
   old_client=TestClient(app,base_url='https://fixture.invalid',follow_redirects=False)
   old_client.cookies.set('lajur_session',old_token)
   check('existing 8 hour session is not upgraded',old_client.get('/login').status_code==303 and row(old_token)[0]==anchor+timedelta(hours=8))
   bad_company=client.post('/perusahaan',data=dict(company=str(ctx['other']),csrf=csrf),headers={'origin':'https://fixture.invalid'})
   check('forged company remains rejected',bad_company.status_code==403 and row(token)[1]==ctx['company'])
   check('bad origin remains rejected',client.post('/perusahaan',data=dict(company=str(ctx['company']),csrf=csrf),headers={'origin':'https://other.invalid'}).status_code==403)
   check('bad CSRF remains rejected',client.post('/perusahaan',data=dict(company=str(ctx['company']),csrf='x'*43),headers={'origin':'https://fixture.invalid'}).status_code==403)
   with ctx['setup'].admin()as c:c.execute('UPDATE lajur.keanggotaan SET aktif=false WHERE pengguna_id=%s AND perusahaan_id=%s',(user,ctx['company']))
   check('revoked membership is checked fresh',client.get('/__qa_session').status_code==403 and client.get('/login').headers['location']=='/perusahaan')
   with ctx['setup'].admin()as c:c.execute('UPDATE lajur.keanggotaan SET aktif=true WHERE pengguna_id=%s AND perusahaan_id=%s',(user,ctx['company']));c.execute('UPDATE lajur.pengguna SET aktif=false WHERE id=%s',(user,))
   check('deactivated account is checked fresh',client.get('/__qa_session').status_code==401)
   with ctx['setup'].admin()as c:c.execute('UPDATE lajur.pengguna SET aktif=%s WHERE id=%s',(old_active,user));c.execute("UPDATE lajur.sesi SET berakhir_pada=clock_timestamp()-interval'1 second'WHERE id_hash=%s",(digest(token),))
   check('expired server session rejected even with cookie',client.get('/__qa_session').status_code==401 and client.get('/login').status_code==200)
   expired=row(token)[0];r=login(client,password);new_token=client.cookies.get('lajur_session');owned.append(new_token)
   check('relogin creates new session without renewing expired row',r.status_code==303 and new_token!=token and row(new_token)[0]==anchor+timedelta(days=30)and row(token)[0]==expired)
   csrf=client.cookies.get('lajur_csrf');replay=clone(app,client)
   r=client.post('/logout',data=dict(csrf=csrf),headers={'origin':'https://fixture.invalid'})
   check('logout deletes session and clears cookies',r.status_code==303 and row(new_token)is None and sum('Max-Age=0'in s for s in r.headers.get_list('set-cookie'))==2 and replay.get('/__qa_session').status_code==401)
   revoked=secrets.token_urlsafe(32);owned.append(revoked)
   with ctx['setup'].admin()as c:c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,%s)",(digest(revoked),user,ctx['company'],digest(csrf),anchor+timedelta(days=30)))
   replay.cookies.clear();replay.cookies.set('lajur_session',revoked)
   assert replay.get('/__qa_session').status_code==200
   with ctx['setup'].admin()as c:c.execute('DELETE FROM lajur.sesi WHERE id_hash=%s',(digest(revoked),))
   check('explicit server revocation rejects remaining cookie',replay.get('/__qa_session').status_code==401)
  finally:
   identity_pool118.close_idle()
   with ctx['setup'].admin()as c:
    c.execute('DELETE FROM lajur.sesi WHERE id_hash=ANY(%s)',([digest(t)for t in owned if t],))
    c.execute('DELETE FROM lajur.percobaan_login WHERE email_hash=%s',(digest(email.lower()),))
    c.execute('UPDATE lajur.keanggotaan SET aktif=true WHERE pengguna_id=%s AND perusahaan_id=%s',(user,ctx['company']))
    c.execute('UPDATE lajur.pengguna SET sandi_hash=%s,aktif=%s WHERE id=%s',(old_hash,old_active,user))
    startup76.same_facts(before,startup76.facts(core,c,time.monotonic()+90))
 print('PERF119_FOCUSED_RESULT='+json.dumps(dict(status='VERIFIED_SESSION_30_DAYS_NATIVE',checks=checks,seconds=web.SESSION_SECONDS,canonical_facts_unchanged=True,full_ci=False,beta_changed=False,limits=['ASGI and owned local PG18.7 socket, not a hosted browser or deployment test','Controlled app timestamp only; database and system clock unchanged','No shared-computer short mode exists in current active form; no mode introduced','Password-change route not present; no new reset/revocation policy claimed']),sort_keys=True),flush=True)
