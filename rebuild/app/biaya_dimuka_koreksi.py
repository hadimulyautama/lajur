"""Pure full-restatement impact. SQL remains authoritative under the root lock."""
from dataclasses import dataclass
from .biaya_dimuka import Plan,Invalid

@dataclass(frozen=True)
class Accounts:
    asset:str
    expense:str
    cash:str

    def __post_init__(self):
        if any(not isinstance(v,str)or not v.strip()for v in(self.asset,self.expense,self.cash))or len({self.asset,self.expense,self.cash})!=3:
            raise Invalid('Akun aset, beban dan kas harus berbeda.')

@dataclass(frozen=True)
class Correction:
    before:Plan
    before_accounts:Accounts
    completed:int
    after:Plan|None
    after_accounts:Accounts|None

    def __post_init__(self):
        self.before.remaining(self.completed)
        if (self.after is None)!=(self.after_accounts is None):raise Invalid('Rencana dan akun pengganti harus lengkap.')
        if self.completed and self.after and(self.before.payment_date,self.before.first_date,self.before.months)!=(self.after.payment_date,self.after.first_date,self.after.months):
            raise Invalid('Tanggal pembayaran, pengakuan pertama dan jumlah bulan tetap saat koreksi pengakuan.')

    @property
    def before_recognized(self):return self.before.total_minor-self.before.remaining(self.completed)
    @property
    def after_recognized(self):return 0 if self.after is None else self.after.total_minor-self.after.remaining(self.completed)
    @property
    def remaining(self):return 0 if self.after is None else self.after.remaining(self.completed)
    @property
    def next_date(self):return None if self.after is None else self.after.next_date(self.completed)
    def account_delta(self):
        # Positive means debit, negative means credit. Aggregate across identical
        # account codes; never infer a refund or a bank transfer from this delta.
        out={}
        def add(code,minor):out[code]=out.get(code,0)+minor
        add(self.before_accounts.asset,-self.before.remaining(self.completed))
        add(self.before_accounts.expense,-self.before_recognized)
        add(self.before_accounts.cash,self.before.total_minor)
        if self.after:
            add(self.after_accounts.asset,self.remaining)
            add(self.after_accounts.expense,self.after_recognized)
            add(self.after_accounts.cash,-self.after.total_minor)
        assert sum(out.values())==0
        return out
