"""Server-side plans for canonical procurement ports; never posts or accepts UI facts.
Only an authorized repository may construct these source envelopes. The existing
65/62/37 writer owns lock, replay, revalidation, journal and atomic adoption.
"""
from dataclasses import dataclass
from datetime import date
from uuid import UUID
MAX_MINOR=100_000_000_000_000
class ContractHeld(ValueError):pass
def require(ok,msg):
 if not ok:raise ContractHeld(msg)
def money(v,zero=False):
 require(type(v)is int and (0 if zero else 1)<=v<=MAX_MINOR,"Nilai minor tidak sah")
 return v
def ident(v):
 require(type(v)is str and str(UUID(v))==v,"Identitas kanonis diperlukan");return v
def business_day(v):
 require(type(v)is date,"Tanggal buku diperlukan");return v
@dataclass(frozen=True)
class Ref:
 company:str
 kind:str
 document:str
 event:str
 revision:int
 line:str|None=None
 def check(self,kinds):
  ident(self.company);ident(self.document);ident(self.event)
  if self.line is not None:ident(self.line)
  require(self.kind in kinds and type(self.revision)is int and 1<=self.revision<=1_000_000,"Jenis/versi sumber tidak sah")
@dataclass(frozen=True)
class Leg:
 account:str
 debit:int=0
 credit:int=0
@dataclass(frozen=True)
class Plan:
 action:str
 sources:tuple
 legs:tuple
 asset_ids:tuple=()
 cash_change_minor:int=0
 activates_depreciation:bool=False
 creates_order:bool=False
 creates_invoice:bool=False
 requires_atomic_writer:bool=True
 def balanced(self):
  require(all(type(x.debit)is int and type(x.credit)is int and min(x.debit,x.credit)==0 and max(x.debit,x.credit)>0 and x.account for x in self.legs),"Jurnal kosong/tidak sah")
  require(sum(x.debit for x in self.legs)==sum(x.credit for x in self.legs),"Jurnal tidak seimbang")
  return self
def shared(a,b,day,today,period_open):
 a["ref"].check(a["allowed_kinds"]);b["ref"].check(b["allowed_kinds"])
 require(a["ref"].company==b["ref"].company,"Sumber lintas perusahaan")
 require(ident(a["supplier"])==ident(b["supplier"]),"Pemasok berbeda")
 require(a["current"]is True and b["current"]is True,"Sumber berubah/dibatalkan")
 require(a["currency"]==b["currency"]=="IDR","Mata uang belum didukung")
 require(period_open is True,"Periode terkunci")
 business_day(day);business_day(today)
 require(max(business_day(a["date"]),business_day(b["date"]))<=day<=today,"Tanggal sumber/periode tidak sah")
def allocate_paid_advance(advance,invoice,amount,day,today,*,period_open):
 """No requirement that a direct invoice have or invent an order."""
 shared(advance,invoice,day,today,period_open)
 require(advance["ref"].kind in {"paid_advance65","paid_advance70"},"Sumber bukan pembayaran DP")
 require(invoice["ref"].kind in {"invoice_stock26","invoice_asset65","invoice_receipt69"},"Sumber bukan tagihan kanonis")
 require(advance["posted"]is True and invoice["posted"]is True,"DP/tagihan belum benar-benar terposting")
 amount=money(amount);remaining=money(advance["remaining_minor"],True);due=money(invoice["remaining_minor"],True)
 require(amount<=min(remaining,due),"Alokasi melebihi DP atau sisa tagihan")
 require(advance["accounts_valid"]is True and invoice["accounts_valid"]is True,"Pemetaan akun belum sah")
 dp,ap=advance["advance_account"],invoice["payable_account"]
 require(type(dp)is str and type(ap)is str and dp and ap and dp!=ap,"Akun DP/Utang tidak sah")
 return Plan("allocate_paid_advance",(advance["ref"],invoice["ref"]),(Leg(ap,debit=amount),Leg(dp,credit=amount))).balanced()
def recognize_unbilled_asset(receipt,*,day,today,period_open,asset_account,unbilled_account,accounts_valid):
 """Receipt basis must come from the canonical approved allocation port."""
 r=receipt["ref"];r.check({"asset_handover65"})
 require(receipt["current"]is True and receipt["control_verified"]is True,"Serah terima/penguasaan belum sah")
 require(receipt["currency"]=="IDR"and receipt["tax_scope"]=="no_tax","Butuh kontrak valuasi/pajak kanonis")
 require(period_open is True and business_day(receipt["date"])<=business_day(day)<=business_day(today),"Periode/tanggal pengakuan tidak sah")
 require(accounts_valid is True and asset_account and unbilled_account and asset_account!=unbilled_account,"Pemetaan aset/utang belum ditagih wajib sah")
 units=receipt["units"];require(type(units)is tuple and 0<len(units)<=200,"Unit kanonis diperlukan")
 require(len({x["unit_id"]for x in units})==len(units),"Unit berulang")
 ids=tuple(ident(x["asset_id"])for x in units)
 require(len(set(ids))==len(ids),"Identitas aset berulang")
 require(all(x["recognized"]is False and x["basis_source"]=="approved_purchase"for x in units),"Unit sudah diakui atau basis belum terverifikasi")
 total=sum(money(x["basis_minor"])for x in units);money(total)
 require(total==money(receipt["basis_minor"]),"Basis unit tidak sama dengan sumber")
 return Plan("recognize_unbilled_asset",(r,),(Leg(asset_account,debit=total),Leg(unbilled_account,credit=total)),ids).balanced()
def adopt_asset_invoice(recognition,invoice,*,day,today,period_open,asset_account,unbilled_account,accounts_valid):
 """Convert the real unbilled liability; retain the original asset identity."""
 shared(recognition,invoice,day,today,period_open)
 require(recognition["ref"].kind=="asset_unbilled_recognition77"and recognition["posted"]is True,"Butuh pengakuan serah terima terposting")
 require(invoice["ref"].kind=="asset_invoice_claim65"and recognition["unit_id"]==invoice["unit_id"],"Tagihan bukan klaim unit asal")
 require(invoice["posted"]is False and invoice["claim_validated"]is True,"Invoice sudah dibukukan atau klaim belum terkunci; dilarang kapitalisasi kedua")
 require(recognition["adopted"]is False,"Pengakuan sudah diadopsi; periksa replay kanonis")
 require(recognition["depreciation_started"]is False,"Butuh port penyesuaian prospektif sebelum adopsi")
 require(accounts_valid is True and invoice["accounts_valid"]is True,"Pemetaan adopsi belum sah")
 ap=invoice["payable_account"];require(len({asset_account,unbilled_account,ap})==3 and all((asset_account,unbilled_account,ap)),"Akun adopsi harus terpisah")
 old=money(recognition["unbilled_minor"]);gross=money(invoice["gross_minor"])
 delta=gross-old;legs=[Leg(unbilled_account,debit=old),Leg(ap,credit=gross)]
 if delta:legs.append(Leg(asset_account,debit=delta)if delta>0 else Leg(asset_account,credit=-delta))
 ident(recognition["asset_id"])
 return Plan("adopt_asset_invoice",(recognition["ref"],invoice["ref"]),tuple(legs),(recognition["asset_id"],)).balanced()
