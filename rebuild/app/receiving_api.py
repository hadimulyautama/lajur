"""Compatibility ingress: existing staff session/CSRF, then one private Rust hop.

No receiving business writer, SQL stock mutation, role switching or POST retry
lives here. This router stays unmounted until the combined release is ready.
"""
from dataclasses import dataclass
from functools import lru_cache
import base64,hashlib,hmac,http.client,json,os,re,threading
from uuid import uuid4
import psycopg
from fastapi import APIRouter,Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from . import web,db
from .internal_channel import Producer,ServerIdentity,ident,BODY_LIMIT

PREFIX='/api/v1/purchasing/receiving'
HEADERS={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'same-origin'}
RESPONSE_LIMIT=1_048_576
router=APIRouter()
_budget=threading.BoundedSemaphore(4)

@dataclass(frozen=True)
class EndpointProfile:
    prefix:str
    enabled_env:str
    posting_env:str
    label:str

RECEIVING=EndpointProfile(PREFIX,'LAJUR_RECEIVING_ENABLED','LAJUR_POSTING_ENABLED','Penerimaan Barang')
PURCHASING=EndpointProfile('/api/v1/purchasing/settlements','LAJUR_PURCHASING69_ENABLED','LAJUR_PURCHASING69_POSTING','Penyelesaian Pembelian')
ADVANCES=EndpointProfile('/api/v1/purchasing/advances','LAJUR_PURCHASING70_ENABLED','LAJUR_PURCHASING70_POSTING','DP Pembelian')
SUPPLIER_MONEY=EndpointProfile('/api/v1/purchasing/supplier-money','LAJUR_SUPPLIER_MONEY71_ENABLED','LAJUR_SUPPLIER_MONEY71_POSTING','Pembayaran & pengembalian DP pemasok')
LOT_CONVERSION=EndpointProfile('/api/v1/inventory/lot-conversions','LAJUR_PHYSICAL_LOTS72_ENABLED','LAJUR_PHYSICAL_LOTS72_POSTING','Konversi Produk per Lot')
SALES_RETURN=EndpointProfile('/api/v1/sales/returns','LAJUR_SALES_RETURN74_ENABLED','LAJUR_SALES_RETURN74_POSTING','Retur Penjualan')

CLOSING_PREVIEW=EndpointProfile('/api/v1/accounting/closing-preview','LAJUR_CLOSING_PREVIEW_ENABLED','LAJUR_POSTING_ENABLED','Pratinjau Tutup Buku')
PERIOD_CONTROL=EndpointProfile('/api/v1/accounting/period-control','LAJUR_PERIOD_CONTROL_ENABLED','LAJUR_PERIOD_CONTROL_POSTING','Tutup Buku')
ASSET_ADJUSTMENT=EndpointProfile('/api/v1/assets/adjustments','LAJUR_ASSET_ADJUSTMENT76_ENABLED','LAJUR_ASSET_ADJUSTMENT76_POSTING','Penyesuaian Aset')
CANONICAL_REPORTS=EndpointProfile('/api/v1/accounting/reports','LAJUR_REPORTS76_ENABLED','LAJUR_POSTING_ENABLED','Laporan Keuangan')
PURCHASE_DOCUMENTS=EndpointProfile('/api/v1/purchasing/documents','LAJUR_ASET_TETAP_ENABLED','LAJUR_POSTING_ENABLED','Penawaran dan Pemesanan')
EXPENSES=EndpointProfile('/api/v1/expenses','LAJUR_DOKUMEN_BIAYA_ENABLED','LAJUR_POSTING_ENABLED','Biaya')
ASSET_REGISTER=EndpointProfile('/api/v1/assets/register','LAJUR_ASET_TETAP_ENABLED','LAJUR_ASET_TETAP_WRITE_ENABLED','Aset Tetap')
CASH_BANK=EndpointProfile('/api/v1/cash-bank','LAJUR_POSTING_ENABLED','LAJUR_POSTING_ENABLED','Kas & Bank')
SALES_DOCUMENTS=EndpointProfile('/api/v1/sales/documents','LAJUR_KONTAK_ENABLED','LAJUR_POSTING_ENABLED','Penjualan')

def writable(profile):
    if profile in(CLOSING_PREVIEW,CANONICAL_REPORTS,PURCHASE_DOCUMENTS,EXPENSES,SALES_DOCUMENTS,CASH_BANK,ASSET_REGISTER):return False
    return os.environ.get('LAJUR_POSTING_ENABLED')=='1'and os.environ.get(profile.posting_env)=='1'

