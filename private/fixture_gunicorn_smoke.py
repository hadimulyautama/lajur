"""Temporary real Gunicorn startup against the same synthetic TLS PostgreSQL.

Only public/test pins are overlaid in a disposable directory. It exercises the
actual disposable startup, but synthetic platform metadata is not live proof.
HTTP loopback is direct; public HTTPS ingress is not tested here.
"""
import base64,hashlib,http.client,json,os,re,signal,socket,subprocess,sys,time
from pathlib import Path

WEB='lajur.example.test'

def run(root,raw,signed,ca_bytes,passwords,companies):
    root=Path(root).resolve(strict=True)
    if root.parent!=Path('/tmp').resolve() or not root.name.startswith('lajur-http-fixture.') or root.stat().st_uid!=os.getuid():raise ValueError('fixture unavailable')
    overlay=root/'startup-pins';overlay.mkdir(mode=0o700)
    cert_hash=hashlib.sha256(ca_bytes).hexdigest()
    raw_pub=base64.b64decode(signed['public_b64'],validate=True)
    config_pin=hashlib.sha256(raw_pub).hexdigest()
    openssl_pin=hashlib.sha256(Path('/usr/bin/openssl').read_bytes()).hexdigest()
    now=int(time.time())
    doc={'version':1,'purpose':'lajur-disposable-live-v1','target_id':'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','project':'fixture-project','environment':'fixture-env','service':'fixture-service','deployment':'fixture-deployment','volume_id':'fixture-volume-id','volume_name':'fixture-volume','mount':'/var/lib/postgresql','image_sha256':'a'*64,'public_domains':0,'tcp_proxies':0,'system_identifier':'123456789','issued_at':now-1,'expires_at':now+600}
    receipt=json.dumps(doc,sort_keys=True,separators=(',',':')).encode()
    pins={'TARGET_ID':doc['target_id'],'RECEIPT_SHA256':hashlib.sha256(receipt).hexdigest(),'CA_SHA256':cert_hash,'PROJECT':doc['project'],'ENVIRONMENT':doc['environment'],'SERVICE':doc['service'],'DEPLOYMENT':doc['deployment'],'VOLUME_NAME':doc['volume_name'],'VOLUME_ID':doc['volume_id'],'IMAGE_SHA256':doc['image_sha256'],'SYSTEM_IDENTIFIER':doc['system_identifier']}
    (overlay/'staff_disposable_anchor.py').write_text(''.join(key+' = '+repr(value)+'\n' for key,value in pins.items()))
    (overlay/'deployment_trust_anchor.py').write_text('CONFIG_KEY_SHA256 = '+repr(config_pin)+'\nOPENSSL_SHA256 = '+repr(openssl_pin)+'\nRECOVERY_KEY_SHA256 = None\nMIGRATION_SHA256 = None\n')
    source=Path('/app/manual_pilot_trusted_source.py').read_text()
    if source.count('_QA_HOST=None')!=1 or source.count('_QA_CA_SHA256=None')!=1:raise ValueError('fixture unavailable')
    source=source.replace('_QA_HOST=None',"_QA_HOST='fixture-beta.railway.internal'").replace('_QA_CA_SHA256=None','_QA_CA_SHA256='+repr(cert_hash))
    (overlay/'manual_pilot_trusted_source.py').write_text(source)
    for file in overlay.iterdir():file.chmod(0o400)
    with socket.socket() as probe:
        probe.bind(('127.0.0.1',0));port=probe.getsockname()[1]
    env={'PATH':'/usr/local/bin:/usr/bin:/bin','HOME':str(root),'LANG':'C.UTF-8','PYTHONDONTWRITEBYTECODE':'1',
      'PYTHONPATH':str(overlay)+':/app','PGHOSTADDR':'127.0.0.1','PORT':str(port),
      'LAJUR_HOSTED_HOST':WEB,'LAJUR_HOSTED_DJANGO_SECRET':'synthetic-django-secret-'+('x'*48),
      'LAJUR_HOSTED_IDENTITY_HOST':'fixture-beta.railway.internal','LAJUR_HOSTED_IDENTITY_DB':'lajur_pilot_qa',
      'LAJUR_HOSTED_IDENTITY_USER':'lajur_identity_web','LAJUR_HOSTED_IDENTITY_PASSWORD':passwords['lajur_identity_web'],
      'LAJUR_DATABASE_CA_B64':base64.b64encode(ca_bytes).decode(),
      'LAJUR_CONFIG_JSON_B64':base64.b64encode(raw).decode(),'LAJUR_CONFIG_SIGNATURE_B64':signed['signature_b64'],
      'LAJUR_CONFIG_SIGNER_B64':signed['public_b64'],'LAJUR_DISPOSABLE_TARGET_RECEIPT_B64':base64.b64encode(receipt).decode(),
      'LAJUR_LEDGER_0_PASSWORD':passwords['lajur_qa_actor_a'],'LAJUR_LEDGER_1_PASSWORD':passwords['lajur_qa_actor_b']}
    program="import sys;sys.path.insert(0,sys.argv[1]);import staff_disposable_start;staff_disposable_start.main()"
    process=subprocess.Popen([sys.executable,'-B','-c',program,str(overlay)],cwd='/app',env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    class Browser:
        def __init__(self):self.cookies={}
        def request(self,method,path,data=None):
            from urllib.parse import urlencode
            headers={'Host':WEB,'Origin':'https://'+WEB,'Connection':'close'}
            if self.cookies:headers['Cookie']='; '.join(k+'='+v for k,v in self.cookies.items())
            body=None
            if data is not None:body=urlencode(data);headers['Content-Type']='application/x-www-form-urlencoded'
            conn=http.client.HTTPConnection('127.0.0.1',port,timeout=5)
            try:
                conn.request(method,path,body=body,headers=headers);response=conn.getresponse();content=response.read();status=response.status;location=response.getheader('Location')
                from http.cookies import SimpleCookie
                for key,value in response.getheaders():
                    if key.lower()=='set-cookie':
                        parsed=SimpleCookie();parsed.load(value)
                        for name,morsel in parsed.items():
                            if morsel.value:self.cookies[name]=morsel.value
                            else:self.cookies.pop(name,None)
                return status,location,content
            finally:conn.close()
    def token(body):
        found=re.search(rb'name="csrfmiddlewaretoken" value="([^"]+)"',body)
        if not found:raise ValueError('fixture token unavailable')
        return found.group(1).decode('ascii')
    def expected(actual,want,phase):
        if actual!=want:raise ValueError('fixture gunicorn '+phase+' unavailable')
    def login(browser,email,password,company):
        status,_,body=browser.request('GET','/login');expected(status,200,'login form')
        status,_,_=browser.request('POST','/login',{'email':email,'password':password,'csrfmiddlewaretoken':token(body)});expected(status,302,'login')
        status,_,body=browser.request('GET','/companies');expected(status,200,'companies')
        status,_,_=browser.request('POST','/companies/switch',{'company_id':company,'csrfmiddlewaretoken':token(body)});expected(status,302,'switch')
    try:
        deadline=time.monotonic()+45
        while True:
            if process.poll() is not None:raise ValueError('fixture gunicorn startup unavailable')
            try:
                browser=Browser();status,_,_=browser.request('GET','/ready')
                if status==200:break
            except (OSError,http.client.HTTPException):pass
            if time.monotonic()>=deadline:raise ValueError('fixture gunicorn readiness unavailable')
            time.sleep(0.2)
        first=Browser();login(first,'owner-a@fixture.invalid','fixture-password-A',companies[0])
        status,_,body=first.request('GET','/manual-drafts');expected(status,200,'draft form')
        status,path,_=first.request('POST','/manual-drafts',{'date':'2026-01-02','description':'Draf Gunicorn sintetis','debit_account':'qa-expense','credit_account':'qa-cash','amount':'125000','csrfmiddlewaretoken':token(body)});expected(status,302,'save')
        if not path or not re.fullmatch(r'/manual-drafts/[0-9a-f-]{36}',path):raise ValueError('fixture gunicorn draft unavailable')
        fresh=Browser();login(fresh,'owner-a@fixture.invalid','fixture-password-A',companies[0]);status,_,body=fresh.request('GET',path);expected(status,200,'reopen')
        if b'Draf Gunicorn sintetis' not in body:raise ValueError('fixture gunicorn reopen unavailable')
        other=Browser();login(other,'owner-b@fixture.invalid','fixture-password-B',companies[1]);status,_,_=other.request('GET',path);expected(status,403,'tenant')
        print('PASS synthetic disposable Gunicorn startup, readiness, login, draft reopen and tenant isolation',flush=True)
    finally:
        if process.poll() is None:
            try:os.killpg(process.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                process.wait(timeout=5)
