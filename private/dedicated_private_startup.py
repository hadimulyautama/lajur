"""Fail-closed private PostgreSQL start after independently signed preflight.

No initdb, reset, role grants, password changes or public proxy are performed.
The issuer is responsible for independently verifying the operator preflight;
the signed document is not a Railway-signed platform attestation.
"""
import hashlib,os,re,socket,stat,subprocess,tempfile,time
from pathlib import Path
from deployment_evidence import _json,_keys,_read,_verify_signature
import dedicated_socket_startup as startup
from private_preflight import _binding,NAME,RESERVED

_PLAN=('version','purpose','project','environment','service','volume_name','volume_id',
       'system_identifier','source_sha256','host','ca_sha256','roles','checks','issued_at','expires_at')
_CHECKS=('catalog','scram_roles','tls_material','private_interface')
_TLS=Path('/var/lib/postgresql/lajur-tls')


def _plan(raw,statement,anchor,now):
    plan=_json(raw);_keys(plan,_PLAN)
    if (type(plan['version']) is not int or plan['version']!=1 or plan['purpose']!='lajur-dedicated-private-v1'
        or plan['host']!=anchor['target_host'] or plan['ca_sha256']!=anchor['ca_sha256']):raise ValueError
    # Preflight and private deployment have different Railway deployment IDs.
    # Bind the signed plan to the durable target and source, while _check()
    # separately verifies the new deployment ID and operator-observed digest.
    for field in ('project','environment','service','volume_name','volume_id','system_identifier','source_sha256'):
        if plan[field]!=statement[field]:raise ValueError
    roles=plan['roles']
    if (type(roles) is not list or len(roles)!=3 or roles[0]!='lajur_identity_web' or len(set(roles))!=3
        or any(type(role) is not str or not NAME.fullmatch(role) or role in RESERVED or not role.startswith('lajur_') for role in roles)):
        raise ValueError
    _keys(plan['checks'],_CHECKS)
    if any(plan['checks'][name] is not True for name in _CHECKS):raise ValueError
    issued,expires=plan['issued_at'],plan['expires_at']
    if type(now) is not int or type(issued) is not int or type(expires) is not int or not issued<=now<expires or not 0<expires-issued<=30*86400:raise ValueError
    return plan


def _hba(roles):
    if type(roles) is not list or len(roles)!=3:raise ValueError
    lines=['local all postgres peer','local lajur_pilot_qa lajur_qa_migrator scram-sha-256','local all all reject',
           'hostnossl all all ::/0 reject','hostnossl all all 0.0.0.0/0 reject']
    lines.extend('hostssl lajur_pilot_qa '+role+' fc00::/7 scram-sha-256' for role in roles)
    lines.extend(('host all all ::/0 reject','host all all 0.0.0.0/0 reject'))
    return '\n'.join(lines)+'\n'


def _tls(plan):
    item=_TLS.lstat()
    if not stat.S_ISDIR(item.st_mode) or _TLS.resolve()!=_TLS or item.st_uid not in (0,__import__('pwd').getpwnam('postgres').pw_uid) or item.st_mode&0o022:raise ValueError
    ca=_TLS/'root.crt'
    fd=os.open(ca,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        item=os.fstat(fd)
        if not stat.S_ISREG(item.st_mode) or item.st_uid not in (0,__import__('pwd').getpwnam('postgres').pw_uid) or item.st_mode&0o022 or not 0<item.st_size<=1048576:raise ValueError
        with os.fdopen(fd,'rb') as stream:
            fd=-1;data=stream.read(1048577)
    finally:
        if fd!=-1:os.close(fd)
    if hashlib.sha256(data).hexdigest()!=plan['ca_sha256']:raise ValueError
    if os.geteuid()==0:command=['/usr/local/bin/gosu','postgres','/usr/local/bin/lajur-tls-preflight']
    elif os.geteuid()==__import__('pwd').getpwnam('postgres').pw_uid:command=['/usr/local/bin/lajur-tls-preflight']
    else:raise ValueError
    result=subprocess.run([*command,plan['host'],str(_TLS/'server.crt'),str(_TLS/'server.key'),str(ca)],
                          stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                          env={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C'},check=False,timeout=10)
    if result.returncode!=0:raise ValueError


def _check(values):
    item=startup._check(values)
    raw=startup._decode(values,'LAJUR_PG_PRIVATE_PLAN_B64',32768)
    signature=startup._decode(values,'LAJUR_PG_PRIVATE_SIGNATURE_B64',8192)
    public=startup._decode(values,'LAJUR_PG_PRIVATE_SIGNER_B64',16384)
    key_pin=_read('/usr/local/share/lajur','startup-signer.sha256',0,128).decode('ascii').strip()
    binary_pin=_read('/usr/local/share/lajur','startup-openssl.sha256',0,128).decode('ascii').strip()
    _verify_signature('/usr/bin/openssl',binary_pin,public,key_pin,raw,signature)
    anchor=_json(_read('/run/lajur-release','release.json',0,8192))
    startup._anchor_matches(item,anchor)
    plan=_plan(raw,item,anchor,int(time.time()))
    _tls(plan)
    dns={row[4][0] for row in socket.getaddrinfo(plan['host'],5432,socket.AF_INET6,socket.SOCK_STREAM)}
    address=_binding(dns,Path('/proc/net/if_inet6').read_text().splitlines())
    return plan,address


def _write_hba(content):
    root=Path('/run/lajur-private')
    try:root.mkdir(mode=0o755)
    except FileExistsError:pass
    item=root.lstat()
    if not stat.S_ISDIR(item.st_mode) or root.resolve()!=root or item.st_uid!=0 or item.st_mode&0o022:raise ValueError
    fd,name=tempfile.mkstemp(prefix='hba-',dir=root)
    try:
        os.fchmod(fd,0o644)
        with os.fdopen(fd,'w',encoding='ascii') as stream:
            fd=-1;stream.write(content)
    finally:
        if fd!=-1:os.close(fd)
    return name


def main():
    try:
        from dedicated_anchor_materializer import materialize
        from dedicated_public_hold import await_public
        values=await_public(dict(os.environ),private=True);materialize(values);plan,address=_check(values)
        hba=_write_hba(_hba(plan['roles']))
    except Exception:raise SystemExit('dedicated private startup unavailable') from None
    env={'PATH':'/usr/lib/postgresql/18/bin:/usr/bin:/bin','HOME':'/tmp','LANG':'C','LC_ALL':'C'}
    os.execve('/usr/local/bin/gosu',['gosu','postgres','/usr/lib/postgresql/18/bin/postgres',
        '-D',str(startup.PGDATA),'-c','listen_addresses='+address,'-c','unix_socket_directories=/var/run/postgresql',
        '-c','unix_socket_permissions=0770','-c','ssl=on','-c','ssl_min_protocol_version=TLSv1.2',
        '-c','ssl_cert_file='+str(_TLS/'server.crt'),'-c','ssl_key_file='+str(_TLS/'server.key'),'-c','hba_file='+hba],env)

if __name__=='__main__':main()
