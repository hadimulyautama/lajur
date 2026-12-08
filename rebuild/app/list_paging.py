"""Request-local, read-only list preferences. Never part of a posting payload.

The ASGI context covers streaming/threaded loaders and is reset after each request.
SQL limits/offsets and HTML slicing use the same immutable preference. Lookups,
editable item rows and accounting totals deliberately do not use this helper.
"""
from contextvars import ContextVar
from dataclasses import dataclass
from html import escape
import re
from urllib.parse import parse_qsl,urlencode
from starlette.requests import Request
from starlette.responses import PlainTextResponse

SIZES=(10,20,50,100)
COOKIE='lajur_list_size'
@dataclass(frozen=True)
class Preferences:
    size:int=50
    path:str=''
    query:tuple=()
_current=ContextVar('lajur_list_preferences',default=Preferences())
def size():return _current.get().size
def max_page(path):return 10000 if path.startswith(('/jurnal-umum','/jurnal-manual','/buku-besar')) else 100000
def page(key='page'):
    values=[v for k,v in _current.get().query if k==key]
    if not values:return 1
    if len(values)!=1 or not re.fullmatch(r'[1-9][0-9]{0,5}',values[0]) or int(values[0])>100000:
        raise ValueError('Halaman tidak valid.')
    return int(values[0])
def offset(number):
    if type(number) is not int or not 1<=number<=100000:raise ValueError('Halaman tidak valid.')
    return (number-1)*size()
def sql(statement):
    # Only a deliberately paginated list query may enter this adapter. The
    # replacement is a whitelisted integer, never request text or an identifier.
    pattern=r'\bLIMIT (?:41|51|101) OFFSET %s'
    if len(re.findall(pattern,statement))!=1:raise ValueError('Kontrak batas daftar tidak cocok.')
    return re.sub(pattern,'LIMIT '+str(size()+1)+' OFFSET %s',statement)
def controls(path,number,more,query=None,*,count=None,label='Baris per halaman',page_key='page',loading=False):
    e=lambda v:escape(str(v),quote=True)
    current=_current.get()
    # Preserve independent pagers and applied filters on this exact page.
    pairs=[(k,v) for k,v in current.query if k not in (page_key,'per_page')] if path==current.path else []
    keys=set(query or {})
    pairs=[(k,v) for k,v in pairs if k not in keys]+[(k,str(v)) for k,v in (query or {}).items() if v is not None]
    hidden=''.join('<input type="hidden" name="'+e(k)+'" value="'+e(v)+'">' for k,v in pairs if k!='page' and not k.endswith('_page'))
    opts=''.join('<option value="'+str(n)+'"'+(' selected' if n==size() else '')+'>'+str(n)+'</option>' for n in SIZES)
    links=[]
    for n,text,ok in ((number-1,'Sebelumnya',number>1),(number+1,'Berikutnya',more and number<max_page(path))):
        links.append('<a class="page-link" href="'+e(path+'?'+urlencode([*pairs,('per_page',size()),(page_key,n)]))+'">'+text+'</a>' if ok and not loading else '<span aria-disabled="true">'+text+'</span>')
    status=('Memuat…' if loading else 'Halaman '+str(number))
    if count is not None and not loading:
        shown=min(count,size());status=('Baris '+str(offset(number)+1)+'–'+str(offset(number)+shown)+' · '+status) if shown else 'Tidak ada baris · '+status
    return ('<div class="list-paging" data-list-paging data-list-key="'+e(page_key)+'" data-list-page="'+str(number)+'" data-list-size="'+str(size())+'" data-list-path="'+e(path)+'"><form method="get" action="'+e(path)+'">'+hidden+'<input type="hidden" name="'+e(page_key)+'" value="1"><label>'+e(label)+'<select name="per_page" aria-label="'+e(label)+'">'+opts+'</select></label><button type="submit">Tampilkan</button></form><span role="status">'+status+'</span><nav aria-label="Halaman '+e(label.lower())+'">'+''.join(links)+'</nav></div>')
def path():return _current.get().path
def window(rows,key):
    start=offset(page(key));return rows[start:start+size()+1]
def history_controls(rows,key,label):
    return controls(path(),page(key),len(rows)>size(),count=len(rows),label=label,page_key=key)
