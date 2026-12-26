"""Private composer/guard tests. Native PostgreSQL RLS/snapshot proof is separate."""
from pathlib import Path
from datetime import date,datetime,timezone
from decimal import Decimal
from uuid import UUID
from copy import deepcopy
import hashlib,json,sys,unittest
from types import SimpleNamespace
from psycopg.pq import TransactionStatus
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import neraca as n
from app.neraca_tampilan import render

SEED=json.loads((Path(__file__).resolve().parents[1]/'qa/neraca101/shared-cutoff-seed.json').read_text())
A,B=UUID(int=101),UUID(int=102)
FACTOR=SEED['minor_per_seed_unit']

def payload(company='A',journals=None,cutoff=date(2026,1,31)):
    # Independent fabricated SQL-result DTO for composer tests, not DB/RLS proof.
    source=SEED['journals']if journals is None else journals;rows={};selected=[]
    for j in source:
        if j['company']!=company or date.fromisoformat(j['date'])>cutoff:continue
        selected.append(j)
        for line in j['lines']:
            alias=line['account'];kind,normal=SEED['accounts'][alias]
            row=rows.setdefault(alias,[alias,'Sintetis '+alias,kind,True,normal,None,0,0,0]);row[6]+=line['debit']*FACTOR;row[7]+=line['credit']*FACTOR;row[8]+=1
    return dict(company=str(A if company=='A'else B),cutoff=cutoff.isoformat(),accounts=list(rows.values()),debit=sum(r[6]for r in rows.values()),credit=sum(r[7]for r in rows.values()),line_count=sum(r[8]for r in rows.values()),journal_count=len(selected),invalid_journals=0,ledger_fingerprint=hashlib.sha256(json.dumps(selected,sort_keys=True).encode()).hexdigest(),chart_fingerprint='c'*64)

def report(data,company=A):return n.compose(data,company,n.Cutoff(date.fromisoformat(data['cutoff'])))

