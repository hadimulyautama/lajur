"""Fail-closed startup for an already initialized dedicated pilot volume.

Never creates, deletes, imports or repairs a cluster. The root-owned public-key
pin is baked into the image, while the non-secret signed deployment statement
may be supplied separately. Its signer must independently verify Railway scope;
this is not a Railway-signed attestation. The signer asserts the image digest
observed after deployment; the process cannot independently measure its image.
No network listener is enabled.
"""
import base64,hashlib,os,pwd,re,stat,subprocess,time
from pathlib import Path
from deployment_evidence import _json,_keys,_read,_verify_signature

ROOT=Path('/var/lib/postgresql')
PGDATA=ROOT/'18/docker'
_KEYS=('version','purpose','project','environment','service','deployment','volume_name','volume_id',
       'mount','pgdata','system_identifier','source_sha256','image_sha256','issued_at','expires_at')
_NAME=re.compile(r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}\Z')
_HEX=re.compile(r'[0-9a-f]{64}\Z')


def _decode(values,name,limit):
    value=values.get(name)
    if type(value) is not str or not value or len(value)>limit*2:raise ValueError
    raw=base64.b64decode(value.encode('ascii'),validate=True)
    if not raw or len(raw)>limit:raise ValueError
    return raw


def _statement(raw,values,source_sha,now):
    item=_json(raw);_keys(item,_KEYS)
    if type(item['version']) is not int or item['version']!=1 or item['purpose']!='lajur-dedicated-socket-runtime-v1':raise ValueError
    for field in ('project','environment','service','deployment','volume_name','volume_id'):
        if type(item[field]) is not str or not _NAME.fullmatch(item[field]):raise ValueError
    for key,field in (('RAILWAY_PROJECT_ID','project'),('RAILWAY_ENVIRONMENT_ID','environment'),('RAILWAY_SERVICE_ID','service'),('RAILWAY_DEPLOYMENT_ID','deployment'),('RAILWAY_VOLUME_NAME','volume_name')):
        if values.get(key)!=item[field]:raise ValueError
    if (item['mount']!='/var/lib/postgresql' or values.get('RAILWAY_VOLUME_MOUNT_PATH')!=item['mount']
        or item['pgdata']!='/var/lib/postgresql/18/docker' or item['source_sha256']!=source_sha
        or type(source_sha) is not str or not _HEX.fullmatch(source_sha)
        or type(item['image_sha256']) is not str or not _HEX.fullmatch(item['image_sha256'])
        or type(item['system_identifier']) is not str or not re.fullmatch(r'[1-9][0-9]{0,19}',item['system_identifier'])):raise ValueError
    issued,expires=item['issued_at'],item['expires_at']
    if type(now) is not int or type(issued) is not int or type(expires) is not int or not issued<=now<expires or not 0<expires-issued<=30*86400:raise ValueError
    return item


def _paths(root,pgdata,postgres_uid,mountinfo):
    if root!=Path('/var/lib/postgresql') or pgdata!=root/'18/docker':raise ValueError
    if not any(len(fields:=line.split())>4 and fields[4]==str(root) for line in mountinfo.splitlines()):raise ValueError
    for path in (root,root/'18',pgdata,pgdata/'global'):
        item=path.lstat()
        if not stat.S_ISDIR(item.st_mode) or path.resolve()!=path:raise ValueError
    for path in (pgdata,pgdata/'global'):
        item=path.lstat()
        if item.st_uid!=postgres_uid or stat.S_IMODE(item.st_mode)!=0o700:raise ValueError
    for path in (pgdata/'PG_VERSION',pgdata/'global'/'pg_control'):
        item=path.lstat()
        if not stat.S_ISREG(item.st_mode) or item.st_uid!=postgres_uid or stat.S_IMODE(item.st_mode)!=0o600:raise ValueError
    if (pgdata/'PG_VERSION').read_bytes()!=b'18\n':raise ValueError
    # Never overwrite or delete a potentially active or stale PID file.
    if (pgdata/'postmaster.pid').exists() or (pgdata/'postmaster.pid').is_symlink():raise ValueError


def _anchor_matches(item,anchor):
    # The root-owned anchor is placed after build by an authorized operator
    # who independently inspected the live Railway deployment and volume.
    # This is not a runtime measurement or a platform-signed assertion.
    from dedicated_release_attestation import ANCHOR_KEYS
    _keys(anchor,ANCHOR_KEYS)
    if type(anchor['version']) is not int or anchor['version']!=1:raise ValueError
    for field in ('project','environment','service','volume_name','volume_id','image_sha256'):
        if anchor[field]!=item[field]:raise ValueError


def _check(values):
    if os.geteuid()!=0:raise ValueError
    signer_pin=_read('/usr/local/share/lajur','startup-signer.sha256',0,128).decode('ascii').strip()
    openssl_pin=_read('/usr/local/share/lajur','startup-openssl.sha256',0,128).decode('ascii').strip()
    if not _HEX.fullmatch(signer_pin) or not _HEX.fullmatch(openssl_pin):raise ValueError
    raw=_decode(values,'LAJUR_PG_STARTUP_STATEMENT_B64',32768)
    signature=_decode(values,'LAJUR_PG_STARTUP_SIGNATURE_B64',8192)
    public=_decode(values,'LAJUR_PG_STARTUP_SIGNER_B64',16384)
    _verify_signature('/usr/bin/openssl',openssl_pin,public,signer_pin,raw,signature)
    source_sha=hashlib.sha256(_read('/app','SOURCE-CANDIDATE.json',0,1048576)).hexdigest()
    item=_statement(raw,values,source_sha,int(time.time()))
    _anchor_matches(item,_json(_read('/run/lajur-release','release.json',0,8192)))
    account=pwd.getpwnam('postgres')
    _paths(ROOT,PGDATA,account.pw_uid,Path('/proc/self/mountinfo').read_text())
    environment={'PATH':'/usr/lib/postgresql/18/bin:/usr/bin:/bin','HOME':'/tmp','LANG':'C','LC_ALL':'C'}
    version=subprocess.run(['/usr/lib/postgresql/18/bin/postgres','--version'],stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=environment,check=True,timeout=5).stdout
    if not re.fullmatch(rb'postgres \(PostgreSQL\) 18\.7(?: [^\r\n]*)?\n',version):raise ValueError
    result=subprocess.run(['/usr/local/bin/gosu','postgres','/usr/lib/postgresql/18/bin/pg_controldata',str(PGDATA)],
                          stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=environment,check=True,timeout=10)
    matches=re.findall(rb'^Database system identifier:\s*([0-9]+)\s*$',result.stdout,re.MULTILINE)
    if len(matches)!=1 or matches[0].decode('ascii')!=item['system_identifier']:raise ValueError
    return item


def main():
    try:
        from dedicated_anchor_materializer import materialize
        from dedicated_public_hold import await_public
        values=await_public(dict(os.environ));materialize(values);_check(values)
    except Exception:raise SystemExit('dedicated socket startup unavailable') from None
    # PostgreSQL gets only an inert, fixed environment. It starts as postgres;
    # no inherited POSTGRES_ or PG* values can trigger initdb/config changes.
    env={'PATH':'/usr/lib/postgresql/18/bin:/usr/bin:/bin','HOME':'/tmp','LANG':'C','LC_ALL':'C'}
    os.execve('/usr/local/bin/gosu',['gosu','postgres','/usr/lib/postgresql/18/bin/postgres',
              '-D',str(PGDATA),'-c','listen_addresses=','-c','unix_socket_directories=/var/run/postgresql',
              '-c','unix_socket_permissions=0770'],env)

if __name__=='__main__':main()
