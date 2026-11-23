import io, re, html, json, struct
from urllib.parse import urlsplit
import explore

def get(path,method='GET',query=''):
    result=[]
    data=b''.join(explore.application({'PATH_INFO':path,'REQUEST_METHOD':method,'QUERY_STRING':query,'wsgi.input':io.BytesIO()},lambda s,h:result.append((s,h))))
    return result[0][0],dict(result[0][1]),data

assert explore._SNAPSHOT is None
assert get('/static/app.css')[0].startswith('200')
assert explore._SNAPSHOT is None
status,h,body=get('/')
assert status.startswith('200') and b'Gambaran usaha Anda' in body and b'DATA CONTOH' in body
assert b'name="viewport"' in body
assert b'rel="manifest" href="/static/manifest.webmanifest"' in body
assert b'rel="apple-touch-icon" href="/static/lajur-icon-180.png"' in body
csp = set(x.strip() for x in h['Content-Security-Policy'].split(';'))
assert {"default-src 'none'", "manifest-src 'self'", "form-action 'none'", "frame-ancestors 'none'"} <= csp
assert h['Cache-Control'] == 'no-store'
status, mh, raw = get('/static/manifest.webmanifest')
assert status.startswith('200') and mh['Content-Type'] == 'application/manifest+json'
manifest = json.loads(raw)
assert (manifest['name'], manifest['display'], manifest['start_url'], manifest['scope']) == ('Lajur', 'standalone', '/', '/')
for size, path in [(180, '/static/lajur-icon-180.png')] + [(int(i['sizes'].split('x')[0]), i['src']) for i in manifest['icons']]:
    status, ih, png = get(path)
    assert status.startswith('200') and ih['Content-Type'] == 'image/png' and png.startswith(b'\x89PNG\r\n\x1a\n') and struct.unpack('>II', png[16:24]) == (size, size)
assert {i['sizes'] for i in manifest['icons']} == {'192x192', '512x512'}
assert get('/sw.js')[0].startswith('404')
nav=re.search(rb'<nav\b.*?</nav>',body,re.S).group()
links=[html.unescape(u.decode()) for u in re.findall(rb'href="([^"]+)"',nav)]
assert len(links)>=30 and '/' in links and '/catalog' in links
for link in links:
    u=urlsplit(link); status,_,page=get(u.path,query=u.query)
    assert status.startswith('200'),(link,status)
    assert b'<nav' in page,(link,'missing original sidebar')
    if u.path in explore._HELD: assert b'Belum aktif' in page,link
for method in ('POST','PUT','PATCH','DELETE'):
    assert get('/documents',method)[0].startswith('405')
assert get('/integrations')[0].startswith('404')
assert get('/static/../../etc/passwd')[0].startswith('404')
assert get('/ready')[0].startswith('200')
directory,db,token=explore._SNAPSHOT
assert db.stat().st_size < 5_000_000
c=explore._readonly(db)
try: c.execute("UPDATE accounts SET name='changed' WHERE id='bank'")
finally: c.close()
original=explore.connect(db)
try:
    assert original.execute("SELECT name FROM accounts WHERE id='bank'").fetchone()[0] == 'Bank Contoh'
    assert [tuple(r) for r in original.execute('SELECT side,total_minor FROM trade_documents ORDER BY side')] == [('purchase',5000000),('sale',15000000)]
    debit,credit=original.execute('SELECT sum(debit_minor),sum(credit_minor) FROM journal_lines').fetchone()
    assert debit == credit == 20000000
    for path,query,expected in [('/', '', ('150.000','50.000')),('/trade','side=sale&kind=invoice',('150.000',)),('/trade','side=purchase',('50.000',)),('/documents','kind=manual',('150.000','50.000')),('/reports','',('150.000','50.000'))]:
        status,_,page=get(path,query=query)
        assert status.startswith('200') and all(value.encode() in page for value in expected)
        assert b'BETA DATA CONTOH' in page and b'RUANG KERJA LOKAL' not in page
finally: original.close()
css=(explore.ROOT/'lajur'/'static'/'app.css').read_text()
assert '@media(max-width:760px)' in css
print('PASS',len(links),'sidebar URLs, original home, mobile CSS, PWA manifest/icons, bounded snapshot, methods and health')
directory.cleanup()
