import io, re, html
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
try: c.execute('DELETE FROM accounts')
finally: c.close()
original=explore.connect(db)
try: assert original.execute('SELECT count(*) FROM accounts').fetchone()[0] == 1
finally: original.close()
css=(explore.ROOT/'lajur'/'static'/'app.css').read_text()
assert '@media(max-width:760px)' in css
print('PASS',len(links),'sidebar URLs, original home, mobile CSS, bounded snapshot, methods and health')
directory.cleanup()
