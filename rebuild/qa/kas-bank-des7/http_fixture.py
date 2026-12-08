"""Local synthetic-only HTTP factory. Never imported by app.main/operator.
No production connector/readiness is disabled; QA injects only local socket DB.
"""
import sys,os
from pathlib import Path
sys.path[:0]=['/tmp/qa-deps','/candidate/rebuild']
import psycopg
from fastapi import FastAPI
from app import web,db,rekonsiliasi_bank_web

def socket(user):
    return psycopg.connect(host='/var/run/postgresql',dbname='postgres',user=user)

def factory():
    if any(k.startswith('RAILWAY_')for k in os.environ)or not Path('/tmp/kasbank59/baseline.json').exists():raise RuntimeError('Owned synthetic fixture required')
    import json
    proof=json.loads(Path('/tmp/kasbank59/baseline.json').read_text())
    if proof['status']!='PASS_EXACT_SCHEMA59'or proof['catalogue_checks']!=47:raise RuntimeError('Exact pre-draft baseline required')
    os.environ.update(LAJUR_KAS_BANK_DRAFT_FIXTURE='1',LAJUR_POSTING_ENABLED='1',LAJUR_PUBLIC_HOST='kas-bank-fixture.up.railway.app',LAJUR_CSRF_SECRET='synthetic-fixture-only-7-not-production')
    db.identitas=lambda:socket('lajur_pilot_identity')
    db.perusahaan=socket
    app=FastAPI();app.state.matching_writes=True;app.include_router(rekonsiliasi_bank_web.router)
    return app