def error(code,message,status,*,field='',request_id=None):
    return JSONResponse(dict(code=code,message=message,fields=[dict(field=field,message=message)]if field else[],request_id=request_id),status,headers=HEADERS)

@dataclass(frozen=True)
class Resolved:
    identity:ServerIdentity
    company_name:str
    today:str

def resolve(request,active):
    actor,company,csrf_hash=active
    if company is None:raise web.HTTPException(403,'Pilih perusahaan terlebih dahulu.')
    with db.identitas()as c:
        row=c.execute("""SELECT p.role_name,r.oid::bigint,c.nama,
          (extract(epoch FROM s.berakhir_pada)*1000)::bigint,(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date::text
          FROM lajur.sesi s JOIN lajur.pengguna u ON u.id=s.pengguna_id
          JOIN lajur.keanggotaan m ON(m.pengguna_id,m.perusahaan_id)=(s.pengguna_id,s.perusahaan_id)
          JOIN lajur.prinsipal p ON(p.pengguna_id,p.perusahaan_id)=(m.pengguna_id,m.perusahaan_id)
          JOIN lajur.perusahaan c ON c.id=m.perusahaan_id
          JOIN pg_catalog.pg_roles r ON r.rolname=p.role_name
          WHERE s.id_hash=%s AND s.pengguna_id=%s AND s.perusahaan_id=%s AND s.csrf_hash=%s
          AND s.berakhir_pada>now() AND u.aktif AND m.aktif AND m.peran='admin' AND c.aktif
          AND coalesce(to_jsonb(u)->>'jenis_subjek','manusia')='manusia'
          AND r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls""",
          (web._hash(request.cookies.get('lajur_session','')),actor,company,csrf_hash)).fetchone()
    if row is None:raise web.HTTPException(409,'Sesi, perusahaan atau akses berubah. Buka kembali halaman.')
    identity=ServerIdentity(str(actor),str(company),row[0],int(row[1]),int(row[3]));identity.validate()
    return Resolved(identity,row[2],row[4])

@lru_cache(maxsize=1)
def producer():
    encoded=os.environ.get('LAJUR_INTERNAL_KEY','')
    try:
        key=base64.b64decode(encoded+'='*((-len(encoded))%4),altchars=b'-_',validate=True)
        return Producer(key,os.environ.get('LAJUR_INTERNAL_BOOT',''))
    except(ValueError,TypeError):raise ValueError('Internal channel unavailable')from None

def transport(method,target,body,authorization):
    raw_port=os.environ.get('LAJUR_RECEIVING_INTERNAL_PORT','')
    if not re.fullmatch('[0-9]{1,5}',raw_port)or not 1<=int(raw_port)<=65535:
        raise OSError('Internal listener unavailable')
    connection=http.client.HTTPConnection('127.0.0.1',int(raw_port),timeout=1)
    try:
        connection.connect();connection.sock.settimeout(12)
        # A new allowlist is constructed. No Cookie, Authorization, actor,
        # principal, proxy or hop-by-hop header from the caller is forwarded.
        headers={'Accept':'application/json','Authorization':authorization}
        if method=='POST':headers['Content-Type']='application/json'
        connection.request(method,target,body=body,headers=headers)
        response=connection.getresponse();data=response.read(RESPONSE_LIMIT+1)
        if len(data)>RESPONSE_LIMIT:raise OSError('Internal response unavailable')
        decoded=json.loads(data)
        if type(decoded)is not dict:raise ValueError('Internal response unavailable')
        if response.status>=400 and set(decoded)!={'code','message','fields','request_id'}:
            raise ValueError('Internal response unavailable')
        if response.status not in(200,201,401,403,404,409,413,422,429,503):
            raise OSError('Internal response unavailable')
        return JSONResponse(decoded,response.status,headers=HEADERS)
    finally:connection.close()

def _response_context(request,active,resolved):
    # Read data may arrive after another tab switches company or rights change.
    # Recheck before publication. A command response is a commit receipt, not a
    # read result: changing context must never turn a known commit into failure.
    current=web._session(request)
    if current!=active:raise web.HTTPException(409,'Sesi atau perusahaan berubah.')
    fresh=resolve(request,current)
    if fresh.identity!=resolved.identity:raise web.HTTPException(409,'Akses berubah.')
    if web._session(request)!=active:raise web.HTTPException(409,'Sesi atau perusahaan berubah.')

