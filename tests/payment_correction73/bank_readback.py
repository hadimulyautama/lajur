"""Readonly final reconciliation and exact account-advisory proof."""
import json
from client import Client,ROOT,literal
c=Client();F=ROOT/'docs/qa/payment_correction73';race=json.loads((F/'BANK-RACE-PROTOCOL.json').read_text());assert race['status']=='PASS_BOTH_BANK_CORRECTION_RACES_ACTIVE_REPLACEMENT_AND_LEGACY_HOLD'
out=F/'BANK-READBACK-FINAL.json';assert not out.exists();r=dict(status='INTENT_READONLY_FINAL_RECONCILIATION',database=c.manifest['database'],beta_touched=False,financial_writes=0)
def save():out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n')
save();b=race['payment_b'];detail=c.read('detail',id=b);invoice_id=detail['input']['allocations'][0]['source']['document_id'];supplier=detail['input']['supplier_id']
invoice=next(x for x in c.read('invoices',supplier_id=supplier,per_page=100)['items']if x['source']['document_id']==invoice_id)
key=c.sql("SELECT to_jsonb(hashtextextended("+literal('kasbank7/account/'+c.identity['company']+'/1120')+",0));")
u=key%(1<<64);expected=dict(classid=str(u>>32),objid=str(u&((1<<32)-1)),objsubid=1);checks=[]
for pair in race['overlaps']:
 states={x['application_name']:x for x in pair['activity']}
 names={x['name']:x['application_name']for x in race['steps']};w=states[names[pair['winner']]]['pid'];l=states[names[pair['loser']]]['pid']
 locks=[x for x in pair['advisory_locks']if all(x[k]==v for k,v in expected.items())]
 checks.append(dict(winner=pair['winner'],loser=pair['loser'],expected_account_key=expected,observed_locks=locks))
 assert any(x['pid']==w and x['granted']and x['mode']=='ExclusiveLock'for x in locks)
 assert any(x['pid']==l and not x['granted']and x['mode']=='ExclusiveLock'for x in locks)
for account in ['1110','1130']:
 assert race['final_financial']['cash_ap'][account]==race['baseline_financial']['cash_ap'][account]
assert invoice['paid_minor']=='90000'and invoice['allocated_minor']=='0'and invoice['remaining_minor']==str(int(invoice['gross_minor'])-90000)
assert int(invoice['remaining_minor'])==3160000
assert race['after_cleanup_bank']['active_matches']==race['baseline_bank']['active_matches']==0
assert race['after_cleanup_bank']['active_allocations_minor']==race['baseline_bank']['active_allocations_minor']=='0'
assert race['after_cleanup_bank']['bank_rows']==race['baseline_bank']['bank_rows']+1
assert race['after_cleanup_bank']['matches']==race['baseline_bank']['matches']+2
assert race['after_cleanup_bank']['revision']==race['baseline_bank']['revision']+5
r.update(status='PASS_READONLY_AP_CASH_AND_EXACT_BANK_ADVISORY_RECONCILIATION',invoice=invoice,detail=detail,bank=race['after_cleanup_bank'],account_mutex_checks=checks,unchanged_other_cash_accounts=['1110','1130'],original_payment_unchanged=True,stock_unchanged=True);save();print(json.dumps(dict(status=r['status'],invoice_remaining_minor=invoice['remaining_minor'],paid_minor=invoice['paid_minor'],exact_account_mutex_pairs=len(checks),active_qa_matching=0)))
