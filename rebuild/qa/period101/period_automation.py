"""Actions-service-only period/automation delta. Never connects to hosted DBs."""
from __future__ import annotations
import asyncio,calendar,hashlib,importlib,json,os,secrets,shutil,subprocess,sys,tempfile,time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/'tools'),str(ROOT/'qa/worker100')]
import psycopg
from psycopg.types.json import Jsonb
from psycopg import sql
import profile_worker as fixture
BASE='7c6724f9d69ab37637db5e92a1d8c8fa7583ba48'
SOCKET='/tmp/lajur-period101-socket'
report={'base':BASE,'scope':'Synthetic period and real worker delta; not a new closing UI','checks':[],
        'reused_eight_numeric_oracles':True,'full_ci':False,'hosted_business_writes':False}
passwords={};ca=None;today=None;companies={};actors={};systems={}
def check(name,condition,**data):
    assert condition,name
    report['checks'].append({'name':name,'status':'PASS',**data})
    print('PASS '+name,flush=True)
def scope():
    assert os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
    assert os.environ.get('GITHUB_EVENT_NAME')=='pull_request' and os.environ.get('PERIOD_QA_SCOPE')=='SYNTHETIC_PERIOD_ONLY'
    assert not any(k.startswith(('RAILWAY_','LAJUR_'))for k in os.environ)
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())['pull_request']
    assert event['base']['sha']==BASE and event['head']['repo']['full_name']=='hadimulyautama/lajur'
    import re
    cid=os.environ['PG_CONTAINER'];assert re.fullmatch('[0-9a-f]{64}',cid)
    info=json.loads(fixture.command(['docker','inspect',cid]))[0]
    assert info['Config']['Image']==fixture.IMAGE
    assert info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
    mounts=info['Mounts'];assert any(m['Source']==SOCKET and m['Destination']=='/var/run/postgresql'for m in mounts)
    out=Path(os.environ['PERIOD_OUT']).resolve();assert out.parent==Path(os.environ['RUNNER_TEMP']).resolve()and out.name=='period101-public' and not out.exists()
    return cid,out

def connect(role='postgres',*,autocommit=True,socket=False):
    args=fixture.parameters(ca,role,passwords[role])
    if socket:
        assert role=='postgres';args={'host':SOCKET,'user':role,'dbname':'postgres','password':passwords[role],'connect_timeout':3}
    c=psycopg.connect(**args,autocommit=autocommit)
    assert c.info.user==role
    if not socket:assert c.pgconn.ssl_in_use
    return c

def install():
    from app.pasang_pilot import install as pilot
    from migrasi_penjualan_utuh import APPROVED_ENTRY_ACL
    from purchasing69_source import predecessor
    roles=['lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b','web_login_a','web_login_b']
    generated=[secrets.token_urlsafe(36)for _ in roles];passwords.update(zip(roles,generated))
    migrations=ROOT/'migrations'
    with connect()as c:
        check('PG18.7 TLS exact',c.execute('SHOW server_version_num').fetchone()==('180007',))
        pilot(c,generated,*[(migrations/n).read_bytes()for n in ['0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql']])
        c.execute('CREATE ROLE lajur_automation_executor NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
        with c.transaction():
            c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('CREATE TABLE lajur.migrasi_modul(versi text PRIMARY KEY,sha256 text NOT NULL)')
        paths,rows=predecessor()
        for p,row in zip(paths,rows,strict=True):
            assert fixture.digest(p.read_bytes())==row[1]
            with c.transaction():
                c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(p.read_text());c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',row)
                if row[0].startswith('0056_'):
                    for q in APPROVED_ENTRY_ACL:c.execute(q)
        for name in ['purchasing69_source','purchasing70_source','purchasing71_source','physical72_source','payment_correction73_source','financial74_source']:
            m=importlib.import_module(name);raw,marker,_,before=m.assembled(purpose='fixture')if name=='financial74_source'else m.assembled()
            assert c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi').fetchall()==[tuple(x)for x in before]
            with c.transaction():
                c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(raw);c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',marker)
    with connect('lajur_pilot_identity')as c:
        from app import financial_startup74
        check('native schema74 contract unchanged',financial_startup74.ready(c))
    from provision_eksekutor_perusahaan import provision
    for role in ['lajur_pilot_a','lajur_pilot_b']:
        with connect(role)as c:
            actor,company=c.execute('SELECT * FROM lajur.konteks()').fetchone();actors[role]=actor;companies[role]=company
            c.execute('SELECT lajur.siapkan_akun_awal()')
        secret=secrets.token_urlsafe(40)
        # Existing operator helper requires genuine admin Unix transport. The
        # socket is furnished by the Actions managed service, never this executor.
        with connect(socket=True)as c:
            assert c.execute('SELECT inet_server_addr()IS NULL').fetchone()==(True,)
            binding=provision(c,company,secret,enable=True)
        systems[role]=binding;passwords[binding['role']]=secret
    check('two genuine provisioned System logins',len(systems)==2)

def draft(c,amount=10000):
    actor,company=c.execute('SELECT * FROM lajur.konteks()').fetchone();d=uuid4()
    c.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,%s,%s)',(d,company,actor,'Period101 synthetic',Jsonb([dict(akun='1110',debit=amount,kredit=0),dict(akun='3100',debit=0,kredit=amount)])))
    return d