def _dispatch(request,suffix,body,profile=RECEIVING):
    method=request.method;request_id=None;writing=method=='POST'and(suffix=='/commands'or profile in(ADVANCES,SUPPLIER_MONEY)and suffix=='/cancel-request'or profile is LOT_CONVERSION and suffix in('/apply','/cancel'));dispatched=False
    if not _budget.acquire(blocking=False):return error('unavailable','Penerimaan sedang sibuk. Coba lagi.',503)
    try:
        active=web._session(request)
        if profile not in(RECEIVING,PURCHASING,ADVANCES,SUPPLIER_MONEY,LOT_CONVERSION,SALES_RETURN,CLOSING_PREVIEW,PERIOD_CONTROL,ASSET_ADJUSTMENT,CANONICAL_REPORTS,PURCHASE_DOCUMENTS,EXPENSES,SALES_DOCUMENTS,CASH_BANK,ASSET_REGISTER):return error('forbidden','Kanal transaksi tidak tersedia.',403)
        if os.environ.get(profile.enabled_env)!='1':
            return error('unavailable',profile.label+' belum diaktifkan.',503)
        if writing and not writable(profile):return error('forbidden','Pencatatan transaksi sedang dinonaktifkan.',403)
        if active[1]is None:return error('forbidden','Pilih perusahaan terlebih dahulu.',403)
        expected=request.headers.getlist('x-lajur-company')
        if len(expected)!=1 or expected[0]!=str(active[1]):
            return error('conflict','Perusahaan telah berubah. Buka kembali halaman.',409,field='company_id')
        if method=='POST':
            try:payload=json.loads(body)
            except(ValueError,UnicodeError,RecursionError):return error('validation','Format penerimaan tidak sesuai.',422,field='body')
            if type(payload)is not dict:return error('validation','Isian penerimaan harus berupa objek.',422,field='body')
            if payload.get('company_id')!=str(active[1]):
                return error('conflict','Perusahaan pada formulir tidak sesuai sesi.',409,field='company_id')
            # This read-only preview DTO intentionally has no command nonce. Bind a
            # fresh channel correlation ID without injecting it into the body.
            # Every command and every existing module keeps its original rule.
            preview_only=profile is ASSET_ADJUSTMENT and suffix=='/preview'
            try:request_id=str(uuid4())if preview_only else ident(payload.get('request_id'))
            except(ValueError,TypeError):return error('validation','Identitas permintaan tidak sah.',422,field='request_id')
            csrf=request.headers.getlist('x-csrf-token')
            if len(csrf)!=1:return error('forbidden','Permintaan tidak sah.',403,request_id=request_id)
            web._csrf(request,active,csrf[0])
        resolved=resolve(request,active)
        query=request.scope.get('query_string',b'')
        if len(query)>4096:return error('validation','Filter terlalu panjang.',422,field='filter')
        try:query=query.decode('ascii')
        except UnicodeError:return error('validation','Format filter tidak sesuai.',422,field='filter')
        target=profile.prefix+suffix+('?' + query if query else'')
        authorization=producer().sign(resolved.identity,method,target,body,'application/json'if method=='POST'else'',request_id or str(uuid4()))
        dispatched=True
        response=transport(method,target,body,authorization)
        if not writing:_response_context(request,active,resolved)
        return response
    except web.HTTPException as exc:
        status=exc.status_code
        code={401:'unauthenticated',403:'forbidden',409:'conflict'}.get(status,'unavailable')
        return error(code,'Masuk kembali untuk melanjutkan.'if status==401 else
            'Akses belum dapat diperiksa. Isian belum dikonfirmasi tersimpan.'if code=='unavailable'else
            'Periksa sesi, perusahaan dan akses sebelum melanjutkan.',status,request_id=request_id,field='context'if status==409 else'')
    except psycopg.Error:
        return error('unavailable','Akses belum dapat diperiksa. Isian belum dikonfirmasi tersimpan.',503,request_id=request_id)
    except(OSError,ValueError,TypeError,RecursionError,http.client.HTTPException):
        return error('write_unknown'if writing and dispatched else'unavailable',
            'Hasil Simpan belum dapat dipastikan. Periksa status permintaan yang sama.'if writing and dispatched else'Data atau pratinjau belum dapat dimuat. Isian tetap; coba lagi.',
            503,request_id=request_id)
    finally:_budget.release()

