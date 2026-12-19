"""Draft, pure historical-source boundary. No SQL, RPC, transport or privileges.

The producer is not installed/approved. Echoed fingerprints are consistency
bindings, never authentication or proof of a real database snapshot. Production
ownership/readiness/role/receipt verification must exist outside this module.
"""
from dataclasses import dataclass
from datetime import date
import hashlib,json,re
from uuid import UUID
from . import arus_kas_provenance as base

CONTRACT='cash-historical-projection108-v1-draft'
MAX_BATCH=500
CATEGORIES=base.CATEGORIES
class BoundaryError(ValueError):pass

def _keys(x,expected):
    if type(x)is not dict or set(x)!=set(expected):raise BoundaryError('closed_envelope_required')
def _uuid(v):
    if type(v)is not str:raise BoundaryError('invalid_identity')
    try:r=UUID(v)
    except ValueError:raise BoundaryError('invalid_identity')from None
    if str(r)!=v:raise BoundaryError('canonical_identity_required')
    return r

def _money(v):
    if type(v)is not str or not re.fullmatch('0|[1-9][0-9]{0,14}',v):raise BoundaryError('canonical_minor_string_required')
    n=int(v)
    if n>100000000000000:raise BoundaryError('source_amount_out_of_bounds')
    return n

def _day(v):
    if type(v)is not str:raise BoundaryError('invalid_book_date')
    try:d=date.fromisoformat(v)
    except ValueError:raise BoundaryError('invalid_book_date')from None
    if d.isoformat()!=v:raise BoundaryError('canonical_book_date_required')
    return d

def _digest(v):
    if type(v)is not str or not re.fullmatch('[0-9a-f]{64}',v):raise BoundaryError('invalid_fingerprint')
    return v

def _revision(v):
    if type(v)is not int or not 1<=v<=1000000:raise BoundaryError('invalid_source_revision')
    return v

def _tag(v):
    if type(v)is not str or not re.fullmatch('[a-z][a-z0-9_]{0,47}',v):raise BoundaryError('invalid_source_tag')
    return v

