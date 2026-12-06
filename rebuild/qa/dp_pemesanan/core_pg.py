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
FINANCIAL_TABLES={'draf','jurnal','baris_jurnal','audit_posting','nomor_jurnal37','urutan_nomor_jurnal37'}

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
            _functional(c,actor,admin,docker,container,base,passwords,out,modules,observed,report,denied,write)
            report.update(status='PASS_DP45_SYNTHETIC_CORE_NOT_RELEASE_APPROVAL',postgres='18.7',migration_sha256=migration_sha,tables=110,pinned_runtime_ready=True)
        except BaseException as exc:
            if not report['status'].startswith('DISCOVERY_ONLY'):report['status']='FAIL_DP45_SYNTHETIC_CORE'
            report['error_type']=type(exc).__name__;report['error']=str(exc)
            raise
        finally:write('DP45-CORE-REPORT.json',report)
    print(json.dumps(dict(status=report['status'],checks=len(report['checks']),source_sha=report['source_sha'])))


def _functional(c,actor,admin,docker,container,base,passwords,out,modules,observed,report,denied,write):
    raise AssertionError('Functional DP45 harness not yet completed; discovery cannot be called QA PASS')

if __name__=='__main__':main()
