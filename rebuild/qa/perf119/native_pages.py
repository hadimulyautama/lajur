"""Owned real HTTP/Python/Rust/TLS/PG page census; never a hosted browser proxy."""
import ast,contextvars,hashlib,inspect,json,os,re,resource,subprocess,sys,time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin,urlsplit,urlencode,parse_qs
from uuid import UUID,uuid4
BASE='1be3841dfd593ca3749d64b344afa81ea44a1a2e'
TRACE=contextvars.ContextVar('perf119_trace',default=None)
def emit(kind,data):print('PERF119_'+kind+'='+json.dumps(data,sort_keys=True,default=str),flush=True)
def digest(value):return hashlib.sha256(value.encode()).hexdigest()
class Cursor:
 def __init__(self,raw):self.raw=raw
 def __getattr__(self,key):return getattr(self.raw,key)
 def __iter__(self):return iter(self.raw)
class Connection:
 def __init__(self,raw):self.raw=raw
 def __getattr__(self,key):return getattr(self.raw,key)
 @property
 def autocommit(self):return self.raw.autocommit
 @autocommit.setter
 def autocommit(self,value):self.raw.autocommit=value
 def __enter__(self):self.raw.__enter__();return self
 def __exit__(self,*args):return self.raw.__exit__(*args)
 def execute(self,q,p=None,**kw):
  t=time.perf_counter()
  try:return Cursor(self.raw.execute(q,p,**kw))
  finally:
   current=TRACE.get()
   if current is not None:
    elapsed=1000*(time.perf_counter()-t);current['sql_calls']+=1;current['sql_ms']+=elapsed
    if elapsed>100:current['slow_sql'].append(dict(sha256=digest(str(q)),ms=round(elapsed,3)))
class Observe:
 def __init__(self,app):self.app=app
 async def __call__(self,scope,receive,send):
  async def response(message):
   current=TRACE.get()
   if current is not None:
    route=scope.get('route')
    if route is not None:current['actual_route']=getattr(route,'path','')
    if message['type']=='http.response.body':
     elapsed=1000*(time.perf_counter()-current['start']);body=message.get('body',b'')
     if b'<main 'in body:current.setdefault('shell_ms',elapsed)
     if b'#loading-state,#page-scaffold{display:none}'in body:current['data_ms']=elapsed
     if b'Data belum dapat ditampilkan.'in body:current['held']=True
   await send(message)
  await self.app(scope,receive,response)
class Links(HTMLParser):
 def __init__(self,body):super().__init__();self.hrefs=[];self.feed(body)
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='a'and a.get('href'):self.hrefs.append(a['href'])