def history_sql(statement,key):
    # Caller supplies an OFFSET bind after the source's existing parameters.
    if not re.search(r'LIMIT (?:20|40|50|100|101|201)\s*$',statement):raise ValueError('Kontrak riwayat tidak cocok.')
    return re.sub(r'LIMIT (?:20|40|50|100|101|201)\s*$','LIMIT '+str(size()+1)+' OFFSET %s',statement)
LIST_PATHS=frozenset(('/aset-tetap','/pembelian-aset','/penawaran-aset','/biaya-dibayar-di-muka','/akun','/buku-besar','/kas-bank','/jurnal-umum','/jurnal-manual','/jurnal-umum/berulang','/biaya','/biaya-terutang','/biaya-terutang/laporan','/biaya/dokumen/laporan','/biaya/riwayat-dihapus','/penjualan','/penjualan/penawaran','/penjualan/pengiriman','/penjualan/piutang','/penjualan/barang','/penjualan/riwayat-dihapus','/pembelian/tagihan','/pembelian/utang','/kontak','/kontak/grup','/produk','/produk/satuan','/pajak','/persediaan/gudang','/persediaan/barang','/persediaan/saldo-awal','/persediaan/kartu-stok','/persediaan/transfer','/manufaktur','/manufaktur/konversi'))
STYLE="""<style>.list-paging{overflow-anchor:none;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;margin:18px 0;min-width:0}.list-paging .list-more,.list-paging .list-previous{display:none}.list-paging form,.list-paging nav{display:flex;align-items:center;flex-wrap:wrap;gap:12px;margin:0}.list-paging label{display:flex;align-items:center;gap:10px;margin:0}.list-paging select{width:auto;min-width:76px;min-height:44px;font-size:16px}.list-paging a,.list-paging button,.list-paging nav span{display:inline-flex;align-items:center;min-height:44px}.list-paging [aria-disabled=true]{color:#657268}.list-paging :focus-visible{outline:3px solid #28754e;outline-offset:3px}@media(max-width:760px){.list-paging[data-infinite-ready] nav{display:none}.list-paging[data-infinite-ready] .list-more,.list-paging[data-infinite-ready] .list-previous{display:inline-flex}}@media(max-width:580px){.list-paging{align-items:flex-start}.list-paging form{width:100%}.list-paging label{flex:1}.list-paging nav{justify-content:space-between;width:100%}}</style>"""
from .list_paging_client import SCRIPT

class ListPreferences:
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http' or scope['method']!='GET':return await self.app(scope,receive,send)
        # Neraca Saldo owns its validated, actor/company-scoped size preference.
        if scope['path'] in ('/laporan/neraca-saldo','/laporan/neraca-saldo.csv'):
            return await self.app(scope,receive,send)
        request=Request(scope)
        try:pairs=tuple(parse_qsl(scope.get('query_string',b'').decode('ascii'),keep_blank_values=True,max_num_fields=300))
        except (ValueError,UnicodeError):return await PlainTextResponse('Filter tidak valid.',422)(scope,receive,send)
        for key in {k for k,v in pairs if k=='page' or k.endswith('_page') and k!='per_page'}:
            raw=[v for k,v in pairs if k==key]
            if len(raw)!=1 or not re.fullmatch(r'[1-9][0-9]{0,5}',raw[0]) or int(raw[0])>max_page(scope['path']):
                return await PlainTextResponse('Halaman tidak valid.',422)(scope,receive,send)
        values=[v for k,v in pairs if k=='per_page']
        if len(values)>1 or (values and values[0] not in tuple(map(str,SIZES))):
            return await PlainTextResponse('Pilih 10, 20, 50, atau 100 baris per halaman.',422)(scope,receive,send)
        saved=request.cookies.get(COOKIE,'20' if scope['path'] in ('/aset-tetap','/pembelian-aset','/penawaran-aset') else '50')
        selected=int(values[0] if values else saved if saved in tuple(map(str,SIZES)) else '50')
        token=_current.set(Preferences(selected,scope['path'],pairs))
        async def reply(message):
            if values and message['type']=='http.response.start' and message['status']<400:
                headers=list(message.get('headers',[]));headers.append((b'set-cookie',(COOKIE+'='+str(selected)+'; Path=/; Max-Age=31536000; SameSite=Lax; Secure; HttpOnly').encode('ascii')));message={**message,'headers':headers}
            await send(message)
        try:await self.app(scope,receive,reply)
        finally:_current.reset(token)
