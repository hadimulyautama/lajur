"""Review-only explicit mTLS file loader; no network or default trust.

Trusted server code supplies names and a directory. This validates usable
CA and matching client cert/key; it does not authenticate service identity,
key issuance, runtime endpoint or establish hosted readiness.
"""
from dataclasses import dataclass,field
import os
from pathlib import Path
import re
import ssl
import stat

@dataclass(frozen=True,repr=False)
class AuthorityFiles:
    directory: Path=field(repr=False)
    ca_name: str=field(repr=False)
    certificate_name: str=field(repr=False)
    private_key_name: str=field(repr=False)


def _name(name):
    return isinstance(name,str) and bool(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}',name)) and name not in ('.','..')


def load_authority_context(config):
    """Return a TLS client context or fail without printing paths/key material."""
    if (not isinstance(config,AuthorityFiles) or not isinstance(config.directory,Path)
        or not config.directory.is_absolute() or '..' in config.directory.parts
        or not all(_name(n) for n in (config.ca_name,config.certificate_name,config.private_key_name))
        or len({config.ca_name,config.certificate_name,config.private_key_name})!=3
        or not hasattr(os,'O_NOFOLLOW') or not hasattr(os,'O_DIRECTORY')):
        raise ValueError('Authority material unavailable')
    handles=[]
    try:
        directory=os.open('/',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);handles.append(directory)
        for part in config.directory.parts[1:]:
            directory=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory);handles.append(directory)
        info=os.fstat(directory)
        if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.geteuid() or stat.S_IMODE(info.st_mode)&0o022:
            raise ValueError('Authority material unavailable')
        files=[]
        for index,name in enumerate((config.ca_name,config.certificate_name,config.private_key_name)):
            fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=directory);handles.append(fd)
            entry=os.fstat(fd);mode=stat.S_IMODE(entry.st_mode)
            if (not stat.S_ISREG(entry.st_mode) or entry.st_uid!=os.geteuid() or not 0<entry.st_size<=1048576
                or mode&0o022 or (index==2 and mode&0o077)):
                raise ValueError('Authority material unavailable')
            files.append(fd)
        ca=os.read(files[0],1048577)
        if len(ca)>1048576: raise ValueError('Authority material unavailable')
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.minimum_version=ssl.TLSVersion.TLSv1_2
        ctx.check_hostname=True;ctx.verify_mode=ssl.CERT_REQUIRED
        ctx.load_verify_locations(cadata=ca.decode('ascii'))
        prefix='/proc/self/fd' if os.path.isdir('/proc/self/fd') else '/dev/fd'
        # Password callback prevents prompting for an encrypted private key.
        ctx.load_cert_chain(certfile=f'{prefix}/{files[1]}',keyfile=f'{prefix}/{files[2]}',password=lambda:'')
        if ctx.cert_store_stats().get('x509_ca',0)<1: raise ValueError('Authority material unavailable')
        return ctx
    except Exception:
        raise ValueError('Authority material unavailable') from None
    finally:
        for fd in reversed(handles):
            try:os.close(fd)
            except OSError:pass
