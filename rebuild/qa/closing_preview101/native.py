"""Scoped Actions PG18.7/Rust proof. No hosted endpoints, cookies or data."""
from __future__ import annotations
import asyncio,base64,hashlib,http.client,importlib.util,json,os,secrets,shutil,subprocess,sys,tempfile,time,traceback
from datetime import date
from pathlib import Path
from uuid import uuid4
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'rebuild'),str(ROOT/'rebuild/tools'),str(ROOT/'rebuild/qa/worker100')]
BASE='7c6724f9d69ab37637db5e92a1d8c8fa7583ba48'
FOUNDATION='07600ba7bf51844e28fda54996436843305de028'
DB='lajur_closing_preview_fixture'
report={'base':BASE,'foundation':FOUNDATION,'scope':'read-only preview; managed synthetic PG service only','full_ci':False,'checks':[],'reused':{'run':48943889466,'rust':15,'react':5,'ingress':5,'scope':'exact backend/ingress/tests; UI change only generated bootstrap type, verified by workflow'}}
def check(name,condition,**data):
    assert condition,name
    report['checks'].append(dict(name=name,status='PASS',**data));print('PASS '+name,flush=True)
def load_foundation():
    path=ROOT/'qa-foundation/rebuild/qa/period101/period_automation.py'
    actual=subprocess.check_output(['git','-C',str(ROOT/'qa-foundation'),'rev-parse','HEAD'],text=True).strip()
    assert actual==FOUNDATION
    spec=importlib.util.spec_from_file_location('period_foundation',path);q=importlib.util.module_from_spec(spec);spec.loader.exec_module(q)
    q.ROOT=ROOT/'rebuild' # only source locator; exact installer/business SQL and pins unchanged
    return q
q=load_foundation()
def fixture_tls(cid,private):
    # The old metadata-only fixture used one CA:TRUE cert as server+root.
    # Native Rust/WebPKI requires a separate CA and CA:FALSE server leaf.
    run=q.fixture.command;ca=private/'ca.pem';root_key=private/'ca.key'
    key=private/'server.key';csr=private/'server.csr';leaf=private/'server.pem';ext=private/'server.ext'
    run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-sha256','-subj','/CN=ClosingPreview synthetic root','-addext','basicConstraints=critical,CA:TRUE','-addext','keyUsage=critical,keyCertSign,cRLSign','-keyout',str(root_key),'-out',str(ca)])
    run(['openssl','req','-new','-newkey','rsa:2048','-nodes','-sha256','-subj','/CN='+q.fixture.HOST,'-keyout',str(key),'-out',str(csr)])
    ext.write_text('basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:'+q.fixture.HOST+'\nsubjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid,issuer\n')
    run(['openssl','x509','-req','-in',str(csr),'-CA',str(ca),'-CAkey',str(root_key),'-CAcreateserial','-days','1','-sha256','-extfile',str(ext),'-out',str(leaf)])
    run(['openssl','verify','-CAfile',str(ca),'-verify_hostname',q.fixture.HOST,str(leaf)])
    leaf_info=run(['openssl','x509','-in',str(leaf),'-noout','-text'])
    assert 'CA:FALSE'in leaf_info and 'DNS:'+q.fixture.HOST in leaf_info
    run(['docker','cp',str(leaf),cid+':/tmp/closing-preview-server.crt'])
    run(['docker','cp',str(key),cid+':/tmp/closing-preview-server.key'])
    run(['docker','exec','--user','0',cid,'sh','-ec','chown postgres:postgres /tmp/closing-preview-server.key /tmp/closing-preview-server.crt; chmod 600 /tmp/closing-preview-server.key'])
    with psycopg.connect(host='127.0.0.1',port=5432,user='postgres',dbname='postgres',password=os.environ['FIXTURE_ADMIN_PASSWORD'],autocommit=True)as c:
        c.execute("ALTER SYSTEM SET ssl_cert_file='/tmp/closing-preview-server.crt'")
        c.execute("ALTER SYSTEM SET ssl_key_file='/tmp/closing-preview-server.key'")
        c.execute('ALTER SYSTEM SET ssl=on');c.execute('SELECT pg_reload_conf()')
    for attempt in range(12):
        try:
            with psycopg.connect(**q.fixture.parameters(ca,'postgres',os.environ['FIXTURE_ADMIN_PASSWORD']))as c:assert c.pgconn.ssl_in_use
            break
        except psycopg.OperationalError:
            if attempt==11:raise
            time.sleep(.25)
    report['fixture_tls_profile']={'distinct_ca_and_server_leaf':True,'leaf_ca':False,'hostname_verified':True,'tls_verification_disabled':False,'production_changed':False,'cause_reference':48945829809}
    return ca

