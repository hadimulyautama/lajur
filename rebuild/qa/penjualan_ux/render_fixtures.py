"""Actual Lajur presentation + explicit in-memory READ fixtures. No database/server boot."""
import asyncio,contextlib,datetime,hashlib,json,os,pathlib,sys
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID
SID=UUID('61111111-1111-4111-8111-111111111111');PART=UUID('62222222-2222-4222-8222-222222222222');HIST=UUID('63333333-3333-4333-8333-333333333333')
GID=UUID('64444444-4444-4444-8444-444444444444');CID=UUID('65555555-5555-4555-8555-555555555555');PID=UUID('66666666-6666-4666-8666-666666666666');WID=UUID('67777777-7777-4777-8777-777777777777')
ACTOR=UUID('68888888-8888-4888-8888-888888888888');COMPANY=UUID('69999999-9999-4999-8999-999999999999');KEY=UUID('60000000-0000-4000-8000-000000000001')
DAY=datetime.date(2026,12,5);DUE=datetime.date(2026,12,20)
ACTIVE=(ACTOR,COMPANY,'synthetic-session')
class Cursor:
 def __init__(self,rows):self.rows=rows
 def fetchone(self):return self.rows[0]if self.rows else None
 def fetchall(self):return self.rows
class Reads:
 def __init__(self,services=(),goods=()):self.services=services;self.goods=goods
 def execute(self,query,params=None):
  q=str(query)
  if not q.lstrip().upper().startswith(('SELECT','WITH')):raise AssertionError('Fixture permits reads only')
  if q.startswith('SELECT c.nama,u.email'):return Cursor([('Perusahaan Contoh','operator@contoh.invalid',1)])
  if q.startswith('SELECT count(*) FROM lajur.keanggotaan'):return Cursor([(1,)])
  if 'FROM lajur.faktur_barang_stok ORDER BY'in q:return Cursor(self.goods)
  if 'FROM lajur.penghapusan_faktur_jasa h'in q:return Cursor([(HIST,'FJ-2026-0003',datetime.datetime(2026,12,5,5,tzinfo=datetime.timezone.utc),'Salah pencatatan contoh')])
  if 'FROM lajur.faktur_jasa f JOIN lajur.kontak'in q:return Cursor(self.services)
  if 'FROM lajur.rekening'in q:return Cursor([('1100','Bank Operasional','aset')])
  raise AssertionError('Undeclared in-memory read: '+q[:100])
 def __enter__(self):return self
 def __exit__(self,*a):return False
def blocked(*a,**k):raise AssertionError('Actual DB/network connection forbidden in presentation fixtures')
def request(path,*,method='GET',safe_get=''):
 from starlette.requests import Request
 from app import header_navigasi
 clean=path.split('?')[0]
 assert method in('GET','POST')
 if method=='GET':assert not safe_get
 else:
  assert clean=='/penjualan/'+str(SID)+'/terima'and safe_get=='/penjualan/'+str(SID),'Only declared receipt409 POST context is permitted'
  assert header_navigasi.route(clean)[0]==header_navigasi.route(safe_get)[0]
 # Normal ASGI HeaderRequestContext sets this tuple. Fixture builder is serial:
 # each case sets its declared presentation context BEFORE calling actual routes.
 # This does not execute/prove middleware routing, authentication or safe-ref validation.
 header_navigasi._request.set((clean,method,safe_get))
 headers=[(b'host',b'127.0.0.1'),(b'cookie',b'lajur_csrf=synthetic-csrf')]
 if safe_get:headers.append((b'referer',('http://127.0.0.1'+safe_get).encode()))
 return Request(dict(type='http',method=method,path=clean,query_string=(path.partition('?')[2]).encode(),headers=headers,scheme='http',server=('127.0.0.1',80),client=('127.0.0.1',1),root_path=''))