async def proxy(request,suffix,profile=RECEIVING):
    body=b''
    if request.method=='POST':
        if request.headers.get('content-type','').lower()!='application/json':
            return error('validation','Gunakan format JSON aplikasi.',415,field='body')
        async for part in request.stream():
            if len(body)+len(part)>BODY_LIMIT:return error('validation','Formulir melebihi batas penerimaan.',413,field='body')
            body+=part
    if profile is RECEIVING:return await run_in_threadpool(_dispatch,request,suffix,body)
    return await run_in_threadpool(_dispatch,request,suffix,body,profile)

def _bootstrap(request,profile=RECEIVING):
    try:
        active=web._session(request)
        if profile not in(RECEIVING,PURCHASING,ADVANCES,SUPPLIER_MONEY,LOT_CONVERSION,SALES_RETURN,CLOSING_PREVIEW,PERIOD_CONTROL,ASSET_ADJUSTMENT,CANONICAL_REPORTS,PURCHASE_DOCUMENTS,EXPENSES,SALES_DOCUMENTS,CASH_BANK,ASSET_REGISTER):return error('forbidden','Kanal transaksi tidak tersedia.',403)
        if os.environ.get(profile.enabled_env)!='1':return error('unavailable',profile.label+' belum diaktifkan.',503)
        if profile is LOT_CONVERSION and request.headers.getlist('x-lajur-company')!=[str(active[1])]:return error('conflict','Perusahaan telah berubah. Buka kembali halaman.',409,field='company_id')
        resolved=resolve(request,active)
        csrf=request.cookies.get('lajur_csrf','')
        if not re.fullmatch('[A-Za-z0-9_-]{40,100}',csrf)or not hmac.compare_digest(hashlib.sha256(csrf.encode()).hexdigest(),active[2]):
            return error('forbidden','Sesi formulir perlu dibuka kembali.',403)
        _response_context(request,active,resolved)
        return JSONResponse(dict(api_version='1',actor_id=resolved.identity.actor,company_id=resolved.identity.company,
            company_name=resolved.company_name,csrf_token=csrf,today=resolved.today,capabilities=dict(read=True,write=writable(profile))),headers=HEADERS)
    except web.HTTPException as exc:return error('unauthenticated'if exc.status_code==401 else'conflict'if exc.status_code==409 else'forbidden','Periksa sesi dan perusahaan sebelum melanjutkan.',exc.status_code,field='context'if exc.status_code==409 else'')
    except(psycopg.Error,ValueError,TypeError):return error('unavailable','Akses belum dapat diperiksa.',503)

@router.get(PREFIX+'/bootstrap')
async def bootstrap(request:Request):return await run_in_threadpool(_bootstrap,request)
@router.get(PREFIX+'/orders')
async def orders(request:Request):return await proxy(request,'/orders')
@router.get(PREFIX+'/orders/{ident_value}')
async def order(request:Request,ident_value:str):
    try:value=ident(ident_value)
    except ValueError:return error('validation','Identitas Pesanan tidak sah.',422,field='id')
    return await proxy(request,'/orders/'+value)
@router.get(PREFIX+'/choices')
async def choices(request:Request):return await proxy(request,'/choices')
@router.get(PREFIX+'/receipts')
async def receipts(request:Request):return await proxy(request,'/receipts')
@router.get(PREFIX+'/receipts/{ident_value}')
async def receipt(request:Request,ident_value:str):
    try:value=ident(ident_value)
    except ValueError:return error('validation','Identitas penerimaan tidak sah.',422,field='id')
    return await proxy(request,'/receipts/'+value)
@router.get(PREFIX+'/receipts/{ident_value}/history')
async def history(request:Request,ident_value:str):
    try:value=ident(ident_value)
    except ValueError:return error('validation','Identitas penerimaan tidak sah.',422,field='id')
    return await proxy(request,'/receipts/'+value+'/history')
@router.get(PREFIX+'/requests/{ident_value}')
async def request_status(request:Request,ident_value:str):
    try:value=ident(ident_value)
    except ValueError:return error('validation','Identitas permintaan tidak sah.',422,field='id')
    return await proxy(request,'/requests/'+value)
@router.post(PREFIX+'/preview')
async def preview(request:Request):return await proxy(request,'/preview')
@router.post(PREFIX+'/commands')
async def commands(request:Request):return await proxy(request,'/commands')
