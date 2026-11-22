"""Future isolated builder: exact public PyPI wheels only, no redirects.

Never run automatically on the Mac; inputs are fixed to the reviewed manifest.
The caller must supply an empty private directory and authorize network access.
"""
import hashlib,json,os,sys,urllib.parse,urllib.request
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
INPUT=HERE/'inputs.json'
INPUT_SHA='abe68f3edb7e9484eb20e66c067655c99b31e6a8ddacc48fcad7e86af215a871'
MAX_ONE=50*1024*1024
MAX_TOTAL=200*1024*1024
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
OPENER=urllib.request.build_opener(NoRedirect())

def safe_url(url,host):
 p=urllib.parse.urlsplit(url)
 if p.scheme!='https' or p.hostname!=host or p.netloc!=host or p.username or p.password or p.query or p.fragment:raise ValueError('url_scope')
 return url

def select(record,metadata):
 rows=metadata.get('urls')
 if type(rows) is not list:raise ValueError('metadata')
 matches=[x for x in rows if x.get('filename')==record['filename']]
 if len(matches)!=1:raise ValueError('wheel_name')
 item=matches[0]
 if (item.get('packagetype')!='bdist_wheel' or item.get('yanked') is not False
     or item.get('digests',{}).get('sha256')!=record['sha256']
     or type(item.get('size')) is not int or not 0<item['size']<=MAX_ONE):raise ValueError('wheel_metadata')
 url=safe_url(item['url'],'files.pythonhosted.org')
 if not urllib.parse.urlsplit(url).path.startswith('/packages/') or not url.endswith('/'+record['filename']):raise ValueError('wheel_path')
 return url,item['size']

def fetch(destination):
 if INPUT.is_symlink() or hashlib.sha256(INPUT.read_bytes()).hexdigest()!=INPUT_SHA:raise ValueError('manifest_pin')
 obj=json.loads(INPUT.read_bytes());rows=obj['wheels']
 if obj.get('source_manifest_sha256')!='3214c74885c0608140c71b4cdf8218b846f1d70ba35ae6a5d17ade98c4dcf548' or obj.get('platform')!='linux/amd64' or len(rows)!=14:raise ValueError('manifest_scope')
 if destination.is_symlink() or not destination.is_dir() or any(destination.iterdir()):raise ValueError('destination_not_empty')
 total=0
 for item in rows:
  if Path(item['filename']).name!=item['filename']:raise ValueError('wheel_name')
  meta_url=safe_url('https://pypi.org/pypi/'+item['name']+'/'+item['version']+'/json','pypi.org')
  with OPENER.open(meta_url,timeout=20) as response:
   if response.status!=200:raise ValueError('metadata_http')
   raw=response.read(20*1024*1024+1)
  if len(raw)>20*1024*1024:raise ValueError('metadata_size')
  url,size=select(item,json.loads(raw));total+=size
  if total>MAX_TOTAL:raise ValueError('total_size')
  out=destination/item['filename'];digest=hashlib.sha256();count=0
  with OPENER.open(url,timeout=60) as response, out.open('xb') as file:
   if response.status!=200:raise ValueError('wheel_http')
   while True:
    block=response.read(1024*1024)
    if not block:break
    count+=len(block)
    if count>size:raise ValueError('wheel_size')
    digest.update(block);file.write(block)
  if count!=size or digest.hexdigest()!=item['sha256']:raise ValueError('wheel_digest')
 print('official_wheels_verified count='+str(len(rows))+' bytes='+str(total))
if __name__=='__main__':
 if len(sys.argv)!=2:raise SystemExit('empty wheel directory required')
 try:fetch(Path(sys.argv[1]))
 except Exception:raise SystemExit('wheel verification held') from None