def _hash(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()

@dataclass(frozen=True)
class Request:
    index:int
    total:int
    journal_ids:tuple[UUID,...]
    fingerprint:str

@dataclass(frozen=True)
class Slice:
    journal:UUID
    category:str
    debit:int
    credit:int
    reason:str
    allocation:UUID|None=None
    event:UUID|None=None
    revision:int|None=None

@dataclass(frozen=True)
class Result:
    baseline:base.Report
    slices:tuple[Slice,...]
    evidence_fingerprint:str
    fingerprint:str
    @property
    def execution_state(self):return 'DRAFT_BOUNDARY_ONLY_NOT_CONNECTED'
    def debit(self,category):return sum(s.debit for s in self.slices if s.category==category)
    def credit(self,category):return sum(s.credit for s in self.slices if s.category==category)
    def net(self,category):return self.debit(category)-self.credit(category)
    @property
    def unmapped_journals(self):return tuple(sorted({s.journal for s in self.slices if s.category=='unmapped'},key=str))
    @property
    def classification_complete(self):return not self.unmapped_journals
    @property
    def requires_review(self):return bool(self.unmapped_journals)
    @property
    def difference(self):return self.baseline.cash.opening+sum(self.net(k)for k in CATEGORIES)-self.baseline.cash.closing


def plan(report,*,batch_size=MAX_BATCH):
    if type(report)is not base.Report or type(batch_size)is not int or not 1<=batch_size<=MAX_BATCH:raise BoundaryError('invalid_boundary_input')
    ids=tuple(sorted((a.movement.journal for a in report.assignments if a.category=='unmapped'),key=str))
    if len(ids)!=len(set(ids)):raise BoundaryError('duplicate_baseline_journal')
    chunks=[ids[i:i+batch_size]for i in range(0,len(ids),batch_size)]
    scope=(str(report.cash.company),str(report.cash.period.start),str(report.cash.period.cutoff),report.cash.ledger_fingerprint,report.cash.cash_codes_fingerprint,report.fingerprint)
    return tuple(Request(i,len(chunks),v,_hash([CONTRACT,scope,i,len(chunks),list(map(str,v))]))for i,v in enumerate(chunks))

ALLOC_KEYS=('allocation_id','source_document_id','source_event_id','source_revision','source_scope','registry_kind','economic_type','amount_minor','source_fingerprint','origin_allocation_id')
ANCHOR_KEYS=('company_id','journal_id','journal_on','cash_leg_id','source_module','source_kind','owner_document_id','owner_event_id','owner_revision','cash_account','cash_debit_minor','cash_credit_minor','allocations','snapshot_fingerprint')
RECORD_KEYS=ANCHOR_KEYS+('state','leg_kind','predecessor_event_id','original_leg_id','historical_mode','allocation_coverage','origin')

def _allocation(x):
    _keys(x,ALLOC_KEYS)
    for k in('allocation_id','source_document_id','source_event_id'):_uuid(x[k])
    _revision(x['source_revision']);_tag(x['source_scope']);_digest(x['source_fingerprint'])
    if x['origin_allocation_id']is not None:_uuid(x['origin_allocation_id'])
    for k in('registry_kind','economic_type'):
        if x[k]is not None:_tag(x[k])
    if _money(x['amount_minor'])<=0:raise BoundaryError('nonpositive_allocation')

def _anchor(x,company):
    _keys(x,ANCHOR_KEYS)
    if _uuid(x['company_id'])!=company:raise BoundaryError('foreign_source_tenant')
    for k in('journal_id','cash_leg_id','owner_document_id','owner_event_id'):_uuid(x[k])
    _day(x['journal_on']);_revision(x['owner_revision']);_digest(x['snapshot_fingerprint'])
    _tag(x['source_module']);_tag(x['source_kind'])
    if type(x['cash_account'])is not str or not x['cash_account']or len(x['cash_account'])>80:raise BoundaryError('invalid_cash_account')
    _money(x['cash_debit_minor']);_money(x['cash_credit_minor'])
    if type(x['allocations'])is not list or not 1<=len(x['allocations'])<=500:raise BoundaryError('invalid_allocation_list')
    for a in x['allocations']:_allocation(a)

def _record(x,company):
    if type(x)is not dict:raise BoundaryError('invalid_source_record')
    if x.get('state')=='unavailable':
        _keys(x,('state','company_id','journal_id','reason'))
        if _uuid(x['company_id'])!=company:raise BoundaryError('foreign_source_tenant')
        _uuid(x['journal_id'])
        if x['reason']not in('not_readable','not_supported','missing_history','ambiguous_source','pending_receipt'):raise BoundaryError('invalid_unavailable_reason')
        return
    _keys(x,RECORD_KEYS)
    if x['state']!='evidence':raise BoundaryError('invalid_evidence_state')
    _anchor({k:x[k]for k in ANCHOR_KEYS},company)
    if x['leg_kind']not in('post','reverse','replace')or x['historical_mode']!='owner_version':raise BoundaryError('historical_owner_version_required')
    if x['allocation_coverage']not in('complete','incomplete'):raise BoundaryError('invalid_allocation_coverage')
    for k in('predecessor_event_id','original_leg_id'):
        if x[k]is not None:_uuid(x[k])
    if x['origin']is not None:_anchor(x['origin'],company)

# These are proposed semantic tuples proved from source, not installed rules.
# Unknown tuple/purpose remains unmapped; there is no manual-financing shortcut.
RULES={
 ('supplier71','batch_payment','direct_goods','goods','stok'):'operating',
 ('supplier71','batch_payment','receipt_invoice','goods','penerimaan'):'operating',
 ('supplier71','batch_payment','asset_purchase','fixed_asset','aset'):'investing',
 ('supplier71','advance_refund','goods_order','goods',None):'operating',
 ('supplier71','advance_refund','asset_purchase','fixed_asset',None):'investing',
 ('supplier71','advance_refund','legacy_acquisition','fixed_asset',None):'investing',
 ('purchase65_70','advance_payment','goods_order','goods',None):'operating',
 ('purchase65_70','advance_payment','asset_purchase','fixed_asset',None):'investing',
 ('purchase65_70','advance_payment','legacy_acquisition','fixed_asset',None):'investing',
 ('purchase69','return_refund','goods_return','goods','stok'):'operating',
 ('purchase69','return_refund','goods_return','goods','penerimaan'):'operating',
 ('purchase69','return_refund','asset_return','fixed_asset','aset'):'investing',
 ('sales47','customer_receipt','goods_customer','goods',None):'operating',
 ('sales47','customer_refund','goods_customer','goods',None):'operating',
}
INCOMING={('supplier71','advance_refund'),('purchase69','return_refund'),('sales47','customer_receipt')}
OUTGOING={('supplier71','batch_payment'),('purchase65_70','advance_payment'),('sales47','customer_refund')}

def _source_signature(x):
    return tuple(x[k]for k in ANCHOR_KEYS if k!='allocations')+(sorted(x['allocations'],key=lambda a:a['allocation_id']),)

def _problem(x,row,baseline,records,allocation_owners,leg_owners):
    if x['allocation_coverage']!='complete':return 'allocation_coverage_incomplete'
    if _day(x['journal_on'])!=row.day:return 'source_date_mismatch'
    if x['cash_account']not in baseline.cash.cash_codes:return 'cash_account_not_canonical'
    d,k=_money(x['cash_debit_minor']),_money(x['cash_credit_minor'])
    if (d,k)!=(row.debit,row.credit):return 'cash_gross_mismatch'
    if bool(d)==bool(k):return 'mixed_or_empty_cash_direction'
    if len(leg_owners[x['cash_leg_id']])!=1:return 'cash_leg_reused_across_journals'
    if len({a['allocation_id']for a in x['allocations']})!=len(x['allocations']):return 'duplicate_allocation'
    if any(len(allocation_owners[a['allocation_id']])!=1 for a in x['allocations']):return 'allocation_reused_across_journals'
    if sum(_money(a['amount_minor'])for a in x['allocations'])!=d+k:return 'allocation_total_mismatch'
    origin=x['origin'];leg=x['leg_kind']
    if leg=='post':
        if origin is not None or x['predecessor_event_id']is not None or x['original_leg_id']is not None or any(a['origin_allocation_id']is not None for a in x['allocations']):return 'unexpected_origin_for_post'
    else:
        if origin is None or x['predecessor_event_id']!=origin['owner_event_id']or x['original_leg_id']!=origin['cash_leg_id']:return 'missing_original_lineage'
        if x['cash_leg_id']==origin['cash_leg_id']:return 'original_leg_self_reference'
        if x['owner_revision']<=origin['owner_revision']or x['owner_event_id']==origin['owner_event_id']or x['journal_id']==origin['journal_id']:return 'invalid_revision_lineage'
        if(x['source_module'],x['source_kind'],x['owner_document_id'])!=(origin['source_module'],origin['source_kind'],origin['owner_document_id']):return 'source_lineage_mismatch'
        siblings=records.get(origin['journal_id'],())
        if siblings and(len(siblings)!=1 or siblings[0]['state']!='evidence'or _source_signature(siblings[0])!=_source_signature(origin)):return 'original_anchor_conflicts_with_report'
        original_pair=(origin['source_module'],origin['source_kind'])
        if original_pair in INCOMING and _money(origin['cash_credit_minor'])or original_pair in OUTGOING and _money(origin['cash_debit_minor']):return 'original_economic_direction_mismatch'
        if leg=='reverse':
            if x['cash_account']!=origin['cash_account']or(d,k)!=(_money(origin['cash_credit_minor']),_money(origin['cash_debit_minor'])):return 'reversal_cash_mismatch'
            originals={a['allocation_id']:a for a in origin['allocations']}
            if len(originals)!=len(origin['allocations'])or len(originals)!=len(x['allocations']):return 'reversal_allocation_mismatch'
            seen=set()
            for a in x['allocations']:
                old=originals.get(a['origin_allocation_id'])
                if old is None or a['origin_allocation_id']in seen or a['allocation_id']==a['origin_allocation_id']:return 'reversal_allocation_mismatch'
                seen.add(a['origin_allocation_id'])
                fields=('source_document_id','source_event_id','source_revision','source_scope','registry_kind','economic_type','amount_minor','source_fingerprint')
                if any(a[f]!=old[f]for f in fields):return 'reversal_changes_historical_source'
    pair=(x['source_module'],x['source_kind'])
    if leg!='reverse'and(pair in INCOMING and k or pair in OUTGOING and d):return 'economic_cash_direction_mismatch'
    return None


def adapt(baseline,pages,*,batch_size=MAX_BATCH):
    requests=plan(baseline,batch_size=batch_size)
    if type(pages)not in(list,tuple):raise BoundaryError('page_sequence_required')
    pages_by_index={};records={};company=baseline.cash.company
    for page in pages:
        _keys(page,('contract','company_id','from','cutoff','ledger_fingerprint','cash_codes_fingerprint','baseline_fingerprint','index','total','request_fingerprint','coverage','items'))
        if page['contract']!=CONTRACT:raise BoundaryError('contract_revision_mismatch')
        if _uuid(page['company_id'])!=company:raise BoundaryError('foreign_page_tenant')
        if page['from']!=str(baseline.cash.period.start)or page['cutoff']!=str(baseline.cash.period.cutoff):raise BoundaryError('page_range_mismatch')
        for key,expected in(('ledger_fingerprint',baseline.cash.ledger_fingerprint),('cash_codes_fingerprint',baseline.cash.cash_codes_fingerprint),('baseline_fingerprint',baseline.fingerprint)):
            if _digest(page[key])!=expected:raise BoundaryError('snapshot_binding_mismatch')
        i=page['index']
        if type(i)is not int or not 0<=i<len(requests)or type(page['total'])is not int or page['total']!=len(requests):raise BoundaryError('invalid_page_position')
        if i in pages_by_index:raise BoundaryError('duplicate_page')
        req=requests[i]
        if page['request_fingerprint']!=req.fingerprint or page['coverage']!='complete':raise BoundaryError('incomplete_or_wrong_request')
        if type(page['items'])is not list or len(page['items'])>2*len(req.journal_ids):raise BoundaryError('invalid_page_items')
        pages_by_index[i]=page
        for item in page['items']:
            _record(item,company);jid=_uuid(item['journal_id'])
            if jid not in req.journal_ids:raise BoundaryError('unrequested_journal')
            records.setdefault(item['journal_id'],[]).append(item)
    if len(pages_by_index)!=len(requests):raise BoundaryError('missing_page')
    allocation_owners={};leg_owners={}
    for values in records.values():
        for x in values:
            if x['state']=='evidence':
                leg_owners.setdefault(x['cash_leg_id'],set()).add(x['journal_id'])
                for a in x['allocations']:allocation_owners.setdefault(a['allocation_id'],set()).add(x['journal_id'])
    slices=[]
    for assignment in baseline.assignments:
        row=assignment.movement
        if assignment.category!='unmapped':
            slices.append(Slice(row.journal,assignment.category,row.debit,row.credit,'existing_verified_reader'));continue
        values=records.get(str(row.journal),())
        reason=None
        if assignment.evidence:reason='baseline_conflict_not_overridden'
        elif len(values)>1:reason='duplicate_or_alias_source_record'
        elif not values:reason='missing_historical_source'
        elif values[0]['state']=='unavailable':reason=values[0]['reason']
        else:reason=_problem(values[0],row,baseline,records,allocation_owners,leg_owners)
        if reason:
            slices.append(Slice(row.journal,'unmapped',row.debit,row.credit,reason));continue
        x=values[0];incoming=row.debit>0
        for a in sorted(x['allocations'],key=lambda a:a['allocation_id']):
            category=RULES.get((x['source_module'],x['source_kind'],a['source_scope'],a['economic_type'],a['registry_kind']),'unmapped')
            amount=_money(a['amount_minor'])
            slices.append(Slice(row.journal,category,amount if incoming else 0,0 if incoming else amount,'historical_source_allocation'if category!='unmapped'else'explicit_economic_evidence_missing',_uuid(a['allocation_id']),_uuid(x['owner_event_id']),x['owner_revision']))
    for a in baseline.assignments:
        own=[s for s in slices if s.journal==a.movement.journal]
        if sum(s.debit for s in own)!=a.movement.debit or sum(s.credit for s in own)!=a.movement.credit:raise BoundaryError('journal_allocation_not_conserved')
    canonical=tuple(sorted(slices,key=lambda s:(str(s.journal),str(s.allocation),s.category,s.reason)))
    normalized=[]
    for group in records.values():
        for x in group:
            item=dict(x)
            if item['state']=='evidence':
                item['allocations']=sorted(item['allocations'],key=_hash)
                if item['origin']is not None:
                    item['origin']=dict(item['origin'],allocations=sorted(item['origin']['allocations'],key=_hash))
            normalized.append(item)
    evidence_fingerprint=_hash([CONTRACT,sorted(normalized,key=_hash)])
    fingerprint=_hash([CONTRACT,baseline.fingerprint,evidence_fingerprint,[(str(s.journal),s.category,s.debit,s.credit,s.reason,str(s.allocation),str(s.event),s.revision)for s in canonical]])
    result=Result(baseline,canonical,evidence_fingerprint,fingerprint)
    if result.difference:raise BoundaryError('cash_reconciliation_failed')
    return result
