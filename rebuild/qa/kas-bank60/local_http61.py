"""Local synthetic-only HTTP factory. Never imported by app.main/operator.
No production connector/readiness is disabled; QA injects only local socket DB.
"""
import sys,os
from pathlib import Path
sys.path[:0]=['/tmp/qa-deps','/candidate/rebuild','/candidate/rebuild/tools','/candidate/rebuild/qa/kas-bank-des7','/candidate/rebuild/qa/kas-bank60']
import psycopg
from fastapi import FastAPI,Depends,HTTPException
from app import web,db,rekonsiliasi_bank_web

def socket(user):
    return psycopg.connect(host='/var/run/postgresql',dbname='postgres',user=user)

def factory():
    if any(k.startswith('RAILWAY_')for k in os.environ)or not Path('/tmp/kasbank60/lifecycle-proof61/readiness-delta-result.json').exists():raise RuntimeError('Owned exact0061 fixture required')
    os.environ.update(LAJUR_KAS_BANK_DRAFT_FIXTURE='1',LAJUR_POSTING_ENABLED='1',LAJUR_PUBLIC_HOST='kas-bank-fixture.up.railway.app',LAJUR_CSRF_SECRET='synthetic-fixture-only-7-not-production')
    db.identitas=lambda:socket('lajur_pilot_identity')
    db.perusahaan=socket
    from app.main import app as baseline
    import local_gate61
    def strict():
        with socket('lajur_pilot_identity')as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY')
            if not local_gate61.ready(c):raise HTTPException(503,'Local exact0061 metadata failed')
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None);app.state.matching_writes=True
    app.exception_handlers=dict(baseline.exception_handlers)
    for m in baseline.user_middleware:app.add_middleware(m.cls,*m.args,**m.kwargs)
    app.include_router(rekonsiliasi_bank_web.router,dependencies=[Depends(strict)])
    return app