POST='SELECT lajur.posting_draf(%s,1,%s,%s)'
def fingerprint():
    with connect()as c:
        return c.execute("SELECT coalesce(md5(string_agg(x::text,''ORDER BY x::text)),'')FROM(SELECT to_jsonb(j)x FROM lajur.jurnal j UNION ALL SELECT to_jsonb(b)FROM lajur.baris_jurnal b UNION ALL SELECT to_jsonb(a)FROM lajur.audit_posting a)s").fetchone()[0]
def denied(label,operation,states=('P0003','P0002','22023','42501','P0001')):
    before=fingerprint()
    try:operation()
    except psycopg.Error as e:check(label,e.sqlstate in states and fingerprint()==before,sqlstate=e.sqlstate)
    else:raise AssertionError(label+' unexpectedly succeeded')
def set_period(month,opened,company=None):
    company=company or companies['lajur_pilot_a']
    with connect()as c:c.execute('UPDATE lajur.periode SET terbuka=%s WHERE perusahaan_id=%s AND awal=%s',(opened,company,date(today.year,month,1)))
def wait_lock(pid):
    until=time.monotonic()+3
    while time.monotonic()<until:
        with connect()as c:row=c.execute('SELECT wait_event_type,wait_event FROM pg_stat_activity WHERE pid=%s',(pid,)).fetchone()
        if row==('Lock','advisory'):return
        time.sleep(.03)
    raise AssertionError('Expected real advisory lock wait')
