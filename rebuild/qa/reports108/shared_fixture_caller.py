"""Integrator-owned fixture callbacks; no seed, credentials or connections.

Factory contract: connect_staff_rr(role_name) returns a context manager yielding
an already-open genuine staff A/B REPEATABLE READ READ ONLY connection. Factory
owns transaction/lifetime. This module never BEGIN/COMMIT/ROLLBACK/SET ROLE.

Run verify_schema75_readonly before installing an unsealed projection fragment.
verify_projection_component is explicitly component-only, never an automatic
fallback from a failed normal readiness gate. Both return DRAFT, not release QA.
"""
from calendar import monthrange
from contextlib import contextmanager
from datetime import date
import hashlib,json,os,re
from uuid import UUID
from psycopg.pq import TransactionStatus

CONTRACT_CANDIDATE='6bdfb045853ba9decac1b99f57216adbba2a2ed4'
STAFF=('lajur_pilot_a','lajur_pilot_b')
PARTIAL='PARTIAL_REAL_POSTING_RECEIPT_NOT_FULL_ORACLE'
ROLE_QUERY="SELECT session_user::text,current_user::text,current_setting('transaction_isolation'),current_setting('transaction_read_only')"


def _require(ok,reason):
    if not ok:raise AssertionError(reason)

def _digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def _uuid(value):
    _require(type(value)is str,'receipt UUID must be a canonical string')
    parsed=UUID(value);_require(str(parsed)==value,'receipt UUID is not canonical');return parsed

def _header(receipt):
    _require(type(receipt)is dict,'receipt header must be a dict')
    _require(receipt.get('id')=='RECON-NEXT108-DEC'and receipt.get('status')==PARTIAL,'only the shared PARTIAL receipt is supported')
    company=_uuid(receipt['company_id']);other=_uuid(receipt['other_company_id']);_require(company!=other,'two distinct receipt tenants required')
    period=receipt['book_period'];_require(period=='2025-12','only the shared historical December 2025 receipt is supported')
    year,month=map(int,period.split('-'));start=date(year,month,1);end=date(year,month,monthrange(year,month)[1])
    scale=receipt['minor_per_oracle_unit'];_require(type(scale)is int and scale==100000,'shared minor-unit scale differs')
    return company,other,start,end,scale

def _guard():
    _require(os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit(),'official owned native runner required')
    _require(os.geteuid()!=0 and not any(k.startswith('RAILWAY_')for k in os.environ),'hosted/root invocation forbidden')
    candidate=os.getenv('CANDIDATE_SHA','');_require(re.fullmatch('[0-9a-f]{40}',candidate)is not None,'native candidate SHA required')
    return dict(contract_candidate=CONTRACT_CANDIDATE,runner_candidate=candidate,run_id=os.environ['GITHUB_RUN_ID'])

def _readers():
    from app import arus_kas,arus_kas_provenance,neraca
    return arus_kas,arus_kas_provenance,neraca

@contextmanager
def _staff(factory,role,company,cash):
    _require(callable(factory)and role in STAFF,'staff factory/role invalid')
    with factory(role)as connection:
        _require(connection.info.transaction_status==TransactionStatus.INTRANS,'factory must start the genuine RR/RO transaction')
        _require(connection.execute(ROLE_QUERY).fetchone()==(role,role,'repeatable read','on'),'callback requires genuine staff session and current role')
        ctx=connection.execute(cash.CONTEXT).fetchone()
        _require(ctx is not None and ctx[:2]==('repeatable read','on')and ctx[2]==1 and ctx[3]is not None and ctx[4]==company and ctx[5:]==(True,True),'staff tenant/context/RLS differs')
        yield connection
        _require(connection.info.transaction_status==TransactionStatus.INTRANS,'callback must retain caller transaction')

def _denied(fn,reason):
    try:fn()
    except PermissionError:return
    raise AssertionError(reason)

def _ids(pages,company,start,end):
    _require(type(pages)in(list,tuple)and bool(pages),'shared evidence pages missing')
    ids=[]
    for page in pages:
        _require(type(page)is dict and(page.get('company_id'),page.get('from'),page.get('cutoff'))==(str(company),str(start),str(end)),'receipt page scope differs')
        _require(type(page.get('items'))is list,'receipt page items invalid')
        ids.extend(_uuid(x['journal_id'])for x in page['items'])
    _require(len(ids)==len(set(ids)),'receipt has duplicate source journals')
    return set(ids)

