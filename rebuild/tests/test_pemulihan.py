"""Recovery contracts: no payload echo, bounded parsing, and unchanged API status."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from urllib.parse import urlencode
import sys
import unittest
from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import PlainTextResponse
from fastapi.testclient import TestClient
from starlette.requests import Request
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import db, main, pemulihan_web as recovery, web

ORIGIN='https://lajur-ci.up.railway.app'
ENV={'LAJUR_PUBLIC_HOST':'lajur-ci.up.railway.app','LAJUR_CSRF_SECRET':'synthetic-recovery-'+'x'*40}


def request(body=b'',*,accept='*/*',kind='application/x-www-form-urlencoded'):
    chunks=[body[i:i+257] for i in range(0,len(body),257)] or [b'']
    async def receive():
        chunk=chunks.pop(0)
        return {'type':'http.request','body':chunk,'more_body':bool(chunks)}
    return Request({'type':'http','method':'POST','path':'/login','headers':[(b'content-type',kind.encode()),(b'accept',accept.encode())]},receive)


class RecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_chunked_limit_is_actual_bytes_before_login_or_database(self):
        prefix=b'email=a%40contoh.invalid&password='
        suffix=b'&csrf=x'
        exact=prefix+b'x'*(16384-len(prefix)-len(suffix))+suffix
        for body,expected in ((exact,None),(exact+b'x',413)):
            with patch.object(web,'login',return_value=PlainTextResponse('accepted')) as login, \
                 patch.object(db,'identitas',side_effect=AssertionError('No DB before parsing')):
                if expected:
                    with self.assertRaises(HTTPException) as error:
                        await web.login_submit(request(body))
                    self.assertEqual(error.exception.status_code,expected)
                    login.assert_not_called()
                else:
                    response=await web.login_submit(request(body))
                    self.assertEqual(response.body,b'accepted')
                    login.assert_called_once()

    async def test_duplicate_decoded_missing_unknown_and_content_type_rejected(self):
        cases=[(b'email=a&%65mail=b&password=p&csrf=c',422),
               (b'email=a&password=p&other=c',422),(b'email=a&password=&csrf=c',422),
               (b'email=a&password=p',422)]
        with patch.object(web,'login',side_effect=AssertionError('No authentication on parser error')):
            for body,status in cases:
                with self.assertRaises(HTTPException) as error:
                    await web.login_submit(request(body))
                self.assertEqual(error.exception.status_code,status)
            with self.assertRaises(HTTPException) as error:
                await web.login_submit(request(b'{}',kind='application/json'))
            self.assertEqual(error.exception.status_code,415)

    async def test_accept_and_error_headers_preserve_api_and_browser_contract(self):
        for accept,html in [('',False),('*/*',False),('text/html',True),('text/html;q=0,*/*',False),
                            ('application/json,text/html;q=0.5',False),('text/html,application/json;q=0.5',True)]:
            req=request(accept=accept)
            self.assertEqual(recovery.wants_html(req),html)
            response=await recovery.http_error(req,HTTPException(403,'sensitive-unused-detail',headers={'Retry-After':'10'}))
            self.assertEqual(response.status_code,403)
            self.assertEqual(response.headers['retry-after'],'10')
            self.assertEqual(response.headers['cache-control'],'no-store')
            if html:
                self.assertNotIn(b'sensitive-unused-detail',response.body)
                self.assertIn('text/html',response.headers['content-type'])
            else:
                self.assertIn('application/json',response.headers['content-type'])

    async def test_validation_html_never_echoes_sensitive_input(self):
        secret='PASSWORD-THAT-MUST-NOT-APPEAR'
        exc=RequestValidationError([{'type':'value_error','loc':('body','password'),'msg':secret,'input':secret}])
        response=await recovery.validation_error(request(accept='text/html'),exc)
        self.assertEqual(response.status_code,422)
        self.assertNotIn(secret.encode(),response.body)
        self.assertNotIn(b'<form',response.body)


class LoginTests(unittest.TestCase):
    def test_signed_out_browser_is_recoverable_but_api_remains_401_json(self):
        with patch.dict('os.environ',ENV),patch.object(db,'identitas',side_effect=AssertionError('No DB for missing session')):
            client=TestClient(main.app,base_url=ORIGIN)
            for accept in ('text/html','*/*','text/html;q=0,*/*'):
                response=client.get('/draf',headers={'Accept':accept})
                self.assertEqual(response.status_code,401)
                self.assertEqual('text/html' in response.headers['content-type'],accept=='text/html')
                if accept=='text/html':
                    self.assertIn('Masuk kembali',response.text)

    def test_logout_cancel_respects_sessions_without_a_selected_company(self):
        for company,target in ((None,'/perusahaan'),('company','/draf')):
            req=SimpleNamespace(cookies={'lajur_csrf':'synthetic-csrf'})
            with patch.object(web,'_session',return_value=('actor',company,'hash')), \
                 patch.object(db,'identitas',side_effect=AssertionError('Confirmation must not mutate or read company data')):
                response=web.logout_confirm(req)
                self.assertIn(('href="'+target+'">Tetap di Lajur').encode(),response.body)
                self.assertIn(b'method="post"',response.body)

    def connection(self,attempts,row):
        connection=MagicMock()
        def query(sql,args=()):
            result=MagicMock()
            if 'SELECT count(*)' in sql: result.fetchone.return_value=(0,)
            elif 'SELECT jumlah' in sql: result.fetchone.return_value=None
            elif 'INSERT INTO lajur.percobaan_login' in sql: result.fetchone.return_value=(attempts,)
            elif 'FROM lajur.pengguna' in sql:
                self.assertIn("AND u.aktif",sql)
                self.assertIn("coalesce(to_jsonb(u)->>'jenis_subjek','manusia')='manusia'",sql)
                result.fetchone.return_value=row
            return result
        connection.execute.side_effect=query
        manager=MagicMock();manager.__enter__.return_value=connection
        return manager

    def test_wrong_login_keeps_email_not_password_and_rotates_csrf(self):
        with patch.dict('os.environ',ENV),patch.object(db,'identitas',return_value=self.connection(1,None)) as identity, \
             patch.object(web.sandi,'cocok',return_value=False) as verify:
            client=TestClient(main.app,base_url=ORIGIN)
            client.get('/login')
            token=client.cookies['lajur_login_csrf']
            response=client.post('/login',data={'email':'<sample>@contoh.invalid','password':'SECRET-NO-ECHO','csrf':token},
                headers={'Origin':ORIGIN,'Accept':'text/html'})
            self.assertEqual(response.status_code,401)
            self.assertIn('&lt;sample&gt;@contoh.invalid',response.text)
            self.assertNotIn('SECRET-NO-ECHO',response.text)
            self.assertNotEqual(token,client.cookies['lajur_login_csrf'])
            self.assertIn('value="'+client.cookies['lajur_login_csrf']+'"',response.text)
            verify.assert_called_once_with('SECRET-NO-ECHO',web._DUMMY)
            identity.return_value.__exit__.assert_called_once()

    def test_sixth_attempt_skips_hash_and_keeps_transaction_commit_path(self):
        with patch.dict('os.environ',ENV),patch.object(db,'identitas',return_value=self.connection(6,None)) as identity, \
             patch.object(web.sandi,'cocok') as verify:
            client=TestClient(main.app,base_url=ORIGIN);client.get('/login')
            response=client.post('/login',data={'email':'a@contoh.invalid','password':'bad','csrf':client.cookies['lajur_login_csrf']},headers={'Origin':ORIGIN})
            self.assertEqual(response.status_code,401)
            verify.assert_not_called()
            identity.return_value.__exit__.assert_called_once_with(None,None,None)


if __name__=='__main__':
    unittest.main()
