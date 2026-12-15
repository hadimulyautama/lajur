"""Pure draft boundary cases. No database, transport, seed or cosmetic tests."""
from pathlib import Path
from datetime import date
from uuid import uuid4
import copy,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import arus_kas as cash,arus_kas_provenance as provenance,arus_kas_projection_boundary as p


def uid():return str(uuid4())
def allocation(amount=100,scope='direct_goods',kind='stok',economic='goods'):
 return dict(allocation_id=uid(),source_document_id=uid(),source_event_id=uid(),source_revision=1,source_scope=scope,registry_kind=kind,economic_type=economic,amount_minor=str(amount),source_fingerprint='3'*64,origin_allocation_id=None)

class Boundary(unittest.TestCase):
 def setUp(self):self.company=uuid4();self.period=cash.Period(date(2026,12,1),date(2026,12,31))
 def baseline(self,*moves,proofs=()):
  raw=cash.Report(self.company,self.period,('1100','1101','9901'),1000,1000+sum(m.net for m in moves),tuple(moves),'1'*64,'2'*64)
  return provenance.compose(raw,proofs)
 def move(self,d=0,k=100,pure=False,day=None):return cash.Movement(uuid4(),day or date(2026,12,10),d,k,pure)
 def record(self,m,allocs=None,module='supplier71',kind='batch_payment'):
  return dict(company_id=str(self.company),journal_id=str(m.journal),journal_on=str(m.day),cash_leg_id=uid(),source_module=module,source_kind=kind,owner_document_id=uid(),owner_event_id=uid(),owner_revision=1,cash_account='9901',cash_debit_minor=str(m.debit),cash_credit_minor=str(m.credit),allocations=allocs or[allocation(m.debit+m.credit)],snapshot_fingerprint='4'*64,state='evidence',leg_kind='post',predecessor_event_id=None,original_leg_id=None,historical_mode='owner_version',allocation_coverage='complete',origin=None)
 def pages(self,b,records,batch_size=500):
  return [dict(contract=p.CONTRACT,company_id=str(self.company),**{'from':str(b.cash.period.start)},cutoff=str(b.cash.period.cutoff),ledger_fingerprint=b.cash.ledger_fingerprint,cash_codes_fingerprint=b.cash.cash_codes_fingerprint,baseline_fingerprint=b.fingerprint,index=r.index,total=r.total,request_fingerprint=r.fingerprint,coverage='complete',items=[copy.deepcopy(x)for x in records if x['journal_id']in set(map(str,r.journal_ids))])for r in p.plan(b,batch_size=batch_size)]
 def anchor(self,x):return {k:copy.deepcopy(x[k])for k in p.ANCHOR_KEYS}
 def reversal(self,m,old):
  x=self.record(m,[dict(copy.deepcopy(a),allocation_id=uid(),origin_allocation_id=a['allocation_id'])for a in old['allocations']],old['source_module'],old['source_kind']);x.update(leg_kind='reverse',owner_document_id=old['owner_document_id'],owner_revision=old['owner_revision']+1,predecessor_event_id=old['owner_event_id'],original_leg_id=old['cash_leg_id'],origin=self.anchor(old));return x
 def result(self,m,x):
  b=self.baseline(m);return p.adapt(b,self.pages(b,[x]))
 def reason(self,r):return r.slices[0].reason
 def test_mixed_batch_split_uses_each_immutable_source(self):
  m=self.move(k=300);x=self.record(m,[allocation(200),allocation(100,'asset_purchase','aset','fixed_asset')]);r=self.result(m,x)
  self.assertEqual((r.net('operating'),r.net('investing'),r.net('unmapped'),r.difference),(-200,-100,0,0))
 def test_unknown_purpose_can_be_partial_only_when_coverage_exact(self):
  m=self.move(k=300);x=self.record(m,[allocation(200),allocation(100,'legacy_acquisition',None,None)]);r=self.result(m,x)
  self.assertEqual((r.credit('operating'),r.credit('unmapped')),(200,100));self.assertEqual(r.unmapped_journals,(m.journal,))
 def test_incomplete_allocations_hold_whole_journal(self):
  m=self.move(k=300);x=self.record(m,[allocation(200)]);x['allocation_coverage']='incomplete';r=self.result(m,x)
  self.assertEqual((r.credit('operating'),r.credit('unmapped')),(0,300))
 def test_allocation_sum_mismatch_not_guessed_as_fee(self):
  m=self.move(k=300);r=self.result(m,self.record(m,[allocation(295)]));self.assertEqual(self.reason(r),'allocation_total_mismatch')
 def test_mixed_cash_gross_not_netted(self):
  m=self.move(d=100,k=105);r=self.result(m,self.record(m,[allocation(5)]));self.assertEqual(self.reason(r),'mixed_or_empty_cash_direction');self.assertEqual((r.debit('unmapped'),r.credit('unmapped')),(100,105))
 def test_inconsistent_registry_and_scope_is_unknown(self):
  m=self.move();x=self.record(m,[allocation(100,'asset_purchase','stok','fixed_asset')]);self.assertEqual(self.result(m,x).net('unmapped'),-100)
 def test_dp_shared_engine_never_implies_asset(self):
  m=self.move();goods=self.record(m,[allocation(100,'goods_order',None,'goods')],'purchase65_70','advance_payment');asset=self.record(m,[allocation(100,'asset_purchase',None,'fixed_asset')],'purchase65_70','advance_payment')
  self.assertEqual(self.result(m,goods).credit('operating'),100);self.assertEqual(self.result(m,asset).credit('investing'),100)
 def test_legacy_dp_marker_absence_does_not_infer_purpose(self):
  m=self.move();x=self.record(m,[allocation(100,'legacy_acquisition',None,None)],'purchase65_70','advance_payment');self.assertEqual(self.result(m,x).credit('unmapped'),100)
 def test_dp_refund_from_goods_or_asset(self):
  m=self.move(d=100,k=0)
  for scope,econ,category in [('goods_order','goods','operating'),('asset_purchase','fixed_asset','investing'),('legacy_acquisition','fixed_asset','investing')]:
   with self.subTest(scope=scope):self.assertEqual(self.result(m,self.record(m,[allocation(100,scope,None,econ)],'supplier71','advance_refund')).debit(category),100)
 def test_refund_return_must_preserve_goods_vs_asset(self):
  m=self.move(d=100,k=0)
  for scope,registry,econ,cat in [('goods_return','penerimaan','goods','operating'),('asset_return','aset','fixed_asset','investing')]:
   self.assertEqual(self.result(m,self.record(m,[allocation(100,scope,registry,econ)],'purchase69','return_refund')).debit(cat),100)
 def test_source_label_cannot_classify_manual_financing(self):
  m=self.move(d=100,k=0);x=self.record(m,[allocation(100,'owner_funding',None,'financing')],'manual35','owner_deposit');self.assertEqual((self.result(m,x).net('financing'),self.result(m,x).net('unmapped')),(0,100))
 def test_sales_receipt_and_refund_keep_actual_direction(self):
  for kind,d,k in [('customer_receipt',100,0),('customer_refund',0,100)]:
   m=self.move(d,k);x=self.record(m,[allocation(100,'goods_customer',None,'goods')],'sales47',kind);self.assertEqual(self.result(m,x).net('operating'),d-k)
 def test_reverse_can_use_original_anchor_outside_period(self):
  old=self.record(self.move(k=100,day=date(2026,11,30)));m=self.move(d=100,k=0);r=self.result(m,self.reversal(m,old));self.assertEqual(r.debit('operating'),100)
 def test_original_reverse_and_replacement_are_not_latest_only(self):
  a=self.move(k=100);original=self.record(a);b=self.move(d=100,k=0);reverse=self.reversal(b,original);c=self.move(k=80);replacement=self.record(c,[allocation(80)]);replacement.update(owner_document_id=original['owner_document_id'],owner_revision=2,leg_kind='replace',predecessor_event_id=original['owner_event_id'],original_leg_id=original['cash_leg_id'],origin=self.anchor(original));baseline=self.baseline(a,b,c);r=p.adapt(baseline,self.pages(baseline,[replacement,reverse,original]));self.assertEqual(r.net('operating'),-80)
 def test_reverse_missing_origin_remains_unknown(self):
  m=self.move(d=100,k=0);x=self.reversal(m,self.record(self.move()));x['origin']=None;self.assertEqual(self.reason(self.result(m,x)),'missing_original_lineage')
 def test_reverse_cannot_use_changed_latest_source(self):
  m=self.move(d=100,k=0);x=self.reversal(m,self.record(self.move()));x['allocations'][0].update(source_scope='asset_purchase',registry_kind='aset',economic_type='fixed_asset');self.assertEqual(self.reason(self.result(m,x)),'reversal_changes_historical_source')
 def test_reverse_wrong_cash_amount_is_unknown(self):
  m=self.move(d=100,k=0);x=self.reversal(m,self.record(self.move()));x['origin']['cash_credit_minor']='99';self.assertEqual(self.reason(self.result(m,x)),'reversal_cash_mismatch')
 def test_reverse_duplicate_origin_allocation_is_unknown(self):
  m=self.move(d=100,k=0);old=self.record(self.move(k=100),[allocation(50),allocation(50)]);x=self.reversal(m,old);x['allocations'][1]['origin_allocation_id']=x['allocations'][0]['origin_allocation_id'];self.assertEqual(self.reason(self.result(m,x)),'reversal_allocation_mismatch')
 def test_original_anchor_conflict_with_in_range_source_is_unknown(self):
  a=self.move();old=self.record(a);m=self.move(d=100,k=0);x=self.reversal(m,old);x['origin']['snapshot_fingerprint']='9'*64;b=self.baseline(a,m);r=p.adapt(b,self.pages(b,[old,x]));self.assertTrue(any(s.reason=='original_anchor_conflicts_with_report'for s in r.slices))
 def test_revision_must_advance_and_cannot_aba(self):
  m=self.move(d=100,k=0);x=self.reversal(m,self.record(self.move()));x['owner_revision']=1;self.assertEqual(self.reason(self.result(m,x)),'invalid_revision_lineage')
 def test_reverse_wrong_original_economic_direction_is_unknown(self):
  # Cash numbers mirror, but a batch-payment original cannot be incoming.
  m=self.move(k=100);old=self.record(self.move(d=100,k=0));x=self.reversal(m,old);self.assertEqual(self.reason(self.result(m,x)),'original_economic_direction_mismatch')
 def test_duplicate_alias_record_never_doubles(self):
  m=self.move();x=self.record(m);b=self.baseline(m);r=p.adapt(b,self.pages(b,[x,x]));self.assertEqual((r.credit('operating'),r.credit('unmapped')),(0,100))
 def test_duplicate_allocation_same_record_is_unknown(self):
  m=self.move(k=200);a=allocation();r=self.result(m,self.record(m,[a,copy.deepcopy(a)]));self.assertEqual(self.reason(r),'duplicate_allocation')
 def test_reused_allocation_across_journals_holds_both(self):
  a,b=self.move(),self.move();shared=allocation();x,y=self.record(a,[shared]),self.record(b,[copy.deepcopy(shared)]);baseline=self.baseline(a,b);r=p.adapt(baseline,self.pages(baseline,[x,y]));self.assertEqual(r.credit('unmapped'),200)
 def test_reused_cash_leg_identity_holds_both(self):
  a,b=self.move(),self.move();x,y=self.record(a),self.record(b);y['cash_leg_id']=x['cash_leg_id'];baseline=self.baseline(a,b);r=p.adapt(baseline,self.pages(baseline,[x,y]));self.assertEqual(r.credit('unmapped'),200)
 def test_missing_record_still_reconciles_as_unknown(self):
  m=self.move();b=self.baseline(m);r=p.adapt(b,self.pages(b,[]));self.assertEqual((r.credit('unmapped'),r.difference),(100,0))
 def test_unavailable_is_explicit_not_zero_activity(self):
  m=self.move();x=dict(state='unavailable',company_id=str(self.company),journal_id=str(m.journal),reason='pending_receipt');r=self.result(m,x);self.assertEqual((r.credit('unmapped'),self.reason(r)),(100,'pending_receipt'))
 def test_date_and_cash_account_are_bound(self):
  m=self.move();x=self.record(m);x['journal_on']='2026-12-11';self.assertEqual(self.reason(self.result(m,x)),'source_date_mismatch');x=self.record(m);x['cash_account']='112233';self.assertEqual(self.reason(self.result(m,x)),'cash_account_not_canonical')
 def test_extra_fee_field_cannot_override_contract(self):
  m=self.move();x=self.record(m);x['fee_minor']='1'
  with self.assertRaises(p.BoundaryError):self.result(m,x)
 def test_latest_mode_not_accepted_as_historical(self):
  m=self.move();x=self.record(m);x['historical_mode']='latest'
  with self.assertRaises(p.BoundaryError):self.result(m,x)
 def test_bad_minor_forms_do_not_round_or_coerce(self):
  for v in [100,True,1.5,'1.5','-1','01','1e2','NaN','100000000000001']:
   m=self.move();x=self.record(m);x['allocations'][0]['amount_minor']=v
   with self.subTest(v=v),self.assertRaises(p.BoundaryError):self.result(m,x)
 def test_cross_tenant_page_and_record_and_origin_reject(self):
  m=self.move();b=self.baseline(m);x=self.record(m)
  for target in ('page','record','origin'):
   pages=self.pages(b,[x])
   if target=='page':pages[0]['company_id']=uid()
   elif target=='record':pages[0]['items'][0]['company_id']=uid()
   else:
    pages=self.pages(b,[self.reversal(m,self.record(self.move(d=100,k=0)))]);pages[0]['items'][0]['origin']['company_id']=uid()
   with self.subTest(target=target),self.assertRaises(p.BoundaryError):p.adapt(b,pages)
 def test_all_scope_fingerprints_are_bound(self):
  m=self.move();b=self.baseline(m)
  for key in ('ledger_fingerprint','cash_codes_fingerprint','baseline_fingerprint'):
   pages=self.pages(b,[self.record(m)]);pages[0][key]='9'*64
   with self.subTest(key=key),self.assertRaises(p.BoundaryError):p.adapt(b,pages)
 def test_range_contract_and_request_binding_reject(self):
  m=self.move();b=self.baseline(m)
  for key,value in [('from','2026-11-01'),('cutoff','2026-12-30'),('contract','other'),('request_fingerprint','9'*64),('coverage','partial')]:
   pages=self.pages(b,[self.record(m)]);pages[0][key]=value
   with self.subTest(key=key),self.assertRaises(p.BoundaryError):p.adapt(b,pages)
 def test_pagination_complete_out_of_order_and_retry_deterministic(self):
  moves=[self.move()for _ in range(3)];b=self.baseline(*moves);pages=self.pages(b,[self.record(m)for m in moves],batch_size=1);r=p.adapt(b,pages,batch_size=1);self.assertEqual(r,p.adapt(b,list(reversed(pages)),batch_size=1));self.assertEqual(r,p.adapt(b,pages,batch_size=1))
 def test_missing_or_duplicate_page_rejects(self):
  a,b=self.move(),self.move();baseline=self.baseline(a,b);pages=self.pages(baseline,[self.record(a),self.record(b)],batch_size=1)
  for bad in (pages[:1],pages+[pages[0]]):
   with self.assertRaises(p.BoundaryError):p.adapt(baseline,bad,batch_size=1)
 def test_page_cannot_add_journal_not_requested(self):
  m=self.move();b=self.baseline(m);pages=self.pages(b,[]);pages[0]['items']=[self.record(self.move())]
  with self.assertRaises(p.BoundaryError):p.adapt(b,pages)
 def test_known_baseline_and_internal_are_not_reclassified(self):
  known=self.move();proof=provenance.Proof(self.company,known.journal,uuid4(),uuid4(),'supplier_payment27','stok','9901',0,100,0,100,'bayar');t=self.move(70,70,True);b=self.baseline(known,t,proofs=[proof]);self.assertEqual(p.plan(b),());r=p.adapt(b,[]);self.assertEqual((r.credit('operating'),r.debit('internal'),r.difference),(100,70,0))
 def test_projection_cannot_override_a_baseline_source_conflict(self):
  m=self.move();f=provenance.Proof(self.company,m.journal,uuid4(),uuid4(),'supplier_payment27','stok','9901',0,99,0,99,'bayar');b=self.baseline(m,proofs=[f]);r=p.adapt(b,self.pages(b,[self.record(m)]));self.assertEqual(self.reason(r),'baseline_conflict_not_overridden')
 def test_no_false_runtime_ready_state_or_empty_activity_claim(self):
  m=self.move();r=self.result(m,self.record(m));self.assertEqual(r.execution_state,'DRAFT_BOUNDARY_ONLY_NOT_CONNECTED');self.assertEqual(r.credit('operating'),100)
 def test_batch_limits_are_not_business_or_permission_defaults(self):
  b=self.baseline(self.move())
  for n in(0,501,True,-1):
   with self.assertRaises(p.BoundaryError):p.plan(b,batch_size=n)

 def test_delta_anchor_cash_leg_identity_must_match_original_record(self):
  a=self.move();old=self.record(a);m=self.move(d=100,k=0);x=self.reversal(m,old);x['origin']['cash_leg_id']=uid();x['original_leg_id']=x['origin']['cash_leg_id'];b=self.baseline(a,m);r=p.adapt(b,self.pages(b,[old,x]));self.assertTrue(any(s.reason=='original_anchor_conflicts_with_report'for s in r.slices))
 def test_delta_anchor_date_must_match_original_record(self):
  a=self.move();old=self.record(a);m=self.move(d=100,k=0);x=self.reversal(m,old);x['origin']['journal_on']='2026-12-09';b=self.baseline(a,m);r=p.adapt(b,self.pages(b,[old,x]));self.assertTrue(any(s.reason=='original_anchor_conflicts_with_report'for s in r.slices))
 def test_delta_reverse_cannot_reuse_original_cash_leg(self):
  m=self.move(d=100,k=0);x=self.reversal(m,self.record(self.move()));x['cash_leg_id']=x['original_leg_id'];self.assertEqual(self.reason(self.result(m,x)),'original_leg_self_reference')
 def test_delta_reverse_allocation_identity_must_be_new(self):
  m=self.move(d=100,k=0);x=self.reversal(m,self.record(self.move()));x['allocations'][0]['allocation_id']=x['allocations'][0]['origin_allocation_id'];self.assertEqual(self.reason(self.result(m,x)),'reversal_allocation_mismatch')
 def test_delta_post_cannot_claim_unbound_origin_allocation(self):
  m=self.move();x=self.record(m);x['allocations'][0]['origin_allocation_id']=uid();self.assertEqual(self.reason(self.result(m,x)),'unexpected_origin_for_post')
 def test_delta_evidence_hash_changes_even_when_cash_categories_do_not(self):
  m=self.move();x=self.record(m);r=self.result(m,x);y=copy.deepcopy(x);y['snapshot_fingerprint']='8'*64;s=self.result(m,y);self.assertEqual(r.net('operating'),s.net('operating'));self.assertNotEqual(r.evidence_fingerprint,s.evidence_fingerprint);self.assertNotEqual(r.fingerprint,s.fingerprint)
 def test_delta_source_fingerprint_changes_are_bound(self):
  m=self.move();x=self.record(m);r=self.result(m,x);x['allocations'][0]['source_fingerprint']='8'*64;self.assertNotEqual(r.fingerprint,self.result(m,x).fingerprint)
 def test_delta_allocation_order_does_not_change_evidence_hash(self):
  m=self.move(k=300);x=self.record(m,[allocation(200),allocation(100,'asset_purchase','aset','fixed_asset')]);r=self.result(m,x);x['allocations'].reverse();self.assertEqual(r,self.result(m,x))
 def test_delta_pagination_size_is_not_economic_evidence(self):
  moves=[self.move()for _ in range(3)];b=self.baseline(*moves);records=[self.record(m)for m in moves];self.assertEqual(p.adapt(b,self.pages(b,records,batch_size=1),batch_size=1),p.adapt(b,self.pages(b,records,batch_size=2),batch_size=2))

 def test_delta_unknown_bank_receipt30_preserves_known_oracle_subtotals(self):
  # Reuse the coordinator's VERIFIED_ORACLE_ONLY subtotals as trusted baseline
  # model inputs. This neither re-proves them nor posts an alternative fixture.
  scale=100000
  sale=self.move(200*scale,0);supplier=self.move(0,120*scale);asset=self.move(0,100*scale);owner=self.move(100*scale,0);transfer=self.move(70*scale,70*scale,True);unknown=self.move(30*scale,0)
  moves=(sale,supplier,asset,owner,transfer,unknown)
  raw=cash.Report(self.company,self.period,('1100','1101','9901'),1000*scale,1110*scale,moves,'1'*64,'2'*64)
  assignments=tuple(provenance.Assignment(m,kind,'provided_december_oracle_baseline')for m,kind in zip(moves,('operating','operating','investing','financing','internal','unmapped')))
  baseline=provenance.Report(raw,assignments,(),'5'*64)
  x=self.record(unknown,[allocation(30*scale,'unknown_purpose',None,None)],'manual35','bank_suspense_receipt')
  result=p.adapt(baseline,self.pages(baseline,[x]))
  self.assertEqual((result.net('operating'),result.net('investing'),result.net('financing'),result.net('unmapped')),(80*scale,-100*scale,100*scale,30*scale))
  self.assertEqual((result.baseline.cash.closing,sum(result.net(k)for k in p.CATEGORIES),result.difference),(1110*scale,110*scale,0))
  self.assertEqual(result.unmapped_journals,(unknown.journal,))
  self.assertFalse(result.classification_complete);self.assertTrue(result.requires_review)

if __name__=='__main__':unittest.main()
