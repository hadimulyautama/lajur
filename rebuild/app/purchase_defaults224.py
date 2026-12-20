"""Shared company defaults adapter; metadata only, never a financial writer."""
from dataclasses import dataclass
from uuid import UUID
import re

class DefaultAccountError(ValueError):
    status=503
    code='PURCHASE_DEFAULTS_UNAVAILABLE'
    field='akun_dp'
    def __init__(self,message=None):
        super().__init__(message or 'Default akun Pembelian belum siap. Tidak ada transaksi disimpan.')

class SetupRequired(DefaultAccountError):
    code='PURCHASE_DEFAULTS_REQUIRED'
    def __init__(self,message=None):
        super().__init__(message or 'Default akun DP dan Utang belum ditetapkan untuk perusahaan ini. Minta admin melengkapi pemetaan akun; tidak ada transaksi disimpan.')

class InvalidDefault(DefaultAccountError):
    status=409
    code='PURCHASE_DEFAULTS_INVALID'
    def __init__(self,message=None):
        super().__init__(message or 'Pemetaan default tidak sesuai akun aktif perusahaan ini. Minta admin memeriksanya; tidak ada transaksi disimpan.')

class StaleDefault(DefaultAccountError):
    status=409
    code='PURCHASE_DEFAULTS_CHANGED'
    def __init__(self,message=None):
        super().__init__(message or 'Default akun berubah sejak pratinjau. Muat ulang pemetaan dan periksa dampak sebelum Simpan.')

class AccessDenied(DefaultAccountError):
    status=403
    code='PURCHASE_DEFAULTS_FORBIDDEN'
    def __init__(self,message=None):
        super().__init__(message or 'Pemetaan Pembelian tidak tersedia untuk sesi atau perusahaan ini.')

@dataclass(frozen=True)
class Defaults:
    company_id: UUID
    revision: int
    advance_account: str
    payable_account: str

def _code(value):
    return type(value)is str and 1<=len(value)<=80 and value==value.strip() and not any(ord(x)<32 or 127<=ord(x)<=159 for x in value)

def _error(exc):
    state=getattr(exc,'sqlstate',None)
    if state=='55000':raise SetupRequired()from None
    if state=='22023':raise InvalidDefault()from None
    if state=='40001':raise StaleDefault()from None
    if state=='42501':raise AccessDenied()from None
    if state in('42883','42P01','25006'):raise DefaultAccountError()from None
    raise exc

def resolve(conn,company,*,revision=None,write=False):
    """Inside the caller's canonical transaction; SQL owns tenant/account checks."""
    expected=UUID(str(company))
    if type(write)is not bool:raise ValueError('Write mode must be explicit')
    if write and getattr(conn,'autocommit',None)is not False:raise DefaultAccountError('Default akun harus diperiksa dalam transaksi Simpan yang sama.')
    if revision is not None and(type(revision)is not int or revision<1):raise StaleDefault()
    try:
        row=(conn.execute('SELECT lajur.kunci_akun_pembelian_default77(%s)',(revision,))if write
             else conn.execute('SELECT lajur.akun_pembelian_default77()')).fetchone()
    except Exception as exc:_error(exc)
    data=row[0]if row else None
    if data is None:raise SetupRequired()
    if type(data)is not dict or set(data)!={'company_id','revision','advance_account','payable_account'}:raise DefaultAccountError()
    try:actual=UUID(data['company_id'])
    except(ValueError,TypeError,AttributeError):raise DefaultAccountError()from None
    if actual!=expected:raise AccessDenied()
    if type(data['revision'])is not int or not 1<=data['revision']<=2147483647:raise DefaultAccountError()
    if not _code(data['advance_account'])or not _code(data['payable_account'])or data['advance_account']==data['payable_account']:raise DefaultAccountError()
    if revision is not None and(type(revision)is not int or revision!=data['revision']):raise StaleDefault()
    return Defaults(actual,data['revision'],data['advance_account'],data['payable_account'])

def bind(defaults,values,*,advance=None,payable=None):
    """Reject supplied overrides. The caller keeps the original nonce and amounts."""
    if not isinstance(defaults,Defaults)or type(values)is not dict:raise DefaultAccountError()
    result=dict(values)
    for field,code in((advance,defaults.advance_account),(payable,defaults.payable_account)):
        if field is None:continue
        if field not in('akun_dp','advance_account','akun_utang','payable_account'):raise ValueError('Unsupported default field')
        if field in result and result[field]not in('',code):raise StaleDefault()
        result[field]=code
    return result

FIELDS=('csrf','company','permintaan','revisi','akun_dp','akun_utang','referensi')
def parse_setup(form):
    pairs=list(form.multi_items())
    if len(pairs)!=len(FIELDS)or {k for k,v in pairs}!=set(FIELDS)or any(type(v)is not str for k,v in pairs):raise InvalidDefault()
    v=dict(pairs)
    try:
        v['company']=str(UUID(v['company']));v['permintaan']=str(UUID(v['permintaan']))
        if not re.fullmatch(r'0|[1-9][0-9]{0,9}',v['revisi']):raise ValueError()
        revision=int(v['revisi'])
        if revision>2147483646:raise ValueError()
    except(ValueError,TypeError):raise InvalidDefault()from None
    if not _code(v['akun_dp'])or not _code(v['akun_utang'])or v['akun_dp']==v['akun_utang']:raise InvalidDefault()
    reason=v['referensi'].strip()
    if not 1<=len(reason)<=240 or any(ord(x)<32 or 127<=ord(x)<=159 for x in reason):raise InvalidDefault()
    return v,dict(revision=revision,advance_account=v['akun_dp'],payable_account=v['akun_utang'],reason=reason)

def save_profile(conn,company,values,parsed):
    """Only immutable account-profile metadata; real account validation stays in SQL."""
    if UUID(values['company'])!=UUID(str(company)):raise AccessDenied()
    try:
        row=conn.execute('SELECT lajur.simpan_akun_pembelian_default77(%s,%s,%s,%s,%s)',
            (UUID(values['permintaan']),parsed['revision'],parsed['advance_account'],parsed['payable_account'],parsed['reason'])).fetchone()
    except Exception as exc:_error(exc)
    if not row or type(row[0])is not dict:raise DefaultAccountError()
    receipt=row[0]
    if set(receipt)!={'company_id','revision','request_id'}:raise DefaultAccountError()
    try:
        if(UUID(receipt['company_id']),UUID(receipt['request_id']))!=(UUID(str(company)),UUID(values['permintaan'])):raise AccessDenied()
    except(ValueError,TypeError):raise DefaultAccountError()from None
    if type(receipt['revision'])is not int or receipt['revision']!=parsed['revision']+1:raise DefaultAccountError()
    return receipt


def apply_with_existing_writer(conn,company,values,writer,*,revision,advance=None,payable=None):
    """Caller owns the write transaction and resolves known receipts before this call."""
    defaults=resolve(conn,company,revision=revision,write=True)
    canonical=bind(defaults,values,advance=advance,payable=payable)
    return writer(conn,canonical)