def _phase(receipt,raw,company,start,end):
    actual={r.journal for r in raw.rows};candidates=[]
    for name,key,observed in(('normal','source_pages','observed'),('reversal','reversal_pages','reversal_observed')):
        if key in receipt and actual==_ids(receipt[key],company,start,end):candidates.append((name,key,observed))
    _require(len(candidates)==1,'live cash journal IDs do not uniquely match the shared receipt stage')
    name,key,observed=candidates[0];expected=receipt[observed]
    needed=('closing','operating','unmapped')
    _require(type(expected)is dict and all(type(expected.get(k))is int for k in needed),'shared observed amounts invalid')
    opening=receipt['observed']['opening'];_require(type(opening)is int,'shared opening invalid')
    _require(opening==1000 and(expected['closing'],expected['operating'],expected['unmapped'])==((910,-120,30)if name=='normal'else(1030,0,30)),'receipt is not the agreed partial scenario; refresh contract, do not coerce oracle')
    return name,receipt[key],dict(opening=opening,**{k:expected[k]for k in needed})

def _summary(scope,verification,checks,**values):
    return dict(status='DRAFT',verification=verification,coverage='PARTIAL',combined_successor_http_ready=False,release_ready=False,scope=scope,checks=[dict(name=n,status='PASS')for n in checks],**values)


def verify_schema75_readonly(connect_staff_rr,receipt_header):
    """Strict normal75 reader, before pending projection changes its catalogue.

    Header requires id/status/company_id/other_company_id/book_period/
    minor_per_oracle_unit.
    It may be the full source receipt. No failed readiness is caught or patched.
    """
    scope=_guard();company,other,start,end,scale=_header(receipt_header);cash,prov,neraca=_readers();period=cash.Period(start,end);checks=[]
    with _staff(connect_staff_rr,STAFF[0],company,cash)as c:
        # The real strict schema/System/role gate remains inside prov.read.
        normal=prov.read(c,period,expected_company=company)
        before=neraca.read(c,neraca.Cutoff(end),expected_company=company)
        _require(normal.cash.company==company and normal.cash.difference==0 and before.difference==0,'strict75 ledger reconciliation differs')
        checks.append('normal75 caller and Neraca use same staff snapshot')
        _denied(lambda:cash.read(c,period,expected_company=other),'staff A accepted requested company B')
        checks.append('A cannot substitute receipt tenant B')
        again=neraca.read(c,neraca.Cutoff(end),expected_company=company)
        _require((before.ledger_fingerprint,before.chart_fingerprint,before.journal_count,before.line_count)==(again.ledger_fingerprint,again.chart_fingerprint,again.journal_count,again.line_count),'read callback changed its snapshot ledger')
        checks.append('normal callback retains ledger census/fingerprints')
        cash_values=dict(opening_minor=str(normal.cash.opening),closing_minor=str(normal.cash.closing),difference_minor=str(normal.cash.difference))
    with _staff(connect_staff_rr,STAFF[1],other,cash)as c:
        own=prov.read(c,period,expected_company=other)
        _require(own.cash.company==other and own.cash.difference==0,'staff B own snapshot differs')
        _denied(lambda:cash.read(c,period,expected_company=company),'staff B accepted requested company A')
        checks.append('B reader retains own tenant and rejects A')
    return _summary(scope,'STRICT_SCHEMA75_READONLY_CALLBACK',checks,book_period=receipt_header['book_period'],cash=cash_values,strict75_gate_executed=True,projection_component_executed=False,scale=scale)