def sample(source,label,payload,benchmark_only=False):
 sys.path[:0]=[str(Path(source)/'rebuild'),str(Path(source)/'rebuild/tools')]
 import psycopg
 from psycopg import sql
 from unittest.mock import patch
 from contextlib import ExitStack
 from starlette.testclient import TestClient
 from fastapi.routing import APIRoute
 from starlette.routing import Match
 # No startup/lifespan is entered. All workers stay off in this read audit.
 all_text='\n'.join(p.read_text()for p in(Path(source)/'rebuild/app').glob('*.py'))
 flags=set(re.findall(r"""['"](LAJUR_[A-Z0-9_]+)['"]""",all_text))
 for key in flags:
  if key.endswith(('_ENABLED','_POSTING')):
   os.environ[key]='0'if any(v in key for v in('RUNNER','ISOLATED','CANDIDATE','FIXTURE'))else'1'
 os.environ['LAJUR_FRONTEND_DIST']='/opt/lajur-perf119-frontend'
 os.environ['LAJUR_RECEIVING_INTERNAL_PORT']='4099'
 from app import db,web,identity_pool118,main
 def connect(role):
  t=time.perf_counter()
  if role in payload['passwords']:
   raw=psycopg.connect(host='localhost',dbname='postgres',user=role,password=payload['passwords'][role],sslmode='verify-full',sslrootcert=payload['ca'],connect_timeout=3)
  else:
   raw=psycopg.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=True)
   raw.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)));raw.autocommit=False
  trace=TRACE.get()
  if trace is not None:trace['connects']+=1;trace['connect_ms']+=1000*(time.perf_counter()-t)
  return Connection(raw)
 routes=[r for r in main.app.routes if isinstance(r,APIRoute)and'GET'in r.methods]
 def resolved(url):
  parsed=urlsplit(url)
  scope=dict(type='http',path=parsed.path,root_path='',method='GET')
  for route in routes:
   match,child=route.matches(scope)
   if match==Match.FULL:return route,child.get('path_params',{})
  return None,{}
 def page_case(url):
  route,params=resolved(url)
  if route is None:return None
  modes={k:v for k,v in parse_qs(urlsplit(url).query).items()if k in('tab','jenis','kind','side','status','mode')}
  return route.path+'|'+str({k:v for k,v in params.items()if k in('slug','action','kind','rest')})+'|'+json.dumps(modes,sort_keys=True)
 previous=json.loads(Path('/qa108/src/rebuild/qa/perf119/prior_page_passes.json').read_text())
 assert previous['run']==49746697050 and previous['source']=='bc642830fa772c354d5bd5d53521ce11a5ef5ace'
 prior_cases={page_case(x['url'])for x in previous['rows']}
 def changed_or_populated(path):
  return path.startswith(('/biaya','/jurnal-umum/berulang','/kas-bank','/pembelian-aset/dokumen'))
 def affected(path):
  return path.startswith(('/penjualan/pengiriman','/penjualan/barang','/penjualan/pemesanan','/aset-tetap','/pembelian-aset','/kas-bank'))
 queue=list(payload['urls']);seen_urls=set();seen_cases=set();results=[];reused=[]
 # Literal GETs plus real documents and approved native source identifiers.
 for route in routes:
  if'{'not in route.path and route.path not in('/health','/keluar','/login','/'):
   queue.append(route.path)

 with ExitStack()as stack:
  stack.enter_context(patch.object(db,'identitas',side_effect=lambda:connect('lajur_pilot_identity')))
  stack.enter_context(patch.object(db,'perusahaan',side_effect=connect))
  stack.enter_context(patch.object(identity_pool118,'_config_key',return_value=b'owned-perf119-identity'))
  stack.enter_context(patch.object(web,'_settings',return_value=('fixture.invalid',b'owned-only-not-a-production-key00')))
  client=TestClient(Observe(main.app),base_url='https://fixture.invalid',follow_redirects=False,raise_server_exceptions=False)
  headers={'cookie':'lajur_session='+payload['token']+'; lajur_csrf='+payload['csrf'],'x-lajur-company':payload['company']}
  try:
   if not benchmark_only:
    while queue and len(results)<400:
     url=queue.pop(0);parts=urlsplit(url)
     if parts.netloc and parts.netloc!='fixture.invalid':continue
     url=parts.path+('?' + parts.query if parts.query else'')
     if url in seen_urls or parts.path.startswith('/static/'):continue
     seen_urls.add(url);route,params=resolved(url)
     if route is None:continue
     case=page_case(url)
     if case in seen_cases:continue
     seen_cases.add(case)
     if label=='baseline'and case in prior_cases and not changed_or_populated(parts.path):
      reused.append(dict(route=route.path,url=url,reason='49746697050 exact read/source scope unchanged; only new fixture and read-path deltas execute'));continue
     # Optional date inputs retain their real UI defaults. Do not invent ISO
     # transport for older DD-MM-YYYY fields or omit required company scope.
     signature=inspect.signature(route.endpoint)
     query={}
     if not parts.query:
      if 'company'in signature.parameters:query['company']=payload['company']
      known={
       '/biaya-dibayar-di-muka/pilihan':'aset','/manufaktur/konversi/pilihan':'gudang',
       '/manufaktur/pilihan':'barang','/persediaan/saldo-awal/pilihan':'barang',
       '/persediaan/transfer/pilihan':'gudang','/pembelian/pilihan':'gudang',
       '/pembelian/tagihan/pilihan':'gudang','/penjualan/penawaran/pilihan':'pelanggan',
       '/penjualan/pemesanan/pilihan':'pelanggan','/penjualan/barang/pilihan':'pelanggan',
       '/pembelian-aset/pilihan':'pemasok'}
      if 'jenis'in signature.parameters and route.path in known:query['jenis']=known[route.path]
      if query:url+='?'+urlencode(query)
     headers={'cookie':'lajur_session='+payload['token']+'; lajur_csrf='+payload['csrf'],'x-lajur-company':payload['company']}
     trace=dict(start=time.perf_counter(),sql_calls=0,sql_ms=0.0,connects=0,connect_ms=0.0,slow_sql=[])
     token=TRACE.set(trace);error_type=None;status=None;response=None
     try:response=client.get(url,headers=headers);status=response.status_code
     except Exception as error:error_type=type(error).__name__
     finally:TRACE.reset(token)
     elapsed=1000*(time.perf_counter()-trace.pop('start'))
     record=dict(label=label,route=route.path,url=url,status=status,ms=round(elapsed,3),bytes=len(response.content)if response is not None else 0,**trace)
     record['coverage']='MEASURED'if status in(200,201,303,307)and not trace.get('held')else'NEEDS_VALID_INPUT_OR_FIXTURE'if status in(404,409,422)else'RUNTIME_FAILURE'
     if error_type:record['error_type']=error_type
     results.append(record);emit('PAGE',record)
     if response is not None and status==200 and'text/html'in response.headers.get('content-type',''):
      for href in Links(response.text).hrefs:
       new=urlsplit(urljoin('https://fixture.invalid'+url,href))
       if new.netloc=='fixture.invalid'and(new.path!=parts.path or set(parse_qs(new.query))&{'tab','jenis','side','mode'}):queue.append(new.path+('?' + new.query if new.query else''))
     if response is not None and status in(303,307):
      href=response.headers.get('location','');new=urlsplit(urljoin('https://fixture.invalid'+url,href))
      if new.netloc=='fixture.invalid':queue.append(new.path+('?' + new.query if new.query else''))
    # Exercise the exact browser form's POST preview, never confirmation/save.
    bank=payload['bank_review']
    form=dict(company=payload['company'],csrf=payload['csrf'],key=str(uuid4()),revision=str(bank['revision']),bank=[p['baris_bank']for p in bank['allocations']],journal=[p['jurnal']+':'+str(p['urutan'])for p in bank['allocations']],amount=['0.01']*len(bank['allocations']),catatan='Owned batch read audit')
    trace=dict(start=time.perf_counter(),sql_calls=0,sql_ms=0.0,connects=0,connect_ms=0.0,slow_sql=[])
    token=TRACE.set(trace)
    try:preview=client.post('/kas-bank/1110/rekonsiliasi/periksa',data=form,headers=dict(headers,origin='https://fixture.invalid'))
    finally:TRACE.reset(token)
    emit('BANK_HTTP',dict(label=label,status=preview.status_code,ms=round(1000*(time.perf_counter()-trace.pop('start')),3),pairs=len(bank['allocations']),valid=preview.status_code==200 and 'Konfirmasi pasangan'in preview.text,**trace))
    assert preview.status_code==200 and'Konfirmasi pasangan'in preview.text
    from app import rekonsiliasi_bank_api as bank_api
    for role in('lajur_pilot_a','lajur_pilot_b'):
     trace=dict(start=time.perf_counter(),sql_calls=0,sql_ms=0.0,connects=0,connect_ms=0.0,slow_sql=[])
     token=TRACE.set(trace);rejected=False;rows=[]
     try:
      with connect(role)as c:
       c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
       try:rows=bank_api.review(c,'1110',bank['revision']if role.endswith('_a')else 0,bank['allocations'])
       except ValueError:rejected=True
       c.execute('ROLLBACK')
     finally:TRACE.reset(token)
     if role.endswith('_a'):assert not rejected and len(rows)==50 and all(r['bank_sisa_sesudah']==r['jurnal_sisa_sesudah']==0 for r in rows)
     else:assert rejected
     emit('BANK_BATCH',dict(label=label,role=role,rejected=rejected,rows=len(rows),sha256=digest(json.dumps(rows,sort_keys=True,default=str)),ms=round(1000*(time.perf_counter()-trace.pop('start')),3),**trace))

   def cgroup():
    try:
     values=dict(line.split()for line in Path('/sys/fs/cgroup/cpu.stat').read_text().splitlines())
     return int(values['usage_usec']),int(Path('/sys/fs/cgroup/memory.current').read_text())
    except(OSError,ValueError,KeyError):return None,None
   for case,url in payload['benchmark_urls'].items():
    for sample_number in range(10):
     cpu_before,memory_before=cgroup();python_before=time.process_time()
     trace=dict(start=time.perf_counter(),sql_calls=0,sql_ms=0.0,connects=0,connect_ms=0.0,slow_sql=[])
     token=TRACE.set(trace)
     try:response=client.get(url,headers=headers)
     finally:TRACE.reset(token)
     elapsed=1000*(time.perf_counter()-trace.pop('start'));python_ms=1000*(time.process_time()-python_before);cpu_after,memory_after=cgroup()
     valid=response.status_code==200 and'Data belum dapat ditampilkan.'not in response.text
     emit('BENCH',dict(label=label,case=case,sample=sample_number+1,benchmark_only=benchmark_only,status=response.status_code,valid=valid,ms=round(elapsed,3),python_cpu_ms=round(python_ms,3),container_cpu_ms=None if cpu_before is None or cpu_after is None else(cpu_after-cpu_before)/1000,memory_before_bytes=memory_before,memory_after_bytes=memory_after,**trace))
     assert valid,'Benchmark cannot count a failed/held response as success'

   for probe_url in payload.get('extra_probe_urls',[]):
    for who in('a','b')if '/rekonsiliasi/pilihan'in probe_url else('a',):
     h=headers if who=='a'else{'cookie':'lajur_session='+payload['other_session']['token']+'; lajur_csrf='+payload['other_session']['csrf'],'x-lajur-company':payload['other_session']['company']}
     trace=dict(start=time.perf_counter(),sql_calls=0,sql_ms=0.0,connects=0,connect_ms=0.0,slow_sql=[])
     marker=TRACE.set(trace)
     try:r=client.get(probe_url,headers=h)
     finally:TRACE.reset(marker)
     good=r.status_code==200 and'Data belum dapat ditampilkan.'not in r.text
     data=r.json()if'application/json'in r.headers.get('content-type','')else None
     if who=='b':assert data and data['rows']==[]and data['more']is False
     emit('PRIME_HTTP',dict(label=label,scope=who,url=probe_url,status=r.status_code,valid=good,ms=round(1000*(time.perf_counter()-trace.pop('start')),3),json_sha256=digest(json.dumps(data,sort_keys=True))if data is not None else None,json_rows=len(data['rows'])if data is not None else None,**trace))
     assert good,'Probe must not count a held response'
  finally:
   client.close();identity_pool118.close_idle()
 usage=resource.getrusage(resource.RUSAGE_SELF)
 registered=[dict(path=r.path,handler=r.endpoint.__module__+'.'+r.endpoint.__name__,depth=len(r.path.strip('/').split('/')))for r in routes]
 missing=[r for r in registered if not any(x['route']==r['path']for x in results)and not any(x['route']==r['path']for x in reused)]
 if not benchmark_only:emit('MATRIX',dict(label=label,results=results,reused=reused,missing=missing,cpu_seconds=usage.ru_utime+usage.ru_stime,max_rss_kib=usage.ru_maxrss,limits=['One observation per distinct route/mode, not p95/p99','TestClient HTTP to real optimized Rust/TLS/PG where dispatched; Python identity uses owned socket seam','No browser rendering or real users; missing valid fixture rows remain NOT_TESTED']))