class CanonicalBalance(unittest.TestCase):
    def test_shared_oracle_cumulative_result_added_once(self):
        r=report(payload());self.assertEqual((r.assets,r.liabilities,r.canonical_equity,r.canonical_result_balance,r.equity,r.difference),tuple(x*FACTOR for x in(2090,30,2000,60,2060,0)))
    def test_conditional_closing_is_counted_canonically_without_guessing(self):
        r=report(payload(journals=[*SEED['journals'],SEED['illustrative_closing']]));self.assertEqual((r.assets,r.liabilities,r.canonical_equity,r.canonical_result_balance,r.equity),tuple(x*FACTOR for x in(2090,30,2060,0,2060)));self.assertGreater(r.nominal_activity_lines,0);self.assertEqual(r.classification_state,'UNRESOLVED');self.assertIsNone(r.classification_revision);self.assertIsNone(r.verified_operating_profit);self.assertEqual(r.structural_events,())
    def test_reopen_with_no_journal_does_not_move_profit_again(self):
        data=payload(journals=[*SEED['journals'],SEED['illustrative_closing']]);before=report(data);after=report(deepcopy(data));self.assertEqual(before,after);self.assertEqual(after.equity,2060*FACTOR)
    def test_conditional_closing_mirror_restores_residual_not_extra_equity(self):
        closing=SEED['illustrative_closing'];mirror={**closing,'id':'explicit-close-reversal','date':'2026-01-31','role':'STRUCTURAL_CLOSE_REVERSAL','lines':[dict(account=x['account'],debit=x['credit'],credit=x['debit'])for x in closing['lines']]};r=report(payload(journals=[*SEED['journals'],closing,mirror]));self.assertEqual((r.canonical_equity,r.canonical_result_balance,r.equity),(2000*FACTOR,60*FACTOR,2060*FACTOR));self.assertIsNone(r.verified_operating_profit)
    def test_no_period_start_excludes_untransferred_previous_year_result(self):
        previous=dict(id='previous-result',company='A',date='2025-12-31',lines=[dict(account='cashA',debit=25,credit=0),dict(account='revenue',debit=0,credit=25)]);r=report(payload(journals=[previous,*SEED['journals']]));self.assertEqual((r.assets,r.canonical_result_balance,r.equity),(2115*FACTOR,85*FACTOR,2085*FACTOR))
    def test_cutoff_excludes_future_journal_and_includes_book_date(self):
        future=dict(id='future',company='A',date='2026-02-01',lines=[dict(account='cashA',debit=999,credit=0),dict(account='capital',debit=0,credit=999)]);self.assertEqual(report(payload()),report(payload(journals=[*SEED['journals'],future])))
    def test_contra_asset_and_archived_account_are_not_dropped_or_flipped(self):
        data=payload();next(r for r in data['accounts']if r[0]=='accumDep')[3]=False;r=report(data);contra=next(x for x in r.rows if x.code=='accumDep');self.assertEqual(contra.amount,-20*FACTOR);self.assertEqual(r.assets,2090*FACTOR)
    def test_two_synthetic_company_payloads_do_not_mix(self):
        self.assertEqual(report(payload()).assets,2090*FACTOR);self.assertEqual(report(payload('B'),B).assets,9999*FACTOR)
    def test_company_or_cutoff_mismatch_rejected(self):
        with self.assertRaises(PermissionError):report(payload('B'))
        with self.assertRaises(PermissionError):n.compose(payload(),A,n.Cutoff(date(2026,1,30)))
    def test_unknown_category_is_not_inferred_from_account_name(self):
        d=payload();d['accounts'][0][2]='unknown'
        with self.assertRaises(ValueError):report(d)
    def test_duplicate_rows_fractional_amount_or_missing_account_rejected(self):
        for kind in('duplicate','fraction','missing','bad-journal','totals'):
            d=payload()
            if kind=='duplicate':d['accounts'].append(d['accounts'][0])
            if kind=='fraction':d['accounts'][0][6]=Decimal('0.5')
            if kind=='missing':d['accounts'].pop()
            if kind=='bad-journal':d['invalid_journals']=1
            if kind=='totals':d['debit']+=1
            with self.subTest(kind=kind),self.assertRaises(ValueError):report(d)
    def test_empty_canonical_snapshot_is_balanced_not_classified(self):
        r=report(payload(journals=[]));self.assertEqual((r.assets,r.equity,r.difference),(0,0,0));self.assertEqual(r.classification_state,'UNRESOLVED')
    def test_parent_and_child_direct_balances_not_rolled_up_twice(self):
        d=payload();d['accounts'][1][5]=d['accounts'][0][0];self.assertEqual(report(d).assets,2090*FACTOR)
    def test_preview_contains_uncertainty_and_no_write_action(self):
        html=render(report(payload()));self.assertIn('Rp2.090.000',html);self.assertIn('Rp2.060.000',html);self.assertIn('Klasifikasi penutupan belum terverifikasi',html);self.assertNotIn('<form',html);self.assertNotIn('/laporan',html);self.assertNotIn('<script',html)
    def test_jakarta_date_boundary_and_naive_time_rejection(self):
        self.assertEqual(n.book_day(datetime(2026,12,31,16,59,tzinfo=timezone.utc)),date(2026,12,31));self.assertEqual(n.book_day(datetime(2026,12,31,17,0,tzinfo=timezone.utc)),date(2027,1,1))
        with self.assertRaises(ValueError):n.book_day(datetime(2026,1,1))
        with self.assertRaises(ValueError):n.Cutoff(datetime(2026,1,1))

class Guard(unittest.TestCase):
    def test_autocommit_or_idle_connection_rejected_without_any_query(self):
        from unittest.mock import Mock
        c=Mock();c.info.transaction_status=TransactionStatus.IDLE
        with self.assertRaises(PermissionError):n.read(c,n.Cutoff(date(2026,1,31)),expected_company=A)
        c.execute.assert_not_called()
    def test_rejects_unbound_wrong_tenant_non_snapshot_and_owner_before_ledger(self):
        good=('repeatable read','on',1,UUID(int=1),A,True,True)
        for changes in({0:'read committed'},{1:'off'},{2:0},{4:B},{5:False},{6:False}):
            ctx=list(good)
            for i,v in changes.items():ctx[i]=v
            class Connection:
                def __init__(self):self.calls=[];self.info=SimpleNamespace(transaction_status=TransactionStatus.INTRANS)
                def execute(self,query,*args):self.calls.append(query);return self
                def fetchone(self):return tuple(ctx)
            c=Connection()
            with self.assertRaises(PermissionError):n.read(c,n.Cutoff(date(2026,1,31)),expected_company=A)
            self.assertEqual(c.calls,[n.CONTEXT])

if __name__=='__main__':unittest.main()
