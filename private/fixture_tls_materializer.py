"""Build-only root fixture: validates atomic TLS file staging, no live volume."""
import hashlib,os,pwd,re,stat,sys
from pathlib import Path
from dedicated_tls_materializer import _pem,_stage_publish


def main():
    if os.geteuid()!=0 or len(sys.argv)!=2:raise ValueError
    root=Path(sys.argv[1]).resolve(strict=True)
    if root.parent!=Path('/tmp') or not re.fullmatch(r'lajur-dedicated-smoke\.[A-Za-z0-9]+',root.name):raise ValueError
    cert=_pem((root/'server.crt').read_bytes(),'cert');key=_pem((root/'server.key').read_bytes(),'key');ca=_pem((root/'ca.crt').read_bytes(),'cert')
    badkey=_pem((root/'wrong.key').read_bytes(),'key');pin=hashlib.sha256(ca).hexdigest();account=pwd.getpwnam('postgres')
    parent=root/'tls-material-fixture';parent.mkdir(mode=0o700)
    def attempt(host,leaf,private,authority,expected=pin):
        _stage_publish(parent,host,expected,leaf,private,authority,account.pw_uid,account.pw_gid,lambda:None)
    for host,private,expected in (('wrong.railway.internal',key,pin),('fixture-beta.railway.internal',badkey,pin),('fixture-beta.railway.internal',key,'0'*64)):
        try:attempt(host,cert,private,ca,expected)
        except Exception:pass
        else:raise AssertionError('fixture invalid TLS accepted')
        if list(parent.iterdir()):raise AssertionError('fixture temporary material not cleaned')
    attempt('fixture-beta.railway.internal',cert,key,ca)
    directory=parent/'lajur-tls';d=directory.lstat();k=(directory/'server.key').lstat()
    if not stat.S_ISDIR(d.st_mode) or d.st_uid!=account.pw_uid or stat.S_IMODE(d.st_mode)!=0o700:raise ValueError
    if not stat.S_ISREG(k.st_mode) or k.st_uid!=account.pw_uid or stat.S_IMODE(k.st_mode)!=0o600:raise ValueError
    original=hashlib.sha256((directory/'server.key').read_bytes()).digest()
    try:attempt('fixture-beta.railway.internal',cert,key,ca)
    except ValueError:pass
    else:raise AssertionError('fixture overwrote existing TLS')
    if hashlib.sha256((directory/'server.key').read_bytes()).digest()!=original:raise AssertionError('fixture existing TLS changed')
    parent2=root/'tls-symlink-fixture';parent2.mkdir(mode=0o700);link=parent2/'lajur-tls';link.symlink_to('/nonexistent-fixture')
    try:_stage_publish(parent2,'fixture-beta.railway.internal',pin,cert,key,ca,account.pw_uid,account.pw_gid,lambda:None)
    except ValueError:pass
    else:raise AssertionError('fixture symlink accepted')
    if not link.is_symlink():raise AssertionError('fixture symlink changed')
    parent3=root/'tls-partial-fixture';parent3.mkdir(mode=0o700);partial=parent3/'lajur-tls';partial.mkdir();(partial/'sentinel').write_text('synthetic')
    try:_stage_publish(parent3,'fixture-beta.railway.internal',pin,cert,key,ca,account.pw_uid,account.pw_gid,lambda:None)
    except ValueError:pass
    else:raise AssertionError('fixture partial target accepted')
    if (partial/'sentinel').read_text()!='synthetic':raise AssertionError('fixture partial target changed')
    print('PASS synthetic TLS material validation, no overwrite, symlink and partial refusal',flush=True)
if __name__=='__main__':
    try:main()
    except Exception:raise SystemExit('synthetic TLS material fixture unavailable') from None
