"""Materialize only public, independently signed target evidence at startup.

The startup signer fingerprint is baked into the image. No private key or
credential is accepted. Railway variables contain public signed documents,
not trust anchors. This does not attest Railway by itself or authorize DDL.
"""
import os,stat,time
from pathlib import Path
from deployment_evidence import _json,_read,_verify_signature
import dedicated_release_attestation as binding
import dedicated_socket_startup as startup

ROOT=Path('/run/lajur-release')
_FIELDS=(('LAJUR_RELEASE_ANCHOR_B64','anchor',8192),
         ('LAJUR_RELEASE_ANCHOR_SIGNATURE_B64','anchor_signature',8192),
         ('LAJUR_RELEASE_ANCHOR_SIGNER_B64','anchor_signer',16384),
         ('LAJUR_RELEASE_RECEIPT_B64','receipt',8192),
         ('LAJUR_RELEASE_RECEIPT_SIGNATURE_B64','receipt_signature',8192),
         ('LAJUR_RELEASE_RECEIPT_SIGNER_B64','receipt_signer',16384))


def _public_key(raw):
    # Only a single public PEM block is accepted, never private-key material.
    if (type(raw) is not bytes or not raw.startswith(b'-----BEGIN PUBLIC KEY-----\n')
        or not raw.rstrip().endswith(b'-----END PUBLIC KEY-----')
        or raw.count(b'-----BEGIN ' )!=1 or b'PRIVATE KEY' in raw):raise ValueError
    return raw


def verify_inputs(values,signer_pin,openssl_pin,now):
    data={name:startup._decode(values,key,limit) for key,name,limit in _FIELDS}
    _public_key(data['anchor_signer']);_public_key(data['receipt_signer'])
    _verify_signature('/usr/bin/openssl',openssl_pin,data['anchor_signer'],signer_pin,data['anchor'],data['anchor_signature'])
    anchor=_json(data['anchor']);receipt=_json(data['receipt'])
    binding._keys(anchor,binding.ANCHOR_KEYS)
    _verify_signature('/usr/bin/openssl',openssl_pin,data['receipt_signer'],anchor['signer_sha256'],data['receipt'],data['receipt_signature'])
    binding._validate(anchor,receipt,values,now)
    if values.get('RAILWAY_VOLUME_MOUNT_PATH')!='/var/lib/postgresql':raise ValueError
    return {'release.json':data['anchor'],'receipt.json':data['receipt'],
            'receipt.sig':data['receipt_signature'],'signer.pem':data['receipt_signer']}


def materialize(values):
    if os.geteuid()!=0:raise ValueError('public anchor unavailable')
    try:
        key_pin=_read('/usr/local/share/lajur','startup-signer.sha256',0,128).decode('ascii').strip()
        openssl_pin=_read('/usr/local/share/lajur','startup-openssl.sha256',0,128).decode('ascii').strip()
        files=verify_inputs(values,key_pin,openssl_pin,int(time.time()))
        try:ROOT.mkdir(mode=0o700)
        except FileExistsError:
            st=ROOT.lstat()
            if not stat.S_ISDIR(st.st_mode) or ROOT.resolve()!=ROOT or st.st_uid!=0 or st.st_mode&0o022:raise ValueError
            if set(p.name for p in ROOT.iterdir())!=set(files):raise ValueError
            if any(_read(ROOT,name,0,len(data))!=data for name,data in files.items()):raise ValueError
            return
        fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            for name,data in files.items():
                child=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o644,dir_fd=fd)
                try:
                    os.fchmod(child,0o644)
                    with os.fdopen(child,'wb') as stream:
                        child=-1;stream.write(data)
                finally:
                    if child!=-1:os.close(child)
            os.fchmod(fd,0o755)
        finally:os.close(fd)
    except Exception:
        raise ValueError('public anchor unavailable') from None