def clone_connect(role='postgres'):
    args=q.fixture.parameters(q.ca,role,q.passwords[role]);args['dbname']=DB
    c=psycopg.connect(**args,autocommit=True);assert c.pgconn.ssl_in_use;return c

def fingerprint():
    with clone_connect()as c:
        return c.execute("SELECT md5(coalesce(string_agg(x::text,''ORDER BY x::text),''))FROM(SELECT to_jsonb(j)x FROM lajur.jurnal j UNION ALL SELECT to_jsonb(b)FROM lajur.baris_jurnal b UNION ALL SELECT to_jsonb(a)FROM lajur.audit_posting a)s").fetchone()[0]

def request(port,target,authorization=None,method='GET'):
    c=http.client.HTTPConnection('127.0.0.1',port,timeout=12)
    try:
        c.request(method,target,headers={'Authorization':authorization}if authorization else{})
        r=c.getresponse();raw=r.read(1048577);assert len(raw)<=1048576
        try:body=json.loads(raw)
        except ValueError:body={'non_json':True}
        return r.status,body,r.getheader('cache-control')
    finally:c.close()

def settlement_checks(port,target,auth,held):
    # Only fixture administration reopens its period; application has no close writer.
    with clone_connect()as c:c.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s AND awal=%s',(q.companies['lajur_pilot_a'],q.today.replace(day=1)))
    before=fingerprint()
    with clone_connect(q.systems['lajur_pilot_a']['role'])as c:
        result=c.execute('SELECT lajur.jalankan_pengakuan41(%s,1,1,%s)',(held,uuid4())).fetchone()[0]
    check('canonical retry respects fresh five-minute cooldown',result['jenis']=='menunggu_ulang'and fingerprint()==before)
    async def settle():
        from app import jadwal_runner as engine
        async def transport(role=None):
            role=role or'lajur_pilot_identity'
            assert role=='lajur_pilot_identity'or role in [v['role']for v in q.systems.values()]
            args=q.fixture.parameters(q.ca,role,q.passwords[role]);args['dbname']=DB
            args['options']='-c statement_timeout=4000 -c lock_timeout=1000 -c idle_in_transaction_session_timeout=5000'
            c=await psycopg.AsyncConnection.connect(**args);assert c.pgconn.ssl_in_use;return c
        deadline=time.monotonic()+330
        while True:
            with clone_connect('lajur_pilot_a')as observer:
                remaining=observer.execute("SELECT greatest(0,extract(epoch FROM(max(waktu)+interval'5 minutes'-clock_timestamp())))FROM lajur.pengakuan_biaya_dimuka WHERE akar_id=%s AND jenis='gagal'",(held,)).fetchone()[0]
            if remaining<=0:break
            assert time.monotonic()<deadline,'Real cooldown did not expire; never alter receipt/clock'
            print('WAIT legitimate source cooldown '+str(round(float(remaining)))+'s',flush=True)
            await asyncio.sleep(min(30,float(remaining)+.1))
        result=await engine.tick(engine.State(),asyncio.Event(),importlib.import_module('app.biaya_dimuka_runner').spec(),connect=transport)
        report['settlement_worker']=result
        check('real System worker settles original held December after cooldown',result['selected']==1 and result['committed']==1 and result['failed']==0 and not(result['errors']or result['timed_out']or result.get('health_errors')))
    import importlib
    asyncio.run(settle())
    with clone_connect('lajur_pilot_a')as c:
        rows=c.execute("SELECT ordinal,tanggal,permintaan_id,jurnal_id FROM lajur.pengakuan_biaya_dimuka WHERE akar_id=%s AND jenis='berhasil'",(held,)).fetchall()
        check('one canonical success preserves original ordinal and book date',len(rows)==1 and rows[0][0:2]==(1,q.today)and rows[0][3]is not None)
        replay=rows[0][2]
    status,body,_=request(port,target,auth('lajur_pilot_a',target));check('settled December clears from new preview',status==200 and body['snapshot']['total_outstanding']==0)
    after=fingerprint()
    with clone_connect(q.systems['lajur_pilot_a']['role'])as c:c.execute('SELECT lajur.jalankan_pengakuan41(%s,1,1,%s)',(held,replay))
    status,_,_=request(port,target,auth('lajur_pilot_a',target));check('receipt and read replay cannot duplicate posting',status==200 and fingerprint()==after)
    with clone_connect()as c:
        sums=c.execute('SELECT sum(b.debit),sum(b.kredit),count(DISTINCT j.id)FROM lajur.jurnal j JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)').fetchone()
        check('final canonical journals balanced',sums[0]==sums[1],journal_count=sums[2])