async def body(response):
 if hasattr(response,'body'):return response.body.decode()
 parts=[]
 async for part in response.body_iterator:parts.append(part.decode()if isinstance(part,bytes)else part)
 return ''.join(parts)
def generate(repo,out):
 repo=pathlib.Path(repo).resolve();out=pathlib.Path(out).resolve()
 assert (repo/'rebuild/app/web.py').is_file(),'--repo must be a Lajur checkout'
 sys.path.insert(0,str(repo/'rebuild'))
 from app import web,db,faktur_jasa_web as service,faktur_jasa,penjualan_barang_web as goodsweb,penjualan_barang_tampilan as goodsview,penjualan_barang_read as goodsread,penjualan_barang_gate as goodsgate
 from app import report_catalog_web,pembelian_navigasi67 as purchase_nav
 from app import faktur_koreksi,faktur_koreksi_gate,faktur_hapus_gate,faktur_hapus_web as deleted,penerimaan_koreksi_web as receipts
 import psycopg
 flags={name for f in(repo/'rebuild/app').glob('*.py')for name in __import__('re').findall(r'LAJUR_[A-Z_]+_ENABLED',f.read_text())}
 item=dict(nama='Jasa pengeringan gabah',qty='10',satuan='kg',nilai=100000000)
 def row(ident,total=100000000,balance=100000000):
  return (ident,'FJ-2026-'+str(ident)[:4],CID,'Pelanggan Contoh',DAY,DUE,'Pengeringan musim panen',{},[item],1,KEY,total,balance)
 sr=[(SID,'FJ-2026-0001','Pelanggan Contoh',DAY,DUE,True,100000000),(PART,'FJ-2026-0002','Pelanggan Contoh',DAY,DUE,False,100000000)]
 gr=[(GID,'FJB-2026-0001',DAY,DUE,'Pelanggan Contoh','Gudang Utama',10000000)]
 conn=Reads(sr,gr);outputs={};fixtures=out/'fixtures';fixtures.mkdir(parents=True,exist_ok=False)
 async def put(name,response,path,status=200):
  html=await body(response)
  if name!='service-list-failed':assert 'Data belum dapat ditampilkan.'not in html,'Actual loader failed in '+name
  target=fixtures/(name+'.html');target.write_text(html)
  from app import header_navigasi
  context=header_navigasi._request.get()
  assert context[0],'Missing declared source request context'
  nav=__import__('re').search(r'data-navigation-path="([^"]*)"',html)
  assert nav and nav.group(1),'Missing actual rendered navigation path'
  outputs[name]=dict(path=path,file=str(target),sha256=hashlib.sha256(html.encode()).hexdigest(),status=status,declared_render_context=context,rendered_navigation_path=nav.group(1))
 with contextlib.ExitStack()as stack:
  for flag in flags:stack.enter_context(patch.dict(os.environ,{flag:'1'}))
  for target,value in [(db.__name__+'.identitas',lambda:conn),(web.__name__+'._principal',lambda *a,**k:conn),(web.__name__+'._session',lambda *a:ACTIVE),(service.__name__+'.session',lambda *a:ACTIVE),(goodsweb.__name__+'.session_for',lambda *a:ACTIVE),(goodsweb.__name__+'.available',lambda *a:True),(goodsgate.__name__+'.installed',lambda *a:True),(goodsgate.__name__+'.ready',lambda *a:True),(faktur_koreksi_gate.__name__+'.relation',lambda *a:'lajur.faktur_jasa'),(faktur_hapus_gate.__name__+'.installed',lambda *a:False),(faktur_koreksi.__name__+'.history',lambda *a:[]),(receipts.__name__+'.history',lambda *a:'<p>Belum ada penerimaan aktif.</p>'),('psycopg.connect',blocked)]:
   stack.enter_context(patch(target,value))
  async def build():
   request('/laporan')
   items=[dict(id=i,title=t,category=c,description=d,href=h)for i,t,c,d,h,f in report_catalog_web.DESCRIPTORS if i=='piutang']
   await put('report-catalog',web._page('Laporan',report_catalog_web.content(ACTIVE,items,'','Semua'),ACTIVE),'/laporan')

   # Presentation-only purchasing delta; actual registry, no data reader/writer.
   with patch.dict(os.environ,{'LAJUR_ASET_TETAP_ENABLED':'1','LAJUR_POSTING_ENABLED':'1','LAJUR_RECEIVING_ENABLED':'1','LAJUR_PURCHASING69_ENABLED':'1','LAJUR_SUPPLIER_MONEY71_ENABLED':'1'}):
    request('/pembelian/penyelesaian/tagihan')
    await put('purchase-operational',web._page('Pembelian',purchase_nav.nav('tagihan')+'<section class="panel"><h2>Tagihan sintetis</h2></section>',ACTIVE),'/pembelian/penyelesaian/tagihan')
    outputs['purchase-operational']['expected_purchase_stages']=list(purchase_nav.destinations())
    request('/pembelian/utang')
    await put('supplier-debt-report',web._page('Utang Pemasok',purchase_nav.nav('utang')+'<section class="panel"><p>Ringkasan sintetis; bukan bukti perhitungan laporan.</p></section>',ACTIVE),'/pembelian/utang')
    request('/laporan?q=utang&kategori=Pembelian')
    supplier_items=[dict(id=i,title=t,category=c,description=d,href=h)for i,t,c,d,h,f in report_catalog_web.DESCRIPTORS if i=='utang']
    assert len(supplier_items)==1 and supplier_items[0]['href']=='/pembelian/utang'
    await put('report-purchase-filtered',web._page('Laporan',report_catalog_web.content(ACTIVE,supplier_items,'utang','Pembelian'),ACTIVE),'/laporan?q=utang&kategori=Pembelian')

   await put('service-list',service.daftar(request('/penjualan')),'/penjualan')
   await put('goods-list',goodsweb.listing(request('/penjualan/barang')),'/penjualan/barang')
   with patch.object(faktur_hapus_gate,'installed',return_value=True),patch.object(faktur_hapus_gate,'ready',return_value=True):
    await put('service-deleted-list',deleted.deleted_list(request('/penjualan/riwayat-dihapus')),'/penjualan/riwayat-dihapus')
   ar=[('jasa',SID,'FJ-2026-0001',CID,'Pelanggan Contoh',DAY,DUE,'1200',100000000,40000000,60000000,0),('barang',GID,'FJB-2026-0001',CID,'Pelanggan Contoh',DAY,DUE,'1200',10000000,0,10000000,0)]
   with patch.object(goodsread,'laporan',return_value=(ar,(70000000,0,0,0,0),[('1200',70000000,70000000,0)])):
    await put('receivables',service.piutang(request('/penjualan/piutang'),sampai=DAY.isoformat()),'/penjualan/piutang')
   for name,ident,balance,historical in [('service-unpaid',SID,100000000,False),('service-partial',PART,60000000,False),('service-historical',HIST,60000000,True)]:
    meta=dict(number='FJ-2026-0001',root=SID,latest=SID,successor=SID if historical else None,version=1,removed=None,reason='Sudah mempunyai penerimaan.'if balance<100000000 else '')
    with patch.object(faktur_koreksi,'info',return_value=meta),patch.object(faktur_jasa,'execute',return_value=Cursor([row(ident,balance=balance)])):
     await put(name,service.detail(request('/penjualan/'+str(ident)),ident),'/penjualan/'+str(ident))
   meta=dict(number='FJ-2026-0001',root=SID,latest=SID,successor=None,version=1,removed=None,reason='')
   with patch.object(faktur_koreksi,'info',return_value=meta):
    values=dict(tanggal=DAY.isoformat(),rekening='1100',jumlah='9999999.00')
    html=service.posted_html(conn,request('/penjualan/'+str(SID)+'/terima',method='POST',safe_get='/penjualan/'+str(SID)),ACTIVE,row(SID),KEY,values,'Jumlah penerimaan melebihi sisa piutang.')
    await put('service-receipt-error',web._page('Faktur Jasa',html,ACTIVE),'/__qa__/receipt-error',409)
   opts=([(str(CID),'Pelanggan Contoh')],[(str(PID)+'|1','JS-001 · Jasa pengeringan · kg')],[])
   with patch.object(service,'choices',return_value=opts),patch.object(faktur_jasa,'execute',return_value=Cursor([])):
    await put('service-form',service.detail(request('/penjualan/'+str(KEY)+'?baru=1'),KEY,baru='1'),'/penjualan/baru')
   snap=dict(total=10000000,total_hpp=5500000,metode='FIFO',akun_piutang='1200',nama_piutang='Piutang Usaha',pelanggan=dict(nama='Pelanggan Contoh'),gudang=dict(kode='GD-01',nama='Gudang Utama'),item=[dict(produk=str(PID),sku='BR-001',nama='Beras Premium Pulenesia',jumlah='5',satuan='kg',dasar='kg',harga='20000',nilai=10000000,saldo=dict(jumlah='10',nilai=11000000),sesudah_jumlah='5',sesudah_nilai=5500000,sumber=[])],jurnal=[dict(akun='1200',nama='Piutang Usaha',debit=10000000,kredit=0),dict(akun='4100',nama='Pendapatan Barang',debit=0,kredit=10000000),dict(akun='5100',nama='HPP',debit=5500000,kredit=0),dict(akun='1300',nama='Persediaan',debit=0,kredit=5500000)])
   record=dict(id=GID,nomor='FJB-2026-0001',tanggal=DAY,jatuh_tempo=DUE,gudang=WID,total=10000000,referensi='Pesanan toko contoh',jurnal=KEY,waktu=datetime.datetime(2026,12,5,5,tzinfo=datetime.timezone.utc),snapshot=snap)
   with patch.object(goodsweb.domain,'source',return_value=record):
    await put('goods-detail',goodsweb.detail(request('/penjualan/barang/'+str(GID)),GID),'/penjualan/barang/'+str(GID))
   options={kind:dict(items=[dict(value=value,label=label)],page=1,has_more=False)for kind,value,label in [('pelanggan',str(CID),'Pelanggan Contoh'),('gudang',str(WID),'Gudang Utama'),('piutang','1200','Piutang Usaha'),('pendapatan','4100','Pendapatan Barang')]}
   options['barang']=dict(items=[dict(value=str(PID),label='BR-001 · Beras Premium',base='kg',units=[dict(code='kg',label='kg')])],page=1,has_more=False)
   with patch.object(goodsweb.domain,'options',return_value=options),patch.object(goodsweb.domain,'current_policy',return_value=dict(metode='FIFO')):
    await put('goods-form',goodsweb.new(request('/penjualan/barang/baru')),'/penjualan/barang/baru')
   original=conn.services;conn.services=[]
   await put('service-list-empty',service.daftar(request('/penjualan')),'/__qa__/empty')
   conn.services=original
   with patch.object(web,'_principal',side_effect=RuntimeError('Controlled fixture read failure')):
    await put('service-list-failed',service.daftar(request('/penjualan')),'/__qa__/failed')
  asyncio.run(build())
 manifest=dict(status='ACTUAL_RENDERERS_SYNTHETIC_READS_ONLY',fixture_only=True,writer_proof=False,postgres_rls_proof=False,source={str(f.relative_to(repo)):hashlib.sha256(f.read_bytes()).hexdigest()for f in(repo/'rebuild/app').glob('*.py')},cases=outputs)
 (out/'FIXTURES.json').write_text(json.dumps(manifest,indent=2))
 return manifest
