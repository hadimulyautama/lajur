"""Integrator-owned source extraction. Internal caller only; no route or raw-table grant.
The baseline and every evidence page are read through the same caller-owned
RR/RO session. Current active schema/role gates remain in provenance.read().
"""
from uuid import UUID
from psycopg.pq import TransactionStatus
from psycopg.types.json import Jsonb
from . import arus_kas_provenance as base,arus_kas_projection_boundary as boundary

PRODUCER='supplier71-historical-cash-v1'
SQL="SELECT lajur.baca_uang_pemasok71('cash_projection',%s::jsonb)"

def _context(connection,company):
    if connection.info.transaction_status!=TransactionStatus.INTRANS:raise PermissionError('Gunakan snapshot baca yang sama.')
    ctx=connection.execute(base.cash.CONTEXT).fetchone()
    if not ctx or ctx[:2]!=('repeatable read','on')or ctx[2]!=1 or ctx[4]!=company or ctx[5:]!=(True,True):raise PermissionError('Projection memerlukan tenant pada snapshot RR/RO.')

def _record(row,by_leg):
    if row.get('state')=='unavailable':return row
    if row.get('state')!='available':raise ValueError('Bentuk sumber historis tidak sah.')
    result={k:row[k]for k in boundary.RECORD_KEYS if k not in('origin',)}
    result['state']='evidence';result['leg_kind']='post'if row['leg_kind']=='normal'else row['leg_kind']
    source=row['original_leg_id'];origin=by_leg.get(source)if source else None
    result['origin']={k:origin[k]for k in boundary.ANCHOR_KEYS}if origin else None
    return result

def _produce(connection,baseline):
    """Only orchestrator/owned component harness calls this with a server-built baseline."""
    if type(baseline)is not base.Report:raise ValueError('Baseline berasal dari pembaca resmi.')
    c=baseline.cash;_context(connection,c.company);pages=[]
    for req in boundary.plan(baseline):
        payload=dict(company_id=str(c.company),journal_ids=list(map(str,req.journal_ids)),**{'from':str(c.period.start),'cutoff':str(c.period.cutoff)})
        raw=connection.execute(SQL,(Jsonb(payload),)).fetchone()[0]
        if set(raw)!=set(('company_id','from','cutoff','items'))or(raw['company_id'],raw['from'],raw['cutoff'])!=(str(c.company),str(c.period.start),str(c.period.cutoff))or type(raw['items'])is not list:raise ValueError('Konteks bukti berubah.')
        by_leg={};by_journal={}
        for row in raw['items']:
            if type(row)is not dict or row.get('company_id')!=str(c.company):raise ValueError('Bukti perusahaan lain ditolak.')
            if row.get('state')=='available':
                if row['cash_leg_id']in by_leg:raise ValueError('Identitas kaki sumber berulang.')
                by_leg[row['cash_leg_id']]=row
            if not row.get('anchor_only',False):
                jid=row.get('journal_id')
                if jid in by_journal:raise ValueError('Jurnal sumber berulang.')
                by_journal[jid]=row
        items=[]
        for jid in req.journal_ids:
            row=by_journal.get(str(jid))
            items.append(_record(row,by_leg)if row else dict(state='unavailable',company_id=str(c.company),journal_id=str(jid),reason='Tujuan atau alokasi historis belum dapat dibuktikan oleh sumber yang tersedia.'))
        if set(by_journal)-set(map(str,req.journal_ids)):raise ValueError('Sumber di luar batch ditolak.')
        pages.append(dict(contract=boundary.CONTRACT,company_id=str(c.company),**{'from':str(c.period.start),'cutoff':str(c.period.cutoff)},ledger_fingerprint=c.ledger_fingerprint,cash_codes_fingerprint=c.cash_codes_fingerprint,baseline_fingerprint=baseline.fingerprint,index=req.index,total=req.total,request_fingerprint=req.fingerprint,coverage='complete',items=items))
    return tuple(pages)

def read(connection,period,*,expected_company):
    """Normal caller retains the genuine current schema/System/role gates."""
    if type(expected_company)is not UUID:raise ValueError('Perusahaan tidak sah.')
    _context(connection,expected_company)
    baseline=base.read(connection,period,expected_company=expected_company)
    return boundary.adapt(baseline,_produce(connection,baseline))
