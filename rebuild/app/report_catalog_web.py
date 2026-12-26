"""Authenticated metadata-only catalogue. No ledger queries or report activation."""
from html import escape
import json,os
from uuid import UUID
from fastapi import APIRouter,HTTPException,Request
from . import web,frontend_assets,faktur_jasa_web,persediaan_gate,dokumen_biaya_gate,biaya_terutang
router=APIRouter()
BASE='/laporan'
CATEGORIES=('Keuangan','Akuntansi','Kas & Bank','Penjualan','Pembelian','Biaya','Persediaan')
# Existing exact GET routes only. New Neraca/Arus Kas require their own real
# caller/seal and are deliberately not advertised by a placeholder link.
DESCRIPTORS=(
 ('neraca','Neraca','Keuangan','Posisi aset, liabilitas dan ekuitas dari jurnal terposting.','/laporan/neraca','canonical_reports'),
 ('arus-kas','Arus Kas','Keuangan','Mutasi kas bersumber, transfer internal dan rincian belum terklasifikasi.','/laporan/arus-kas','canonical_reports'),
 ('laba-rugi','Laba Rugi','Keuangan','Pendapatan dan beban dari jurnal terposting.','/laporan/laba-rugi','posting'),
 ('neraca-saldo','Neraca Saldo','Akuntansi','Saldo awal, mutasi dan saldo akhir akun.','/laporan/neraca-saldo','posting'),
 ('buku-besar','Buku Besar','Akuntansi','Rincian jurnal dan saldo per akun.','/buku-besar','posting'),
 ('jurnal-umum','Jurnal Umum','Akuntansi','Daftar jurnal dari seluruh transaksi yang terposting.','/jurnal-umum','journal'),
 ('kas-bank','Kas & Bank','Kas & Bank','Saldo dan mutasi rekening perusahaan.','/kas-bank','posting'),
 ('piutang','Piutang Pelanggan','Penjualan','Piutang dan jatuh tempo pelanggan.','/penjualan/piutang','sales'),
 ('utang','Utang Pemasok','Pembelian','Kewajiban pemasok dan kontrol buku besar.','/pembelian/utang','inventory'),
 ('retur-pembelian','Retur Pembelian','Pembelian','Barang dan aset tetap yang dikembalikan beserta sisa kredit pemasoknya.','/pembelian/penyelesaian/retur','purchasing'),
 ('refund-pembelian','Refund Pemasok','Pembelian','Uang yang diterima dari pemasok atas retur barang dan aset tetap.','/pembelian/penyelesaian/refund','purchasing'),
 ('utang-biaya','Saldo Utang Biaya','Biaya','Saldo pengakuan dan pembayaran per item biaya.','/biaya/dokumen/laporan','expense'),
 ('utang-biaya-lama','Saldo Biaya Terdahulu','Biaya','Laporan biaya dari format sebelumnya.','/biaya-terutang/laporan','legacy_expense'),
 ('kartu-stok','Kartu Stok','Persediaan','Riwayat kuantitas dan nilai per barang dan gudang.','/persediaan/kartu-stok','inventory'),
)

def reports(request):
 from . import jurnal_umum_gate,canonical_reports_web,purchasing_web
 flags=dict(canonical_reports=web._posting_enabled()and canonical_reports_web.available(),posting=web._posting_enabled(),journal=web._posting_enabled()and jurnal_umum_gate.configured(),sales=faktur_jasa_web.enabled(),inventory=persediaan_gate.enabled(),purchasing=os.getenv('LAJUR_PURCHASING69_ENABLED')=='1',expense=dokumen_biaya_gate.enabled(),legacy_expense=biaya_terutang.enabled())
 def mounted(path):
  # One workspace route serves every purchasing list.
  if path.startswith(purchasing_web.BASE+'/'):path=purchasing_web.BASE+'/{rest:path}'
  return any('GET'in getattr(route,'methods',())and getattr(route,'path','')==path for route in request.app.routes)
 return [dict(id=i,title=t,category=c,description=d,href=h)for i,t,c,d,h,f in DESCRIPTORS if flags[f]and mounted(h)]

def filters(params,company):
 if any(k not in('q','kategori','company')or len(params.getlist(k))!=1 for k in params):raise HTTPException(422,'Filter laporan tidak sah.')
 q=params.get('q','');category=params.get('kategori','Semua')
 if len(q)>160 or any(ord(x)<32 or 127<=ord(x)<=159 for x in q)or category not in('Semua',*CATEGORIES):raise HTTPException(422,'Filter laporan tidak sah.')
 if params.get('company')is not None:
  try:match=UUID(params['company'])==company
  except(ValueError,TypeError,AttributeError):match=False
  if not match:raise HTTPException(409,'Perusahaan berubah. Buka kembali Laporan.')
 return q,category

def content(active,items,q,category):
 e=lambda v:escape(str(v),quote=True)
 selected=[x for x in items if(category=='Semua'or x['category']==category)and q.strip().casefold()in(' '.join([x['title'],x['category'],x['description']])).casefold()]
 categories=[c for c in CATEGORIES if any(x['category']==c for x in items)]
 options=''.join('<option'+(' selected'if c==category else'')+'>'+e(c)+'</option>'for c in('Semua',*categories))
 form='<form method="get" action="/laporan" role="search" aria-label="Cari laporan"><div class="form-grid"><label>Cari laporan<input name="q" type="search" maxlength="160" value="'+e(q)+'"></label><label>Kategori<select name="kategori">'+options+'</select></label></div><p><button>Tampilkan</button></p></form>'
 groups=''
 for cat in CATEGORIES:
  rows=[x for x in selected if x['category']==cat]
  if rows:groups+='<section class="panel"><h2>'+e(cat)+'</h2><ul>'+''.join('<li><a href="'+e(x['href'])+'">'+e(x['title'])+'</a><p>'+e(x['description'])+'</p></li>'for x in rows)+'</ul></section>'
 if not groups:groups='<section class="panel"><p role="status">'+('Tidak ada laporan yang cocok. Ubah pencarian atau kategori.'if items else'Belum ada laporan yang tersedia untuk akses dan fitur ini.')+'</p></section>'
 # React replaces this native fallback in the SAME root only after it mounts.
 # The visible shell already owns the page H1; suppress the duplicate sr H1.
 body='<style>#report-catalog>.report-catalog>.catalog-sr-only{display:none}</style><div id="report-catalog">'+form+'<p>'+str(len(selected))+' laporan</p>'+groups+'</div>'
 payload=json.dumps(dict(actor=str(active[0]),company=str(active[1]),reports=items),ensure_ascii=True,separators=(',',':')).replace('<','\u003c').replace('>','\u003e').replace('&','\u0026')
 return body+'<script id="report-catalog-config" type="application/json">'+payload+'</script>'+frontend_assets.report_catalog_markup()

@router.get(BASE)
def catalogue(request:Request):
 if not web._posting_enabled():raise HTTPException(404,'Tidak tersedia.')
 active=web._session(request)
 q,category=filters(request.query_params,active[1])
 response=web._page('Laporan',content(active,reports(request),q,category),active)
 if web._session(request)!=active:raise HTTPException(409,'Perusahaan atau sesi berubah. Buka kembali Laporan.')
 return response
