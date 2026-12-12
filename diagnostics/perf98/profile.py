"""Scoped Actions-only schema74 read profiler. Import/self-test performs no DB IO."""
from __future__ import annotations
import argparse,asyncio,contextvars,hashlib,importlib,json,math,os,re,secrets,shutil,statistics,subprocess,sys,tempfile,time,uuid
from pathlib import Path
P97='454436269070c737bed5bf39b75b901f2fd14df6'
P98='4144747401a51265cdb3278f77aafaf88276eff0'
IMAGE='postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86'
HOST='fixture-perf98.railway.internal'
PRIMARY=('/jurnal-umum','/jurnal-manual','/produk')
PANEL=('/draf','/penjualan','/pembelian','/biaya','/kas-bank','/aset-tetap','/persediaan/gudang','/laporan/neraca-saldo','/laporan/laba-rugi')
FILES=('metrics.json','query-metrics.json','integrity.json','cleanup.json')
TRACE=contextvars.ContextVar('profile',default=None)
PHASE=contextvars.ContextVar('phase',default='other')
class Held(Exception): pass
def need(ok,code):
    if not ok: raise Held(code)
def digest(x): return hashlib.sha256(x if isinstance(x,bytes) else x.encode()).hexdigest()
def json_bytes(x):return (json.dumps(x,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
def event_guard(event):
    pr=event.get('pull_request',{})
    need(pr.get('base',{}).get('sha')==P98,'event_base')
    need(pr.get('base',{}).get('ref')=='rilis/batch-pembelian-cloud98','event_branch')
    need(pr.get('head',{}).get('repo',{}).get('full_name')=='hadimulyautama/lajur','event_fork')
    need(re.fullmatch('[0-9a-f]{40}',pr.get('head',{}).get('sha','')) is not None,'event_head')
def actual_event():
    p=Path(os.environ.get('GITHUB_EVENT_PATH',''))
    need(p.is_file() and p.stat().st_size<2000000,'event_file')
    event_guard(json.loads(p.read_text()))
def scope(env=None):
    e=os.environ if env is None else env
    need(e.get('GITHUB_ACTIONS')=='true' and e.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur' and e.get('GITHUB_EVENT_NAME')=='pull_request' and e.get('RUNNER_OS')=='Linux','scope')
    need(e.get('PROFILE_SCOPE')=='LAJUR_SYNTHETIC_READ97_98','scope')
    need(not any(k.startswith(('RAILWAY_','LAJUR_','PG')) and k!='PG_CONTAINER' for k in e),'inherited_db_context')
    need(re.fullmatch('[0-9a-f]{64}',e.get('PG_CONTAINER','')) is not None,'container')
    root=Path(e['RUNNER_TEMP']).resolve()
    a=Path(e['PROFILE_PRIVATE']);b=Path(e['PROFILE_OUT'])
    need(a.is_absolute() and b.is_absolute() and not a.is_symlink() and not b.is_symlink(),'paths')
    a=a.resolve();b=b.resolve()
    need(a.parent==root and b.parent==root and a.name=='lajur-perf98-private' and b.name=='lajur-perf98-public','paths')
    need(e.get('BASE97')==P97 and e.get('BASE98')==P98,'pins')
    return a,b
def proc(args,**kw):
    p=subprocess.run(args,capture_output=True,text=True,timeout=kw.pop('timeout',60),**kw)
    need(p.returncode==0,'child_command')
    return p.stdout
def docker(*args,**kw):return proc(['docker',*args],**kw)
def owned_container():
    cid=os.environ['PG_CONTAINER']
    d=json.loads(docker('inspect',cid))[0]
    need(d['Id']==cid and d['Config']['Image']==IMAGE,'image')
    ports=d['HostConfig']['PortBindings']
    need(ports=={'5432/tcp':[{'HostIp':'127.0.0.1','HostPort':'5432'}]},'loopback')
    need(d['HostConfig']['NanoCpus']==500000000 and d['HostConfig']['Memory']==500000000 and d['HostConfig']['MemorySwap']==500000000,'resources')
    return cid
def pin_source(path,sha):
    p=Path(path).resolve()
    need(proc(['git','-C',str(p),'rev-parse','HEAD']).strip()==sha,'source_pin')
    need(not proc(['git','-C',str(p),'status','--porcelain']).strip(),'dirty_source')
    return p
def load_app(path):
    sys.path[:0]=[str(Path(path)/'rebuild'),str(Path(path)/'rebuild/tools')]
def state(private):
    need(private.is_dir() and not private.is_symlink(),'private_state')
    p=private/'state.private.json'
    need(p.is_file() and not p.is_symlink(),'private_state')
    d=json.loads(p.read_text())
    need(d['container']==os.environ['PG_CONTAINER'] and re.fullmatch('[0-9a-f]{32}',d['operation']) is not None,'owner')
    return d
def save_private(private,d):
    p=private/'state.private.json';p.write_bytes(json_bytes(d));p.chmod(0o600)
def base(private):
    return dict(host=HOST,hostaddr='127.0.0.1',port=5432,dbname='postgres',sslmode='verify-full',sslrootcert=str(private/'ca.pem'),connect_timeout=3,options='-c statement_timeout=45000 -c lock_timeout=5000 -c idle_in_transaction_session_timeout=60000')
def admin(private):
    import psycopg
    return psycopg.connect(**base(private),user='postgres',password=os.environ['PROFILE_ADMIN_PASSWORD'],autocommit=True)
def actor(private,d,who):
    import psycopg
    role='lajur_pilot_'+who.lower()
    return psycopg.connect(**base(private),user=role,password=d['passwords'][role])
def fingerprints(c):
    from psycopg import sql
    names=c.execute("SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur' AND c.relkind='r' ORDER BY c.relname").fetchall()
    rows={}
    for (n,) in names:
        rows[n]=c.execute(sql.SQL("SELECT count(*),md5(coalesce(string_agg(to_jsonb(t)::text,'|' ORDER BY to_jsonb(t)::text),'')) FROM lajur.{} t").format(sql.Identifier(n))).fetchone()
    return digest(json_bytes(rows))
def prepare(args):
    private,out=scope();actual_event();need(not private.exists() and not out.exists(),'no_prepare_retry')
    src=pin_source(args.schema_source,P98)
    need((args.tls_host,args.hostaddr,args.port)==(HOST,'127.0.0.1',5432),'endpoint')
    cid=owned_container();private.mkdir(mode=0o700);out.mkdir(mode=0o700)
    d=dict(container=cid,operation=uuid.uuid4().hex,prepared=False)
    save_private(private,d)
    script=r"""umask 077
mkdir /tmp/perf98-tls
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj '/CN=fixture-perf98.railway.internal' -addext 'basicConstraints=critical,CA:TRUE' -addext 'extendedKeyUsage=serverAuth' -addext 'subjectAltName=DNS:fixture-perf98.railway.internal' -keyout /tmp/perf98-tls/server.key -out /tmp/perf98-tls/server.crt >/dev/null 2>&1
printf '\nssl=on\nssl_cert_file=\047/tmp/perf98-tls/server.crt\047\nssl_key_file=\047/tmp/perf98-tls/server.key\047\n' >> "$PGDATA/postgresql.conf"
printf 'local all all trust\nhostssl all all 0.0.0.0/0 scram-sha-256\nhostnossl all all 0.0.0.0/0 reject\nhost all all ::/0 reject\n' > "$PGDATA/pg_hba.conf"
pg_ctl -D "$PGDATA" reload >/dev/null
"""
    docker('exec','--user','postgres',cid,'sh','-ec',script)
    docker('cp',cid+':/tmp/perf98-tls/server.crt',str(private/'ca.pem'))
    import psycopg
    for attempt in range(12):
        try:
            with admin(private) as c:need(c.pgconn.ssl_in_use,'tls')
            break
        except psycopg.OperationalError:
            if attempt==11:raise Held('tls_not_ready')
            time.sleep(.25)
    load_app(src)
    from app.pasang_pilot import install
    from migrasi_penjualan_utuh import APPROVED_ENTRY_ACL
    from purchasing69_source import predecessor
    passwords=[secrets.token_urlsafe(28) for _ in range(5)]
    with admin(private) as c:
        need(c.execute("SELECT current_database(),current_setting('server_version_num'),datcollate FROM pg_database WHERE datname=current_database()").fetchone()==('postgres','180007','en_US.utf8'),'database_version_locale')
        paths=src/'rebuild/migrations'
        install(c,passwords,*[(paths/n).read_bytes() for n in ['0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql']])
        c.execute('CREATE ROLE lajur_automation_executor NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
        with c.transaction():
            c.execute('SET LOCAL ROLE lajur_pilot_owner')
            c.execute('CREATE TABLE lajur.migrasi_modul(versi text PRIMARY KEY,sha256 text NOT NULL)')
        paths,rows=predecessor()
        for path,(version,sha) in zip(paths,rows,strict=True):
            need(digest(path.read_bytes())==sha,'migration_pin')
            with c.transaction():
                c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(path.read_text())
                c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(version,sha))
                if version.startswith('0056_'):
                    for q in APPROVED_ENTRY_ACL:c.execute(q)
        for name in ['purchasing69_source','purchasing70_source','purchasing71_source','physical72_source','payment_correction73_source','financial74_source']:
            mod=importlib.import_module(name)
            raw,marker,_,before=mod.assembled(purpose='fixture') if name=='financial74_source' else mod.assembled()
            need(c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi').fetchall()==[tuple(x) for x in before],'registry')
            with c.transaction():
                c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(raw)
                c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',marker)
        from app import financial_startup74 as schema
        need(schema.ready(c),'schema74')
        companies=c.execute('SELECT role_name,pengguna_id::text,perusahaan_id::text FROM lajur.prinsipal ORDER BY role_name').fetchall()
        need({r[0] for r in companies}=={'lajur_pilot_a','lajur_pilot_b'},'principals')
        d['passwords']=dict(zip(['lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b'],passwords[:3],strict=True))
        d['companies']={r[0][-1].upper():dict(actor=r[1],company=r[2]) for r in companies}
        d['tokens']={};d['csrf']=secrets.token_urlsafe(36)
        for who,p in d['companies'].items():
            token=secrets.token_urlsafe(36);d['tokens'][who]=token
            c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,now()+interval '1 hour')",(digest(token),p['actor'],p['company'],digest(d['csrf'])))
        d['jit']=c.execute('SHOW jit').fetchone()[0]=='on'
        d['pg_version_num']=180007
    save_private(private,d)
    from app import jurnal_umum
    roots={}
    for who in ('A','B'):
        with actor(private,d,who) as c:
            need(schema.ready(c),'tenant_schema74')
            c.execute('SELECT lajur.siapkan_akun_awal()')
            choices=c.execute("SELECT r.kode FROM lajur.rekening r WHERE r.aktif AND NOT EXISTS(SELECT FROM lajur.rekening child WHERE child.induk_kode=r.kode AND child.aktif) ORDER BY kode LIMIT 2").fetchall()
            need(len(choices)==2,'seed_accounts')
            for i in range(60):
                root=uuid.uuid5(uuid.NAMESPACE_URL,'lajur-perf98-'+who+'-'+str(i));roots.setdefault(who,[]).append(str(root))
                values=dict(tanggal='11-12-2026',nomor='',referensi='Synthetic performance '+who+' '+str(i),permintaan=str(uuid.uuid5(root,'request')),revisi='0',
                    baris=[dict(akun=choices[0][0],deskripsi='Synthetic debit',debit='100.00',kredit='0'),dict(akun=choices[1][0],deskripsi='Synthetic credit',debit='0',kredit='100.00')])
                jurnal_umum.store(c,root,values,'buat')
    for who in ('A','B'):
        with actor(private,d,who) as c:
            need(c.execute('SELECT count(*) FROM lajur.jurnal_manual').fetchone()==(60,),'seed_count')
            other='B' if who=='A' else 'A'
            need(c.execute('SELECT count(*) FROM lajur.jurnal_manual WHERE akar_id=%s',(roots[other][0],)).fetchone()==(0,),'tenant_isolation')
    with admin(private) as c:d['fingerprint_before']=fingerprints(c)
    d['prepared']=True;save_private(private,d)
def quantiles(xs):
    if not xs:return dict(n=0,p50_ms=None,p95_ms=None,p99_ms=None,max_ms=None)
    v=sorted(xs)
    def p(f):return v[max(0,math.ceil(f*len(v))-1)]
    return dict(n=len(v),p50_ms=p(.5),p95_ms=p(.95),p99_ms=p(.99),max_ms=v[-1])
def record_query(q,elapsed,role,fetch=False):
    t=TRACE.get()
    if t is not None:
        key=digest(q if isinstance(q,str) else str(q))
        t['queries'].append(dict(query_id=key,ms=elapsed,phase=PHASE.get(),role=role,fetch=fetch))
class Cursor:
    def __init__(self,c,role,query=None):self.c=c;self.role=role;self.query=query
    def _fetch(self,name,*args):
        start=time.perf_counter()
        try:return getattr(self.c,name)(*args)
        finally:
            t=TRACE.get()
            if t is not None:t['fetches'].append(dict(query_id=digest(self.query or 'cursor'),ms=(time.perf_counter()-start)*1000,phase=PHASE.get(),role=self.role))
    def fetchone(self):return self._fetch('fetchone')
    def fetchall(self):return self._fetch('fetchall')
    def fetchmany(self,*args):return self._fetch('fetchmany',*args)
    def __getattr__(self,k):return getattr(self.c,k)
    def execute(self,q,p=None,**kw):
        start=time.perf_counter()
        try:self.query=q if isinstance(q,str) else str(q);self.c.execute(q,p,**kw);return self
        finally:record_query(q,(time.perf_counter()-start)*1000,self.role)
    def __enter__(self):self.c.__enter__();return self
    def __exit__(self,*a):return self.c.__exit__(*a)
    def __iter__(self):return iter(self.c)
class Connection:
    def __init__(self,c,role):self.c=c;self.role=role
    def __getattr__(self,k):return getattr(self.c,k)
    def execute(self,q,p=None,**kw):
        start=time.perf_counter()
        try:return Cursor(self.c.execute(q,p,**kw),self.role,q if isinstance(q,str) else str(q))
        finally:record_query(q,(time.perf_counter()-start)*1000,self.role)
    def cursor(self,*a,**kw):return Cursor(self.c.cursor(*a,**kw),self.role)
    def __enter__(self):self.c.__enter__();return self
    def __exit__(self,*args):
        start=time.perf_counter()
        try:return self.c.__exit__(*args)
        finally:
            t=TRACE.get()
            if t is not None:t['closes'].append((time.perf_counter()-start)*1000)
    def close(self):
        start=time.perf_counter()
        try:return self.c.close()
        finally:
            t=TRACE.get()
            if t is not None:t['closes'].append((time.perf_counter()-start)*1000)
class TraceHTTP:
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        async def reply(m):
            t=TRACE.get()
            if t is not None:
                if m['type']=='http.response.start':t['http_status']=m['status']
                if m['type']=='http.response.body':
                    b=m.get('body',b'');now=(time.perf_counter()-t['start'])*1000
                    if b and t.get('first_chunk_ms') is None:t['first_chunk_ms']=now
                    if b'<main ' in b:t.setdefault('framework_ms',now)
                    if b'#loading-state,#page-scaffold{display:none}' in b:t['data_ms']=now
                    if b'Data belum dapat ditampilkan.' in b:t['held']=True
            await send(m)
        await self.app(scope,receive,reply)
def child(args):
    private,_=scope();actual_event();d=state(private);need(d['prepared'],'not_prepared')
    src=pin_source(args.source,P97 if args.variant==97 else P98);load_app(src)
    # All endpoint/principal secrets originate in the isolated fixture; no inherited app environment.
    os.environ.update(LAJUR_DB_HOST=HOST,LAJUR_DB_NAME='postgres',LAJUR_DB_USER='lajur_pilot_identity',LAJUR_DB_PASSWORD=d['passwords']['lajur_pilot_identity'],LAJUR_DB_CA=str(private/'ca.pem'),
        LAJUR_DB_SERVICE_ID='83038144-9a2f-47f7-9644-7346cea62ea6',RAILWAY_PROJECT_ID='5518c07b-e1c9-4876-ae5c-89ac304ca476',RAILWAY_ENVIRONMENT_ID='d88245f4-e0cc-4040-83ea-4ea6406ff50b',
        LAJUR_ROLE_PASSWORDS_JSON=json.dumps(d['passwords']),PGHOSTADDR='127.0.0.1',PGPORT='5432',LAJUR_PUBLIC_HOST='perf98-fixture.up.railway.app',LAJUR_CSRF_SECRET=secrets.token_hex(32))
    for name in ['LAJUR_JURNAL_MANUAL_ENABLED','LAJUR_POSTING_ENABLED','LAJUR_PRODUK_ENABLED','LAJUR_KONTAK_ENABLED','LAJUR_PERSEDIAAN_ENABLED','LAJUR_ASET_TETAP_ENABLED']:os.environ[name]='1'
    from app import db,web,jurnal_umum,jurnal_umum_web
    from app.main import app
    from app.read_snapshot95 import ReadSnapshot
    from app.health_catalogue import _key
    from starlette.testclient import TestClient
    original=db._connect
    def connect(role,password):
        start=time.perf_counter();c=original(role,password);t=TRACE.get()
        kind='identity' if role=='lajur_pilot_identity' else 'tenant'
        if t is not None:t['connects'].append(dict(ms=(time.perf_counter()-start)*1000,role=kind,at_ms=(start-t['start'])*1000))
        return Connection(c,kind)
    db._connect=connect
    def phase_wrapper(fn,name):
        def wrapped(*a,**kw):
            token=PHASE.set(name);start=time.perf_counter()
            try:
                result=fn(*a,**kw)
                t=TRACE.get()
                if t is not None and name in ('listing','general_listing'):t['row_count']=len(result)
                return result
            finally:
                t=TRACE.get()
                if t is not None:t['spans'].setdefault(name,[]).append((time.perf_counter()-start)*1000)
                PHASE.reset(token)
        return wrapped
    for obj,name,phase in [(web,'_session','session'),(web,'_principal','principal'),(jurnal_umum_web,'available','gate'),(jurnal_umum,'listing','read'),(jurnal_umum,'general_listing','read')]:
        setattr(obj,name,phase_wrapper(getattr(obj,name),phase))
    execute=ReadSnapshot.execute
    def cached(self,q,p=None,**kw):
        t=TRACE.get();hit=not kw and _key(q,p) in self.rows
        result=execute(self,q,p,**kw)
        if t is not None and hit:t['cache_hits']+=1
        return result
    ReadSnapshot.execute=cached
    client=TestClient(TraceHTTP(app),base_url='https://perf98-fixture.up.railway.app')
    samples=[]
    def sample(route,size,who,cache):
        t=dict(start=time.perf_counter(),queries=[],fetches=[],connects=[],closes=[],spans={},cache_hits=0,held=False)
        token=TRACE.set(t)
        try:
            response=client.get(route+'?per_page='+str(size),headers={'cookie':'lajur_session='+d['tokens'][who]+'; lajur_csrf='+d['csrf']},follow_redirects=False)
            need(response.status_code==t['http_status'],'http_trace')
        finally:TRACE.reset(token)
        t['total_ms']=(time.perf_counter()-t['start'])*1000;t.pop('start')
        t.update(variant=args.variant,block=args.block,route=route,page_size=size,tenant=who,cache=cache)
        success=t['http_status']==200 and not t['held'] and 'framework_ms'in t and 'data_ms'in t
        if route in PRIMARY:need(success,'primary_failed')
        t['measured']=success
        if success:t['framework_to_data_ms']=t['data_ms']-t['framework_ms']
        samples.append(t)
    try:
        sample(PRIMARY[0],20,'A','cold')
        for who in ('A','B'):
            for route in PRIMARY:
                sample(route,20,who,'primer')
                for _ in range(args.samples):sample(route,20,who,'warm')
            for size in (10,50):
                for route in PRIMARY[:2]:sample(route,size,who,'size_probe')
        for route in PANEL:sample(route,20,'A','panel')
    finally:client.close()
    target=private/('block-'+str(args.block)+'.private.json');target.write_bytes(json_bytes(samples));target.chmod(0o600)
def explain(args):
    private,_=scope();actual_event();d=state(private);need(d['prepared'],'not_prepared')
    src=pin_source(args.source,P98);load_app(src)
    from app import jurnal_umum,list_paging
    plans=[]
    token=list_paging._current.set(list_paging.Preferences(size=20))
    try:
        for who in ('A','B'):
            with actor(private,d,who) as c:
                c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
                for query in (jurnal_umum.LIST_SQL,jurnal_umum.GENERAL_SQL):
                    query=list_paging.sql(query)
                    need(re.match(r'^\s*(SELECT|WITH)\b',query) is not None and ';' not in query,'explain_read_only')
                    document=c.execute('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) '+query,(0,)).fetchone()[0][0]
                    plan=document['Plan'];jit=document.get('JIT',{})
                    plans.append(dict(variant=98,tenant=who,page_size=20,query_id=digest(query),planning_ms=document.get('Planning Time',0),execution_ms=document.get('Execution Time',0),actual_rows=plan.get('Actual Rows',0),shared_hit_blocks=plan.get('Shared Hit Blocks',0),shared_read_blocks=plan.get('Shared Read Blocks',0),jit_ms=jit.get('Timing',{}).get('Total',0),jit_functions=jit.get('Functions',0)))
    finally:list_paging._current.reset(token)
    path=private/'plans.private.json';path.write_bytes(json_bytes(plans));path.chmod(0o600)
def public_valid(value):
    """Strict metric schema: no free-text payload fields or SQL/credential strings."""
    enums={'status':{'pass','held','cleaned','absent'},'route':set(PRIMARY+PANEL),'tenant':{'A','B','ALL'},'cache':{'cold','primer','warm','size_probe','panel'},'role':{'identity','tenant'},'phase':{'session','principal','gate','read','other','connect_tls_auth','sql_execute','sql_fetch','close','total'},'error_code':{'profile_failed','fixture_failed','cleanup_failed'}}
    hashes={'source97','source98','fingerprint_before','fingerprint_after','query_id','source_sha','dependency_sha'}
    keys=set(enums)|hashes|{'n','p50_ms','p95_ms','p99_ms','max_ms','ms','total_ms','first_chunk_ms','framework_ms','data_ms','framework_to_data_ms','connect_ms','close_ms','sql_ms','phase_ms','fetch_ms','cache_hits','query_count','connection_count','post_framework_connections','variant','block','page_size','http_status','measured','held','tls','pg_version_num','jit','rows_per_tenant','cpu_limit','memory_bytes','schema_checks','unchanged','isolation','private_absent','database_stopped','summary','queries','cleanup','count','sample_count','versions','stages','row_count','plans','planning_ms','execution_ms','actual_rows','shared_hit_blocks','shared_read_blocks','jit_ms','jit_functions'}
    def walk(v,key=None):
        if isinstance(v,dict):
            need(all(k in keys for k in v),'public_key')
            for k,x in v.items():walk(x,k)
        elif isinstance(v,list):
            for x in v:walk(x,key)
        elif isinstance(v,str):
            if key in hashes:need(re.fullmatch('[0-9a-f]{40}|[0-9a-f]{64}',v) is not None,'public_hash')
            else:need(key in enums and v in enums[key],'public_string')
        else:need(v is None or isinstance(v,bool) or type(v) in (int,float) and math.isfinite(v) and abs(v)<1e15,'public_number')
    walk(value);need(len(json_bytes(value))<=5_000_000,'public_size')
    return value
def publish(out,name,value):
    need(name in FILES,'public_filename');public_valid(value)
    p=out/(name+'.tmp');p.write_bytes(json_bytes(value));p.replace(out/name)
def aggregate_samples(rows):
    groups={}
    for row in rows:
        key=tuple(row[k] for k in ('variant','route','tenant','cache','page_size'))
        groups.setdefault(key,[]).append(row)
        if row['cache']=='warm':
            combined=(row['variant'],row['route'],'ALL',row['cache'],row['page_size'])
            groups.setdefault(combined,[]).append(row)
    result=[]
    for key,found in sorted(groups.items()):
        good=[r for r in found if r.get('measured')]
        item=dict(zip(('variant','route','tenant','cache','page_size'),key,strict=True))
        item.update(sample_count=len(found),measured=len(good)==len(found),**quantiles([r['framework_to_data_ms']for r in good]))
        for field in ('query_count','connection_count','post_framework_connections','cache_hits'):
            item[field]=sum(r[field]for r in good)
        stages=[]
        for phase,field in [('connect_tls_auth','connect_ms'),('sql_execute','sql_ms'),('sql_fetch','fetch_ms'),('close','close_ms'),('total','total_ms')]:
            stages.append(dict(phase=phase,**quantiles([r[field]for r in good])))
        for phase in ('session','principal','gate','read'):
            values=[sum(t['ms']for t in r['stages']if t['phase']==phase)for r in good]
            stages.append(dict(phase=phase,**quantiles(values)))
        item['stages']=stages;result.append(item)
    return result
def artifact_budget(out):
    import io,zipfile
    paths=list(out.iterdir())
    need(all(p.name in FILES and p.is_file() and not p.is_symlink()for p in paths),'artifact')
    # 512KiB plaintext leaves ample room under the 1MiB retained-artifact cap.
    need(sum(p.stat().st_size for p in paths)<=512*1024,'artifact_budget')
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',compression=zipfile.ZIP_STORED)as archive:
        for p in paths:archive.writestr(p.name,p.read_bytes())
    need(len(b.getvalue())<=1024*1024,'artifact_budget')
def run(args):
    private,out=scope();actual_event();d=state(private);need(d['prepared'],'not_prepared');owned_container()
    need(args.page_sizes=='10,20,50' and args.block_order=='97,98,98,97' and args.primary_samples_per_block==5 and args.budget_seconds==600,'profile_bounds')
    sources={97:pin_source(args.source97,P97),98:pin_source(args.source98,P98)}
    need((sources[97]/'rebuild/requirements.txt').read_bytes()==(sources[98]/'rebuild/requirements.txt').read_bytes(),'dependency_delta')
    start=time.monotonic();all_rows=[];plans=[];failed=False
    try:
        for block,variant in enumerate((97,98,98,97)):
            remaining=600-(time.monotonic()-start);need(remaining>0,'budget')
            proc([sys.executable,'-B',str(Path(__file__).resolve()),'child','--source',str(sources[variant]),'--variant',str(variant),'--block',str(block),'--samples','5'],timeout=remaining)
            all_rows+=json.loads((private/('block-'+str(block)+'.private.json')).read_text())
        remaining=600-(time.monotonic()-start);need(remaining>0,'budget')
        proc([sys.executable,'-B',str(Path(__file__).resolve()),'explain','--source',str(sources[98])],timeout=remaining)
        plans=json.loads((private/'plans.private.json').read_text())
    except Exception:failed=True
    scalar=[];qgroups={}
    for t in all_rows:
        row={k:t[k] for k in ('variant','block','route','page_size','tenant','cache','http_status','measured','total_ms','first_chunk_ms','framework_ms','data_ms','framework_to_data_ms','cache_hits','row_count') if k in t}
        row.update(query_count=len(t['queries']),connection_count=len(t['connects']),connect_ms=sum(x['ms'] for x in t['connects']),close_ms=sum(t['closes']),sql_ms=sum(x['ms'] for x in t['queries']),
            post_framework_connections=sum(x['at_ms']>=t.get('framework_ms',float('inf')) for x in t['connects']))
        row['fetch_ms']=sum(x['ms'] for x in t['fetches'])
        row['stages']=[dict(phase=name,n=len(values),ms=sum(values)) for name,values in sorted(t['spans'].items())]
        scalar.append(row)
        for q in t['queries']:
            key=(t['variant'],q['query_id'],q['phase'],q['role'])
            qgroups.setdefault(key,[]).append(q['ms'])
    summary=aggregate_samples(scalar)
    with admin(private) as c:
        after=fingerprints(c)
    integrity=dict(status='pass' if after==d['fingerprint_before'] else 'held',fingerprint_before=d['fingerprint_before'],fingerprint_after=after,unchanged=after==d['fingerprint_before'],rows_per_tenant=60,isolation=True)
    publish(out,'integrity.json',integrity)
    publish(out,'metrics.json',dict(status='held' if failed or not integrity['unchanged'] else 'pass',source97=P97,source98=P98,dependency_sha=digest((sources[98]/'rebuild/requirements.txt').read_bytes()),pg_version_num=180007,jit=d['jit'],cpu_limit=.5,memory_bytes=500000000,summary=summary))
    publish(out,'query-metrics.json',dict(status='held' if failed else 'pass',plans=plans,queries=[dict(variant=v,query_id=q,phase=p,role=r,**quantiles(xs)) for (v,q,p,r),xs in sorted(qgroups.items())]))
    need(not failed and integrity['unchanged'],'profile_failed')
def cleanup(args):
    private,out=scope()
    if not private.exists():
        if out.exists():publish(out,'cleanup.json',dict(status='absent',private_absent=True,database_stopped=False))
        return
    d=state(private);cid=owned_container()
    # Only the verified ephemeral Actions service is stopped. No host service or arbitrary process.
    # Stopping PID1 can terminate docker-exec before it reports success.
    # A nonzero stop is accepted only after the exact owned container is stopped.
    stopped=subprocess.run(['docker','exec','--user','postgres',cid,'sh','-ec','pg_ctl -D "$PGDATA" -m fast -w stop >/dev/null'],capture_output=True,text=True,timeout=60)
    meta=json.loads(docker('inspect',cid))[0]
    need(meta['Id']==cid and meta['Config']['Image']==IMAGE and meta['State']['Running'] is False,'cleanup_failed')
    shutil.rmtree(private);need(not private.exists(),'cleanup_failed')
    publish(out,'cleanup.json',dict(status='cleaned',private_absent=True,database_stopped=True))
def validate_output(args):
    private,out=scope()
    need(not private.exists(),'cleanup_required')
    need((out/'cleanup.json').exists(),'cleanup_receipt')
    need(not any(p.name not in FILES for p in out.iterdir()),'extra_artifact')
    for p in out.iterdir():
        need(p.is_file() and not p.is_symlink() and p.stat().st_size<=5_000_000,'artifact')
        public_valid(json.loads(p.read_text()))
    artifact_budget(out)
    # A failed profile can publish safe diagnostics; it cannot become PASS.
def self_test(args):
    import unittest
    class Guards(unittest.TestCase):
        def test_environment_and_paths(self):
            with tempfile.TemporaryDirectory(prefix='lajur-perf98-guard-') as n:
                e=dict(GITHUB_ACTIONS='true',GITHUB_REPOSITORY='hadimulyautama/lajur',GITHUB_EVENT_NAME='pull_request',RUNNER_OS='Linux',PROFILE_SCOPE='LAJUR_SYNTHETIC_READ97_98',PG_CONTAINER='a'*64,RUNNER_TEMP=n,PROFILE_PRIVATE=n+'/lajur-perf98-private',PROFILE_OUT=n+'/lajur-perf98-public',BASE97=P97,BASE98=P98)
                self.assertEqual(scope(e)[0],Path(n)/'lajur-perf98-private')
                for k,v in [('GITHUB_ACTIONS','false'),('GITHUB_REPOSITORY','public/repo'),('GITHUB_EVENT_NAME','push'),('PROFILE_PRIVATE',n),('BASE98',P97),('PG_CONTAINER','x'),('LAJUR_DB_HOST','anything'),('PGHOST','anything'),('RAILWAY_SERVICE_ID','anything')]:
                    changed=dict(e);changed[k]=v
                    with self.assertRaises(Held):scope(changed)
        def test_exact_pr_event(self):
            event=dict(pull_request=dict(base=dict(sha=P98,ref='rilis/batch-pembelian-cloud98'),head=dict(sha='c'*40,repo=dict(full_name='hadimulyautama/lajur'))))
            event_guard(event)
            for position,key,value in [('base','sha',P97),('base','ref','main'),('head','sha','main')]:
                bad=json.loads(json.dumps(event));bad['pull_request'][position][key]=value
                with self.assertRaises(Held):event_guard(bad)
            bad=json.loads(json.dumps(event));bad['pull_request']['head']['repo']['full_name']='outside/fork'
            with self.assertRaises(Held):event_guard(bad)
        def test_quantiles(self):
            self.assertEqual(quantiles(list(range(1,101))),dict(n=100,p50_ms=50,p95_ms=95,p99_ms=99,max_ms=100))
            self.assertIsNone(quantiles([])['p95_ms'])
        def test_output_rejects_payloads(self):
            public_valid(dict(status='pass',query_id='a'*64,queries=[dict(ms=1.2,phase='gate',role='tenant')]))
            for data in [dict(password='secret'),dict(status='SELECT account FROM ledger'),dict(query_id='select'),dict(ms=float('nan')),dict(route='/not-scoped'),dict(ms={'password':'bad'})]:
                with self.assertRaises(Held):public_valid(data)
        def test_atomic_publish(self):
            with tempfile.TemporaryDirectory(prefix='lajur-perf98-output-') as n:
                p=Path(n)
                with self.assertRaises(Held):publish(p,'metrics.json',dict(token='bad'))
                self.assertEqual(list(p.iterdir()),[])
                publish(p,'metrics.json',dict(status='held',sample_count=0))
                self.assertEqual(json.loads((p/'metrics.json').read_text())['status'],'held')
        def test_trace_proxy_closes_on_error(self):
            class Raw:
                def execute(self,*a,**kw):return 'ok'
                def __enter__(self):return self
                def __exit__(self,*a):self.closed=True
            raw=Raw();t=dict(queries=[],closes=[]);token=TRACE.set(t)
            try:
                with self.assertRaises(ValueError):
                    with Connection(raw,'tenant') as c:c.execute('SELECT synthetic');raise ValueError()
            finally:TRACE.reset(token)
            self.assertTrue(raw.closed);self.assertEqual(len(t['closes']),1)
            self.assertNotIn('synthetic',json.dumps(t));self.assertEqual(len(t['queries']),1)
        def test_stream_phase_and_error_detection(self):
            async def fake(scope,receive,send):
                await send(dict(type='http.response.start',status=200,headers=[]))
                await send(dict(type='http.response.body',body=b'<main id="main-content">',more_body=True))
                await send(dict(type='http.response.body',body=b'<style>#loading-state,#page-scaffold{display:none}</style>fixture',more_body=False))
            async def consume(message):pass
            t=dict(start=time.perf_counter(),held=False)
            token=TRACE.set(t)
            try:asyncio.run(TraceHTTP(fake)({},None,consume))
            finally:TRACE.reset(token)
            self.assertEqual(t['http_status'],200)
            self.assertGreaterEqual(t['data_ms'],t['framework_ms'])
            self.assertFalse(t['held'])
        def test_real_testclient_thread_context(self):
            from starlette.testclient import TestClient
            import anyio
            async def fake(scope,receive,send):
                await send(dict(type='http.response.start',status=200,headers=[]))
                await send(dict(type='http.response.body',body=b'<main id="main-content">',more_body=True))
                await anyio.to_thread.run_sync(lambda:record_query('SELECT synthetic worker',1.0,'tenant'))
                await send(dict(type='http.response.body',body=b'<style>#loading-state,#page-scaffold{display:none}</style>fixture',more_body=False))
            t=dict(start=time.perf_counter(),held=False,queries=[]);token=TRACE.set(t)
            try:
                client=TestClient(TraceHTTP(fake))
                try:self.assertEqual(client.get('/').status_code,200)
                finally:client.close()
            finally:TRACE.reset(token)
            self.assertEqual(len(t['queries']),1)
            self.assertGreaterEqual(t['data_ms'],t['framework_ms'])
        def test_cleanup_owned_paths_only_mock_container(self):
            from unittest.mock import patch
            with tempfile.TemporaryDirectory(prefix='lajur-perf98-clean-') as n:
                root=Path(n);private=root/'lajur-perf98-private';out=root/'lajur-perf98-public';private.mkdir();out.mkdir()
                keep=root/'unrelated';keep.write_text('keep')
                cid='a'*64;save_private(private,dict(container=cid,operation='b'*32))
                with patch.dict(os.environ,{'PG_CONTAINER':cid}),patch(__name__+'.scope',return_value=(private,out)),patch(__name__+'.owned_container',return_value=cid),patch(__name__+'.docker',return_value=json.dumps([dict(Id=cid,Config=dict(Image=IMAGE),State=dict(Running=False))])) as cmd,patch(__name__+'.subprocess.run') as stop:
                    cleanup(None)
                    self.assertEqual(cmd.call_count,1)
                self.assertFalse(private.exists());self.assertEqual(keep.read_text(),'keep')
                self.assertTrue(json.loads((out/'cleanup.json').read_text())['private_absent'])
        def test_cleanup_refuses_running_container(self):
            from unittest.mock import patch
            with tempfile.TemporaryDirectory(prefix='lajur-perf98-clean-') as n:
                root=Path(n);private=root/'lajur-perf98-private';out=root/'lajur-perf98-public';private.mkdir();out.mkdir()
                cid='a'*64;save_private(private,dict(container=cid,operation='b'*32))
                with patch.dict(os.environ,{'PG_CONTAINER':cid}),patch(__name__+'.scope',return_value=(private,out)),patch(__name__+'.owned_container',return_value=cid),patch(__name__+'.docker',return_value=json.dumps([dict(Id=cid,Config=dict(Image=IMAGE),State=dict(Running=True))])),patch(__name__+'.subprocess.run'):
                    with self.assertRaises(Held):cleanup(None)
                self.assertTrue(private.exists());self.assertFalse((out/'cleanup.json').exists())
        def test_symlink_private_path_rejected(self):
            with tempfile.TemporaryDirectory(prefix='lajur-perf98-link-') as n:
                root=Path(n);(root/'target').mkdir();(root/'lajur-perf98-private').symlink_to(root/'target',target_is_directory=True)
                e=dict(GITHUB_ACTIONS='true',GITHUB_REPOSITORY='hadimulyautama/lajur',GITHUB_EVENT_NAME='pull_request',RUNNER_OS='Linux',PROFILE_SCOPE='LAJUR_SYNTHETIC_READ97_98',PG_CONTAINER='a'*64,RUNNER_TEMP=n,PROFILE_PRIVATE=n+'/lajur-perf98-private',PROFILE_OUT=n+'/lajur-perf98-public',BASE97=P97,BASE98=P98)
                with self.assertRaises(Held):scope(e)
    suite=unittest.TestSuite(Guards(name)for name in ['test_cleanup_owned_paths_only_mock_container','test_cleanup_refuses_running_container']) if args.command=='self-test-cleanup' else unittest.defaultTestLoader.loadTestsFromTestCase(Guards)
    result=unittest.TextTestRunner(stream=sys.stderr,verbosity=1).run(suite)
    need(result.wasSuccessful(),'guard_tests')
    print(json.dumps(dict(status='pass',count=result.testsRun)))
def self_test_storage(args):
    import unittest
    class StorageDelta(unittest.TestCase):
        def test_aggregation_has_no_request_rows(self):
            row=dict(variant=98,route='/jurnal-umum',tenant='A',cache='warm',page_size=20,measured=True,framework_to_data_ms=10,query_count=2,connection_count=6,post_framework_connections=6,cache_hits=1,connect_ms=2,sql_ms=5,fetch_ms=1,close_ms=1,total_ms=11,stages=[dict(phase='gate',n=1,ms=4)])
            report=dict(status='pass',summary=aggregate_samples([row,dict(row,framework_to_data_ms=20)]))
            public_valid(report)
            self.assertNotIn('samples',report)
            self.assertEqual([x['n']for x in report['summary']],[2,2])
            self.assertEqual(report['summary'][0]['p50_ms'],10)
            with self.assertRaises(Held):public_valid(dict(samples=[row]))
        def test_exact_budget_fail_closed(self):
            with tempfile.TemporaryDirectory(prefix='lajur-perf98-size-')as n:
                out=Path(n);(out/'metrics.json').write_bytes(b'0'*(512*1024));artifact_budget(out)
                (out/'cleanup.json').write_bytes(b'0')
                with self.assertRaises(Held):artifact_budget(out)
        def test_budget_rejects_extra_or_symlink(self):
            with tempfile.TemporaryDirectory(prefix='lajur-perf98-size-')as n:
                out=Path(n);(out/'not-allowed').write_bytes(b'0')
                with self.assertRaises(Held):artifact_budget(out)
                (out/'not-allowed').unlink();(out/'metrics.json').symlink_to('/dev/null')
                with self.assertRaises(Held):artifact_budget(out)
    result=unittest.TextTestRunner(stream=sys.stderr,verbosity=1).run(unittest.defaultTestLoader.loadTestsFromTestCase(StorageDelta))
    need(result.wasSuccessful(),'storage_delta_tests');print(json.dumps(dict(status='pass',count=result.testsRun)))
def main():
    p=argparse.ArgumentParser();s=p.add_subparsers(dest='command',required=True)
    a=s.add_parser('prepare');a.add_argument('--schema-source',required=True);a.add_argument('--tls-host',required=True);a.add_argument('--hostaddr',required=True);a.add_argument('--port',required=True,type=int)
    a=s.add_parser('run');a.add_argument('--source97',required=True);a.add_argument('--source98',required=True);a.add_argument('--page-sizes',required=True);a.add_argument('--block-order',required=True);a.add_argument('--primary-samples-per-block',required=True,type=int);a.add_argument('--budget-seconds',required=True,type=int)
    a=s.add_parser('child');a.add_argument('--source',required=True);a.add_argument('--variant',choices=[97,98],type=int,required=True);a.add_argument('--block',choices=range(4),type=int,required=True);a.add_argument('--samples',choices=[5],type=int,required=True)
    a=s.add_parser('explain');a.add_argument('--source',required=True)
    for name in ('cleanup','validate-output','self-test','self-test-storage','self-test-cleanup'):s.add_parser(name)
    args=p.parse_args();fn={'prepare':prepare,'run':run,'child':child,'explain':explain,'cleanup':cleanup,'validate-output':validate_output,'self-test':self_test,'self-test-storage':self_test_storage,'self-test-cleanup':self_test}[args.command]
    try:fn(args)
    except Exception as error:
        reason=str(error) if isinstance(error,Held) and re.fullmatch('[a-z0-9_]+',str(error)) else 'driver_error'
        raise SystemExit('Scoped synthetic profiler held: '+args.command+': '+reason) from None
if __name__=='__main__':main()