def period_checks():
    global today
    with connect()as c:
        today=c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date").fetchone()[0]
        assert today.year==2026 and today.month>=4
        report['business_today']=str(today)
        # Fixture setup only: separate exact monthly periods, no closing product claim.
        for company in companies.values():
            c.execute('DELETE FROM lajur.periode WHERE perusahaan_id=%s',(company,))
            for month in range(1,13):c.execute('INSERT INTO lajur.periode(id,perusahaan_id,awal,akhir)VALUES(%s,%s,%s,%s)',(uuid4(),company,date(today.year,month,1),date(today.year,month,calendar.monthrange(today.year,month)[1])))
    with connect('lajur_pilot_a')as a,connect('lajur_pilot_b')as b:
        d=draft(a);key=uuid4();j=a.execute(POST,(d,today,key)).fetchone()[0]
        set_period(today.month,False);before=fingerprint()
        check('P01 committed replay after lock',a.execute(POST,(d,today,key)).fetchone()==(j,)and fingerprint()==before)
        denied('P02 same key different date rejected',lambda:a.execute(POST,(d,today.replace(day=1),key)))
        pending=draft(a);denied('P04 new closed-date posting denied',lambda:a.execute(POST,(pending,today,uuid4())))
        next_day=date(today.year+1,1,1)
        with connect()as c:c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(uuid4(),companies['lajur_pilot_a'],next_day,date(today.year+1,1,31)))
        a.execute(POST,(draft(a),next_day,uuid4()))
        check('P04 independent next-period posting valid',True)
        b.execute(POST,(draft(b),today,uuid4()))
        check('P05 tenantB remains open and isolated',b.execute('SELECT count(*)FROM lajur.jurnal WHERE perusahaan_id=%s',(companies['lajur_pilot_a'],)).fetchone()==(0,))
        denied('runtime user cannot change period',lambda:a.execute('UPDATE lajur.periode SET terbuka=true'),states=('42501',))
        with connect()as audit:
            check('P07 canonical manual audit actor',audit.execute('SELECT pengguna_id FROM lajur.audit_posting WHERE jurnal_id=%s',(j,)).fetchone()==(actors['lajur_pilot_a'],))
        denied('posted journal cannot be removed',lambda:a.execute('DELETE FROM lajur.jurnal WHERE id=%s',(j,)),states=('42501',))
        pending=draft(a)
    # Posting wins the shared authority barrier; close waits until commit.
    set_period(today.month,True)
    with connect('lajur_pilot_a',autocommit=False)as a,connect(autocommit=False)as admin,ThreadPoolExecutor(max_workers=1)as pool:
        j=a.execute(POST,(pending,today,uuid4())).fetchone()[0]
        f=pool.submit(lambda:(admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s AND awal=%s',(companies['lajur_pilot_a'],today.replace(day=1))),admin.commit()))
        wait_lock(admin.info.backend_pid);a.commit();f.result(timeout=5)
        check('P03 posting first then close serializes',True)
    # Close owns the exclusive barrier; later posting observes closed state.
    set_period(today.month,True)
    with connect('lajur_pilot_a')as a:pending=draft(a)
    with connect(autocommit=False)as admin,connect('lajur_pilot_a',autocommit=False)as a,ThreadPoolExecutor(max_workers=1)as pool:
        admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s AND awal=%s',(companies['lajur_pilot_a'],today.replace(day=1)))
        before=fingerprint()
        def later():
            try:a.execute(POST,(pending,today,uuid4()));a.commit();return None
            except psycopg.Error as e:a.rollback();return e.sqlstate
        f=pool.submit(later);wait_lock(a.info.backend_pid);admin.commit();state=f.result(timeout=5)
        check('P03 close first denies concurrent backdate',state in('P0001','P0003')and fingerprint()==before,sqlstate=state)
    with connect(autocommit=False)as c:
        c.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s AND awal=%s',(companies['lajur_pilot_a'],today.replace(day=1)));c.rollback()
    with connect()as c:check('period rollback preserves closed state',c.execute('SELECT terbuka FROM lajur.periode WHERE perusahaan_id=%s AND awal=%s',(companies['lajur_pilot_a'],today.replace(day=1))).fetchone()==(False,))
    set_period(today.month,True)

def create_prepaid(c,start,total):
    root=uuid4();payload=dict(tanggal=start,mulai=start,jumlah_bulan=2,nilai=total,akun_aset='1400',akun_beban='5300',rekening_bayar='1110',referensi='Synthetic period101')
    c.execute("SELECT lajur.simpan_biaya_dimuka40(%s,0,%s,'buat',%s,'{}'::uuid[],NULL)",(root,uuid4(),Jsonb(payload)))
    return root
async def worker(module,max_events=10):
    from app import jadwal_runner as engine
    async def transport(role=None):
        role=role or'lajur_pilot_identity'
        assert role=='lajur_pilot_identity'or role in [v['role']for v in systems.values()]
        args=fixture.parameters(ca,role,passwords[role]);args['options']='-c statement_timeout=4000 -c lock_timeout=1000 -c idle_in_transaction_session_timeout=5000'
        c=await psycopg.AsyncConnection.connect(**args);assert c.pgconn.ssl_in_use;return c
    spec=importlib.import_module('app.'+module).spec()
    out=await engine.tick(engine.State(),asyncio.Event(),spec,connect=transport,max_events=max_events)
    report.setdefault('worker_results',[]).append({'module':module,'result':out})
    assert not(out['errors']or out['timed_out']or out.get('not_ready')or out.get('health_errors')),out
    return out

def prepaid_checks():
    with connect('lajur_pilot_a')as a:
        held=create_prepaid(a,f'{today.year}-01-12',12000)
        active=create_prepaid(a,f'{today.year}-02-12',10001)
        manual_draft=draft(a)
    set_period(1,False)
    with connect()as c:c.execute('UPDATE lajur.pengguna SET aktif=false WHERE id=%s',(actors['lajur_pilot_a'],))
    before=fingerprint();denied('P06 revoked human cannot post',lambda:human_post(manual_draft))
    out=asyncio.run(worker('biaya_dimuka_runner'))
    # Production transport selects at most one occurrence per root per tick;
    # serve continues after progress. Test the next genuine tick, not a bypass.
    continued=asyncio.run(worker('biaya_dimuka_runner'))
    with connect()as c:
        blocked=c.execute("SELECT ordinal,jenis,alasan FROM lajur.pengakuan_biaya_dimuka WHERE akar_id=%s ORDER BY waktu",(held,)).fetchall()
        success=c.execute("SELECT ordinal,nilai,pengguna_id,jurnal_id,permintaan_id FROM lajur.pengakuan_biaya_dimuka WHERE akar_id=%s AND jenis='berhasil' ORDER BY ordinal",(active,)).fetchall()
        check('W02 blocked first ordinal remains original',len(blocked)==1 and blocked[0][0:2]==(1,'gagal') and 'periode'in blocked[0][2].lower())
        check('W02 next-period independent job finite rounding',len(success)==2 and [x[0]for x in success]==[1,2]and [x[1]for x in success]==[5000,5001])
        check('P06 System continues after creator revoked',all(str(x[2])==systems['lajur_pilot_a']['actor']for x in success))
        check('P07 System journals tie to source occurrence',all(c.execute('SELECT diposting_oleh FROM lajur.jurnal WHERE id=%s',(x[3],)).fetchone()==(x[2],)for x in success))
        key=success[0][4]
    count=fingerprint();asyncio.run(worker('biaya_dimuka_runner'))
    check('W02 exhausted no duplicate and blocked ordinal not skipped',fingerprint()==count)
    with connect(systems['lajur_pilot_a']['role'])as c:
        c.execute('SELECT lajur.jalankan_pengakuan41(%s,1,1,%s)',(active,key))
    check('P01 worker exact receipt replay no duplicate',fingerprint()==count)
    denied('P05 SystemB cannot dispatch companyA schedule',lambda:foreign_dispatch(active))
    check('W04 real worker selected and committed, not heartbeat only',out['committed']==1 and continued['committed']==1 and out['failed']==1 and out['health_updates']==2,selected=out['selected']+continued['selected'],committed=out['committed']+continued['committed'],failed=out['failed']+continued['failed'])
    with connect()as c:c.execute('UPDATE lajur.pengguna SET aktif=true WHERE id=%s',(actors['lajur_pilot_a'],))
def human_post(d):
    with connect('lajur_pilot_a')as c:c.execute(POST,(d,today,uuid4()))
def foreign_dispatch(root):
    with connect(systems['lajur_pilot_b']['role'])as c:c.execute('SELECT lajur.jalankan_pengakuan41(%s,1,1,%s)',(root,uuid4()))

def prepare_worker_periods():
    global today
    with connect()as c:
        today=c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date").fetchone()[0]
        assert today.year==2026 and today.month>=4
        report['business_today']=str(today)
        for company in companies.values():
            c.execute('DELETE FROM lajur.periode WHERE perusahaan_id=%s',(company,))
            for month in range(1,13):c.execute('INSERT INTO lajur.periode(id,perusahaan_id,awal,akhir)VALUES(%s,%s,%s,%s)',(uuid4(),company,date(today.year,month,1),date(today.year,month,calendar.monthrange(today.year,month)[1])))

def supplier(c):
    ident=uuid4()
    c.execute('SELECT lajur.simpan_kontak(%s,0,%s,%s,%s,%s,%s,%s,%s,%s,true)',(ident,['pemasok'],'Pemasok sintetis periode101','','','','',Jsonb({}),''))
    return ident

def recurring_checks():
    roots={}
    for role in ['lajur_pilot_a','lajur_pilot_b']:
        with connect(role)as c:
            sid=supplier(c);root=uuid4()
            payload=dict(mulai=str(today),interval_bulan=1,selesai=str(today),tanpa_akhir=False,referensi='Period101 synthetic recurring',terapkan_tertunda=False,item=[dict(penerima=str(sid),uraian='Biaya sintetis',akun_beban='5300',jumlah='30000',tag=[],tempo_hari=7,mode_bayar='terutang',mode_pajak='tanpa_pajak')])
            c.execute("SELECT lajur.simpan_biaya_berulang58(%s,0,%s,'buat',%s)",(root,uuid4(),Jsonb(payload)));roots[role]=root
    set_period(today.month,False,companies['lajur_pilot_b'])
    with connect()as c:c.execute('UPDATE lajur.pengguna SET aktif=false WHERE id=ANY(%s)',(list(actors.values()),))
    out=asyncio.run(worker('biaya_berulang58_runner'))
    with connect()as c:
        rows=c.execute('SELECT akar_id,ordinal,jenis,jurnal_id,pengguna_id,permintaan_id FROM lajur.pelaksanaan_biaya_berulang58 ORDER BY akar_id').fetchall()
        aa=[r for r in rows if r[0]==roots['lajur_pilot_a']];bb=[r for r in rows if r[0]==roots['lajur_pilot_b']]
        check('W01 recurring System creates one journal',len(aa)==1 and aa[0][1:3]==(1,'berhasil')and str(aa[0][4])==systems['lajur_pilot_a']['actor'])
        check('W01 recurring closed period holds ordinal',len(bb)==1 and bb[0][1:3]==(1,'gagal')and bb[0][3]is None)
        check('W01 recurring audit to canonical',c.execute('SELECT diposting_oleh FROM lajur.jurnal WHERE id=%s',(aa[0][3],)).fetchone()==(aa[0][4],))
        key=aa[0][5]
    before=fingerprint()
    with connect(systems['lajur_pilot_a']['role'])as c:c.execute('SELECT lajur.jalankan_biaya_berulang58(%s,1,1,%s)',(roots['lajur_pilot_a'],key))
    asyncio.run(worker('biaya_berulang58_runner'))
    check('W01 recurring replay and subsequent tick no duplicate',fingerprint()==before)
    check('W01 real worker one success one held',out['committed']==1 and out['failed']==1)
    with connect()as c:c.execute('UPDATE lajur.pengguna SET aktif=true WHERE id=ANY(%s)',(list(actors.values()),))
    set_period(today.month,True,companies['lajur_pilot_b'])

def asset_early_checks():
    # Do not fake clock or weaken activation/backfill rules to force a due date.
    with connect()as c:
        first,second=c.execute('SELECT lajur.tanggal_susut63(%s,1),lajur.tanggal_susut63(%s,2)',(today,today)).fetchone()
    check('W03 native calendar dates remain twentieth',first.day==20 and second.day==20 and second>first)
    report['asset_due_limit']={'today':str(today),'first_for_new_plan':str(first),'positive_due_posting':'NOT_RUN; no controlled-clock fixture attested; no product clock/activation bypass','prior_heartbeat':'#101 scan proof only, not posting'}

def close_worker_checks():
    role=systems['lajur_pilot_a']['role']
    run='SELECT lajur.jalankan_pengakuan41(%s,1,1,%s)'
    with connect('lajur_pilot_a')as c:first=create_prepaid(c,str(today),10000)
    # Real System writer commits before close; exclusive period trigger waits.
    with connect(role,autocommit=False)as system,connect(autocommit=False)as admin,ThreadPoolExecutor(max_workers=1)as pool:
        result=system.execute(run,(first,uuid4())).fetchone()[0]
        assert result['jenis']=='berhasil'
        future=pool.submit(lambda:(admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s AND awal=%s',(companies['lajur_pilot_a'],today.replace(day=1))),admin.commit()))
        wait_lock(admin.info.backend_pid);system.commit();future.result(timeout=5)
        check('C01 System posting first then close serializes',True)
    with connect()as c:
        first_rows=c.execute("SELECT ordinal,jenis,jurnal_id FROM lajur.pengakuan_biaya_dimuka WHERE akar_id=%s",(first,)).fetchall()
        check('C01 committed worker source and journal retained',len(first_rows)==1 and first_rows[0][0:2]==(1,'berhasil')and first_rows[0][2]is not None)
    set_period(today.month,True)
    with connect('lajur_pilot_a')as c:second=create_prepaid(c,str(today),10002)
    # Fresh worker tick: metadata, due selection and dispatch remain real. The
    # admin observer releases its exclusive close barrier only after dispatch waits.
    with connect(autocommit=False)as admin,ThreadPoolExecutor(max_workers=1)as pool:
        admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s AND awal=%s',(companies['lajur_pilot_a'],today.replace(day=1)))
        before=fingerprint();future=pool.submit(lambda:asyncio.run(worker('biaya_dimuka_runner')))
        until=time.monotonic()+10;waiting=False
        while time.monotonic()<until:
            with connect()as observer:
                waiting=observer.execute("SELECT EXISTS(SELECT FROM pg_stat_activity WHERE usename=%s AND wait_event_type='Lock' AND wait_event='advisory' AND query LIKE 'SELECT lajur.jalankan_pengakuan41%%')",(role,)).fetchone()[0]
            if waiting:break
            if future.done():raise AssertionError('Worker ended before dispatch barrier observed')
            time.sleep(.03)
        assert waiting,'Real worker dispatch advisory wait not observed'
        admin.commit();result=future.result(timeout=8)
        check('C02 close first real worker denies posting',result['failed']==1 and result['committed']==0 and fingerprint()==before)
    with connect()as c:
        rows=c.execute('SELECT ordinal,jenis,tanggal,alasan FROM lajur.pengakuan_biaya_dimuka WHERE akar_id=%s',(second,)).fetchall()
        check('C02 held worker keeps ordinal and book date',len(rows)==1 and rows[0][0:3]==(1,'gagal',today)and 'periode'in rows[0][3].lower())
        check('C03 tenantB remains open during companyA close',c.execute('SELECT terbuka FROM lajur.periode WHERE perusahaan_id=%s AND awal=%s',(companies['lajur_pilot_b'],today.replace(day=1))).fetchone()==(True,))
    report['closing_scope']='Fixture admin period mutation versus canonical System dispatch; not close/reopen UI or a new product writer'

def integrity():
    with connect()as c:
        unbalanced=c.execute('SELECT count(*)FROM(SELECT jurnal_id FROM lajur.baris_jurnal GROUP BY jurnal_id HAVING sum(debit)<>sum(kredit))x').fetchone()[0]
        check('canonical journals balanced',unbalanced==0)
        check('canonical audit exactly one per journal',c.execute('SELECT(SELECT count(*)FROM lajur.jurnal)=(SELECT count(*)FROM lajur.audit_posting)').fetchone()==(True,))
        check('no duplicate posting request',c.execute('SELECT count(*)FROM(SELECT perusahaan_id,permintaan_id FROM lajur.jurnal GROUP BY 1,2 HAVING count(*)>1)x').fetchone()==(0,))
    report['remaining']=[{'id':'P08','status':'NOT_IMPLEMENTED','scope':'audited close/reopen UI and append-only closing event writer'}, {'id':'W03','status':'NOT_RUN','scope':'asset real due-date20 posting; no clock/contract bypass'}, {'id':'UI01','status':'NOT_RUN','scope':'close UI/API does not exist; SQL foundation is not end-user flow'}]
def main():
    global ca
    cid,out=scope();out.mkdir();private=Path(tempfile.mkdtemp(prefix='period101-private-',dir=os.environ['RUNNER_TEMP']))
    passwords['postgres']=os.environ['FIXTURE_ADMIN_PASSWORD']
    try:
        ca=fixture.fixture_tls(cid,private);install()
        if sys.argv[1:]==['--close-worker-only']:
            prepare_worker_periods()
            report['prior_evidence_reused']={'period_run':48938126706,'worker_run':48938735712,'worker_source':'ef39fe5cda4b6aeb1cae7df6ce2d2a4787c79c32','scope':'Only new close-vs-real-worker delta; no previous business suite rerun'}
            close_worker_checks();integrity();report['status']='PASS_CLOSE_VS_REAL_WORKER_DELTA'
        else:
            if sys.argv[1:]==['--workers-only']:
                prepare_worker_periods()
                report['period_checks_reused']={'run':48938126706,'source':'976ebf4d9d50a4748ef41d508884a2f5b2f289fa','scope':'14 setup/period checks passed; failure only in Python revoked-user harness before worker'}
            else:
                assert len(sys.argv)==1
                period_checks()
            prepaid_checks();recurring_checks();asset_early_checks();integrity();report['status']='PASS_PERIOD_AUTOMATION_DELTA_WITH_EXPLICIT_GAPS'
    except BaseException as e:
        report.update(status='FAILED_RECONCILE_BEFORE_RETRY',phase_error_type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),error=str(e)[:800]);raise
    finally:
        passwords.clear();shutil.rmtree(private);report['cleanup']={'private_tls_files_removed':not private.exists(),'service_cleanup':'Actions final step stops and removes owned service/container; inspect job receipt'}
        (out/'period.json').write_text(json.dumps(report,indent=2,default=str)+'\n')
if __name__=='__main__':main()
