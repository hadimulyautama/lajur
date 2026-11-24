"""Exercise actual draft routes against the installed fixture via TLS.

Django's in-process client exercises HTTP/CSRF but not a public HTTPS ingress.
The registry is genuinely signed with an ephemeral fixture key; operational
Railway admission is replaced only in this isolated worker.
"""
import base64,hashlib,json,os,re,subprocess,sys,tempfile,time
from pathlib import Path
from unittest.mock import patch

HOST='fixture-beta.railway.internal';WEB='lajur.example.test';DB='lajur_pilot_qa'
ACTORS=('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb','cccccccc-cccc-4ccc-8ccc-cccccccccccc')
COMPANIES=('dddddddd-dddd-4ddd-8ddd-dddddddddddd','eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee')
ROLES=('lajur_qa_actor_a','lajur_qa_actor_b')

def token(response):
    found=re.search(rb'name="csrfmiddlewaretoken" value="([^"]+)"',response.content)
    if not found:raise ValueError('fixture form unavailable')
    return found.group(1).decode('ascii')

def status(response,expected,stage):
    if response.status_code!=expected:raise RuntimeError('fixture '+stage+' status '+str(response.status_code))

def main():
    if os.geteuid()==0 or len(sys.argv)!=2:raise ValueError('fixture unavailable')
    root=Path(sys.argv[1]).resolve(strict=True)
    if root.parent!=Path('/tmp').resolve() or not root.name.startswith('lajur-http-fixture.') or root.stat().st_uid!=os.getuid():raise ValueError('fixture unavailable')
    passwords=json.load(sys.stdin)
    if set(passwords)!={'lajur_identity_web',*ROLES}:raise ValueError('fixture unavailable')
    ca=root/'ca.pem';ca_bytes=ca.read_bytes();now=int(time.time())
    config=root/'config';secrets=root/'secrets';config.mkdir(mode=0o700);secrets.mkdir(mode=0o700)
    (config/'ca.pem').write_bytes(ca_bytes);(config/'ca.pem').chmod(0o600)
    for index,role in enumerate(ROLES):
        path=secrets/('ledger-'+str(index)+'.secret');path.write_text(passwords[role]);path.chmod(0o600)
    payload={'version':1,'purpose':'lajur-manual-pilot-registry','target_id':'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','generation':1,'host':HOST,'port':5432,'database':DB,'ca_sha256':hashlib.sha256(ca_bytes).hexdigest(),'identity_role':'lajur_identity_web','public_host':WEB,'ingress_profile':'canonical-browser-v1','bindings':[{'actor':ACTORS[i],'company':COMPANIES[i],'role':ROLES[i]} for i in range(2)],'issued_at':now-1,'expires_at':now+600}
    raw=json.dumps(payload,sort_keys=True,separators=(',',':')).encode()
    result=subprocess.run([sys.executable,'-I','-B','/opt/lajur-private/fixture_http_sign.py'],input=raw,capture_output=True,check=True,timeout=30,env={'PATH':'/usr/bin:/bin','HOME':str(root),'LANG':'C'})
    signed=json.loads(result.stdout)
    for name,data in (('config.json',raw),('config.sig',base64.b64decode(signed['signature_b64'],validate=True)),('signer.pem',base64.b64decode(signed['public_b64'],validate=True))):
        path=config/name;path.write_bytes(data);path.chmod(0o600)
    os.environ.update(DJANGO_SETTINGS_MODULE='draft_only_settings',LAJUR_HOSTED_HOST=WEB,LAJUR_HOSTED_DJANGO_SECRET='synthetic-django-secret-'+('x'*48),LAJUR_HOSTED_IDENTITY_HOST=HOST,LAJUR_HOSTED_IDENTITY_DB=DB,LAJUR_HOSTED_IDENTITY_USER='lajur_identity_web',LAJUR_HOSTED_IDENTITY_PASSWORD=passwords['lajur_identity_web'],LAJUR_HOSTED_IDENTITY_CA=str(config/'ca.pem'))
    import django;django.setup()
    from django.conf import settings
    settings.DATABASES['default']['OPTIONS']['hostaddr']='127.0.0.1'
    from operator_registry import load_signed_registry
    registry=load_signed_registry(config_root=config,secrets_root=secrets,owner_uid=os.getuid(),service_group=os.getgid(),config_key_sha256=hashlib.sha256((config/'signer.pem').read_bytes()).hexdigest(),openssl_sha256=hashlib.sha256(Path('/usr/bin/openssl').read_bytes()).hexdigest())
    import psycopg
    from django.test import Client
    from hosted_profile import registry as registry_module
    original=psycopg.connect
    tls=dict(host=HOST,hostaddr='127.0.0.1',port=5432,dbname=DB,user='lajur_identity_web',password=passwords['lajur_identity_web'],sslmode='verify-full',sslrootcert=str(config/'ca.pem'),connect_timeout=5)
    with original(**tls) as probe:
        if probe.pgconn.ssl_in_use is not True:raise ValueError('fixture TLS unavailable')
    wrong_ca=root/'wrong-ca.pem';wrong_ca.write_text('invalid fixture CA');wrong_ca.chmod(0o600)
    for changes in ({'host':'wrong.railway.internal'},{'sslrootcert':str(wrong_ca)},{'sslmode':'disable'}):
        try:
            connection=original(**{**tls,**changes})
        except psycopg.OperationalError:pass
        else:
            connection.close();raise ValueError('fixture TLS rejection unavailable')
    def loopback(**kwargs):
        if (kwargs.get('host')!=HOST or kwargs.get('port')!=5432 or kwargs.get('dbname')!=DB or
            kwargs.get('user') not in ROLES or kwargs.get('sslmode')!='verify-full'):
            raise ValueError('fixture TLS target unavailable')
        return original(hostaddr='127.0.0.1',**kwargs)
    def client():return Client(enforce_csrf_checks=True,HTTP_HOST=WEB,HTTP_ORIGIN='https://'+WEB)
    def login(c,email,password):
        page=c.get('/login',secure=True);status(page,200,'login form')
        response=c.post('/login',{'email':email,'password':password,'csrfmiddlewaretoken':token(page)},secure=True);status(response,302,'login')
        page=c.get('/companies',secure=True);status(page,200,'company list')
        return page
    def select(c,page,company):status(c.post('/companies/switch',{'company_id':company,'csrfmiddlewaretoken':token(page)},secure=True),302,'company select')
    with patch.object(registry_module,'current_registry',return_value=registry),patch('standalone_target_registry.connect',side_effect=loopback):
        a=client();select(a,login(a,'owner-a@fixture.invalid','fixture-password-A'),COMPANIES[0])
        form=a.get('/manual-drafts',secure=True);status(form,200,'draft form')
        body={'date':'2026-01-01','description':'Draf UI sintetis','debit_account':'qa-expense','credit_account':'qa-cash','amount':'125000','csrfmiddlewaretoken':token(form)}
        status(a.post('/manual-drafts',{k:v for k,v in body.items() if k!='csrfmiddlewaretoken'},secure=True),403,'csrf denial')
        result=a.post('/manual-drafts',body,secure=True);status(result,302,'draft save')
        path=result['Location']
        if not re.fullmatch(r'/manual-drafts/[0-9a-f-]{36}',path):raise ValueError('fixture draft unavailable')
        fresh=client();select(fresh,login(fresh,'owner-a@fixture.invalid','fixture-password-A'),COMPANIES[0])
        detail=fresh.get(path,secure=True);status(detail,200,'draft reopen')
        if b'Draf UI sintetis' not in detail.content:raise ValueError('fixture reopen unavailable')
        other=client();select(other,login(other,'owner-b@fixture.invalid','fixture-password-B'),COMPANIES[1]);status(other.get(path,secure=True),403,'tenant denial')
        viewer=client();select(viewer,login(viewer,'viewer@fixture.invalid','fixture-password-V'),COMPANIES[0]);status(viewer.get('/manual-drafts',secure=True),403,'viewer denial')
    from fixture_gunicorn_smoke import run as gunicorn_smoke
    gunicorn_smoke(root,raw,signed,ca_bytes,passwords,COMPANIES)
    print('PASS synthetic v1 HTTP login, csrf, draft save/reopen, tenant and viewer denial',flush=True)
if __name__=='__main__':
    try:main()
    except Exception as exc:
        message=str(exc)
        if re.fullmatch(r'fixture (?:login form|login|company list|company select|draft form|csrf denial|draft save|draft reopen|tenant denial|viewer denial) status [1-5][0-9]{2}|fixture gunicorn (?:startup|readiness|login form|login|companies|switch|draft form|save|draft|reopen|tenant) unavailable',message):
            print('HTTP_FAILURE '+message,file=sys.stderr)
        raise SystemExit('fixture HTTP unavailable') from None
