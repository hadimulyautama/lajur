"""Sanitized actual-app HTML snapshot, synthetic only; no tokens or live forms."""
from local_http61 import factory
from pathlib import Path
from fastapi.testclient import TestClient
import json,re
root=Path('/tmp/kasbank60');auth=json.loads((root/'browser-auth.private.json').read_text());client=TestClient(factory(),base_url='https://kas-bank-fixture.up.railway.app')
client.cookies.set('lajur_session',auth['token']);client.cookies.set('lajur_csrf',auth['csrf'])
r=client.get('/kas-bank/1130/rekonsiliasi?per_page=10');assert r.status_code==200 and 'BROWSER-SPLIT-1'in r.text and 'BROWSER-FEE-NO-GL'in r.text
html=re.sub(r'<input\b[^>]*type="hidden"[^>]*>','',r.text)
html=re.sub(r'<form\b[^>]*>','<div class="static-form">',html).replace('</form>','</div>').replace('<button','<button disabled')
html=re.sub(r'href="[^"]*"','href="#"',html)
html=html.replace('<body','<body',1).replace('<main','<p style="background:#fff0ce;padding:16px">SNAPSHOT SINTETIS · kandidat0061, belum Beta. Dua baris Rp75 cocok ke satu jurnal Rp150; fee Rp5 belum cocok. Kontrol dinonaktifkan.</p><main',1)
assert auth['token']not in html and auth['csrf']not in html
(root/'mockup61.html').write_text(html)
print('SANITIZED_ACTUAL_APP_SNAPSHOT_READY')
