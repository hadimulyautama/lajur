"""DP45 targeted QA on a disposable, native PostgreSQL18.7 TLS fixture.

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
FINANCIAL_TABLES={'draf','audit_draf','jurnal','baris_jurnal','audit_posting','nomor_jurnal37','urut_nomor_jurnal37','antrean_nomor_jurnal37'}

def need(ok,message):
    if not ok:raise AssertionError(message)

def main():
    need(os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('LAJUR_DP_QA_FIXTURE')=='DP45_CORE_ONLY','DP45 disposable GitHub fixture only')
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
    report=dict(status='STARTED_DP45_SYNTHETIC_CORE',source_sha=os.environ['LAJUR_QUOTE_QA_SHA'],checks=[],limits=['not full CI','not hosted data','not release/platform approval','no taxpayer classification','no allocation/refund/shipment support'])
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
            paths=sorted(p for p in(ROOT/'migrations').glob('*.sql')if 4<=int(p.name[:4])<=44);need(len(paths)==41,'Exact baseline registry4through44 required')
            with c.transaction():
                c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('CREATE TABLE lajur.migrasi_modul(versi text PRIMARY KEY,sha256 text NOT NULL)')
                for path in paths:
                    c.execute(path.read_text());c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(path.stem,hashlib.sha256(path.read_bytes()).hexdigest()))
            modules={label:importlib.import_module('app.'+name)for label,name in(('dp45','dp_pemesanan_gate'),('order44','pemesanan_gate'),('quote43','penawaran_gate'),('stock34','formula_opsional_gate'),('system41','otomasi_perusahaan_gate'),('number37','nomor_jurnal_gate'))}
            gate=modules['dp45'];order_gate=modules['order44']
            def catalogues():return {name:c.execute(module.CATALOG).fetchone()[0]for name,module in modules.items()if name!='dp45'}
            baseline_rows=table_fingerprints(c);baseline_catalogues=catalogues()
            need(len(baseline_rows)==106 and order_gate.ready(c),'Exact baseline schema44 not ready')
            migration=ROOT/'migrations'/'0045_dp_pemesanan.sql';migration_sha=hashlib.sha256(migration.read_bytes()).hexdigest()
            with c.transaction(force_rollback=True):
                c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(migration.read_text());c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(migration.stem,migration_sha))
            need(table_fingerprints(c)==baseline_rows and catalogues()==baseline_catalogues,'Rollback45 changed baseline rows or metadata')
            need(not gate.installed(c),'Rollback45 left partial footprint')
            write('ROLLBACK45-REPORT.json',dict(status='PASS_SYNTHETIC_ROLLBACK45_TO44',tables=106,rows_and_catalogues_identical=True,rows_sha256=fingerprint_digest(baseline_rows)))
            report['checks'].append('migration45-rollback-keeps44-rows-and-metadata')
            if gate.pinned():
                from qa.dp_pemesanan.operator_pg import rehearse
                c,recovery=rehearse(docker=docker,container=container,connection=c,reopen=admin,resources=resources,base=base,out=out,root=ROOT)
                need(isinstance(recovery,dict)and recovery.get('status','').startswith('PASS'),'Official DP45 operator rehearsal did not return PASS')
                report['operator_recovery']=recovery;report['official_operator_tested']=True;report['frozen_cold_start_tested']=True
                report['checks'].append('official-operator45-recovery-replay-and-frozen-cold-start')
            else:
                with c.transaction():
                    c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(migration.read_text());c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(migration.stem,migration_sha))
            observed={name:c.execute(module.CATALOG).fetchone()[0]for name,module in modules.items()}
            check_results=[]
            for query,params,expected in gate.checks():
                actual=c.execute(query,params).fetchone()
                check_results.append(dict(query_sha256=hashlib.sha256(query.encode()).hexdigest(),expected=expected,actual=actual[0]if actual and len(actual)==1 else actual,matches=actual==(expected,)))
            write('DP45-PINS.json',dict(status='DIAGNOSTIC_NOT_QA_OR_RELEASE_APPROVAL',migration_sha256=migration_sha,before44=baseline_catalogues,after45=observed,checks=check_results,pinned=gate.pinned(),tables=len(table_fingerprints(c))))
            need(len(table_fingerprints(c))==110,'DP45 must add exactly four tables')
            if not gate.pinned():
                report['status']='DISCOVERY_ONLY_UNPINNED_NOT_QA_PASS'
                raise AssertionError('DP45 pins not reviewed; discovery only')
            need(gate.MIGRATION_SHA==migration_sha and observed['dp45']==gate.EXPECTED and gate.ready(c),'Exact pinned DP45 runtime not ready')
            for who,secret in(('identity',passwords[0]),('a',passwords[1]),('b',passwords[2])):
                with psycopg.connect(**base,user='lajur_pilot_'+who,password=secret)as conn:need(gate.ready(conn),'Nonprivileged gate not ready: '+who)
            async def async_gate():
                for who,secret in(('identity',passwords[0]),('a',passwords[1]),('b',passwords[2])):
                    async with await psycopg.AsyncConnection.connect(**base,user='lajur_pilot_'+who,password=secret)as conn:need(await gate.async_ready(conn),'Async DP gate not ready: '+who)
            asyncio.run(async_gate());report['checks'].append('identity-a-b-sync-async-pinned-gates-ready')
            from app import dp_pemesanan_startup45 as frozen45
            need(frozen45.expected_system_catalogue(c)==observed['system41'],'Frozen45 did not accept exact installed system catalogue')
            for version in('0043_penawaran','0044_pemesanan'):
                for corruption in('missing','wrong-sha'):
                    with c.transaction(force_rollback=True):
                        c.execute('SET LOCAL ROLE lajur_pilot_owner')
                        if corruption=='missing':c.execute('DELETE FROM lajur.migrasi_modul WHERE versi=%s',(version,))
                        else:c.execute('UPDATE lajur.migrasi_modul SET sha256=%s WHERE versi=%s',('0'*64,version))
                        try:frozen45.expected_system_catalogue(c)
                        except ValueError:pass
                        else:raise AssertionError('Frozen45 accepted corrupt prerequisite marker '+version+' '+corruption)
                    need(frozen45.expected_system_catalogue(c)==observed['system41']and gate.ready(c),'Frozen45 did not recover after marker rollback')
            with c.transaction(force_rollback=True):
                c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('GRANT EXECUTE ON FUNCTION lajur._snapshot_dp_pemesanan45(uuid,uuid,integer,uuid,integer,text,jsonb,uuid)TO PUBLIC')
                need(not gate.ready(c),'DP gate accepted tampered private helper ACL')
                try:frozen45.expected_system_catalogue(c)
                except ValueError:pass
                else:raise AssertionError('Frozen45 accepted tampered helper ACL')
            need(gate.ready(c)and frozen45.expected_system_catalogue(c)==observed['system41'],'ACL rollback did not restore exact runtime/startup')
            report['checks']+=['frozen45-exact-startup-catalogue','missing-and-wrong43-44-registry-markers-fail-closed','private-helper-acl-tamper-fails-runtime-and-startup-rollback-recovers']
            _functional(c,actor,admin,docker,container,base,passwords,out,modules,observed,report,denied,write)
            report.update(status='PASS_DP45_SYNTHETIC_CORE_NOT_RELEASE_APPROVAL',postgres='18.7',migration_sha256=migration_sha,tables=110,pinned_runtime_ready=True)
        except BaseException as exc:
            if not report['status'].startswith('DISCOVERY_ONLY'):report['status']='FAIL_DP45_SYNTHETIC_CORE'
            report['error_type']=type(exc).__name__;report['error']=str(exc)
            raise
        finally:write('DP45-CORE-REPORT.json',report)
    print(json.dumps(dict(status=report['status'],checks=len(report['checks']),source_sha=report['source_sha'])))


def _functional(c,actor,admin,docker,container,base,passwords,out,modules,observed,report,denied,write):
    companies=dict(c.execute('SELECT role_name,perusahaan_id FROM lajur.prinsipal').fetchall())
    products,customers,taxes={},{},{}
    for who in('a','b'):
        with actor(who)as conn:
            conn.execute('SELECT lajur.siapkan_akun_awal()')
            for code,name,category,normal,parent in(('1131','Bank A sintetis','aset','debit','1130'),('1132','Bank B sintetis','aset','debit','1130'),('1133','Bank C sintetis','aset','debit','1130'),('2301','Uang muka pelanggan sintetis','liabilitas','kredit','2000'),('2291','PPN sintetis','liabilitas','kredit','2200')):
                conn.execute('SELECT lajur.buat_rekening(%s,%s,%s,%s,%s)',(code,name,category,normal,parent))
            customer,product,tax,version=[uuid4()for _ in range(4)]
            conn.execute('SELECT lajur.simpan_kontak('+','.join(['%s']*11)+')',(customer,0,['pelanggan'],'Pelanggan contoh '+who,'Perusahaan contoh','contoh@fixture.invalid','','Alamat contoh',Jsonb({}),'',True))
            conn.execute('SELECT lajur.simpan_produk('+','.join(['%s']*16)+')',(product,0,'DP-ITEM','Barang contoh','barang','Bahan','','kg',True,True,Decimal('100'),None,None,None,True,Jsonb([])))
            conn.execute('SELECT lajur.tambah_versi_pajak('+','.join(['%s']*17)+')',(tax,0,'DP-SYN0','PPN nol sintetis','jual',version,'2026-01-01',None,'nol',Decimal('0'),'umum',1,1,'2291','https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021','Fixture, bukan penetapan pajak',False))
            products[who],customers[who],taxes[who]=product,customer,(tax,version)
    other_customer=uuid4()
    with actor()as conn:conn.execute('SELECT lajur.simpan_kontak('+','.join(['%s']*11)+')',(other_customer,0,['pelanggan'],'Pelanggan kedua contoh a','Perusahaan contoh','kedua@fixture.invalid','','Alamat kedua',Jsonb({}),'',True))
    def order_raw(who='a',amount='1000000',**changes):
        value=dict(pelanggan=str(customers[who]),tanggal='2026-12-06',jatuh_tempo='',termin='Custom',referensi='',harga_termasuk_pajak=False,pesan='',item=[dict(id=str(uuid4()),produk=str(products[who]),produk_revisi='1',deskripsi='Barang contoh',jumlah='1',satuan='kg',harga=amount,diskon_jenis='persen',diskon='0',versi_ppn='')]);value.update(changes)
        return pemesanan.normalize_input(value)
    def order_preview(root,rev,raw,who='a'):
        with actor(who)as conn:return conn.execute('SELECT lajur.pratinjau_pemesanan44(%s,%s,%s,%s)',(root,rev,Jsonb(raw),None)).fetchone()[0]
    def order_save(root,rev,raw,proposal,who='a',action=None):
        with actor(who)as conn:return conn.execute('SELECT lajur.simpan_pemesanan44('+','.join(['%s']*8)+')',(root,rev,uuid4(),action or('buat'if rev==0 else'ubah'),'dihapus'if action=='hapus'else'open',Jsonb(raw),proposal['fingerprint'],None)).fetchone()[0]
    def new_order(who='a',amount='1000000',raw=None):
        root=uuid4();raw=raw or order_raw(who,amount);p=order_preview(root,0,raw,who);order_save(root,0,raw,p,who);return root,raw,p
    def dp_raw(amount='300000',bank='1131',**changes):
        value=dict(tanggal='2026-12-06',rekening=bank,akun_uang_muka='2301',jumlah=amount,referensi='DP sintetis');value.update(changes);return value
    def preview(order,root,rev,raw,who='a',order_rev=1,action=None):
        with actor(who)as conn:return conn.execute('SELECT lajur.pratinjau_dp_pemesanan45(%s,%s,%s,%s,%s,%s)',(order,order_rev,root,rev,action or('terima'if rev==0 else'ubah'),Jsonb(raw))).fetchone()[0]
    def save(order,root,rev,key,raw,p,who='a',order_rev=1,action=None):
        with actor(who)as conn:return conn.execute('SELECT lajur.simpan_dp_pemesanan45('+','.join(['%s']*8)+')',(order,order_rev,root,rev,key,action or('terima'if rev==0 else'ubah'),Jsonb(raw),p['fingerprint'])).fetchone()[0]
    def call_save(conn,order,root,rev,key,raw,p,order_rev=1,action=None):
        return conn.execute('SELECT lajur.simpan_dp_pemesanan45('+','.join(['%s']*8)+')',(order,order_rev,root,rev,key,action or('terima'if rev==0 else'ubah'),Jsonb(raw),p['fingerprint'])).fetchone()[0]
    def state():return table_fingerprints(c)
    def unchanged(before):need(state()==before,'Denied, replay, preview or cancelled operation mutated rows/counters')
    def rows(root):return c.execute('SELECT id,revisi,aksi,jumlah_minor,snapshot,jurnal_id,pembalik_id FROM lajur.versi_dp_pemesanan45 WHERE akar_id=%s ORDER BY revisi',(root,)).fetchall()
    def balance(order,code,cutoff='2026-12-31'):
        return c.execute('SELECT coalesce(sum(b.debit-b.kredit),0)FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id)WHERE b.akun=%s AND j.tanggal<=%s AND j.id IN(SELECT jurnal_id FROM lajur.versi_dp_pemesanan45 WHERE pesanan_id=%s UNION ALL SELECT pembalik_id FROM lajur.versi_dp_pemesanan45 WHERE pesanan_id=%s)',(code,cutoff,order,order)).fetchone()[0]
    def changed_table_metadata(before,after):
        return [dict(table=name,before_rows=before.get(name,(None,None))[0],after_rows=after.get(name,(None,None))[0],
                     before_md5=before.get(name,(None,None))[1],after_md5=after.get(name,(None,None))[1])
                for name in sorted(set(before)|set(after))if before.get(name)!=after.get(name)]
    # Posting creates a draft and its immutable audit through catat_draf0001.
    # Classifying that audit as legitimate does not exempt it from proof:
    # this fixture only inserts fully posted drafts, never edits them.
    baseline_drafts=[row[0]for row in c.execute('SELECT id FROM lajur.draf ORDER BY id').fetchall()]
    baseline_audit_max=c.execute('SELECT coalesce(max(id),0)FROM lajur.audit_draf').fetchone()[0]
    def selected_fingerprint(table,where,params):
        return c.execute(sql.SQL("SELECT count(*),md5(coalesce(string_agg(to_jsonb(x)::text,'|'ORDER BY to_jsonb(x)::text),''))FROM lajur.{} x WHERE "+where).format(sql.Identifier(table)),params).fetchone()
    old_drafts=selected_fingerprint('draf','id=ANY(%s::uuid[])',(baseline_drafts,))
    old_audit=selected_fingerprint('audit_draf','id<=%s',(baseline_audit_max,))
    def audit_draft_integrity():
        need(selected_fingerprint('draf','id=ANY(%s::uuid[])',(baseline_drafts,))==old_drafts,'Posting changed an existing draft')
        need(selected_fingerprint('audit_draf','id<=%s',(baseline_audit_max,))==old_audit,'Posting changed historical draft audit')
        new_drafts=c.execute('SELECT count(*)FROM lajur.draf WHERE NOT(id=ANY(%s::uuid[]))',(baseline_drafts,)).fetchone()[0]
        new_audit=c.execute('SELECT count(*)FROM lajur.audit_draf WHERE id>%s',(baseline_audit_max,)).fetchone()[0]
        need(new_audit==new_drafts,'Draft audit delta differs from inserted draft count')
        invalid=c.execute("""SELECT count(*)FROM lajur.audit_draf a
          LEFT JOIN lajur.draf d ON(d.perusahaan_id,d.id)=(a.perusahaan_id,a.draf_id)
          LEFT JOIN lajur.jurnal j ON(j.perusahaan_id,j.draf_id)=(d.perusahaan_id,d.id)
          WHERE a.id>%s AND(d.id IS NULL OR d.id=ANY(%s::uuid[])OR j.id IS NULL
          OR a.tindakan<>'buat'OR a.revisi<>1 OR d.revisi<>1 OR j.revisi_draf<>1
          OR a.pengguna_id IS DISTINCT FROM d.dibuat_oleh OR a.pengguna_id IS DISTINCT FROM j.diposting_oleh)
          """,(baseline_audit_max,baseline_drafts)).fetchone()[0]
        need(invalid==0,'New draft audit is not an exact create/actor/company/revision proof for a posted journal')
        missing=c.execute("""SELECT count(*)FROM lajur.draf d WHERE NOT(d.id=ANY(%s::uuid[]))AND(
          (SELECT count(*)FROM lajur.audit_draf a WHERE(a.perusahaan_id,a.draf_id)=(d.perusahaan_id,d.id)AND a.id>%s)<>1
          OR NOT EXISTS(SELECT FROM lajur.jurnal j WHERE(j.perusahaan_id,j.draf_id)=(d.perusahaan_id,d.id)))""",(baseline_drafts,baseline_audit_max)).fetchone()[0]
        need(missing==0,'A new draft lacks its unique create audit or canonical journal')
        report['draft_audit_integrity']=dict(status='PASS_CREATE_AUDIT_ONE_PER_NEW_POSTED_DRAFT',new_drafts=new_drafts,new_audit_rows=new_audit,
            existing_draft_rows_unchanged=old_drafts[0],historical_audit_rows_unchanged=old_audit[0],actor_company_revision_and_journal_links=True)
    protected=table_fingerprints(c,DP_TABLES|ORDER_TABLES|FINANCIAL_TABLES)
    def protected_unchanged():
        current=table_fingerprints(c,DP_TABLES|ORDER_TABLES|FINANCIAL_TABLES)
        if current!=protected:report['unexpected_table_changes']=changed_table_metadata(protected,current)
        need(current==protected,'DP changed stock, HPP, revenue, AR, another module or master; see metadata-only unexpected_table_changes')
        audit_draft_integrity()
    order,raw,op=new_order();root_a,key_a=uuid4(),uuid4();raw_a=dp_raw();before=state();pa=preview(order,root_a,0,raw_a);unchanged(before)
    need(pa['snapshot']['sesudah']['jumlah_minor']==30000000 and pa['snapshot']['sesudah']['sisa_minor']==70000000,'DP minor-unit preview oracle failed')
    event_a=save(order,root_a,0,key_a,raw_a,pa);original_a=deepcopy(rows(root_a));before=state();need(save(order,root_a,0,key_a,raw_a,pa)==event_a,'Replay changed receipt');unchanged(before)
    denied(lambda:save(order,root_a,0,key_a,dict(raw_a,referensi='Berbeda'),pa),'P0003');unchanged(before)
    root_b,key_b=uuid4(),uuid4();raw_b=dp_raw('200000','1132');pb=preview(order,root_b,0,raw_b);save(order,root_b,0,key_b,raw_b,pb);original_b=deepcopy(rows(root_b))
    need(balance(order,'1131')==30000000 and balance(order,'1132')==20000000 and balance(order,'2301')==-50000000,'Two receipts do not reconcile cash/advance500k')
    need(all(balance(order,code)==0 for code in('1200','4100','5100','1300')),'DP posted AR/income/HPP/inventory')
    need(balance(order,'2301','2026-12-05')==0,'Cutoff includes future DP')
    need(c.execute('SELECT status FROM lajur.versi_pemesanan44 WHERE akar_id=%s ORDER BY revisi DESC LIMIT 1',(order,)).fetchone()==('open',),'DP changed order fulfilment')
    need(c.execute("SELECT bool_and(n.mesin='DPJ'AND n.nomor LIKE 'LJ-DPJ-2026-%%')FROM lajur.nomor_jurnal37 n WHERE n.jurnal_id IN(SELECT jurnal_id FROM lajur.versi_dp_pemesanan45 WHERE pesanan_id=%s)",(order,)).fetchone()==(True,),'DP numbering classified incorrectly')
    from app import dp_pemesanan_read as dp_reads
    before=state()
    with actor()as reader:
        reader.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY')
        need(reader.execute("SELECT has_table_privilege(session_user,'lajur.periode','SELECT')").fetchone()==(False,),'Period ACL was broadened')
        record=dp_reads.source(reader,order,root_a)
        need(record and dp_reads.editable(reader,record)=='','Read-only DP detail eligibility failed without private period access')
    unchanged(before)
    report['checks'].append('dp-detail-readonly-eligibility-via-public-preview-period-acl-stays-private')
    report['checks']+=['preview-no-mutation','two-dp300k200k-cash-and-liability500k-no-ar-income-hpp-stock','number-dpj-and-journal-lj-dpj','cutoff-and-order-fulfilment-unchanged','replay-same-receipt-and-mismatched-payload-denied']
    for invalid in('0','-1','0.001','1000000000000.01','NaN'):
        before=state();denied(lambda:preview(order,uuid4(),0,dp_raw(invalid)),'22023');unchanged(before)
    before=state();denied(lambda:preview(order,uuid4(),0,dp_raw('100',akun_uang_muka='2291')),'22023');unchanged(before)
    report['checks'].append('sql-precision-positive-boundary-and-tax-account-guard')
    changed=dp_raw('250000','1133');pc=preview(order,root_a,1,changed);save(order,root_a,1,uuid4(),changed,pc)
    need(rows(root_a)[0]==original_a[0]and len(rows(root_a))==2 and rows(root_a)[-1][5]and rows(root_a)[-1][6],'Correction lost source/mirror/replacement')
    need(rows(root_b)==original_b and balance(order,'1131')==0 and balance(order,'1133')==25000000 and balance(order,'2301')==-45000000,'Correction changes other receipt or balance')
    changed2=dp_raw('300000','1131');pc2=preview(order,root_a,2,changed2);save(order,root_a,2,uuid4(),changed2,pc2)
    deletion=preview(order,root_a,3,changed2,action='hapus');delete_key=uuid4();deleted=save(order,root_a,3,delete_key,changed2,deletion,action='hapus')
    need(len(rows(root_a))==4 and rows(root_a)[-1][2:4]==('hapus',0)and rows(root_a)[0]==original_a[0]and rows(root_b)==original_b,'Hapus failed immutable receipt chain')
    need(balance(order,'1131')==0 and balance(order,'1133')==0 and balance(order,'1132')==20000000 and balance(order,'2301')==-20000000,'Delete did not reverse exact effective receipt')
    before=state();need(save(order,root_a,3,delete_key,changed2,deletion,action='hapus')==deleted,'Delete replay changed receipt');need(save(order,root_a,0,key_a,raw_a,pa)==event_a,'Original replay after correction/delete not original');unchanged(before)
    denied(lambda:preview(order,root_a,4,raw_a),'P0003');unchanged(before);protected_unchanged()
    report['checks']+=['account-amount-correction-mirror-replacement-original-immutable','second-edit-and-delete-only-effective-receipt-other-dp-intact','historical-replay-after-corrections-and-delete-no-extra-write']
    before=state();denied(lambda:order_save(order,1,raw,op,action='hapus'),'P0003');unchanged(before)
    lower=deepcopy(raw);lower['item'][0]['harga']='100000';denied(lambda:order_preview(order,1,lower),'P0003');denied(lambda:order_save(order,1,lower,op),'P0003');unchanged(before)
    customer_changed=dict(raw,pelanggan=str(other_customer));denied(lambda:order_preview(order,1,customer_changed),'P0003');unchanged(before)
    tax_changed=deepcopy(raw);tax_changed['item'][0]['versi_ppn']=str(taxes['a'][1]);denied(lambda:order_preview(order,1,tax_changed),'P0003');unchanged(before)
    full_order,full_raw,full_op=new_order();full_root=uuid4();full_input=dp_raw('1000000');full_p=preview(full_order,full_root,0,full_input);save(full_order,full_root,0,uuid4(),full_input,full_p)
    before=state();denied(lambda:preview(full_order,uuid4(),0,dp_raw('0.01')),'P0003');unchanged(before)
    need(c.execute('SELECT status FROM lajur.versi_pemesanan44 WHERE akar_id=%s ORDER BY revisi DESC LIMIT 1',(full_order,)).fetchone()==('open',),'Full DP marks order delivered')
    empty_order,empty_raw,empty_op=new_order();empty_dp=uuid4();empty_p=preview(empty_order,empty_dp,0,dp_raw('100'));save(empty_order,empty_dp,0,uuid4(),dp_raw('100'),empty_p)
    ep=preview(empty_order,empty_dp,1,dp_raw('100'),action='hapus');save(empty_order,empty_dp,1,uuid4(),dp_raw('100'),ep,action='hapus')
    before=state();denied(lambda:order_preview(empty_order,1,dict(empty_raw,pelanggan=str(other_customer))),'P0003');unchanged(before)
    order_save(empty_order,1,empty_raw,empty_op,action='hapus')
    report['checks']+=['order-delete-positive-dp-denied','order-total-below-dp-and-customer-tax-drift-denied','full-dp-not-fulfilment-and-overreceipt-denied','customer-frozen-after-ever-had-dp-even-effective-zero']
    for taxable in('zero','mixed','included'):
        traw=order_raw()
        if taxable=='mixed':traw['item'].append(dict(traw['item'][0],id=str(uuid4()),versi_ppn=str(taxes['a'][1])))
        else:traw['item'][0]['versi_ppn']=str(taxes['a'][1])
        if taxable=='included':traw['harga_termasuk_pajak']=True
        tax_order,_,_=new_order(raw=traw);before=state();denied(lambda:preview(tax_order,uuid4(),0,dp_raw('100')),'22023');unchanged(before)
    report['checks'].append('tax-zero-mixed-and-included-orders-blocked-without-erasing-instructions')
    other_order,_,_=new_order('b');before=state();denied(lambda:preview(order,uuid4(),0,dp_raw('100'),who='b'),'P0003');denied(lambda:preview(other_order,uuid4(),0,dp_raw('100')),'P0003');unchanged(before)
    from app import dp_pemesanan_read as reads
    with actor()as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');need(reads.source(conn,order,root_b)is not None and reads.source(conn,other_order,root_b)is None,'Cross order read leak');need(reads.listing(conn,other_order)==[],'Cross tenant list leak')
    with actor()as conn:denied(lambda:conn.execute('UPDATE lajur.versi_dp_pemesanan45 SET referensi=referensi'),'42501')
    before=state();member=c.execute("SELECT p.pengguna_id,p.perusahaan_id,m.aktif FROM lajur.prinsipal p JOIN lajur.keanggotaan m ON(m.pengguna_id,m.perusahaan_id)=(p.pengguna_id,p.perusahaan_id)WHERE p.role_name='lajur_pilot_a'").fetchone()
    try:
        c.execute('UPDATE lajur.keanggotaan SET aktif=false WHERE(pengguna_id,perusahaan_id)=(%s,%s)',member[:2]);denied(lambda:save(order,root_a,0,key_a,raw_a,pa),'42501');denied(lambda:preview(order,uuid4(),0,dp_raw('100')),'42501')
    finally:c.execute('UPDATE lajur.keanggotaan SET aktif=%s WHERE(pengguna_id,perusahaan_id)=(%s,%s)',(member[2],*member[:2]))
    unchanged(before)
    try:
        c.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s',(companies['lajur_pilot_a'],));before_locked=state();denied(lambda:preview(order,root_b,1,raw_b,action='hapus'),'22023');unchanged(before_locked)
    finally:c.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s',(companies['lajur_pilot_a'],))
    report['checks']+=['two-tenant-and-order-read-write-isolation','raw-dml-denied','revoked-membership-before-replay-denied','closed-source-period-denies-correction-delete']
    race_order,_,_=new_order();race_root,race_key=uuid4(),uuid4();race_raw=dp_raw('100');race_p=preview(race_order,race_root,0,race_raw)
    with ThreadPoolExecutor(max_workers=2)as pool:results=list(pool.map(lambda _:save(race_order,race_root,0,race_key,race_raw,race_p),range(2)))
    need(results[0]==results[1]and len(rows(race_root))==1,'Concurrent retry doubled receipt')
    contenders=[dp_raw('90','1132'),dp_raw('80','1133')];proposals=[preview(race_order,race_root,1,value)for value in contenders];barrier=Barrier(2)
    def compete(index):
        barrier.wait(timeout=10)
        try:return'saved',save(race_order,race_root,1,uuid4(),contenders[index],proposals[index])
        except psycopg.Error as exc:need(exc.sqlstate=='P0003','Concurrent correction wrong denial');return'stale',None
    with ThreadPoolExecutor(max_workers=2)as pool:results=list(pool.map(compete,range(2)))
    need(sorted(x[0]for x in results)==['saved','stale']and len(rows(race_root))==2,'Correction CAS failed')
    stale_order,_,_=new_order();stale_roots=[uuid4(),uuid4()];stale_inputs=[dp_raw('700000'),dp_raw('700000','1132')];stale_ps=[preview(stale_order,r,0,v)for r,v in zip(stale_roots,stale_inputs)]
    save(stale_order,stale_roots[0],0,uuid4(),stale_inputs[0],stale_ps[0]);before=state();denied(lambda:save(stale_order,stale_roots[1],0,uuid4(),stale_inputs[1],stale_ps[1]),'P0003');unchanged(before)
    report['checks']+=['concurrent-retry-one-event','concurrent-correction-cas-one-winner','stale-preview-rechecks-aggregate-dp-under-source-lock']
    _request_races(c,actor,new_order,preview,save,call_save,dp_raw,state,unchanged,denied,report,companies)
    # Real failure at replacement-draft insertion, AFTER the mirror journal
    # exists inside the same transaction. The temporary fixture trigger never
    # leaves this test and is not application or migration code.
    fault_raw=dp_raw('180000','1133');fault_p=preview(order,root_b,1,fault_raw);fault_key=uuid4()
    mirror_key=c.execute('SELECT lajur._kunci_dp_pemesanan45(%s,%s,%s)',(companies['lajur_pilot_a'],fault_key,'balik')).fetchone()[0]
    dp_number=c.execute('SELECT nomor FROM lajur.dp_pemesanan45 WHERE id=%s',(root_b,)).fetchone()[0]
    before=state();fault_body=sql.SQL('''CREATE FUNCTION lajur.qa_dp45_fault()RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $fault$
    BEGIN IF NEW.keterangan={note} THEN
      IF EXISTS(SELECT FROM lajur.jurnal WHERE perusahaan_id={tenant} AND permintaan_id={mirror})THEN
        RAISE EXCEPTION USING ERRCODE='P0001',MESSAGE='QA_DP45_AFTER_MIRROR';
      ELSE RAISE EXCEPTION USING ERRCODE='P0001',MESSAGE='QA_DP45_BEFORE_MIRROR';END IF;
    END IF;RETURN NEW;END $fault$''').format(note=sql.Literal('DP Pemesanan · '+dp_number),tenant=sql.Literal(companies['lajur_pilot_a']),mirror=sql.Literal(mirror_key))
    try:
        c.execute(fault_body);c.execute('CREATE TRIGGER qa_dp45_fault BEFORE INSERT ON lajur.draf FOR EACH ROW EXECUTE FUNCTION lajur.qa_dp45_fault()')
        try:save(order,root_b,1,fault_key,fault_raw,fault_p)
        except psycopg.errors.RaiseException as exc:need(exc.diag.message_primary=='QA_DP45_AFTER_MIRROR','Fault was not reached after the mirror leg')
        else:raise AssertionError('Injected replacement failure did not abort correction')
    finally:
        c.execute('DROP TRIGGER IF EXISTS qa_dp45_fault ON lajur.draf');c.execute('DROP FUNCTION IF EXISTS lajur.qa_dp45_fault()')
    unchanged(before);need(modules['dp45'].ready(c),'Gate not restored after fixture-only fault injection')
    report['checks'].append('failure-after-mirror-before-replacement-rolls-back-all-legs-and-metadata')
    rollback_order,_,_=new_order();rollback_dp=uuid4();rollback_raw=dp_raw('200');rollback_p=preview(rollback_order,rollback_dp,0,rollback_raw);before=state()
    try:
        with actor()as conn:
            call_save(conn,rollback_order,rollback_dp,0,uuid4(),rollback_raw,rollback_p)
            conn.execute('SELECT 1/0')
    except psycopg.errors.DivisionByZero:pass
    unchanged(before);report['checks'].append('aborted-transaction-after-posting-leaves-no-legs-reservations-or-number')
    body=c.execute("SELECT prosrc FROM pg_proc WHERE oid='lajur.kunci_request_biaya(uuid,uuid[])'::regprocedure").fetchone()[0]
    for call in('cek_kunci_hapus_biaya','cek_kunci_koreksi_penerimaan','cek_kunci_koreksi_faktur','cek_kunci_hapus_faktur','cek_kunci_saldo_awal','cek_kunci_transfer'):
        need(body.count('PERFORM lajur.'+call+'(p_tenant,p_keys);')==1,'Old request guard removed: '+call)
    report['checks'].append('six-existing-financial-reservation-guards-preserved')
    protected_unchanged()
    from qa.dp_pemesanan.browser_pg import run as run_browser
    before_browser=table_fingerprints(c,DP_TABLES|ORDER_TABLES|FINANCIAL_TABLES|{'sesi','percobaan_login'})
    browser=run_browser(base,passwords,companies,products,customers,out)
    after_browser=table_fingerprints(c,DP_TABLES|ORDER_TABLES|FINANCIAL_TABLES|{'sesi','percobaan_login'})
    if after_browser!=before_browser:report['unexpected_browser_table_changes']=changed_table_metadata(before_browser,after_browser)
    need(after_browser==before_browser,'Browser changed unrelated data or masters; see metadata-only unexpected_browser_table_changes')
    audit_draft_integrity()
    report['checks'].append('draft-create-audit-delta-and-journal-actor-company-links-exact-no-old-row-changes')
    report['browser']=dict(status=browser['status'],checks=len(browser['checks']),connections_closed=browser['connections_closed'])
    report['browser_tested']=True
    report['checks'].append('real-browser-dp-entry-correction-delete-cancel-desktop-mobile-light-dark')
    _restore(c,admin,actor,docker,container,modules,observed,report,write)
    need(c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND pid<>pg_backend_pid()").fetchone()==(0,),'Fixture connections leaked')
    report['checks'].append('fixture-connections-cleaned')


def _request_races(c,actor,new_order,preview,save,call_save,dp_raw,state,unchanged,denied,report,companies):
    def generic(conn,key,draft=None):
        draft=draft or uuid4();t=companies['lajur_pilot_a'];a=conn.execute('SELECT pengguna_id FROM lajur.konteks()').fetchone()[0]
        conn.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,%s,%s)',(draft,t,a,'Jurnal pembanding sintetis',Jsonb([dict(akun='1110',debit=100,kredit=0),dict(akun='3100',debit=0,kredit=100)])))
        return conn.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(draft,'2026-12-06',key)).fetchone()[0]
    def generic_new(key):
        with actor()as conn:return generic(conn,key)
    non_dp_key=uuid4();non_dp_journal=generic_new(non_dp_key);before=state()
    with actor()as conn:
        conn.execute('SELECT pg_advisory_xact_lock(7146081,91)');conn.execute('SELECT pg_advisory_xact_lock(7146072,92)')
        need(conn.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(non_dp_journal,'2026-12-06',non_dp_key)).fetchone()==(non_dp_journal,),'Completed non-DP replay broke under ROOT/DOC locks')
    unchanged(before);report['checks'].append('completed-non-dp-replay-no-late-request-lock')
    for collision in('induk','catat'):
        order,_,_=new_order();root,key=uuid4(),uuid4();raw=dp_raw('100');proposal=preview(order,root,0,raw)
        reserved=key if collision=='induk'else c.execute('SELECT lajur._kunci_dp_pemesanan45(%s,%s,%s)',(companies['lajur_pilot_a'],key,'catat')).fetchone()[0]
        generic_new(reserved);before=state();denied(lambda:save(order,root,0,key,raw,proposal),'P0003');unchanged(before)
    report['checks'].append('outbound-dp-parent-and-child-reject-existing-journal')
    order,_,_=new_order();root,key=uuid4(),uuid4();raw=dp_raw('100');proposal=preview(order,root,0,raw);save(order,root,0,key,raw,proposal)
    reserved_keys=[x[0]for x in c.execute('SELECT permintaan_id FROM lajur.reservasi_dp_pemesanan45 WHERE peristiwa_id=(SELECT id FROM lajur.versi_dp_pemesanan45 WHERE akar_id=%s ORDER BY revisi DESC LIMIT 1)',(root,)).fetchall()]
    for reserved in reserved_keys:
        before=state();denied(lambda:generic_new(reserved),'P0003');unchanged(before)
    report['checks'].append('inbound-generic-posting-rejects-dp-parent-and-child')
    for collision in('induk','catat'):
        order,_,_=new_order();root,key=uuid4(),uuid4();raw=dp_raw('100');proposal=preview(order,root,0,raw)
        reserved=key if collision=='induk'else c.execute('SELECT lajur._kunci_dp_pemesanan45(%s,%s,%s)',(companies['lajur_pilot_a'],key,'catat')).fetchone()[0]
        with ThreadPoolExecutor(max_workers=1)as pool:
            with actor()as held:
                call_save(held,order,root,0,key,raw,proposal)
                future=pool.submit(denied,lambda:generic_new(reserved),'P0003')
                deadline=time.monotonic()+5;waited=False
                while time.monotonic()<deadline:
                    waited=c.execute("SELECT EXISTS(SELECT FROM pg_stat_activity WHERE datname='postgres'AND usename='lajur_pilot_a'AND wait_event_type='Lock'AND query LIKE 'SELECT lajur.posting_draf%%')").fetchone()[0]
                    if waited:break
                    time.sleep(.02)
                need(waited,'Generic/DP race did not observe REQUEST lock')
            future.result(timeout=15)
        need(c.execute('SELECT count(*)FROM lajur.jurnal WHERE perusahaan_id=%s AND permintaan_id=%s',(companies['lajur_pilot_a'],reserved)).fetchone()[0]==(0 if collision=='induk'else 1),'Race created extra generic journal')
    report['checks'].append('dp-commit-vs-generic-parent-child-reuse-lock-linearization')
    # Order edit holds the exact root namespace; a pending advance cannot
    # keep using its old version or preview after the order edit commits.
    order,raw,_=new_order();root,key=uuid4(),uuid4();dp=dp_raw('300000');proposal=preview(order,root,0,dp)
    next_raw=deepcopy(raw);next_raw['item'][0]['harga']='100000'
    with actor()as conn:op=conn.execute('SELECT lajur.pratinjau_pemesanan44(%s,1,%s,NULL)',(order,Jsonb(next_raw))).fetchone()[0]
    protected_before={k:v for k,v in state().items()if k in DP_TABLES|FINANCIAL_TABLES}
    with ThreadPoolExecutor(max_workers=1)as pool:
        with actor()as held:
            held.execute('SELECT lajur.simpan_pemesanan44(%s,1,%s,%s,%s,%s,%s,NULL)',(order,uuid4(),'ubah','open',Jsonb(next_raw),op['fingerprint']))
            future=pool.submit(denied,lambda:save(order,root,0,key,dp,proposal),'P0003')
            deadline=time.monotonic()+5;waited=False
            while time.monotonic()<deadline:
                waited=c.execute("SELECT EXISTS(SELECT FROM pg_stat_activity WHERE datname='postgres'AND usename='lajur_pilot_a'AND wait_event_type='Lock'AND query LIKE 'SELECT lajur.simpan_dp_pemesanan45%%')").fetchone()[0]
                if waited:break
                time.sleep(.02)
            need(waited,'DP/order race did not observe source root wait')
        future.result(timeout=15)
    need({k:v for k,v in state().items()if k in DP_TABLES|FINANCIAL_TABLES}==protected_before,'Stale DP/order race wrote a journal or receipt')
    report['checks'].append('order-edit-vs-dp-rechecks-source-after-root-lock-wait')


def _restore(c,admin,actor,docker,container,modules,observed,report,write):
    canonical=table_fingerprints(c);name='dp45_restore_'+uuid4().hex;dump='/tmp/'+name+'.dump';created=False
    result=dict(status='STARTED_SYNTHETIC_RESTORE',tables=len(canonical),rows_sha256=fingerprint_digest(canonical),dump_uploaded=False,cleanup=False)
    try:
        started=time.monotonic();docker('exec','--user','postgres',container,'pg_dump','-w','-U','postgres','-h','/var/run/postgresql','-Fc','-f',dump,'-d','postgres');result['dump_seconds']=round(time.monotonic()-started,3);result['dump_bytes']=int(docker('exec','--user','postgres',container,'stat','-c','%s','--',dump))
        docker('exec','--user','postgres',container,'createdb','-w','-U','postgres','-h','/var/run/postgresql','-T','template0','--',name);created=True
        started=time.monotonic();docker('exec','--user','postgres',container,'pg_restore','-w','-U','postgres','-h','/var/run/postgresql','--exit-on-error','--single-transaction','-d',name,dump);result['restore_seconds']=round(time.monotonic()-started,3)
        c.execute(sql.SQL('REVOKE ALL ON DATABASE {} FROM PUBLIC').format(sql.Identifier(name)));c.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b').format(sql.Identifier(name)))
        with admin(name)as restored:
            need(table_fingerprints(restored)==canonical,'Restored rows differ');need({label:restored.execute(module.CATALOG).fetchone()[0]for label,module in modules.items()}==observed,'Restored metadata differs')
        for who in('a','b'):
            with actor(who,name)as conn:
                need(modules['dp45'].ready(conn),'Restored runtime gate not ready');need(conn.execute('SELECT count(*)FROM lajur.dp_pemesanan45').fetchone()[0]>0,'Restored tenant receipts missing')
        result.update(status='PASS_SYNTHETIC_DUMP_RESTORE',all_rows_and_catalogues_identical=True,two_tenant_runtime_ready=True)
    finally:
        if created:docker('exec','--user','postgres',container,'dropdb','-w','-U','postgres','-h','/var/run/postgresql','--',name)
        docker('exec','--user','postgres',container,'rm','-f','--',dump);need(c.execute('SELECT NOT EXISTS(SELECT FROM pg_database WHERE datname=%s)',(name,)).fetchone()==(True,),'Restore fixture not cleaned');result['cleanup']=True;write('RESTORE45-REPORT.json',result)
    need(table_fingerprints(c)==canonical,'Restore changed source fixture');report['checks']+=['native110-table-dump-restore-identical','restored-runtime-ready-and-temp-data-cleaned']

if __name__=='__main__':main()