def seed_documents(ctx):
 from uuid import uuid4
 import secrets
 import psycopg
 from psycopg import sql
 from app import jurnal_umum as journals,startup76,migration_ownership_core as core
 setup=ctx['setup'];read=ctx['read'];role=ctx['role'];company=ctx['company']
 role_actor=read(role,'SELECT *FROM lajur.konteks()')[0]
 day=read(role,"SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date")[0]
 roots=[]
 for i in range(120):
  root=uuid4();roots.append(root)
  with ctx['connect'](role)as c:
   c.execute('BEGIN')
   journals.store(c,root,dict(tanggal=day.strftime('%d-%m-%Y'),nomor='',referensi='Owned read audit '+str(i),permintaan=str(uuid4()),revisi='0',baris=[dict(akun='1110',deskripsi='Owned synthetic debit',debit='0.01',kredit='0'),dict(akun='3100',deskripsi='Owned synthetic credit',debit='0',kredit='0.01')]),'buat')
   c.execute('COMMIT')
 with ctx['connect'](role)as c:
  proof_ids=[str(r[0])for r in c.execute('SELECT jurnal_id FROM lajur.jurnal_manual WHERE akar_id=ANY(%s::uuid[])ORDER BY akar_id',(roots,))]
 assert len(proof_ids)==120
 # Real commercial documents make the shipping/detail/confirmation paths usable.
 # All dates come from the fixture's real current WIB date, after the historical
 # report cutoff. No clock or due-posting guard is altered.
 from psycopg.types.json import Jsonb
 from app import pemesanan
 def preview(q,args):
  with ctx['connect'](role)as c:
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ WRITE')
   try:return c.execute(q,args).fetchone()[0]
   finally:c.execute('ROLLBACK')
 def write(q,args):return ctx['write'](role,q,args)[0]
 with ctx['connect'](role)as c:
  product,product_revision=c.execute("SELECT id,revisi FROM lajur.produk WHERE sku='QA-JOINT-RAW'").fetchone()
  warehouse=c.execute("SELECT id FROM lajur.gudang WHERE kode='QA-JOINT'").fetchone()[0]
  exists=c.execute("SELECT kode FROM lajur.rekening WHERE kode='1201'").fetchone()
 if not exists:write("SELECT lajur.buat_rekening('1201','Piutang belum ditagih audit','aset','debit','1200')",())
 customer=uuid4()
 write('SELECT lajur.simpan_kontak(%s,0,%s,%s,%s,%s,%s,%s,%s,%s,true)',(customer,['pelanggan'],'Pelanggan audit sintetis','','','','',Jsonb({}),''))
 policy=uuid4();proposal=preview("SELECT x,encode(sha256(convert_to(x::text,'UTF8')),'hex')FROM(SELECT lajur.snapshot_kebijakan_biaya29(%s,'AVERAGE',%s)x)s",(policy,day))
 # The generic preview helper returns one column; obtain the canonical hash as
 # a separate scalar over the same JSON instead of Python serialization.
 with ctx['connect'](role)as c:fp=c.execute("SELECT encode(sha256(convert_to(%s::jsonb::text,'UTF8')),'hex')",(Jsonb(proposal),)).fetchone()[0]
 write('SELECT lajur.simpan_kebijakan_biaya29(%s,%s,%s,%s,%s)',(policy,uuid4(),fp,'AVERAGE',day))
 raw=pemesanan.normalize_input(dict(pelanggan=str(customer),tanggal=day.isoformat(),jatuh_tempo='',termin='Custom',referensi='Audit halaman bertingkat',harga_termasuk_pajak=False,pesan='',item=[dict(id=str(uuid4()),produk=str(product),produk_revisi=str(product_revision),deskripsi='Bahan sumber audit',jumlah='2',satuan='kg',harga='25000',diskon_jenis='persen',diskon='0',versi_ppn='')]))
 quote=uuid4();quoted=preview('SELECT lajur.pratinjau_penawaran43(%s,0,%s)',(quote,Jsonb(raw)))
 quote_version=write("SELECT lajur.simpan_penawaran43(%s,0,%s,'buat','diterima',%s,%s)",(quote,uuid4(),Jsonb(raw),quoted['fingerprint']))
 order=uuid4();ordered=preview('SELECT lajur.pratinjau_pemesanan44(%s,0,%s,%s)',(order,Jsonb(raw),quote_version))
 write("SELECT lajur.simpan_pemesanan44(%s,0,%s,'buat','open',%s,%s,%s)",(order,uuid4(),Jsonb(raw),ordered['fingerprint'],quote_version))
 shipment=uuid4();ship_input=dict(tanggal=day.isoformat(),jatuh_tempo=(day+__import__('datetime').timedelta(days=30)).isoformat(),gudang=str(warehouse),item=raw['item'][0]['id'],jumlah='1',akun_belum_tagih='1201',akun_pendapatan='4100',referensi='Audit serah terima',serah_terima='ya')
 shipped=preview("SELECT lajur.pratinjau_pengiriman46(%s,1,%s,0,'buat',%s)",(order,shipment,Jsonb(ship_input)))
 write("SELECT lajur.simpan_pengiriman46(%s,1,%s,0,%s,'buat',%s,%s)",(order,shipment,uuid4(),Jsonb(ship_input),shipped['fingerprint']))

 # Populate otherwise empty deepest expense/prepaid/recurring screens through
 # their existing public canonical writers; future schedules stay unprocessed.
 from app import biaya_dimuka as prepaid,jurnal_berulang as recurring,dokumen_biaya_langsung as expense
 tomorrow=day+__import__('datetime').timedelta(days=1)
 prepaid_root=uuid4();recurring_root=uuid4();expense_root=uuid4();draft_expense=uuid4()
 with ctx['connect'](role)as c:
  c.autocommit=False
  prepaid.store(c,prepaid_root,dict(permintaan=str(uuid4()),revisi='0',tanggal=day.isoformat(),mulai=tomorrow.isoformat(),jumlah_bulan='12',nilai='0.12',akun_aset='1420',akun_beban='5600',rekening_bayar='1110',referensi='Owned prepaid read audit',basis_pengakuan='[]',basis_penugasan=''),'buat')
  c.commit()
 with ctx['connect'](role)as c:
  c.autocommit=False
  recurring.store(c,recurring_root,dict(permintaan=str(uuid4()),revisi='0',mulai=tomorrow.isoformat(),interval_bulan='1',selesai=tomorrow.isoformat(),tanpa_akhir='',nomor='',referensi='Owned recurring read audit',baris=[dict(akun='5600',deskripsi='Owned scheduled debit',debit='0.01',kredit='0'),dict(akun='1110',deskripsi='Owned scheduled credit',debit='0',kredit='0.01')]),'buat')
  c.commit()
 values=dict(nomor='',tanggal=day.isoformat(),referensi='Owned expense read audit',items=[dict(penerima=str(ctx['ctx']['supplier']),uraian='Owned expense line',akun_beban='5600',mode_bayar='langsung',akun_kas='1110',jatuh_tempo='',jumlah='0.01',tag=[],mode_pajak='tanpa_pajak',versi_pajak='',kredit_ppn='')])
 with ctx['connect'](role)as c:
  c.autocommit=False
  expense.simpan_dan_posting(c,company,expense_root,0,uuid4(),values,day)
  c.commit()
 with ctx['connect'](role)as c:
  c.autocommit=False
  c.execute('SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,%s,%s,%s,%s)',(draft_expense,uuid4(),'',day,'Owned draft read audit',Jsonb(values['items'])))
  c.commit()

 # Manual statement evidence via its existing public writer. It is evidence
 # only: no matching/save or financial posting is performed by the audit.
 banks=[]
 for i in range(25):
  with ctx['connect'](role)as c:row=c.execute("SELECT revisi FROM lajur.kas_bank_revisi WHERE akun='1110'").fetchone()
  revision=row[0]if row else 0
  ref='Owned read audit '+str(uuid4())
  statement=dict(akun='1110',tanggal=day.isoformat(),jumlah_minor=2,referensi=ref,deskripsi='Owned synthetic statement',konfirmasi_sumber='rekening_koran_bank')
  write('SELECT lajur.kas_bank_manual7(%s,%s,%s)',(uuid4(),revision,Jsonb(statement)))
  with ctx['connect'](role)as c:banks.append(str(c.execute("SELECT id FROM lajur.kas_bank_baris_bank WHERE referensi=%s",(ref,)).fetchone()[0]))
 with ctx['connect'](role)as c:bank_revision=c.execute("SELECT revisi FROM lajur.kas_bank_revisi WHERE akun='1110'").fetchone()[0]
 allocations=[dict(baris_bank=banks[i//2],jurnal=proof_ids[i],urutan=1,jumlah_minor=1)for i in range(50)]
 bank_review=dict(revision=bank_revision,allocations=allocations)

 return dict(roots=roots,proof_ids=proof_ids,prepaid_root=prepaid_root,recurring_root=recurring_root,expense_root=expense_root,draft_expense=draft_expense,banks=banks,bank_review=bank_review,quote=quote,order=order,shipment=shipment,role_actor=role_actor)

def profile(ctx,runtime_env,passwords,ca):
 import secrets
 from psycopg import sql
 from app import startup76,migration_ownership_core as core
 setup=ctx['setup'];read=ctx['read'];role=ctx['role'];company=ctx['company']
 state=seed_documents(ctx)
 roots=state['roots'];proof_ids=state['proof_ids'];prepaid_root=state['prepaid_root'];recurring_root=state['recurring_root'];expense_root=state['expense_root'];draft_expense=state['draft_expense'];banks=state['banks'];bank_review=state['bank_review'];quote=state['quote'];order=state['order'];shipment=state['shipment'];role_actor=state['role_actor']
 emit('REUSED_CATALOGUE_PLAN',dict(run=49750445748,job=153260294826,partial_probe_passed=True,workflow_conclusion='failure',scope='31 identical canonical hashes in two tenants; grouped execution plan only',fixture_failure='expense composer was not given a fresh non-autocommit transaction'))

 token=secrets.token_urlsafe(40);csrf=secrets.token_urlsafe(40)
 with setup.admin()as c:
  c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,now()+interval'2 hours')",(digest(token),role_actor,company,digest(csrf)))
  before=startup76.facts(core,c,time.monotonic()+90)
 urls=['/biaya-dibayar-di-muka/'+str(prepaid_root),'/jurnal-umum/berulang/'+str(recurring_root),'/biaya/dokumen/'+str(expense_root),'/biaya/dokumen/'+str(draft_expense),'/kas-bank/1110/rekonsiliasi/bukti/'+banks[0],'/kas-bank/1110/rekonsiliasi/pilihan?side=bank',
       '/pembelian-aset/dokumen/'+str(ctx['acquired']['doc'])+'/ubah','/pembelian-aset/dokumen/'+str(ctx['acquired']['doc'])+'/duplikat',
       '/pembelian-aset/dokumen/'+str(ctx['acquired']['doc'])+'/penerimaan','/pembelian-aset/dokumen/'+str(ctx['acquired']['doc'])+'/keuangan/bayar',
       '/pembelian-aset/dokumen/'+str(ctx['acquired']['doc'])+'/keuangan/dp',
       '/penjualan/penawaran/'+str(quote),'/penjualan/pemesanan/'+str(order),'/penjualan/pengiriman/'+str(shipment),'/penjualan/pengiriman/'+str(shipment)+'/ubah','/penjualan/pengiriman/'+str(shipment)+'/hapus','/penjualan/pengiriman/baru?pesanan='+str(order),'/jurnal-manual/'+str(roots[0]),'/jurnal-manual/'+str(roots[0])+'/ubah','/jurnal-manual/'+str(roots[0])+'/hapus','/jurnal/'+proof_ids[0],'/kas-bank/1110/rekonsiliasi',
       '/aset-tetap/'+str(ctx['parent']),'/aset-tetap/'+str(ctx['parent'])+'/penyusutan-buku','/aset-tetap/'+str(ctx['parent'])+'/posting-buku','/aset-tetap/'+str(ctx['parent'])+'/koreksi-buku',
       '/aset-tetap/'+str(ctx['parent'])+'/penyesuaian','/pembelian-aset/dokumen/'+str(ctx['acquired']['doc']),'/pembelian-aset/dokumen/'+str(ctx['improvement']['doc']),
       '/api/v1/accounting/reports/snapshot?'+urlencode(dict(kind='cash',**{'from':str(ctx['start']),'to':str(ctx['end'])},per_page=20)),
       '/api/v1/assets/adjustments/acquisitions/'+str(ctx['acquisition']),
       '/api/v1/accounting/period-control/periods?per_page=20']
 with ctx['connect'](role)as c:
  for table,prefix,column in(('produk','/produk/','id'),('kontak','/kontak/','id'),('gudang','/persediaan/gudang/','id'),('profil_persediaan','/persediaan/barang/','produk_id'),('draf','/draf/','id'),('pembelian_barang_stok','/pembelian/tagihan/','id')):
   row=c.execute(sql.SQL('SELECT {} FROM lajur.{} ORDER BY {} LIMIT1'.replace('LIMIT1','LIMIT 1')).format(sql.Identifier(column),sql.Identifier(table),sql.Identifier(column))).fetchone()
   if row:urls.append(prefix+str(row[0]))
 benchmark_urls=dict(journal_list='/jurnal-umum?per_page=20',shipping_edit='/penjualan/pengiriman/'+str(shipment)+'/ubah')
 data=dict(passwords=passwords,ca=str(ca),token=token,csrf=csrf,company=str(company),urls=urls,proof_ids=proof_ids,bank_review=bank_review,benchmark_urls=benchmark_urls,**{'from':str(ctx['start']),'to':str(ctx['end'])})
 result=[];batches=[];bank_batches=[];bank_http=[];benchmarks=[]
 env=dict(runtime_env)
 for label,source,bench_only in(('baseline','/qa119/base',False),('candidate','/qa108/src',False),('candidate','/qa108/src',True),('baseline','/qa119/base',True)):
  command=['/usr/local/bin/python','-B','/qa108/src/rebuild/qa/perf119/native_pages.py','--bench'if bench_only else'--sample',source,label]
  try:out=subprocess.run(command,input=json.dumps(data),text=True,capture_output=True,env=env,timeout=480)
  except subprocess.TimeoutExpired as error:
   output=error.stdout or b''
   if isinstance(output,bytes):output=output.decode('utf-8',errors='replace')
   for line in output.splitlines():
    if line.startswith('PERF119_'):print(line,flush=True)
   emit('TIMEOUT',dict(label=label,partial_evidence=True));raise
  for line in out.stdout.splitlines():
   if line.startswith('PERF119_'):
    print(line,flush=True)
    if line.startswith('PERF119_MATRIX='):result.append(json.loads(line.split('=',1)[1]))
    if line.startswith('PERF119_BATCH='):batches.append(json.loads(line.split('=',1)[1]))
    if line.startswith('PERF119_BANK_BATCH='):bank_batches.append(json.loads(line.split('=',1)[1]))
    if line.startswith('PERF119_BANK_HTTP='):bank_http.append(json.loads(line.split('=',1)[1]))
    if line.startswith('PERF119_BENCH='):benchmarks.append(json.loads(line.split('=',1)[1]))
  if out.returncode:raise AssertionError('Owned page reader subprocess failed: '+label)
 assert len(result)==2 and len(batches)==0 and len(bank_batches)==4 and len(bank_http)==2
 assert all(v['valid']for v in bank_http)
 for role in('lajur_pilot_a','lajur_pilot_b'):
  pair=[v for v in bank_batches if v['role']==role]
  assert pair[0]['sha256']==pair[1]['sha256']and pair[0]['rejected']==pair[1]['rejected']
 import math,statistics
 summaries=[]
 for label in('baseline','candidate'):
  for case in benchmark_urls:
   rows=[r for r in benchmarks if r['label']==label and r['case']==case];assert len(rows)==20 and all(r['valid']for r in rows)
   def percentile(field,q):
    values=sorted(r[field]for r in rows if r[field]is not None)
    return values[math.ceil(q*len(values))-1]if values else None
   summaries.append(dict(label=label,case=case,n=20,p50_ms=percentile('ms',.5),p95_ms=percentile('ms',.95),p99_ms=percentile('ms',.99),max_ms=percentile('ms',1),sql_calls=sorted(set(r['sql_calls']for r in rows)),connects=sorted(set(r['connects']for r in rows)),median_container_cpu_ms=percentile('container_cpu_ms',.5),median_python_cpu_ms=percentile('python_cpu_ms',.5)))
 emit('BENCH_SUMMARY',dict(order='ABBA10',summaries=summaries,limits=['20 observations per endpoint/variant, one sequential user, same owned .5CPU/500MB fixture','HTTP through ASGI, real PostgreSQL TLS; these two legacy routes do not dispatch Rust','No real-user/browser/network SLA claim']))
 with setup.admin()as c:
  startup76.same_facts(before,startup76.facts(core,c,time.monotonic()+90))
 emit('INTEGRITY',dict(reused_journal_batch_run=49746697050,bank_read_parity=True,source_tenant_isolation=True,all_canonical_facts_unchanged=True,full_ci=False,beta_changed=False))

if __name__=='__main__':
 if len(sys.argv)==4 and sys.argv[1]in('--sample','--bench'):
  assert sys.argv[2]in('/qa119/base','/qa108/src')and sys.argv[3]in('baseline','candidate')
  sample(sys.argv[2],sys.argv[3],json.load(sys.stdin),benchmark_only=sys.argv[1]=='--bench')
 else:raise SystemExit('Owned callback only')
