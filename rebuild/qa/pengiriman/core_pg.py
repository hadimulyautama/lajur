"""Shipment46 targeted QA on a disposable, native PostgreSQL18.7 TLS fixture.

Unpinned migrations stop after discovery. No Railway credentials/context, full
suite, production data, migration rollout, or hosted transaction is permitted.
"""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from copy import deepcopy
from decimal import Decimal
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
from threading import Barrier
import time
from uuid import UUID,uuid4
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from app import pasang_pilot,pemesanan
from qa.penawaran.core_pg import table_fingerprints,fingerprint_digest
IMAGE='postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86'
DP_TABLES={'nomor_dp_pemesanan45','dp_pemesanan45','versi_dp_pemesanan45','reservasi_dp_pemesanan45'}
ORDER_TABLES={'nomor_pemesanan44','pemesanan44','versi_pemesanan44','item_pemesanan44'}
SHIP_TABLES={'nomor_pengiriman46','pengiriman46','versi_pengiriman46','reservasi_pengiriman46'}
FINANCIAL_TABLES={'draf','audit_draf','jurnal','baris_jurnal','audit_posting','nomor_jurnal37','urut_nomor_jurnal37','antrean_nomor_jurnal37'}

def need(ok,message):
    if not ok:raise AssertionError(message)

def main():
    need(os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('LAJUR_PENGIRIMAN_QA_FIXTURE')=='PENGIRIMAN46_CORE_ONLY','Pengiriman46 disposable GitHub fixture only')
    need(not any(k.startswith('RAILWAY_')for k in os.environ),'Railway context prohibited')
    container=os.environ['PG_CONTAINER'];need(re.fullmatch('[0-9a-f]{64}',container)is not None,'Exact fixture service container ID required')
    def docker(*args,input_data=None,timeout=90):
        options=dict(capture_output=True,text=True,timeout=timeout)
        if input_data is None:options['stdin']=subprocess.DEVNULL
        else:options['input']=input_data
        result=subprocess.run(['docker',*args],**options)
        need(result.returncode==0,'Disposable Docker fixture command failed: '+args[0])
        return result.stdout.strip()
    need(docker('inspect','--format','{{.Config.Image}}',container)==IMAGE,'Exact native fixture image required')
    temp=Path(os.environ['RUNNER_TEMP']).resolve();ca=Path(os.environ['LAJUR_QUOTE_QA_CA']).resolve();out=Path(os.environ['LAJUR_QUOTE_QA_OUT']).resolve()
    need(ca.is_relative_to(temp)and out.is_relative_to(temp),'Evidence and CA must remain disposable runner material');out.mkdir(parents=True,exist_ok=True)
    base=dict(host='fixture-quote43.railway.internal',hostaddr='127.0.0.1',port=5432,dbname='postgres',sslmode='verify-full',sslrootcert=str(ca),connect_timeout=5,
              options='-c statement_timeout=45000 -c lock_timeout=10000 -c idle_in_transaction_session_timeout=60000')
    password=os.environ['LAJUR_QUOTE_QA_ADMIN_PASSWORD'];passwords=[secrets.token_urlsafe(24)for _ in range(5)]
    report=dict(status='STARTED_PENGIRIMAN46_SYNTHETIC_CORE',source_sha=os.environ['LAJUR_QUOTE_QA_SHA'],checks=[],limits=['not full CI','not hosted data','not release/platform approval','no taxpayer classification','accepted handover/control/unconditional right only','no tax/allocation/refund/source-invoicing support','browser separate; not a release approval'])
    def write(name,value):(out/name).write_text(json.dumps(value,indent=2,default=str))
    def admin(database='postgres'):return psycopg.connect(**{**base,'dbname':database},user='postgres',password=password,autocommit=True)
    def actor(who='a',database='postgres'):return psycopg.connect(**{**base,'dbname':database},user='lajur_pilot_'+who,password=passwords[1 if who=='a'else 2])
    def denied(call,states):
        states={states}if isinstance(states,str)else set(states)
        try:call()
        except psycopg.Error as exc:
            need(exc.sqlstate in states,'Unexpected SQLSTATE '+str(exc.sqlstate)+'; wanted '+str(sorted(states)))
            return exc.sqlstate
        raise AssertionError('Expected denial '+str(sorted(states)))
    with ExitStack()as resources:
        c=resources.enter_context(admin())
        need(c.execute("SELECT current_database(),current_setting('server_version_num')").fetchone()==('postgres','180007'),'Native PG18.7 required')
        try:
            first,second,third=[(ROOT/'migrations'/name).read_bytes()for name in('0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql')]
            pasang_pilot.install(c,passwords,first,second,third)
            c.execute('CREATE ROLE lajur_automation_executor NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
            paths=sorted(p for p in(ROOT/'migrations').glob('*.sql')if 4<=int(p.name[:4])<=45);need(len(paths)==42,'Exact baseline registry4through45 required')
            with c.transaction():
                c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('CREATE TABLE lajur.migrasi_modul(versi text PRIMARY KEY,sha256 text NOT NULL)')
                for path in paths:
                    c.execute(path.read_text());c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(path.stem,hashlib.sha256(path.read_bytes()).hexdigest()))
            modules={label:importlib.import_module('app.'+name)for label,name in(('ship46','pengiriman_gate'),('dp45','dp_pemesanan_gate'),('order44','pemesanan_gate'),('quote43','penawaran_gate'),('stock34','formula_opsional_gate'),('system41','otomasi_perusahaan_gate'),('number37','nomor_jurnal_gate'))}
            gate=modules['ship46'];order_gate=modules['dp45']
            def catalogues():return {name:c.execute(module.CATALOG).fetchone()[0]for name,module in modules.items()if name!='ship46'}
            baseline_rows=table_fingerprints(c);baseline_catalogues=catalogues()
            need(len(baseline_rows)==110 and order_gate.ready(c),'Exact baseline schema45 not ready')
            migration=ROOT/'migrations'/'0046_pengiriman.sql';migration_sha=hashlib.sha256(migration.read_bytes()).hexdigest()
            with c.transaction(force_rollback=True):
                c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(migration.read_text());c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(migration.stem,migration_sha))
            need(table_fingerprints(c)==baseline_rows and catalogues()==baseline_catalogues,'Rollback46 changed baseline rows or metadata')
            need(not gate.installed(c),'Rollback46 left partial footprint')
            write('ROLLBACK46-REPORT.json',dict(status='PASS_SYNTHETIC_ROLLBACK46_TO45',tables=110,rows_and_catalogues_identical=True,rows_sha256=fingerprint_digest(baseline_rows)))
            report['checks'].append('migration46-rollback-keeps45-rows-and-metadata')
            if gate.pinned():
                from qa.pengiriman.operator_pg import rehearse
                c,recovery=rehearse(docker=docker,container=container,connection=c,reopen=admin,resources=resources,base=base,out=out,root=ROOT)
                need(isinstance(recovery,dict)and recovery.get('status','').startswith('PASS'),'Official Pengiriman46 operator rehearsal did not return PASS')
                report['operator_recovery']=recovery;report['official_operator_tested']=True;report['frozen_cold_start_tested']=True
                report['checks'].append('official-operator46-recovery-replay-and-frozen-cold-start')
            else:
                with c.transaction():
                    c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(migration.read_text());c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(migration.stem,migration_sha))
            observed={name:c.execute(module.CATALOG).fetchone()[0]for name,module in modules.items()}
            check_results=[]
            for query,params,expected in gate.checks():
                actual=c.execute(query,params).fetchone()
                check_results.append(dict(query_sha256=hashlib.sha256(query.encode()).hexdigest(),expected=expected,actual=actual[0]if actual and len(actual)==1 else actual,matches=actual==(expected,)))
            write('PENGIRIMAN46-PINS.json',dict(status='DIAGNOSTIC_NOT_QA_OR_RELEASE_APPROVAL',migration_sha256=migration_sha,before45=baseline_catalogues,after46=observed,checks=check_results,pinned=gate.pinned(),tables=len(table_fingerprints(c))))
            need(len(table_fingerprints(c))==114,'Pengiriman46 must add exactly four tables')
            if not gate.pinned():
                report['status']='DISCOVERY_ONLY_UNPINNED_NOT_QA_PASS'
                raise AssertionError('Pengiriman46 pins not reviewed; discovery only')
            need(gate.MIGRATION_SHA==migration_sha and observed['ship46']==gate.EXPECTED and gate.ready(c),'Exact pinned Pengiriman46 runtime not ready')
            for who,secret in(('identity',passwords[0]),('a',passwords[1]),('b',passwords[2])):
                with psycopg.connect(**base,user='lajur_pilot_'+who,password=secret)as conn:need(gate.ready(conn),'Nonprivileged shipment gate not ready: '+who)
            async def async_gate():
                for who,secret in(('identity',passwords[0]),('a',passwords[1]),('b',passwords[2])):
                    async with await psycopg.AsyncConnection.connect(**base,user='lajur_pilot_'+who,password=secret)as conn:need(await gate.async_ready(conn),'Async shipment gate not ready: '+who)
            asyncio.run(async_gate());report['checks'].append('identity-a-b-sync-async-pinned-gates-ready')
            from app import pengiriman_startup46 as frozen46
            need(frozen46.expected_system_catalogue(c)==observed['system41'],'Frozen46 did not accept exact installed system catalogue')
            for version in('0043_penawaran','0044_pemesanan','0045_dp_pemesanan'):
                for corruption in('missing','wrong-sha'):
                    with c.transaction(force_rollback=True):
                        c.execute('SET LOCAL ROLE lajur_pilot_owner')
                        if corruption=='missing':c.execute('DELETE FROM lajur.migrasi_modul WHERE versi=%s',(version,))
                        else:c.execute('UPDATE lajur.migrasi_modul SET sha256=%s WHERE versi=%s',('0'*64,version))
                        try:frozen46.expected_system_catalogue(c)
                        except ValueError:pass
                        else:raise AssertionError('Frozen46 accepted corrupt prerequisite marker '+version+' '+corruption)
                    need(frozen46.expected_system_catalogue(c)==observed['system41']and gate.ready(c),'Frozen46 did not recover after marker rollback')
            with c.transaction(force_rollback=True):
                c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('GRANT EXECUTE ON FUNCTION lajur.simpan_pengiriman46(uuid,integer,uuid,integer,uuid,text,jsonb,text)TO PUBLIC')
                need(not gate.ready(c),'Shipment gate accepted broadened public writer ACL')
                try:frozen46.expected_system_catalogue(c)
                except ValueError:pass
                else:raise AssertionError('Frozen46 accepted tampered writer ACL')
            need(gate.ready(c)and frozen46.expected_system_catalogue(c)==observed['system41'],'ACL rollback did not restore exact runtime/startup')
            report['checks']+=['frozen46-exact-startup-catalogue','missing-and-wrong43-44-45-registry-markers-fail-closed','public-writer-acl-tamper-fails-runtime-and-startup-rollback-recovers']
            _functional(c,actor,admin,docker,container,base,passwords,out,modules,observed,report,denied,write)
            report.update(status='PASS_PENGIRIMAN46_SYNTHETIC_CORE_NOT_RELEASE_APPROVAL',postgres='18.7',migration_sha256=migration_sha,tables=114,pinned_runtime_ready=True,browser_tested=False)
        except BaseException as exc:
            if not report['status'].startswith('DISCOVERY_ONLY'):report['status']='FAIL_PENGIRIMAN46_SYNTHETIC_CORE'
            report['error_type']=type(exc).__name__;report['error']=str(exc)
            raise
        finally:write('PENGIRIMAN46-CORE-REPORT.json',report)
    print(json.dumps(dict(status=report['status'],checks=len(report['checks']),source_sha=report['source_sha'])))


