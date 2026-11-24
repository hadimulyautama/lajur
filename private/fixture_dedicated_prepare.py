"""Create only throwaway signed inputs for the exact-path Docker fixture."""
import base64,hashlib,json,os,re,secrets,subprocess,sys,time
from pathlib import Path
from uuid import uuid4


def sign(raw):
    p=subprocess.run([sys.executable,'-I','-B','/opt/lajur-private/fixture_http_sign.py'],input=raw,
                     capture_output=True,check=True,timeout=30,env={'PATH':'/usr/bin:/bin','HOME':'/tmp','LANG':'C'})
    return json.loads(p.stdout)

def b64(value):return base64.b64encode(value).decode('ascii')

def main():
    if os.geteuid()!=0 or len(sys.argv)!=3:raise ValueError
    root=Path(sys.argv[1]).resolve(strict=True);system=sys.argv[2]
    if root.parent!=Path('/tmp') or not re.fullmatch(r'lajur-dedicated-smoke\.[A-Za-z0-9]+',root.name) or not re.fullmatch(r'[1-9][0-9]{0,19}',system):raise ValueError
    ca=(root/'ca.crt').read_bytes()
    if not ca.startswith(b'-----BEGIN CERTIFICATE-----') or len(ca)>16384:raise ValueError
    now=int(time.time());bindings=[dict(actor=str(uuid4()),company=str(uuid4()),role='lajur_qa_actor_'+suffix) for suffix in ('a','b')]
    payload=dict(version=1,purpose='lajur-manual-pilot-registry',target_id=str(uuid4()),generation=1,host='fixture-beta.railway.internal',port=5432,database='lajur_pilot_qa',ca_sha256=hashlib.sha256(ca).hexdigest(),identity_role='lajur_identity_web',public_host='lajur.example.test',ingress_profile='canonical-browser-v1',bindings=bindings,issued_at=now-1,expires_at=now+600)
    raw=json.dumps(payload,sort_keys=True,separators=(',',':')).encode();signed=sign(raw)
    config_pub=base64.b64decode(signed['public_b64'],validate=True)
    doc=dict(version=1,purpose='lajur-disposable-pilot-target-v1',project='fixture-project',environment='fixture-environment',service='fixture-service',deployment='fixture-deployment',volume_id='fixture-volume-id',volume_name='fixture-volume',mount='/var/lib/postgresql',image_sha256='a'*64,public_domains=0,tcp_proxies=0,system_identifier=system,issued_at=now-1,expires_at=now+240)
    receipt=json.dumps(doc,sort_keys=True,separators=(',',':')).encode();receipt_sign=sign(receipt);pub=base64.b64decode(receipt_sign['public_b64'],validate=True)
    anchor=dict(version=1,project=doc['project'],environment=doc['environment'],service=doc['service'],volume_name=doc['volume_name'],volume_id=doc['volume_id'],image_sha256=doc['image_sha256'],target_host=payload['host'],ca_sha256=payload['ca_sha256'],signer_sha256=hashlib.sha256(pub).hexdigest(),config_key_sha256=hashlib.sha256(config_pub).hexdigest(),openssl_sha256=hashlib.sha256(Path('/usr/bin/openssl').read_bytes()).hexdigest())
    anchor_raw=json.dumps(anchor,sort_keys=True,separators=(',',':')).encode();anchor_signed=sign(anchor_raw)
    pins=Path('/usr/local/share/lajur');pins.mkdir(mode=0o755)
    (pins/'startup-signer.sha256').write_text(hashlib.sha256(base64.b64decode(anchor_signed['public_b64'],validate=True)).hexdigest()+'\n')
    (pins/'startup-openssl.sha256').write_text(anchor['openssl_sha256']+'\n')
    env=dict(RAILWAY_PROJECT_ID=doc['project'],RAILWAY_ENVIRONMENT_ID=doc['environment'],RAILWAY_SERVICE_ID=doc['service'],RAILWAY_DEPLOYMENT_ID=doc['deployment'],RAILWAY_VOLUME_NAME=doc['volume_name'],RAILWAY_VOLUME_MOUNT_PATH=doc['mount'],LAJUR_RELEASE_ANCHOR_B64=b64(anchor_raw),LAJUR_RELEASE_ANCHOR_SIGNATURE_B64=anchor_signed['signature_b64'],LAJUR_RELEASE_ANCHOR_SIGNER_B64=anchor_signed['public_b64'],LAJUR_RELEASE_RECEIPT_B64=b64(receipt),LAJUR_RELEASE_RECEIPT_SIGNATURE_B64=receipt_sign['signature_b64'],LAJUR_RELEASE_RECEIPT_SIGNER_B64=receipt_sign['public_b64'],LAJUR_CONFIG_JSON_B64=b64(raw),LAJUR_CONFIG_SIGNATURE_B64=signed['signature_b64'],LAJUR_CONFIG_SIGNER_B64=signed['public_b64'],LAJUR_DATABASE_CA_B64=b64(ca),LAJUR_LEDGER_0_PASSWORD=secrets.token_urlsafe(24),LAJUR_LEDGER_1_PASSWORD=secrets.token_urlsafe(24),LAJUR_QA_MIGRATOR_PASSWORD=secrets.token_urlsafe(24),LAJUR_PILOT_IDENTITY_PASSWORD=secrets.token_urlsafe(24),LAJUR_QA_DEMO_0_EMAIL='owner-a@fixture.invalid',LAJUR_QA_DEMO_0_PASSWORD=secrets.token_urlsafe(24),LAJUR_QA_DEMO_1_EMAIL='owner-b@fixture.invalid',LAJUR_QA_DEMO_1_PASSWORD=secrets.token_urlsafe(24))
    from dedicated_anchor_materializer import materialize
    materialize(env)
    materialize(env) # Existing exact root-owned public files are idempotent.
    (root/'env.json').write_text(json.dumps(env));(root/'env.json').chmod(0o600)
    import pwd
    account=pwd.getpwnam('postgres');os.chown(root/'env.json',account.pw_uid,account.pw_gid)
if __name__=='__main__':
    try:main()
    except Exception as error:
        category=type(error).__name__
        if category not in ('ValueError','AssertionError','OSError','CalledProcessError','ModuleNotFoundError','ImportError'):category='OTHER'
        print('DEDICATED_PREPARE_FAILURE category='+category,file=sys.stderr)
        raise SystemExit('synthetic dedicated preparation unavailable') from None
