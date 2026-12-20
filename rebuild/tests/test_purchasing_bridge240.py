"""Independent accounting oracles for new contracts; no old suite or DB."""
import importlib.util,sys,unittest
from pathlib import Path
from datetime import date
from uuid import UUID
p=Path(__file__).resolve().parents[1]/"app/purchasing_bridge240.py"
s=importlib.util.spec_from_file_location("bridge240",p);m=importlib.util.module_from_spec(s);sys.modules[s.name]=m;s.loader.exec_module(m)
D=date(2026,12,20)
uid=lambda i:str(UUID(int=i))
def ref(kind,n,line=None):return m.Ref(uid(1),kind,uid(n),uid(n+1),1,line)
class Contract(unittest.TestCase):
 def pair(self):
  common=dict(supplier=uid(2),currency="IDR",date=D,current=True)
  dp=dict(common,ref=ref("paid_advance70",10),allowed_kinds={"paid_advance70"},posted=True,remaining_minor=200,advance_account="DP",accounts_valid=True,real_order_id=uid(12))
  inv=dict(common,ref=ref("invoice_stock26",20),allowed_kinds={"invoice_stock26"},remaining_minor=1000,payable_account="AP",accounts_valid=True,order_id=None,posted=True)
  return dp,inv
 def test_direct_invoice_uses_real_paid_DP_without_inventing_PO_or_cash(self):
  dp,inv=self.pair();p=m.allocate_paid_advance(dp,inv,200,D,D,period_open=True)
  self.assertEqual([(x.account,x.debit,x.credit)for x in p.legs],[("AP",200,0),("DP",0,200)])
  self.assertEqual((inv["remaining_minor"]-200,dp["remaining_minor"]-200),(800,0))
  self.assertFalse(p.creates_order or p.creates_invoice or p.cash_change_minor)
 def test_unpaid_excess_and_foreign_supplier_tenant_are_denied(self):
  for key,value in[("posted",False),("remaining_minor",199),("supplier",uid(3)),("current",False)]:
   dp,inv=self.pair();dp[key]=value
   with self.assertRaises(m.ContractHeld):m.allocate_paid_advance(dp,inv,200,D,D,period_open=True)
  dp,inv=self.pair();inv["posted"]=False
  with self.assertRaises(m.ContractHeld):m.allocate_paid_advance(dp,inv,200,D,D,period_open=True)
  dp,inv=self.pair();inv["ref"]=m.Ref(uid(4),"invoice_stock26",uid(20),uid(21),1)
  with self.assertRaises(m.ContractHeld):m.allocate_paid_advance(dp,inv,200,D,D,period_open=True)
 def test_locked_future_and_wrong_kind_are_denied(self):
  dp,inv=self.pair()
  with self.assertRaises(m.ContractHeld):m.allocate_paid_advance(dp,inv,200,D,D,period_open=False)
  with self.assertRaises(m.ContractHeld):m.allocate_paid_advance(dp,inv,True,D,D,period_open=True)
  inv["ref"]=ref("display_number",20)
  with self.assertRaises(m.ContractHeld):m.allocate_paid_advance(dp,inv,200,D,D,period_open=True)
 def receipt(self):
  return dict(ref=ref("asset_handover65",30),current=True,control_verified=True,currency="IDR",tax_scope="no_tax",date=D,basis_minor=600,units=(dict(unit_id=uid(40),asset_id=uid(41),recognized=False,basis_source="approved_purchase",basis_minor=600),))
 def test_real_handover_recognizes_one_asset_and_unbilled_liability_no_depreciation(self):
  p=m.recognize_unbilled_asset(self.receipt(),day=D,today=D,period_open=True,asset_account="ASSET",unbilled_account="GRNI",accounts_valid=True)
  self.assertEqual([(x.account,x.debit,x.credit)for x in p.legs],[("ASSET",600,0),("GRNI",0,600)])
  self.assertEqual(p.asset_ids,(uid(41),));self.assertFalse(p.activates_depreciation or p.creates_invoice)
 def test_handover_rejects_recapitalization_and_unverified_basis(self):
  for key,value in[("recognized",True),("basis_source","guessed"),("basis_minor",599)]:
   r=self.receipt();r["units"][0][key]=value
   with self.assertRaises(m.ContractHeld):m.recognize_unbilled_asset(r,day=D,today=D,period_open=True,asset_account="ASSET",unbilled_account="GRNI",accounts_valid=True)
 def adoption(self,gross):
  common=dict(supplier=uid(2),currency="IDR",date=D,current=True,unit_id=uid(40))
  rec=dict(common,ref=ref("asset_unbilled_recognition77",50,uid(40)),allowed_kinds={"asset_unbilled_recognition77"},posted=True,adopted=False,depreciation_started=False,asset_id=uid(41),unbilled_minor=600)
  inv=dict(common,ref=ref("asset_invoice_claim65",60,uid(40)),allowed_kinds={"asset_invoice_claim65"},gross_minor=gross,payable_account="AP",accounts_valid=True,posted=False,claim_validated=True)
  return rec,inv
 def test_adoption_price_delta_retains_one_asset_and_converts_liability(self):
  for gross in(650,600,550):
   r,i=self.adoption(gross);p=m.adopt_asset_invoice(r,i,day=D,today=D,period_open=True,asset_account="ASSET",unbilled_account="GRNI",accounts_valid=True)
   balances={k:sum(x.debit-x.credit for x in p.legs if x.account==k)for k in("ASSET","GRNI","AP")}
   self.assertEqual(balances,dict(ASSET=gross-600,GRNI=600,AP=-gross));self.assertEqual(p.asset_ids,(uid(41),));self.assertFalse(p.activates_depreciation)
 def test_adoption_requires_exact_unit_and_no_replay_or_hidden_depreciation_rewrite(self):
  for key,value in[("adopted",True),("depreciation_started",True),("posted",False)]:
   r,i=self.adoption(650);r[key]=value
   with self.assertRaises(m.ContractHeld):m.adopt_asset_invoice(r,i,day=D,today=D,period_open=True,asset_account="ASSET",unbilled_account="GRNI",accounts_valid=True)
  r,i=self.adoption(650);i["posted"]=True
  with self.assertRaises(m.ContractHeld):m.adopt_asset_invoice(r,i,day=D,today=D,period_open=True,asset_account="ASSET",unbilled_account="GRNI",accounts_valid=True)
  r,i=self.adoption(650);i["unit_id"]=uid(99)
  with self.assertRaises(m.ContractHeld):m.adopt_asset_invoice(r,i,day=D,today=D,period_open=True,asset_account="ASSET",unbilled_account="GRNI",accounts_valid=True)
if __name__=="__main__":unittest.main()