def _functional(c,actor,admin,docker,container,base,passwords,out,modules,observed,report,denied,write):
    from datetime import date,timedelta
    day=c.execute("SELECT(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date").fetchone()[0]
    # Stock policy activation is intentionally constrained to today by the
    # application. Synthetic periods follow that real contract, not a clock mock.
    next_year=date(day.year+1,1,1)
    for who in('a','b'):
        company=c.execute('SELECT perusahaan_id FROM lajur.prinsipal WHERE role_name=%s',('lajur_pilot_'+who,)).fetchone()[0]
        if day.year!=2026:
            need(day.year>2026,'Fixture clock predates enrolled pilot period')
            c.execute('INSERT INTO lajur.periode(id,perusahaan_id,awal,akhir)VALUES(%s,%s,%s,%s)',(uuid4(),company,date(day.year,1,1),date(day.year,12,31)))
        c.execute('INSERT INTO lajur.periode(id,perusahaan_id,awal,akhir)VALUES(%s,%s,%s,%s)',(uuid4(),company,next_year,date(next_year.year,12,31)))
    companies=dict(c.execute('SELECT role_name,perusahaan_id FROM lajur.prinsipal').fetchall())
    customers={};suppliers={};taxes={};cases={};methods={'a':'FIFO','b':'AVERAGE'}
    for who in('a','b'):
        with actor(who)as conn:
            conn.execute('SELECT lajur.siapkan_akun_awal()')
            for args in(('1131','Bank sintetis','aset','debit','1130'),('1201','Piutang belum ditagih sintetis','aset','debit','1200'),('1202','Piutang sumber lama sintetis','aset','debit','1200'),('2301','Uang muka pelanggan sintetis','liabilitas','kredit','2000'),('2291','PPN sintetis','liabilitas','kredit','2200')):
                conn.execute('SELECT lajur.buat_rekening(%s,%s,%s,%s,%s)',args)
            conn.execute('SELECT lajur.tambah_satuan(%s,%s,%s)',('karung','Karung','massa'))
            for kind,target in(('pelanggan',customers),('pemasok',suppliers)):
                ident=uuid4();target[who]=ident
                conn.execute('SELECT lajur.simpan_kontak('+','.join(['%s']*11)+')',(ident,0,[kind],kind+' contoh '+who,'Perusahaan contoh','contoh@fixture.invalid','','Alamat contoh',Jsonb({}),'',True))
            tax,version=uuid4(),uuid4();taxes[who]=version
            conn.execute('SELECT lajur.tambah_versi_pajak('+','.join(['%s']*17)+')',(tax,0,'SJ-ZERO','PPN nol sintetis','jual',version,day,None,'nol',Decimal('0'),'umum',1,1,'2291','https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021','Fixture, bukan penetapan pajak',False))
        policy=uuid4()
        with actor(who)as conn:
            snap=conn.execute('SELECT lajur.snapshot_kebijakan_biaya29(%s,%s,%s)',(policy,methods[who],day)).fetchone()[0]
        fp=c.execute("SELECT encode(sha256(convert_to(%s::jsonb::text,'UTF8')),'hex')",(Jsonb(snap),)).fetchone()[0]
        with actor(who)as conn:conn.execute('SELECT lajur.simpan_kebijakan_biaya29(%s,%s,%s,%s,%s)',(policy,uuid4(),fp,methods[who],day))
    def product_args(ident,index,revision=0,ratio=25):
        return(ident,revision,'SJ-'+str(index),'Barang pengiriman '+str(index),'barang','Bahan','','kg',True,True,Decimal('400000'),None,'4100',None,True,Jsonb([dict(satuan='karung',qty_satuan=1,qty_dasar=ratio)]))
    def fingerprint(snap):
        return c.execute("SELECT encode(sha256(convert_to(%s::jsonb::text,'UTF8')),'hex')",(Jsonb(snap),)).fetchone()[0]
    def opening(who,warehouse,product,quantity,value):
        root=uuid4();items=[dict(produk=str(product),satuan='kg',jumlah=str(quantity),nilai=value)]
        args=(root,None,warehouse,day,'3200','Saldo contoh',Jsonb(items))
        with actor(who)as conn:snap=conn.execute('SELECT lajur.snapshot_saldo_awal('+','.join(['%s']*7)+')',args).fetchone()[0]
        with actor(who)as conn:conn.execute('SELECT lajur.simpan_saldo_awal('+','.join(['%s']*9)+')',(root,None,uuid4(),fingerprint(snap),warehouse,day,'3200','Saldo contoh',Jsonb(items)))
    def purchase(who,warehouse,product,quantity=1500,value=1800000000):
        root=uuid4();items=Jsonb([dict(produk=str(product),satuan='kg',jumlah=str(quantity),nilai=value)])
        args=(root,warehouse,suppliers[who],day,day,day,'PB-FIX-'+root.hex,'2100','Pembelian contoh',items)
        with actor(who)as conn:snap=conn.execute('SELECT lajur.snapshot_pembelian_barang('+','.join(['%s']*10)+')',args).fetchone()[0]
        with actor(who)as conn:conn.execute('SELECT lajur.simpan_pembelian_barang('+','.join(['%s']*12)+')',(root,uuid4(),fingerprint(snap),*args[1:]))
        return root
    # Separate SKU/pairs prevent a test's legitimate downstream costs from
    # contaminating the independent oracle for another case.
    for who in('a','b'):
        for index,label in enumerate(('main','correction','race','cutoff','zero'),1):
            product=uuid4();warehouses=[uuid4()for _ in range(3)]
            with actor(who)as conn:
                conn.execute('SELECT lajur.simpan_produk('+','.join(['%s']*16)+')',product_args(product,index))
                conn.execute('SELECT lajur.simpan_profil_persediaan(%s,0,%s,%s,true)',(product,'1300','5100'))
                for n,w in enumerate(warehouses,1):conn.execute('SELECT lajur.simpan_gudang('+','.join(['%s']*7)+')',(w,0,'G'+str(index)+str(n),'Gudang '+label+' '+str(n),'Lokasi bersama','',True))
            case=dict(who=who,product=product,g1=warehouses[0],g2=warehouses[1],g3=warehouses[2],label=label,index=index)
            cases[who,label]=case
            if label=='zero':opening(who,warehouses[0],product,'0.000003',1)
            else:
                opening(who,warehouses[0],product,1000,1000000000);purchase(who,warehouses[0],product)
                opening(who,warehouses[1],product,2500 if label=='race'else 100,2800000000 if label=='race'else 100000000)
    # Browser pairs are separate from every functional oracle. Seed them once
    # through the same public product/opening/purchase writers before protection.
    browser_products={};browser_warehouses={}
    for who in('a','b'):
        product=uuid4();browser_products[who]=product
        with actor(who)as conn:
            conn.execute('SELECT lajur.simpan_produk('+','.join(['%s']*16)+')',product_args(product,101))
            conn.execute('SELECT lajur.simpan_profil_persediaan(%s,0,%s,%s,true)',(product,'1300','5100'))
        for width in(1366,390):
            g1,g2=uuid4(),uuid4();browser_warehouses[who,width]=dict(g1=g1,g2=g2,day=day.isoformat())
            with actor(who)as conn:
                for number,warehouse in enumerate((g1,g2),1):
                    conn.execute('SELECT lajur.simpan_gudang('+','.join(['%s']*7)+')',(warehouse,0,'UI'+str(width)+'-'+str(number),'Gudang browser '+str(width)+' '+str(number),'Lokasi contoh','',True))
            opening(who,g1,product,1000,1000000000);purchase(who,g1,product)
            opening(who,g2,product,100,100000000)
    def order_raw(case,quantity='100',unit='karung',price='400000',**changes):
        value=dict(pelanggan=str(customers[case['who']]),tanggal=day.isoformat(),jatuh_tempo='',termin='Custom',referensi='',harga_termasuk_pajak=False,pesan='',
                   item=[dict(id=str(uuid4()),produk=str(case['product']),produk_revisi='1',deskripsi='Barang sumber',jumlah=quantity,satuan=unit,harga=price,diskon_jenis='persen',diskon='0',versi_ppn='')])
        value.update(changes);return pemesanan.normalize_input(value)
    def order_preview(case,root,rev,raw):
        with actor(case['who'])as conn:return conn.execute('SELECT lajur.pratinjau_pemesanan44(%s,%s,%s,NULL)',(root,rev,Jsonb(raw))).fetchone()[0]
    def order_save(case,root,rev,raw,proposal,action='ubah',conn=None):
        args=(root,rev,uuid4(),action,'dihapus'if action=='hapus'else'open',Jsonb(raw),proposal['fingerprint'])
        if conn is not None:return conn.execute('SELECT lajur.simpan_pemesanan44(%s,%s,%s,%s,%s,%s,%s,NULL)',args).fetchone()[0]
        with actor(case['who'])as reader:return reader.execute('SELECT lajur.simpan_pemesanan44(%s,%s,%s,%s,%s,%s,%s,NULL)',args).fetchone()[0]
    def new_order(case,raw=None):
        root=uuid4();raw=raw or order_raw(case);proposal=order_preview(case,root,0,raw);event=order_save(case,root,0,raw,proposal,'buat')
        return dict(case,order=root,order_version=event,order_rev=1,raw=raw,proposal=proposal,item=UUID(raw['item'][0]['id']))
    def raw_for(case,quantity='60',**changes):
        raw=dict(tanggal=day.isoformat(),jatuh_tempo=(day+timedelta(days=30)).isoformat(),gudang=str(case['g1']),item=str(case['item']),jumlah=quantity,akun_belum_tagih='1201',akun_pendapatan='4100',referensi='Serah terima contoh',serah_terima='ya')
        raw.update(changes);return raw
    def preview(case,root,rev,raw,action=None,who=None):
        with actor(who or case['who'])as conn:return conn.execute('SELECT lajur.pratinjau_pengiriman46(%s,%s,%s,%s,%s,%s)',(case['order'],case['order_rev'],root,rev,action or('buat'if rev==0 else'ubah'),Jsonb(raw))).fetchone()[0]
    def call_save(conn,case,root,rev,key,raw,proposal,action=None):
        return conn.execute('SELECT lajur.simpan_pengiriman46(%s,%s,%s,%s,%s,%s,%s,%s)',(case['order'],case['order_rev'],root,rev,key,action or('buat'if rev==0 else'ubah'),Jsonb(raw),proposal['fingerprint'])).fetchone()[0]
    def save(case,root,rev,key,raw,proposal,action=None,who=None):
        with actor(who or case['who'])as conn:return call_save(conn,case,root,rev,key,raw,proposal,action)
    def state():return table_fingerprints(c)
    def unchanged(before):
        after=state()
        if before!=after:report['unexpected_changes']=[dict(table=k,before=before.get(k),after=after.get(k))for k in sorted(set(before)|set(after))if before.get(k)!=after.get(k)]
        need(before==after,'Rejected/replayed/read-only shipment action changed rows; inspect metadata-only unexpected_changes')
    def versions(root):
        columns=('id','revisi','asal_id','aksi','jumlah','jumlah_dasar','nilai','hpp','ordinal_keluar','ordinal_balik','jurnal_id','pembalik_id','sumber_id','basis_order','rasio_satuan','rasio_dasar','snapshot','permintaan_id')
        return[dict(zip(columns,row,strict=True))for row in c.execute('SELECT '+','.join(columns)+' FROM lajur.versi_pengiriman46 WHERE akar_id=%s ORDER BY revisi',(root,)).fetchall()]
    def stock(case,warehouse=None,cutoff=None):
        with actor(case['who'])as conn:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY')
            return conn.execute('SELECT coalesce(sum(perubahan_jumlah),0),coalesce(sum(perubahan_nilai),0)FROM lajur.peristiwa_stok WHERE gudang_id=%s AND produk_id=%s AND(%s::date IS NULL OR tanggal<=%s)',(warehouse or case['g1'],case['product'],cutoff,cutoff)).fetchone()
    def journal_balance(case,account,cutoff=None):
        return c.execute('SELECT coalesce(sum(b.debit-b.kredit),0)FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id)WHERE b.akun=%s AND(%s::date IS NULL OR j.tanggal<=%s)AND j.id IN(SELECT jurnal_id FROM lajur.versi_pengiriman46 WHERE pesanan_id=%s UNION ALL SELECT pembalik_id FROM lajur.versi_pengiriman46 WHERE pesanan_id=%s)',(account,cutoff,cutoff,case['order'],case['order'])).fetchone()[0]
    def company_reconciles(who):
        with actor(who)as conn:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY')
            value=conn.execute('SELECT coalesce(sum(perubahan_nilai),0)FROM lajur.peristiwa_stok WHERE akun_persediaan=%s',('1300',)).fetchone()[0]
            gl=conn.execute('SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal WHERE akun=%s',('1300',)).fetchone()[0]
            need(value==gl,'Canonical inventory GL does not reconcile to all company stock')
    def reader_oracle(case,expected_right,expected_quantity,cutoff=None,advance=0,require_old_account=False):
        from app import penjualan_barang_read as ar,pengiriman_read as shipments
        cutoff=cutoff or day
        with actor(case['who'])as conn:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY')
            docs,aging,checks=ar.laporan(conn,cutoff)
            roots={row[0]for row in conn.execute('SELECT id FROM lajur.pengiriman46 WHERE pesanan_id=%s',(case['order'],)).fetchall()}
            own=[row for row in docs if row[0]=='pengiriman'and row[1]in roots]
            need(sum(row[10]for row in own)==expected_right,'Actual AR report differs from independent shipment right oracle')
            need(all(row[9]==0 for row in own),'AR report silently treated DP as a shipment receipt')
            need(all(row[3]==customers[case['who']]for row in own),'AR report linked shipment to wrong customer')
            need(len(docs)<50 and sum(aging)==sum(row[10]for row in docs),'Actual aging drops or duplicates positive AR sources')
            need(checks and all(row[3]==0 and row[1]==row[2]for row in checks),'Actual AR report full-account GL reconciliation differs')
            if require_old_account:need(any(row[0]=='1202'and row[1]==row[2]==row[3]==0 for row in checks),'AR historical account spine lost zeroed/corrected source account')
            position=shipments.position(conn,case['order'],cutoff)
            need(position==dict(belum_ditagih_minor=expected_right,dp_minor=advance,neto_minor=expected_right-advance),'Actual order gross/DP/net position differs')
            fulfilled=shipments.fulfilment(conn,case['order'])
            need(fulfilled.get(str(case['item']),0)==Decimal(expected_quantity),'Actual fulfillment reader lost stable source item or quantity')
    def effective(case):
        return c.execute('SELECT coalesce(sum(v.jumlah),0),coalesce(sum(v.nilai),0),coalesce(sum(v.hpp),0)FROM lajur.versi_pengiriman46 v WHERE v.pesanan_id=%s AND NOT EXISTS(SELECT FROM lajur.versi_pengiriman46 n WHERE(n.perusahaan_id,n.akar_id)=(v.perusahaan_id,v.akar_id)AND n.revisi>v.revisi)',(case['order'],)).fetchone()
    # The first order is snapshotted at 25kg. Changing the live unit master to
    # 30kg must not change the immutable physical promise already accepted.
    main={who:new_order(cases[who,'main'])for who in('a','b')}
    for who,case in main.items():
        with actor(who)as conn:conn.execute('SELECT lajur.simpan_produk('+','.join(['%s']*16)+')',product_args(case['product'],case['index'],1,30))
        need(c.execute('SELECT snapshot FROM lajur.versi_pemesanan44 WHERE id=%s',(case['order_version'],)).fetchone()[0]==case['proposal']['snapshot'],'Product master edit changed order snapshot')
    # Genuine customer advances are seeded through their writer, not journal SQL.
    for who,case in main.items():
        for amount in('300000','200000'):
            root,key=uuid4(),uuid4();raw=dict(tanggal=day.isoformat(),rekening='1131',akun_uang_muka='2301',jumlah=amount,referensi='DP tetap')
            with actor(who)as conn:p=conn.execute('SELECT lajur.pratinjau_dp_pemesanan45(%s,1,%s,0,%s,%s)',(case['order'],root,'terima',Jsonb(raw))).fetchone()[0]
            with actor(who)as conn:conn.execute('SELECT lajur.simpan_dp_pemesanan45(%s,1,%s,0,%s,%s,%s,%s)',(case['order'],root,key,'terima',Jsonb(raw),p['fingerprint']))
    dp_before={k:v for k,v in state().items()if k in DP_TABLES}
    def dp_unchanged():need({k:v for k,v in state().items()if k in DP_TABLES}==dp_before,'Shipment changed DP receipts, versions or reserved payment keys')
    # All existing non-ledger business tables, including every DP receipt,
    # remain protected. Only named stock/cost bookkeeping accompanies shipment.
    moving=SHIP_TABLES|ORDER_TABLES|FINANCIAL_TABLES|{'nomor_transfer_stok','nomor_biaya_stok','dokumen_biaya_stok','sumber_biaya_stok','alokasi_biaya_stok'}
    protected=table_fingerprints(c,moving)
    def protected_unchanged():
        actual=table_fingerprints(c,moving)
        if actual!=protected:report['unexpected_module_changes']=[dict(table=k,before=protected.get(k),after=actual.get(k))for k in sorted(set(protected)|set(actual))if protected.get(k)!=actual.get(k)]
        need(actual==protected,'Shipment changed an unrelated business table; see metadata-only unexpected_module_changes')
        dp_unchanged()
    for who,case in main.items():
        # Text may be corrected BEFORE fulfillment starts. Source revision2
        # must keep the original25kg snapshot even though the live master is30.
        noted=dict(case['raw'],referensi='Catatan sebelum penyerahan')
        noted_p=order_preview(case,case['order'],1,noted);order_save(case,case['order'],1,noted,noted_p)
        case.update(raw=noted,proposal=noted_p,order_rev=2)
        before=state();small=preview(case,uuid4(),0,raw_for(case,'1'))
        need((small['snapshot']['belum_ditagih_minor'],small['snapshot']['dp_minor'],small['snapshot']['neto_setelah_dp_minor'])==(40000000,50000000,-10000000),'DP exceeding fulfilled amount was mislabeled or silently allocated')
        unchanged(before)
        root,key=uuid4(),uuid4();raw=raw_for(case);before=state();p=preview(case,root,0,raw);unchanged(before)
        first=save(case,root,0,key,raw,p);a=versions(root);cost=1600000000 if who=='a'else 1680000000;remaining=1200000000 if who=='a'else 1120000000
        need((a[0]['snapshot']['belum_ditagih_minor'],a[0]['snapshot']['dp_minor'],a[0]['snapshot']['neto_setelah_dp_minor'])==(2400000000,50000000,2350000000),'Gross unbilled, separate DP or net contract position differs')
        need(len(a)==1 and a[0]['jumlah']==60 and a[0]['jumlah_dasar']==1500 and a[0]['nilai']==2400000000 and a[0]['hpp']==cost,'Partial60/25kg or independent FIFO/AVERAGE oracle differs')
        need((a[0]['rasio_satuan'],a[0]['rasio_dasar'])==(1,25),'Shipment recalculated source package using live30kg master')
        need(stock(case)==(1000,remaining)and stock(case,case['g2'])==(100,100000000),'Wrong warehouse quantity/value changed')
        need(journal_balance(case,'1201')==2400000000 and journal_balance(case,'4100')==-2400000000 and journal_balance(case,'5100')==cost and journal_balance(case,'1300')==-cost,'First shipment canonical journal oracle differs')
        reader_oracle(case,2400000000,'60',advance=50000000)
        original=deepcopy(a);before=state();need(save(case,root,0,key,raw,p)==first,'Shipment replay returned another event');unchanged(before)
        denied(lambda:save(case,root,0,key,dict(raw,referensi='Payload lain'),p),'P0003');unchanged(before)
        for invalid in('0','-1','0.0000001','1000000001'):
            denied(lambda:preview(case,uuid4(),0,raw_for(case,invalid)),'22023');unchanged(before)
        denied(lambda:preview(case,uuid4(),0,raw_for(case,'41')),{'22023','P0003'});unchanged(before)
        denied(lambda:preview(case,uuid4(),0,raw_for(case,serah_terima='tidak')),'22023');unchanged(before)
        denied(lambda:preview(case,uuid4(),0,raw_for(case,jatuh_tempo='')),'22023');unchanged(before)
        denied(lambda:preview(case,uuid4(),0,raw_for(case,jatuh_tempo=(day-timedelta(days=1)).isoformat())),'22023');unchanged(before)
        denied(lambda:preview(case,uuid4(),0,raw_for(case),action='kirim'),'22023');unchanged(before)
        denied(lambda:preview(case,uuid4(),0,dict(raw_for(case),hpp='1')),'22023');unchanged(before)
        # Initial release freezes ALL source order writes after any shipment
        # history. A new revision may not create a fresh fulfillment quota.
        denied(lambda:order_save(case,case['order'],case['order_rev'],case['raw'],case['proposal'],'hapus'),'P0003');unchanged(before)
        lower=deepcopy(case['raw']);lower['item'][0]['jumlah']='50';denied(lambda:order_preview(case,case['order'],case['order_rev'],lower),'P0003');unchanged(before)
        noted=dict(case['raw'],referensi='Perubahan setelah60 ditahan')
        denied(lambda:order_preview(case,case['order'],case['order_rev'],noted),'P0003');unchanged(before)
        root_b=uuid4();raw_b=raw_for(case,'40');p_b=preview(case,root_b,0,raw_b);save(case,root_b,0,uuid4(),raw_b,p_b)
        need(effective(case)==(100,4000000000,2800000000),'Order revision reset quota, revenue residual, or cost total')
        need(stock(case)==(0,0)and versions(root)==original,'Final40 did not consume exact residual or changed original shipment')
        need(journal_balance(case,'1201')==4000000000 and journal_balance(case,'4100')==-4000000000 and journal_balance(case,'5100')==2800000000,'Full shipment revenue/HPP not recognized once')
        reader_oracle(case,4000000000,'100',advance=50000000)
        # Replay still returns the original receipt after all quantity is fulfilled.
        old=dict(case);before=state();need(save(old,root,0,key,raw,p)==first,'Historical replay revalidated mutable source revision');unchanged(before)
        company_reconciles(who);dp_unchanged()
    report['checks']+=['partial60-then40-frozen25kg-master-now30kg-fifo-average-independent-oracle','canonical-unbilled-revenue-hpp-inventory-and-other-warehouse-unchanged','same-key-replay-before-and-after-source-text-revision-no-mutation','order-commercial-edit-delete-and-overfulfillment-denied','explicit-handover-due-precision-and-old-create-action-validation','pre-fulfillment-source-revision-retains-snapshot-later-source-writes-frozen','dp-financial-history-unchanged','gross-unbilled-and-separate-dp-net-contract-position-not-cash-due']
    # Ubah/Hapus are inverse-and-replacement events, never edits of old rows.
    corrections={who:new_order(cases[who,'correction'])for who in('a','b')}
    for who,case in corrections.items():
        root,key=uuid4(),uuid4();raw=raw_for(case,akun_belum_tagih='1202');p=preview(case,root,0,raw);save(case,root,0,key,raw,p);original=deepcopy(versions(root))
        for revision,quantity,cost in((1,'50',1300000000 if who=='a'else  1400000000),(2,'40',1000000000 if who=='a'else  1120000000)):
            changed=raw_for(case,quantity);proposal=preview(case,root,revision,changed)
            need(proposal['snapshot']['total_hpp']==cost,'Correction preview must use restored original cost layers, including previous inverse')
            write('CORRECTION46-PROGRESS.json',dict(who=who,basis_revision=revision,quantity=quantity,expected_hpp=cost,preview_hpp=proposal['snapshot']['total_hpp'],phase='BEFORE_ATOMIC_SAVE'))
            save(case,root,revision,uuid4(),changed,proposal)
            current=versions(root);need(current[0]==original[0]and current[-1]['hpp']==cost and current[-1]['pembalik_id']and current[-1]['jurnal_id'],'Correction overwrote source or recalculated wrong cost')
            need(stock(case)==(Decimal(2500)-Decimal(quantity)*25,2800000000-cost),'Correction stock quantity/value not exact source inverse plus replacement')
            reader_oracle(case,int(Decimal(quantity)*40000000),quantity,require_old_account=True)
        delete_raw=raw_for(case,'40');proposal=preview(case,root,3,delete_raw,'hapus');delete_key=uuid4();event=save(case,root,3,delete_key,delete_raw,proposal,'hapus')
        current=versions(root);need(len(current)==4 and current[0]==original[0]and current[-1]['aksi']=='hapus'and current[-1]['jumlah']==0 and current[-1]['hpp']==0 and current[-1]['jurnal_id']is None,'Delete did not preserve source and inverse-only terminal event')
        need(stock(case)==(2500,2800000000)and effective(case)==(0,0,0)and all(journal_balance(case,code)==0 for code in('1201','1202','4100','5100','1300')),'Delete did not restore original financial and stock state')
        reader_oracle(case,0,'0',require_old_account=True)
        before=state();need(save(case,root,3,delete_key,delete_raw,proposal,'hapus')==event,'Delete retry duplicated event');need(save(case,root,0,key,raw,p)==original[0]['id'],'Old replay after inverse chain changed identity');unchanged(before)
        company_reconciles(who);dp_unchanged()
    protected_unchanged()
    report['checks']+=['leaf-correction-two-times-original-cost-and-source-immutable','delete-inverse-only-restores-exact-stock-value-and-all-journal-balances','historical-replay-after-shipment-corrections-delete-one-event']
    # Each positive/negative journal is separately numbered by this source.
    need(c.execute("SELECT bool_and(n.mesin='SJ'AND n.nomor LIKE 'LJ-SJ-%%')FROM lajur.nomor_jurnal37 n WHERE n.jurnal_id IN(SELECT jurnal_id FROM lajur.versi_pengiriman46 UNION ALL SELECT pembalik_id FROM lajur.versi_pengiriman46)").fetchone()==(True,),'Shipment/reversal journal numbering is not SJ')
    need(c.execute("SELECT bool_and(nomor~'^SJ-[0-9]{4}-[0-9]{6,}$')FROM lajur.pengiriman46").fetchone()==(True,),'Shipment automatic document number absent')
    report['checks'].append('automatic-shipment-and-canonical-journal-numbers-distinct')
    # A failure reached AFTER the inverse journal but before the replacement
    # must erase the whole request, including cost/physical ordinals and number.
    case=corrections['a'];fault_root=uuid4();raw=raw_for(case,'10');p=preview(case,fault_root,0,raw);save(case,fault_root,0,uuid4(),raw,p)
    changed=raw_for(case,'9');proposal=preview(case,fault_root,1,changed);key=uuid4()
    mirror_key=c.execute('SELECT lajur._kunci_pengiriman46(%s,%s,%s)',(companies['lajur_pilot_a'],key,'balik')).fetchone()[0]
    number=c.execute('SELECT nomor FROM lajur.pengiriman46 WHERE id=%s',(fault_root,)).fetchone()[0]
    body=sql.SQL('''CREATE FUNCTION lajur.qa_pengiriman46_fault()RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $fault$
    BEGIN IF NEW.keterangan={note}THEN
      IF EXISTS(SELECT FROM lajur.jurnal WHERE perusahaan_id={tenant}AND permintaan_id={key})THEN RAISE EXCEPTION USING ERRCODE='P0001',MESSAGE='QA46_AFTER_MIRROR';
      ELSE RAISE EXCEPTION USING ERRCODE='P0001',MESSAGE='QA46_BEFORE_MIRROR';END IF;
    END IF;RETURN NEW;END $fault$''').format(note=sql.Literal('Penyerahan pelanggan · '+number),tenant=sql.Literal(companies['lajur_pilot_a']),key=sql.Literal(mirror_key))
    before=state()
    try:
        c.execute(body);c.execute('CREATE TRIGGER qa_pengiriman46_fault BEFORE INSERT ON lajur.draf FOR EACH ROW EXECUTE FUNCTION lajur.qa_pengiriman46_fault()')
        try:save(case,fault_root,1,key,changed,proposal)
        except psycopg.errors.RaiseException as exc:need(exc.diag.message_primary=='QA46_AFTER_MIRROR','Failure injected before inverse instead of after it')
        else:raise AssertionError('Replacement fault did not abort shipment correction')
    finally:
        c.execute('DROP TRIGGER IF EXISTS qa_pengiriman46_fault ON lajur.draf');c.execute('DROP FUNCTION IF EXISTS lajur.qa_pengiriman46_fault()')
    unchanged(before);need(modules['ship46'].ready(c),'Fixture fault cleanup did not restore gate catalogue')
    report['checks'].append('after-inverse-before-replacement-fault-rolls-back-stock-cost-gl-audit-and-counter')
    # Legitimate new activity depends on the cost/physical pair. Correcting a
    # prior shipment must not silently consume a new receipt's price.
    before_purchase=table_fingerprints(c,moving)
    purchase('a',case['g1'],case['product'],1,1200000)
    after_purchase=table_fingerprints(c,moving)
    changed_purchase={k for k in set(before_purchase)|set(after_purchase)if before_purchase.get(k)!=after_purchase.get(k)}
    need(changed_purchase=={'nomor_pembelian_barang','pembelian_barang_stok','item_pembelian_barang_stok'},'Downstream fixture receipt changed unexpected module tables')
    protected=after_purchase
    before=state();denied(lambda:preview(case,fault_root,1,changed),'P0003');denied(lambda:preview(case,fault_root,1,raw,'hapus'),'P0003');unchanged(before)
    report['checks'].append('downstream-physical-and-cost-activity-blocks-prior-shipment-correction-delete')
    # Distinct warehouse locks cannot replace the source-order quota lock:
    # both contenders have 2,500kg available but only one may ship60 of100.
    race_case=new_order(cases['a','race']);roots=[uuid4(),uuid4()];keys=[uuid4(),uuid4()]
    inputs=[raw_for(race_case),raw_for(race_case,gudang=str(race_case['g2']))];proposals=[preview(race_case,root,0,value)for root,value in zip(roots,inputs)]
    barrier=Barrier(2)
    def contender(index):
        barrier.wait(timeout=10)
        try:return'saved',save(race_case,roots[index],0,keys[index],inputs[index],proposals[index])
        except psycopg.Error as exc:need(exc.sqlstate=='P0003','Quota race did not reject stale source/snapshot cleanly');return'stale',None
    with ThreadPoolExecutor(max_workers=2)as pool:outcomes=list(pool.map(contender,range(2)))
    need(sorted(x[0]for x in outcomes)==['saved','stale']and effective(race_case)[0]==60,'Concurrent different-warehouse shipments exceeded source quota')
    winner=next(i for i,x in enumerate(outcomes)if x[0]=='saved');before=state()
    with ThreadPoolExecutor(max_workers=2)as pool:retries=list(pool.map(lambda _:save(race_case,roots[winner],0,keys[winner],inputs[winner],proposals[winner]),range(2)))
    need(retries[0]==retries[1]==outcomes[winner][1],'Concurrent retry returned a second shipment');unchanged(before)
    denied(lambda:preview(race_case,uuid4(),0,raw_for(race_case,'1',gudang=str(race_case['g3']))),'22023');unchanged(before)
    report['checks']+=['source-quota-race-across-two-stocked-warehouses-one-winner','concurrent-identical-request-replay-no-new-stock-gl-or-number','empty-warehouse-stock-shortage-denied-atomically']
    # Source edit and shipment use the SAME order root lock. Recheck the
    # latest source after waiting; neither stale request may escape as a write.
    source_case=new_order(cases['a','race']);source_case['g1']=race_case['g2']if winner==0 else race_case['g1']
    root,key=uuid4(),uuid4();ship_raw=raw_for(source_case,'20');ship_p=preview(source_case,root,0,ship_raw)
    next_raw=deepcopy(source_case['raw']);next_raw['item'][0]['jumlah']='10'
    next_p=order_preview(source_case,source_case['order'],1,next_raw)
    before_ship={k:v for k,v in state().items()if k not in ORDER_TABLES}
    with ThreadPoolExecutor(max_workers=1)as pool:
        with actor()as held:
            order_save(source_case,source_case['order'],1,next_raw,next_p,conn=held)
            future=pool.submit(denied,lambda:save(source_case,root,0,key,ship_raw,ship_p),'P0003')
            _wait(c,'SELECT lajur.simpan_pengiriman46%','Shipment did not wait for order edit source lock')
        future.result(timeout=15)
    need({k:v for k,v in state().items()if k not in ORDER_TABLES}==before_ship,'Stale shipment after source edit wrote financial/stock state')
    delete_case=new_order(cases['a','race']);delete_case['g1']=source_case['g1'];root,key=uuid4(),uuid4();ship_raw=raw_for(delete_case,'20');ship_p=preview(delete_case,root,0,ship_raw)
    with ThreadPoolExecutor(max_workers=1)as pool:
        with actor()as held:
            call_save(held,delete_case,root,0,key,ship_raw,ship_p)
            future=pool.submit(denied,lambda:order_save(delete_case,delete_case['order'],1,delete_case['raw'],delete_case['proposal'],'hapus'),'P0003')
            _wait(c,'SELECT lajur.simpan_pemesanan44%','Order delete did not wait for shipment source lock')
        future.result(timeout=15)
    need(c.execute('SELECT count(*)FROM lajur.versi_pemesanan44 WHERE akar_id=%s',(delete_case['order'],)).fetchone()==(1,),'Order delete left a tombstone after shipment won')
    report['checks']+=['order-edit-wins-stale-shipment-rejected-after-source-lock-wait','shipment-wins-order-delete-rejected-no-orphan-source']
    # Shared financial request reservations must protect parent and every
    # journal child without breaking completed non-shipment journal replay.
    def generic(key,draft=None):
        draft=draft or uuid4()
        with actor()as conn:
            user=conn.execute('SELECT pengguna_id FROM lajur.konteks()').fetchone()[0]
            conn.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,%s,%s)',(draft,companies['lajur_pilot_a'],user,'Pembanding request sintetis',Jsonb([dict(akun='1131',debit=100,kredit=0),dict(akun='3100',debit=0,kredit=100)])))
            return conn.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(draft,day,key)).fetchone()[0]
    old_key=uuid4();old_j=generic(old_key);before=state()
    with actor()as conn:
        conn.execute('SELECT pg_advisory_xact_lock(7146081,91)');conn.execute('SELECT pg_advisory_xact_lock(7146072,92)')
        need(conn.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(old_j,day,old_key)).fetchone()==(old_j,),'Completed generic replay added a late request lock')
    unchanged(before)
    for leg in('induk','catat'):
        request=uuid4();root=uuid4();raw=raw_for(corrections['a'],'1');p=preview(corrections['a'],root,0,raw)
        used=request if leg=='induk'else c.execute('SELECT lajur._kunci_pengiriman46(%s,%s,%s)',(companies['lajur_pilot_a'],request,leg)).fetchone()[0]
        generic(used);before=state();denied(lambda:save(corrections['a'],root,0,request,raw,p),'P0003');unchanged(before)
    reserved=[row[0]for row in c.execute('SELECT permintaan_id FROM lajur.reservasi_pengiriman46 WHERE peristiwa_id=%s',(outcomes[winner][1],)).fetchall()]
    need(len(reserved)==2,'Shipment parent/child reservation absent')
    for request in reserved:
        before=state();denied(lambda:generic(request),'P0003');unchanged(before)
    report['checks']+=['shared-completed-journal-replay-keeps-no-late-request-fastpath','shipment-parent-child-reject-existing-other-journal','generic-posting-rejects-shipment-parent-and-child-reservations']
    protected_unchanged()
    # No tax instruction may be lost just because the selected item is untaxed
    # or an instructed zero-rate document happens to have zero tax in currency.
    for mixed in(False,True):
        tax_case=cases['a','correction'];traw=order_raw(tax_case)
        if mixed:
            second=deepcopy(traw['item'][0]);second.update(id=str(uuid4()),produk=str(cases['a','zero']['product']),satuan='kg',jumlah='1',harga='1',versi_ppn=str(taxes['a']));traw['item'].append(second)
        else:traw['item'][0]['versi_ppn']=str(taxes['a'])
        tax_order=new_order(tax_case,traw);before=state();denied(lambda:preview(tax_order,uuid4(),0,raw_for(tax_order,'1')),'22023');unchanged(before)
    report['checks'].append('whole-order-zero-rate-or-mixed-tax-instruction-blocked-before-any-posting')
    # Cross-company IDs cannot be used through the API or direct raw reads.
    before=state();denied(lambda:preview(main['a'],uuid4(),0,raw_for(main['a'],'1'),who='b'),'P0003');unchanged(before)
    for who,other in(('a','b'),('b','a')):
        with actor(who)as conn:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY')
            need(conn.execute('SELECT count(*)FROM lajur.versi_pengiriman46 WHERE pesanan_id=%s',(main[other]['order'],)).fetchone()==(0,),'Other tenant shipment source visible')
        with actor(who)as conn:denied(lambda:conn.execute('UPDATE lajur.versi_pengiriman46 SET referensi=referensi'),'42501')
    member=c.execute("SELECT p.pengguna_id,p.perusahaan_id,m.aktif,m.peran FROM lajur.prinsipal p JOIN lajur.keanggotaan m ON(m.pengguna_id,m.perusahaan_id)=(p.pengguna_id,p.perusahaan_id)WHERE p.role_name='lajur_pilot_a'").fetchone()
    for change in('nonactive','viewer'):
        before=state()
        try:
            c.execute('UPDATE lajur.keanggotaan SET aktif=%s,peran=%s WHERE(pengguna_id,perusahaan_id)=(%s,%s)',(change!='nonactive','viewer'if change=='viewer'else member[3],member[0],member[1]))
            denied(lambda:save(race_case,roots[winner],0,keys[winner],inputs[winner],proposals[winner]),'42501')
        finally:c.execute('UPDATE lajur.keanggotaan SET aktif=%s,peran=%s WHERE(pengguna_id,perusahaan_id)=(%s,%s)',(member[2],member[3],member[0],member[1]))
        unchanged(before)
    try:
        c.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s AND %s BETWEEN awal AND akhir',(companies['lajur_pilot_a'],day));before=state()
        denied(lambda:preview(race_case,roots[winner],1,inputs[winner],'hapus'),'22023');unchanged(before)
    finally:c.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s AND %s BETWEEN awal AND akhir',(companies['lajur_pilot_a'],day))
    report['checks']+=['tenant-source-write-and-raw-read-isolation','raw-dml-denied','revoked-member-viewer-replay-denied-before-success-receipt','closed-original-period-blocks-delete']
    # Source total1sen over100kg: a60kg rounded1sen delivery would leave a
    # positive40kg promise with zero residual value. That partial must reject;
    # full100kg still accepts a legitimate below-cost sale, not a fake margin rule.
    rcase=cases['a','correction'];rraw=order_raw(rcase,'100','kg','0.01');rraw['item'][0].update(diskon_jenis='nominal',diskon='0.99')
    rounding=new_order(rcase,rraw);root=uuid4();partial=raw_for(rounding,'60',gudang=str(rounding['g2']));before=state()
    denied(lambda:preview(rounding,root,0,partial),'22023');unchanged(before)
    full=raw_for(rounding,'100',gudang=str(rounding['g2']));p=preview(rounding,root,0,full);save(rounding,root,0,uuid4(),full,p)
    need(versions(root)[0]['nilai']==1 and stock(rounding,rounding['g2'])==(0,0),'Valid full residual delivery rejected or lost source value')
    report['checks'].append('partial-cannot-strand-positive-quantity-at-zero-value-full-below-cost-delivery-accepted')
    # Micro quantities and remaining-value rounding: 3micro/1sen ->0,1,0sen.
    for who in('a','b'):
        z=new_order(cases[who,'zero'],order_raw(cases[who,'zero'],'0.000003','kg','10000'));costs=[];values=[]
        for _ in range(3):
            root=uuid4();raw=raw_for(z,'0.000001');proposal=preview(z,root,0,raw);save(z,root,0,uuid4(),raw,proposal)
            row=versions(root)[0];costs.append(row['hpp']);values.append(row['nilai'])
        need(costs==[0,1,0]and values==[1,1,1]and stock(z)==(0,0),'Zero-cost positive quantity/residual last carry differs')
        need(journal_balance(z,'5100')==1 and journal_balance(z,'1201')==3,'Micro cost or revenue journals duplicated/dropped')
        need(c.execute('SELECT count(*)FROM lajur.baris_jurnal WHERE jurnal_id IN(SELECT jurnal_id FROM lajur.versi_pengiriman46 WHERE pesanan_id=%s)AND debit=0 AND kredit=0',(z['order'],)).fetchone()==(0,),'Zero HPP created a zero journal line')
    report['checks'].append('positive-micro-quantity-zero-cost-allowed-last-residue-0-1-0-exact-no-zero-journal-line')
    # The browser may add its four own advances, but cannot alter any existing
    # payment fact. Verify append-only rows and exact counter increments, rather
    # than excluding the payment module from the invariant without proof.
    protected_unchanged();unrelated_before=table_fingerprints(c,moving|DP_TABLES)
    dp_immutable=('dp_pemesanan45','versi_dp_pemesanan45','reservasi_dp_pemesanan45')
    def json_rows(table):
        return c.execute(sql.SQL('SELECT to_jsonb(t)::text FROM lajur.{} t ORDER BY to_jsonb(t)::text').format(sql.Identifier(table))).fetchall()
    dp_old={table:set(row[0]for row in json_rows(table))for table in dp_immutable}
    counters_before={(tenant,year):last for tenant,year,last in c.execute('SELECT perusahaan_id,tahun,terakhir FROM lajur.nomor_dp_pemesanan45').fetchall()}
    from qa.pengiriman.browser_pg import run as run_browser
    browser=run_browser(base,passwords,companies,browser_products,customers,browser_warehouses,out)
    need(browser.get('status','').startswith('PASS'),'Actual shipment browser journeys did not pass')
    need(table_fingerprints(c,moving|DP_TABLES)==unrelated_before,'Shipment browser changed unrelated module/master data')
    expected_added={'dp_pemesanan45':4,'versi_dp_pemesanan45':4,'reservasi_dp_pemesanan45':8}
    for table in dp_immutable:
        after=set(row[0]for row in json_rows(table))
        need(dp_old[table]<=after and len(after)-len(dp_old[table])==expected_added[table],'Browser changed old DP facts or added unexpected receipt legs: '+table)
    counters_after={(tenant,year):last for tenant,year,last in c.execute('SELECT perusahaan_id,tahun,terakhir FROM lajur.nomor_dp_pemesanan45').fetchall()}
    need(set(counters_after)==set(counters_before)and all(counters_after[key]==value+2 for key,value in counters_before.items()),'Browser receipt counters did not increase exactly twice per company')
    protected=table_fingerprints(c,moving);dp_before={k:v for k,v in state().items()if k in DP_TABLES}
    report['browser']=dict(status=browser['status'],checks=len(browser['checks']),request_reconciliation=browser['request_reconciliation'],application_connections=browser['application_connections'],connections_closed=browser['connections_closed'],new_advances=4,old_advances_unchanged=True)
    report['checks'].append('actual-browser1366-390-light-dark-entry-two-leaf-corrections-delete-cancel-reports-pause-and-old-DP-immutable')
    sanitized_browser=json.loads((out/'BROWSER44-REPORT.json').read_text())
    need(sanitized_browser['status']==browser['status']and sanitized_browser['source_sha']==browser['source_sha'],'Sanitized browser receipt identity differs')
    write('BROWSER46-REPORT.json',dict(sanitized_browser,feature='pengiriman46'))
    # December handover / January billing is represented by handover events now;
    # future invoicing must consume these sources without new income/HPP/stock.
    for who in('a','b'):
        case=new_order(cases[who,'cutoff']);d1=date(day.year,12,31);d2=date(day.year+1,1,2)
        for quantity,received in(('60',d1),('40',d2)):
            root=uuid4();raw=raw_for(case,quantity,tanggal=received.isoformat(),jatuh_tempo=(received+timedelta(days=30)).isoformat());p=preview(case,root,0,raw);save(case,root,0,uuid4(),raw,p)
        cost=1600000000 if who=='a'else  1680000000;remaining=1200000000 if who=='a'else  1120000000
        need(stock(case,cutoff=d1)==(1000,remaining)and journal_balance(case,'1201',d1)==2400000000 and journal_balance(case,'5100',d1)==cost,'Year-end cutoff moved handover recognition to later billing period')
        need(stock(case)==(0,0)and journal_balance(case,'1201')==4000000000 and journal_balance(case,'5100')==2800000000,'Two-year partial totals differ')
        reader_oracle(case,2400000000,'100',cutoff=d1)
        reader_oracle(case,4000000000,'100',cutoff=d2)
        company_reconciles(who)
    protected_unchanged();report['checks'].append('december60-january40-cutoff-stock-unbilled-revenue-hpp-exact-once')
    report['checks']+=['actual-readonly-ar-aging-and-fulfillment-readers-match-independent-oracles','actual-ar-full-gl-control-retains-zeroed-historical-source-account','actual-order-gross-dp-and-net-position-reader-does-not-allocate-payments']
    # Both canonical ordinal streams must be gap-free and every shipment leg
    # must have exactly one linked physical event and a cost document.
    for who in('a','b'):
        with actor(who)as conn:
            physical=conn.execute('SELECT ordinal FROM lajur.dokumen_fisik_stok ORDER BY ordinal').fetchall()
            need([row[0]for row in physical]==list(range(1,len(physical)+1)),'Physical stream ordinal gap or duplicate')
            cost=conn.execute('SELECT ordinal FROM lajur.dokumen_biaya_stok ORDER BY ordinal').fetchall()
            need([row[0]for row in cost]==list(range(1,len(cost)+1)),'Cost stream ordinal gap or duplicate')
    invalid=c.execute("""SELECT count(*)FROM lajur.versi_pengiriman46 v WHERE
      (v.ordinal_keluar IS NOT NULL AND NOT EXISTS(SELECT FROM lajur.dokumen_biaya_stok d WHERE(d.perusahaan_id,d.modul,d.dokumen_id,d.leg)=(v.perusahaan_id,'pengiriman',v.id,'masuk')))
      OR(v.ordinal_balik IS NOT NULL AND NOT EXISTS(SELECT FROM lajur.dokumen_biaya_stok d WHERE(d.perusahaan_id,d.modul,d.dokumen_id,d.leg)=(v.perusahaan_id,'pengiriman_balik',v.id,'balik')))""").fetchone()[0]
    need(invalid==0,'Shipment stock legs lack exact cost provenance documents')
    audit=c.execute("""SELECT count(*)FROM lajur.draf d WHERE
      (SELECT count(*)FROM lajur.audit_draf a WHERE(a.perusahaan_id,a.draf_id,a.tindakan,a.revisi,a.pengguna_id)=(d.perusahaan_id,d.id,'buat',1,d.dibuat_oleh))<>1
      OR NOT EXISTS(SELECT FROM lajur.jurnal j WHERE(j.perusahaan_id,j.draf_id,j.diposting_oleh)=(d.perusahaan_id,d.id,d.dibuat_oleh))""").fetchone()[0]
    need(audit==0,'A fixture posting draft lacks its exact create audit or canonical journal')
    report['checks']+=['physical-and-cost-ordinal-streams-gap-free','every-shipment-inverse-replacement-cost-provenance-exact','every-posted-draft-has-one-create-audit-and-canonical-journal']
    report.update(browser_tested=True,future_source_invoice_tested=False,dispatch_retained_control_supported=False,
                  oracle=dict(source_quantity='100 karung',ratio='25kg/karung',initial_quantity_kg=2500,initial_value_minor=2800000000,
                              fifo_first_hpp_minor=1600000000,average_first_hpp_minor=1680000000,total_revenue_minor=4000000000))
    _restore(c,admin,actor,docker,container,modules,observed,report,write)
    need(c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND pid<>pg_backend_pid()").fetchone()==(0,),'Synthetic fixture connection leaked')
    report['checks'].append('fixture-connections-cleaned')


def _wait(c,query_prefix,message):
    deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        if c.execute("SELECT EXISTS(SELECT FROM pg_stat_activity WHERE datname='postgres'AND usename='lajur_pilot_a'AND wait_event_type='Lock'AND query LIKE %s)",(query_prefix,)).fetchone()==(True,):return
        time.sleep(.02)
    raise AssertionError(message)


def _restore(c,admin,actor,docker,container,modules,observed,report,write):
    canonical=table_fingerprints(c);name='pengiriman46_restore_'+uuid4().hex;dump='/tmp/'+name+'.dump';created=False
    result=dict(status='STARTED_SYNTHETIC_RESTORE',tables=len(canonical),rows_sha256=fingerprint_digest(canonical),dump_uploaded=False,cleanup=False)
    try:
        started=time.monotonic();docker('exec','--user','postgres',container,'pg_dump','-w','-U','postgres','-h','/var/run/postgresql','-Fc','-f',dump,'-d','postgres');result['dump_seconds']=round(time.monotonic()-started,3);result['dump_bytes']=int(docker('exec','--user','postgres',container,'stat','-c','%s','--',dump))
        docker('exec','--user','postgres',container,'createdb','-w','-U','postgres','-h','/var/run/postgresql','-T','template0','--',name);created=True
        started=time.monotonic();docker('exec','--user','postgres',container,'pg_restore','-w','-U','postgres','-h','/var/run/postgresql','--exit-on-error','--single-transaction','-d',name,dump);result['restore_seconds']=round(time.monotonic()-started,3)
        c.execute(sql.SQL('REVOKE ALL ON DATABASE {} FROM PUBLIC').format(sql.Identifier(name)));c.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b').format(sql.Identifier(name)))
        with admin(name)as restored:
            need(table_fingerprints(restored)==canonical,'Restored shipment rows differ');need({label:restored.execute(module.CATALOG).fetchone()[0]for label,module in modules.items()}==observed,'Restored shipment metadata differs')
        for who in('a','b'):
            with actor(who,name)as conn:
                need(modules['ship46'].ready(conn),'Restored runtime gate not ready');need(conn.execute('SELECT count(*)FROM lajur.pengiriman46').fetchone()[0]>0,'Restored tenant shipment source missing')
                need(conn.execute('SELECT count(*)FROM lajur.pengiriman46 WHERE perusahaan_id<>(SELECT perusahaan_id FROM lajur.konteks())').fetchone()==(0,),'Restored shipment tenant isolation differs')
        result.update(status='PASS_SYNTHETIC_DUMP_RESTORE',all_rows_and_catalogues_identical=True,two_tenant_runtime_ready=True)
    finally:
        if created:docker('exec','--user','postgres',container,'dropdb','-w','-U','postgres','-h','/var/run/postgresql','--',name)
        docker('exec','--user','postgres',container,'rm','-f','--',dump);need(c.execute('SELECT NOT EXISTS(SELECT FROM pg_database WHERE datname=%s)',(name,)).fetchone()==(True,),'Restore database not cleaned');result['cleanup']=True;write('RESTORE46-REPORT.json',result)
    need(table_fingerprints(c)==canonical,'Restore changed original source fixture');report['checks']+=['native114-table-dump-restore-identical','restored-runtime-two-tenants-and-temp-data-cleaned']

if __name__=='__main__':main()