def main():
    assert sys.argv[1:]in([],['--settlement-only'])
    settlement_only=bool(sys.argv[1:]);report['mode']='settlement-only'if settlement_only else'full-native-delta'
    if settlement_only:report['reused_native']={'run':48946466964,'scope':'AC cooldown API, SQL projection, tenant/filters/UTC boundary/read-only passed; only unresolved positive settlement runs now','backend_unchanged':True}
    cid,out=q.scope();out.mkdir();private=Path(tempfile.mkdtemp(prefix='closing-preview101-'));process=None
    report['head']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip();report['fixture_db']=DB;report['positive_due_asset']='NOT VERIFIED on guard74; valid nol contract is covered by Rust use-case tests only'
    try:
        q.passwords['postgres']=os.environ['FIXTURE_ADMIN_PASSWORD'];q.ca=fixture_tls(cid,private);q.install();q.prepare_worker_periods()
        assert q.today.year==2026 and q.today.month==12,'Acceptance fixture requires real December, no clock override'
        held=future=settled=None
        with q.connect('lajur_pilot_a')as c:
            held=q.create_prepaid(c,str(q.today),10000)
            future=uuid4();payload=dict(tanggal=str(q.today),mulai='2027-01-12',jumlah_bulan=2,nilai=10000,akun_aset='1400',akun_beban='5300',rekening_bayar='1110',referensi='Synthetic preview future')
            c.execute("SELECT lajur.simpan_biaya_dimuka40(%s,0,%s,'buat',%s,'{}'::uuid[],NULL)",(future,uuid4(),Jsonb(payload)))
        with q.connect('lajur_pilot_b')as c:settled=q.create_prepaid(c,str(q.today),12000)
        q.set_period(q.today.month,False)
        tick=asyncio.run(q.worker('biaya_dimuka_runner'))
        check('real worker December failure and other-tenant completion',tick['selected']==2 and tick['failed']==1 and tick['committed']==1 and tick['health_updates']==2)
        with q.connect(q.systems['lajur_pilot_a']['role'])as c:
            queue=c.execute('SELECT * FROM lajur.biaya_dimuka_jatuh_tempo41(%s,%s)',(5,[])).fetchall()
        with q.connect('lajur_pilot_a')as observer:
            receipt=observer.execute('SELECT jenis,tanggal,waktu FROM lajur.pengakuan_biaya_dimuka WHERE akar_id=%s',(held,)).fetchone()
            age=observer.execute('SELECT extract(epoch FROM(clock_timestamp()-%s))',(receipt[2],)).fetchone()[0]
            check('fresh cooldown with empty executable queue',not queue and receipt[0]=='gagal'and receipt[1]==q.today and 0<=age<300)
        # Rust requires a genuine dedicated fixture DB name, never fake Railway IDs.
        with q.connect()as c:c.execute(sql.SQL('CREATE DATABASE {} TEMPLATE postgres').format(sql.Identifier(DB)))
        with clone_connect()as c:
            c.execute(sql.SQL('REVOKE CONNECT ON DATABASE {} FROM PUBLIC').format(sql.Identifier(DB)))
            for role in ['lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b',*(x['role']for x in q.systems.values())]:
                c.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(sql.Identifier(DB),sql.Identifier(role)))
        if not settlement_only:
            with clone_connect()as c:
                tz=c.execute("SELECT(t AT TIME ZONE'Asia/Jakarta')::date::text FROM unnest(ARRAY['2026-12-31 16:59:00+00'::timestamptz,'2026-12-31 17:00:00+00'])t").fetchall()
                check('Asia Jakarta December January UTC boundary',tz==[('2026-12-31',),('2027-01-01',)])
            params={'company_id':str(q.companies['lajur_pilot_a']),'from':'2026-12-01','to':'2026-12-31','page':1,'account_page':1,'per_page':20}
            query=(ROOT/'backend/src/persistence/dao/closing_preview.sql').read_text()
            with clone_connect('lajur_pilot_a')as c:
                count=query.count('$1');projected=c.execute(query.replace('$1','%s'),tuple(Jsonb(params)for _ in range(count))).fetchone()[0]
                check('canonical SQL identifies held December, excludes future January',projected['total_outstanding']==1 and projected['outstanding'][0]['document_id']==str(held))
                report['canonical_projection_diagnostic']={k:projected[k]for k in ['from','to','cutoff','server_business_day','opening_minor','debit_minor','credit_minor','ending_minor','invalid_journal_count']}
                report['canonical_projection_diagnostic']['registry_matches']=c.execute("SELECT lajur.registri_inti_keuangan74()='71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206'").fetchone()[0]
        from app.internal_channel import Producer,ServerIdentity,encode
        key=secrets.token_bytes(32);boot=secrets.token_hex(16);port=18632
        env={k:v for k,v in os.environ.items()if not k.startswith(('PG','LAJUR_','RAILWAY_'))}
        credentials={r:q.passwords[r]for r in ['lajur_pilot_a','lajur_pilot_b']}
        env.update(LAJUR_DB_HOST=q.fixture.HOST,LAJUR_DB_NAME=DB,LAJUR_DB_CA=str(q.ca),LAJUR_ROLE_PASSWORDS_JSON=json.dumps(credentials),LAJUR_INTERNAL_KEY=encode(key),LAJUR_INTERNAL_BOOT=boot,LAJUR_RECEIVING_INTERNAL_PORT=str(port))
        process=subprocess.Popen([str(ROOT/'backend/target/debug/lajur-api')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        producer=Producer(key,boot)
        def auth(role,target):
            with clone_connect(role)as c:oid=c.execute('SELECT oid::bigint FROM pg_roles WHERE rolname=current_user').fetchone()[0]
            identity=ServerIdentity(str(q.actors[role]),str(q.companies[role]),role,oid,int(time.time()*1000)+60000)
            return producer.sign(identity,'GET',target,b'','',str(uuid4()))
        target='/api/v1/accounting/closing-preview/snapshot?period=2026-12'
        until=time.monotonic()+8
        while True:
            try:status,body,_=request(port,target)
            except OSError:
                if time.monotonic()>=until:raise
                if process.poll()is not None:raise AssertionError('Rust process stopped before readiness')
                time.sleep(.1);continue
            check('unsigned native entry point denied',status==403);break
        if not settlement_only:
            before=fingerprint();status,body,cache=request(port,target,auth('lajur_pilot_a',target))
            report['native_response_diagnostic']={'status':status,'code':body.get('code'),'message':body.get('message'),'fields':body.get('fields'),'cache':cache}
            print('NATIVE RESPONSE '+json.dumps(report['native_response_diagnostic']),flush=True)
            if status!=200:
                existing='/api/v1/purchasing/receiving/orders'
                other_status,other_body,_=request(port,existing,auth('lajur_pilot_a',existing))
                report['existing_read_diagnostic']={'status':other_status,'code':other_body.get('code'),'message':other_body.get('message')}
                print('EXISTING READ '+json.dumps(report['existing_read_diagnostic']),flush=True)
            check('AC CLOSE READY COOLDOWN through native Rust API',status==200 and body['snapshot']['total_outstanding']==1 and body['snapshot']['outstanding'][0]['document_id']==str(held) and not body['closing_available']and cache=='no-store',http=status)
            check('posted ledger and unresolved classification remain explicit',body['snapshot']['debit_minor']==body['snapshot']['credit_minor']and body['snapshot']['ending_minor']=='0'and body['classification']['unresolved']==body['snapshot']['journal_count'])
            status,b,_=request(port,target,auth('lajur_pilot_b',target))
            check('other company cannot see held December obligation',status==200 and b['snapshot']['total_outstanding']==0 and b['snapshot']['company_id']==str(q.companies['lajur_pilot_b']))
            for suffix in ['&company_id='+str(q.companies['lajur_pilot_b']),'&as_of=2027-01-01','&action=close','&per_page=15']:
                t=target+suffix;status,_,_=request(port,t,auth('lajur_pilot_a',t));check('reject forged context or invalid filter '+suffix.split('=')[0],status==422)
            t='/api/v1/accounting/closing-preview/snapshot?period=2027-01';status,_,_=request(port,t,auth('lajur_pilot_a',t));check('future period cannot be declared complete',status==422)
            check('read requests do not alter ledger or audit',fingerprint()==before)
        settlement_checks(port,target,auth,held)
        report['status']='VERIFIED';report['scope_limits']=['No Beta or production access','No complete close/reopen or closing-journal capability','Positive-due asset guard74 not claimed','HTTP API proof, not authenticated browser proof']
    except BaseException as exc:
        report['status']='FAILED';report['failure_type']=type(exc).__name__
        traceback.print_exc();raise
    finally:
        if process is not None:
            process.terminate()
            try:process.communicate(timeout=4)
            except subprocess.TimeoutExpired:process.kill();process.communicate(timeout=2)
        q.passwords.clear();shutil.rmtree(private)
        report['cleanup']={'private_tls_removed':not private.exists(),'rust_stopped':process is None or process.poll()is not None,'database':'owned Actions service removed in always cleanup'}
        (out/'closing-preview.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
