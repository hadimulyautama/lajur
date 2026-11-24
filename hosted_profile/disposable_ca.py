"""Materialize only a release-pinned public CA before Django settings load."""
import base64,hashlib,hmac,os,re,shutil,ssl,tempfile
from pathlib import Path


def prepare(values,pin):
    if type(pin) is not str or not re.fullmatch(r'[0-9a-f]{64}',pin):raise ValueError('disposable CA unavailable')
    encoded=values.get('LAJUR_DATABASE_CA_B64')
    if type(encoded) is not str or not encoded or len(encoded)>180000:raise ValueError('disposable CA unavailable')
    try:
        raw=base64.b64decode(encoded.encode('ascii'),validate=True)
        if not raw or len(raw)>131072 or not hmac.compare_digest(hashlib.sha256(raw).hexdigest(),pin):raise ValueError
        text=raw.decode('ascii')
        if not re.fullmatch(r'-----BEGIN CERTIFICATE-----\r?\n(?:[A-Za-z0-9+/=]+\r?\n)+-----END CERTIFICATE-----\r?\n?',text):raise ValueError
        ssl.PEM_cert_to_DER_cert(text)
    except (ValueError,UnicodeError,ssl.SSLError):raise ValueError('disposable CA unavailable') from None
    directory=Path(tempfile.mkdtemp(prefix='lajur-public-ca-',dir='/tmp'))
    try:
        os.chmod(directory,0o700)
        path=directory/'root.crt'
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0),0o400)
        with os.fdopen(fd,'wb') as out:out.write(raw)
        return directory,path
    except BaseException:
        shutil.rmtree(directory);raise
