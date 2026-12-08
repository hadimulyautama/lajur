"""Whole local candidate composition using baseline routes/middleware.
Not a production entrypoint. Only matching business POSTs can be enabled.
"""
import os,sys,re
from pathlib import Path
sys.path[:0]=['/tmp/qa-deps','/candidate/rebuild','/candidate/rebuild/tools']
import psycopg
from fastapi import FastAPI,APIRouter,Depends,HTTPException,Request
from fastapi.responses import PlainTextResponse
from html import escape
from urllib.parse import quote
from app import db,web,kas_bank,kas_bank_web,rekonsiliasi_bank_web
from app.list_paging import size,offset,page,controls
from app import daftar_transaksi_mobile as mobile
import candidate_gate as gate
PORT=5434;DATABASE='sales56_fixture'
def socket(user):return psycopg.connect(host='/var/run/postgresql',port=PORT,dbname=DATABASE,user=user)
def strict_ready():
 with socket('lajur_pilot_identity')as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY')
  if not gate.ready(c):raise HTTPException(503,'Kandidat belum siap; kontrak metadata atau identitas berbeda.')
def factory(*,writes=False):
 if any(k.startswith('RAILWAY_')for k in os.environ)or not Path('/tmp/recovery59/readiness-delta-result.json').exists():raise RuntimeError('Isolated candidate fixture required')
 os.environ.update(LAJUR_KAS_BANK_DRAFT_FIXTURE='1',LAJUR_POSTING_ENABLED='1',LAJUR_PUBLIC_HOST='kas-bank-fixture.up.railway.app',LAJUR_CSRF_SECRET='synthetic-fixture-only-7-not-production',LAJUR_JURNAL_MANUAL_ENABLED='1',LAJUR_BUKU_BESAR_ENABLED='0',LAJUR_JURNAL_BERULANG_RUNNER_ENABLED='0',LAJUR_BIAYA_DIMUKA_RUNNER_ENABLED='0',LAJUR_BIAYA_BERULANG_RUNNER_ENABLED='0')
 db.identitas=lambda:socket('lajur_pilot_identity');db.perusahaan=socket
 from app.main import app as baseline
 app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None);app.state.matching_writes=bool(writes)
 app.exception_handlers=dict(baseline.exception_handlers)
 for middleware in baseline.user_middleware:app.add_middleware(middleware.cls,*middleware.args,**middleware.kwargs)
 @app.middleware('http')
 async def candidate_scope(request,call_next):
  # Auth selection/logout retain their existing CSRF controls. All other business writes are closed except explicit matching scope.
  if request.method not in('GET','HEAD','OPTIONS')and request.url.path not in('/login','/logout','/perusahaan'):
   allowed=request.method=='POST' and app.state.matching_writes and re.fullmatch(r'/kas-bank/[^/]+/rekonsiliasi/(manual|periksa|cocok|batal)',request.url.path)is not None
   if not allowed:return PlainTextResponse('Mode baca kandidat: perubahan bisnis dimatikan.',503,headers={'Cache-Control':'no-store'})
  return await call_next(request)
 root=APIRouter(dependencies=[Depends(strict_ready)])
 @root.get('/health')
 def candidate_health():return PlainTextResponse('candidate manual-bank contract ready; not a hosted release',headers={'Cache-Control':'no-store'})
 @root.get('/kas-bank')
 def accounts(request:Request):
  s=rekonsiliasi_bank_web.session(request)
  def render(rows=None):
   body=''
   for code,name,active,balance in rows[:size()]if rows is not None else():
    values=[escape(code),escape(name)+(''if active else' (nonaktif)'),kas_bank.rupiah(balance),'<a href="/kas-bank/'+quote(code,safe='')+'/rekonsiliasi">Mutasi dan bukti bank</a> <a href="/akun/'+quote(code,safe='')+'/ubah">Atur akun</a>']
    body+=mobile.record_row(values,labels=('Kode','Rekening','Saldo buku','Rincian'),row_key='candidate-account:'+code)
   if not body:body='<tr><td colspan="4">'+('Memuat rekening…'if rows is None else'Belum ada rekening.')+'</td></tr>'
   return mobile.STYLE+'<p role="note">Kandidat lokal · '+('pencocokan manual aktif'if app.state.matching_writes else'mode baca; perubahan bisnis dimatikan')+'. Belum rilis Beta.</p><p>Pilih rekening untuk mutasi dan bukti rekening koran bank. Kas fisik memakai pemeriksaan terpisah.</p><section class="panel"><h2>Rekening Kas &amp; Bank</h2><div class="table-wrap"><table data-record-list data-list-primary><thead><tr><th>Kode</th><th>Rekening</th><th>Saldo buku</th><th>Rincian</th></tr></thead><tbody>'+body+'</tbody></table></div></section>'+controls('/kas-bank',page(),bool(rows is not None and len(rows)>size()),loading=rows is None)+mobile.SCRIPT
  def load():
   with web._principal(s,read_snapshot=True)as c:rows=c.execute(kas_bank.SALDO+' LIMIT %s OFFSET %s',(size()+1,offset(page()))).fetchall()
   return render(rows)
  return web._stream_page('Kas & Bank · kandidat lokal',s,request,load,render())
 app.include_router(root)
 app.include_router(rekonsiliasi_bank_web.router,dependencies=[Depends(strict_ready)])
 # Actual baseline route implementations, copied by FastAPI; do not mutate baseline app/router/gates.
 inherited=APIRouter();inherited.routes=[r for r in baseline.router.routes if getattr(r,'path',None)not in('/health','/kas-bank')]
 app.include_router(inherited,dependencies=[Depends(strict_ready)])
 return app
