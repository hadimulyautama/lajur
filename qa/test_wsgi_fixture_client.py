"""Tests local WSGI transport itself, not browser or deployment."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wsgi_fixture_client import Client

class WSGITransportTests(unittest.TestCase):
    def test_cookie_and_form_use_wsgi_without_listener(self):
        seen=[]
        def app(env,start):
            seen.append((env['REQUEST_METHOD'],env['wsgi.url_scheme'],env['HTTP_COOKIE'],env['wsgi.input'].read()))
            start('200 OK',[('Set-Cookie','csrftoken=synthetic; Secure; Path=/')]);return [b'ok']
        with patch.dict(sys.modules,{'hosted_profile.wsgi':SimpleNamespace(application=app)}):
            client=Client(enforce_csrf_checks=True,HTTP_HOST='lajur.example.test',HTTP_ORIGIN='https://lajur.example.test')
            self.assertEqual(client.get('/login',secure=True).status_code,200)
            self.assertEqual(client.post('/login',{'csrfmiddlewaretoken':'synthetic'},secure=True).content,b'ok')
        self.assertEqual(seen[0][:3],('GET','https',''))
        self.assertEqual(seen[1][1:3],('https','csrftoken=synthetic'))
        self.assertEqual(seen[1][3],b'csrfmiddlewaretoken=synthetic')
        with self.assertRaises(ValueError):client.get('https://other.example/',secure=True)
        with self.assertRaises(ValueError):client.get('/login',secure=False)

if __name__=='__main__':unittest.main()
