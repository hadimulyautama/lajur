"""Installable app opens the normal entry; assets need no session or database."""
from pathlib import Path
from unittest.mock import patch
import struct,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app import db,main,pemulihan_web,pwa
HOST='lajur-ci.up.railway.app'
ENV={'LAJUR_PUBLIC_HOST':HOST,'LAJUR_CSRF_SECRET':'x'*40}

class PwaTests(unittest.TestCase):
    def setUp(self):
        for item in(patch.dict('os.environ',ENV),patch.object(db,'identitas',side_effect=AssertionError('No database'))):
            item.start();self.addCleanup(item.stop)
        self.client=TestClient(main.app,base_url='https://'+HOST,follow_redirects=False)
    def test_icon_starts_at_the_normal_entry(self):
        response=self.client.get('/static/manifest.webmanifest')
        self.assertEqual(response.status_code,200);self.assertEqual(response.headers['content-type'],'application/manifest+json')
        data=response.json();self.assertEqual((data['id'],data['start_url'],data['scope'],data['display']),('/','/','/','standalone'))
        self.assertEqual(self.client.get(data['start_url']).headers['location'],'/login')
    def test_declared_icons_exist_at_their_declared_size(self):
        for item in pwa.MANIFEST['icons']:
            response=self.client.get(item['src']);self.assertEqual(response.status_code,200)
            self.assertEqual(response.headers['content-type'],'image/png')
            self.assertEqual('%dx%d'%struct.unpack('>II',response.content[16:24]),item['sizes'])
        for name in pwa.ICONS:self.assertEqual(self.client.get('/static/'+name).status_code,200)
    def test_only_listed_files_are_served(self):
        for name in('pwa.py','..%2fweb.py','tidak-ada.png'):self.assertEqual(self.client.get('/static/'+name).status_code,404)
    def test_signed_out_pages_link_the_manifest_once(self):
        for body in(self.client.get('/login').text,pemulihan_web.page('A','B','').body.decode()):
            self.assertEqual(body.count('rel="manifest"'),1);self.assertLess(body.index('rel="manifest"'),body.index('</head>'))

if __name__=='__main__':unittest.main()
