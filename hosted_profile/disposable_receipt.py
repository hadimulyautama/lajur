"""Check one immutable release-pinned disposable target observation."""
import base64,hashlib,hmac,json,re,time
from uuid import UUID
import staff_disposable_anchor as anchor

_KEYS=frozenset(('version','purpose','target_id','project','environment','service','deployment','volume_id','volume_name','mount','image_sha256','public_domains','tcp_proxies','system_identifier','issued_at','expires_at'))

def _object(pairs):
    value={}
    for key,item in pairs:
        if key in value:raise ValueError('disposable target unavailable')
        value[key]=item
    return value

def verify(encoded,registry,now=None):
    pin=anchor.RECEIPT_SHA256
    pins=(anchor.TARGET_ID,anchor.PROJECT,anchor.ENVIRONMENT,anchor.SERVICE,anchor.DEPLOYMENT,anchor.VOLUME_ID,anchor.VOLUME_NAME,anchor.IMAGE_SHA256,anchor.SYSTEM_IDENTIFIER)
    if any(type(v) is not str or not v for v in pins) or type(pin) is not str or not re.fullmatch(r'[0-9a-f]{64}',pin):raise ValueError('disposable target unavailable')
    if not re.fullmatch(r'[0-9a-f]{64}',anchor.IMAGE_SHA256) or not re.fullmatch(r'[1-9][0-9]{0,19}',anchor.SYSTEM_IDENTIFIER):raise ValueError('disposable target unavailable')
    try:
        if str(UUID(anchor.TARGET_ID))!=anchor.TARGET_ID or type(encoded) is not str or not encoded or len(encoded)>12000:raise ValueError
        raw=base64.b64decode(encoded.encode('ascii'),validate=True)
        if not raw or len(raw)>8192 or not hmac.compare_digest(hashlib.sha256(raw).hexdigest(),pin):raise ValueError
        doc=json.loads(raw.decode('utf-8'),object_pairs_hook=_object,parse_constant=lambda _:(_ for _ in ()).throw(ValueError()))
        clock=int(time.time()) if now is None else now
        if (type(doc) is not dict or set(doc)!=_KEYS or type(doc['version']) is not int or doc['version']!=1 or doc['purpose']!='lajur-disposable-live-v1'
            or (doc['target_id'],doc['project'],doc['environment'],doc['service'],doc['deployment'],doc['volume_id'],doc['volume_name'],doc['image_sha256'],doc['system_identifier'])!=pins
            or doc['target_id']!=registry.target_id or doc['mount']!='/var/lib/postgresql'
            or type(doc['public_domains']) is not int or doc['public_domains']!=0 or type(doc['tcp_proxies']) is not int or doc['tcp_proxies']!=0
            or type(clock) is not int or type(doc['issued_at']) is not int or type(doc['expires_at']) is not int
            or not doc['issued_at']<=clock<doc['expires_at'] or not 0<doc['expires_at']-doc['issued_at']<=30*86400):raise ValueError
    except (ValueError,UnicodeError,TypeError,KeyError):raise ValueError('disposable target unavailable') from None
    return True
