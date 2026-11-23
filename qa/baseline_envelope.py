"""Closed review component for encrypting bounded logical backup bytes.

This is not an attestation, a backup command, a storage service, or a receipt.
Production pins remain empty; a reviewed release must bind them independently.
"""
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

OPENSSL_PATH='/usr/bin/openssl'
OPENSSL_SHA256=None
RECIPIENT_CERT_SHA256=None
EXECUTABLE_OWNER_UID=0
MAX_ARCHIVE_BYTES=8*1024*1024
_HEX=re.compile(r'[0-9a-f]{64}\Z')


def _pinned_regular(path,pin,maximum,*,executable=False):
    if type(pin) is not str or not _HEX.fullmatch(pin):raise ValueError('envelope pin unavailable')
    p=Path(path)
    if not p.is_absolute() or p.resolve()!=p:raise ValueError('envelope file unavailable')
    flags=os.O_RDONLY | getattr(os,'O_NOFOLLOW',0)
    fd=os.open(p,flags)
    try:
        metadata=os.fstat(fd)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size<1 or metadata.st_size>maximum:
            raise ValueError('envelope file unavailable')
        if executable and (metadata.st_uid!=EXECUTABLE_OWNER_UID or metadata.st_mode & 0o022 or not metadata.st_mode & 0o111):
            raise ValueError('envelope executable unavailable')
        with os.fdopen(fd,'rb',closefd=False) as f:data=f.read(maximum+1)
    finally:os.close(fd)
    if len(data)>maximum or hashlib.sha256(data).hexdigest()!=pin:raise ValueError('envelope pin mismatch')
    return data


def validate_envelope(recipient_path):
    """Check both release pins before starting a capture."""
    _pinned_regular(OPENSSL_PATH,OPENSSL_SHA256,64*1024*1024,executable=True)
    return _pinned_regular(recipient_path,RECIPIENT_CERT_SHA256,65536)


def encrypt_archive(data,recipient_path):
    """Return encrypted DER and plaintext digest; never persist plaintext.

    Caller must separately prove target, snapshot consistency, private storage,
    retention and a signed digest before treating output as a recovery artifact.
    """
    if type(data) is not bytes or not 1<=len(data)<=MAX_ARCHIVE_BYTES:
        raise ValueError('archive size unavailable')
    certificate=validate_envelope(recipient_path)
    try:
        with tempfile.TemporaryDirectory(prefix='lajur-envelope-') as directory:
            cert=Path(directory)/'recipient.pem'
            fd=os.open(cert,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'wb') as f:f.write(certificate)
            result=subprocess.run([OPENSSL_PATH,'cms','-encrypt','-binary','-aes-256-cbc','-outform','DER',str(cert)],
                input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=30,
                env={'PATH':'/usr/bin:/bin','HOME':'/tmp','LANG':'C'})
    except (OSError,subprocess.SubprocessError):raise ValueError('envelope unavailable') from None
    if not result.stdout or len(result.stdout)>MAX_ARCHIVE_BYTES+65536:raise ValueError('envelope unavailable')
    return result.stdout,hashlib.sha256(data).hexdigest()
