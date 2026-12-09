"""Private hop producer; reuses staff auth elsewhere, never creates a session."""
from dataclasses import dataclass
import base64,hashlib,hmac,json,re,secrets,time
from uuid import UUID

AUDIENCE='lajur/penerimaan-po/v1'
DOMAIN=b'lajur-internal/v1.'
TTL_MS=15_000
BODY_LIMIT=262_144
HEADER_LIMIT=2048

def encode(value):
    return base64.urlsafe_b64encode(value).rstrip(b'=').decode('ascii')

def ident(value):
    if type(value)is not str:raise ValueError('Invalid internal identity')
    try:parsed=UUID(value)
    except(ValueError,AttributeError):raise ValueError('Invalid internal identity')from None
    if str(parsed)!=value or parsed.int==0:raise ValueError('Invalid internal identity')
    return value

@dataclass(frozen=True)
class ServerIdentity:
    actor:str
    company:str
    principal:str
    principal_oid:int
    session_expires_ms:int
    def validate(self):
        ident(self.actor);ident(self.company)
        if(not re.fullmatch(r'lajur_[a-z0-9_]{1,55}',self.principal)
           or self.principal.startswith('lajur_sistem_')
           or self.principal in('lajur_pilot_identity','lajur_automation_executor','lajur_pilot_owner')
           or type(self.principal_oid)is not int or not 1<=self.principal_oid<=4294967295
           or type(self.session_expires_ms)is not int):
            raise ValueError('Invalid internal identity')

class Producer:
    __slots__=('_key','_boot')
    def __init__(self,key,boot_id):
        if type(key)is not bytes or len(key)!=32 or not re.fullmatch('[0-9a-f]{32}',boot_id):
            raise ValueError('Internal channel configuration unavailable')
        self._key=key;self._boot=boot_id
    def __repr__(self):return '<LajurInternalProducer redacted>'
    def sign(self,identity,method,target,body,content_type,request_id,*,now_ms=None,nonce=None):
        identity.validate();ident(request_id)
        now=int(time.time()*1000)if now_ms is None else now_ms
        if(type(now)is not int or type(target)is not str or not target.startswith('/')
           or target.startswith('//')or target.endswith('?')or '#'in target
           or not target.isascii()or any(ord(c)<33 or ord(c)==127 for c in target)
           or method not in('GET','POST')or type(body)is not bytes or len(body)>BODY_LIMIT
           or (method=='GET'and(body or content_type))
           or (method=='POST'and content_type!='application/json')):
            raise ValueError('Invalid internal request')
        expiry=min(now+TTL_MS,identity.session_expires_ms)
        if expiry<=now:raise ValueError('Staff session expired')
        nonce=encode(secrets.token_bytes(16))if nonce is None else nonce
        try:decoded=base64.b64decode(nonce+'==',altchars=b'-_',validate=True)
        except(ValueError,TypeError):raise ValueError('Invalid internal nonce')from None
        if len(decoded)!=16 or encode(decoded)!=nonce:raise ValueError('Invalid internal nonce')
        claims=dict(v=1,aud=AUDIENCE,boot_id=self._boot,nonce=nonce,iat_ms=now,exp_ms=expiry,
            actor=identity.actor,company=identity.company,principal=identity.principal,
            principal_oid=identity.principal_oid,method=method,
            target_sha256=hashlib.sha256(target.encode('ascii')).hexdigest(),
            body_sha256=hashlib.sha256(body).hexdigest(),content_type=content_type,request_id=request_id)
        payload=encode(json.dumps(claims,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf8'))
        mac=encode(hmac.new(self._key,DOMAIN+payload.encode('ascii'),hashlib.sha256).digest())
        authorization='LajurInternal v1.'+payload+'.'+mac
        if len(authorization)>HEADER_LIMIT:raise ValueError('Internal request header too large')
        return authorization