def verify_projection_component(connect_staff_rr,source_receipt):
    """Explicit unsealed component QA, using Tim Satu's owned producer only.

    Runner calls this at normal/reversal stage with the current matching receipt.
    This does not call or replace a normal schema-ready endpoint. There is no
    automatic fallback, seed, writer, readiness patch or alternate transport.
    """
    scope=_guard();company,other,start,end,scale=_header(source_receipt);cash,prov,neraca=_readers()
    from app import cash_historical_projection as producer,arus_kas_projection_boundary as boundary
    period=cash.Period(start,end);checks=[]
    with _staff(connect_staff_rr,STAFF[0],company,cash)as c:
        before=neraca.read(c,neraca.Cutoff(end),expected_company=company)
        basic=cash.read(c,period,expected_company=company)
        phase,expected_pages,expected=_phase(source_receipt,basic,company,start,end)
        # This is the integrator's explicit component protocol, never a fallback
        # from prov.read() failure. Final combined seal/readiness is still pending.
        proofs,access=prov._load(c,basic);baseline=prov.compose(basic,proofs,source_access=access)
        pages=producer._produce(c,baseline)
        _require(_digest(pages)==_digest(expected_pages),'actual source pages differ from the shared receipt/snapshot')
        result=boundary.adapt(baseline,pages)
        _require((basic.opening,basic.closing,result.net('operating'),result.net('unmapped'),result.difference)==(expected['opening']*scale,expected['closing']*scale,expected['operating']*scale,expected['unmapped']*scale,0),'live component differs from PARTIAL receipt')
        checks.append('live canonical cash/projection matches exact partial receipt stage')
        unknown=_uuid(source_receipt['unattributed_journal_id']);unknown_slices=[x for x in result.slices if x.journal==unknown]
        _require(bool(unknown_slices)and all(x.category=='unmapped'for x in unknown_slices)and sum(x.debit-x.credit for x in unknown_slices)==30*scale,'bank30 received an invented economic purpose')
        _require(result.unmapped_journals==(unknown,)and not result.classification_complete and result.requires_review,'partial source coverage must remain incomplete/reviewable')
        checks.append('unattributed bank30 stays unmapped and classification incomplete')
        evidence=[i for page in pages for i in page['items']if i.get('state')=='evidence']
        normal=[i for i in evidence if i['leg_kind']=='post'];inverse=[i for i in evidence if i['leg_kind']=='reverse']
        _require(len(normal)==1 and normal[0]['source_module']=='supplier71'and normal[0]['source_kind']=='batch_payment'and normal[0]['owner_event_id']==source_receipt['supplier_money_event_id']and normal[0]['owner_document_id']==source_receipt['supplier_money_document_id'],'normal source71 receipt identity differs')
        _require(normal[0]['allocations'][0]['source_document_id']==source_receipt['purchase_document_id'],'payment provenance no longer points at the shared purchase')
        if phase=='reversal':
            _require(len(inverse)==1 and inverse[0]['origin']is not None and inverse[0]['owner_event_id']==source_receipt['reversal_ack']['event_id']and inverse[0]['predecessor_event_id']==normal[0]['owner_event_id']and inverse[0]['origin']['owner_event_id']==normal[0]['owner_event_id'],'source-owned reversal lineage differs')
            checks.append('actual reversal preserves original owner/allocation evidence')
        else:_require(not inverse,'normal receipt unexpectedly contains a source reversal')
        checks.append('source71 normal identity agrees with immutable shared receipt')
        retry_pages=producer._produce(c,baseline);retry=boundary.adapt(baseline,retry_pages)
        after=neraca.read(c,neraca.Cutoff(end),expected_company=company)
        _require(result.fingerprint==retry.fingerprint and _digest(retry_pages)==_digest(pages),'same-snapshot callback read retry differs')
        _require((before.ledger_fingerprint,before.chart_fingerprint,before.journal_count,before.line_count)==(after.ledger_fingerprint,after.chart_fingerprint,after.journal_count,after.line_count),'component read changed its snapshot ledger')
        checks.append('component retry retains evidence and same-snapshot census')
        _denied(lambda:cash.read(c,period,expected_company=other),'component accepted company B in staff A snapshot')
        output=dict(phase=phase,observed_minor=dict(opening=str(basic.opening),closing=str(basic.closing),operating=str(result.net('operating')),unmapped=str(result.net('unmapped')),net=str(sum(result.net(k)for k in boundary.CATEGORIES)),difference=str(result.difference)),source_pages_sha256=_digest(pages),classification_fingerprint=result.fingerprint,classification_complete=False,requires_review=True,journal_count=after.journal_count,line_count=after.line_count)
    with _staff(connect_staff_rr,STAFF[1],other,cash)as c:
        raw_b=cash.read(c,period,expected_company=other);proofs_b,access_b=prov._load(c,raw_b);base_b=prov.compose(raw_b,proofs_b,source_access=access_b)
        pages_b=producer._produce(c,base_b);boundary.adapt(base_b,pages_b)
        a_ids=_ids(expected_pages,company,start,end)
        _require(not a_ids.intersection(r.journal for r in raw_b.rows),'staff B ledger contains receipt A cash journals')
        _denied(lambda:cash.read(c,period,expected_company=company),'component accepted A via staff B')
        checks.append('component uses B own RR/RO source and rejects A substitution')
    return _summary(scope,'UNSEALED_SOURCE71_COMPONENT_CALLBACK',checks,strict75_gate_executed_here=False,component_only=True,scale=scale,**output)
