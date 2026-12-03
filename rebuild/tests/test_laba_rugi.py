"""Delta contract checks for the new canonical reader, not the old design validator."""
import json,sys,unittest
from collections import defaultdict
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
from fastapi import HTTPException
from fastapi.responses import HTMLResponse
from starlette.datastructures import QueryParams
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import laba_rugi as d,laba_rugi_web as ui,web
ORACLE=json.loads((Path(__file__).resolve().parents[1]/'qa/laba_rugi/oracle.json').read_text())

class Connection:
    def __init__(self,rows):self.rows=rows;self.calls=[]
    def execute(self,q,params=None):self.calls.append((q,params));return self
    def fetchall(self):return self.rows

def oracle_records(case):
    accounts=ORACLE['companies'][case['perusahaan']]['accounts'];values=defaultdict(lambda:[0,0,0])
    journals=ORACLE['canonical_journals']+ORACLE['scenario_extensions'].get(case['scenario'],[])
    for journal in journals:
        if journal['perusahaan']!=case['perusahaan'] or not case['awal']<=journal['tanggal']<=case['akhir']:continue
        for line in journal['baris']:
            code=line['akun'];account=accounts[code]
            if account['kategori'] not in ('pendapatan','beban'):continue
            row=values[code];row[0]+=line['debit'];row[1]+=line['kredit'];row[2]+=1
    return [(code,code,accounts[code]['kategori'],accounts[code]['aktif'],accounts[code]['induk'],Decimal(dr),Decimal(cr),n) for code,(dr,cr,n) in sorted(values.items())]

class Numbers(unittest.TestCase):
    def test_actual_reader_matches_all_existing_expected_scenarios(self):
        for case in ORACLE['expected']:
            with self.subTest(case=case['key']):
                c=Connection(oracle_records(case));p=d.Period(date.fromisoformat(case['awal']),date.fromisoformat(case['akhir']));report=d.read(c,p)
                self.assertEqual((report.income,report.expense,report.canonical_difference),(case['pendapatan'],case['beban'],case['laba']))
                self.assertIsNone(report.verified_profit);self.assertTrue(report.has_activity)
                self.assertEqual(c.calls[-1][1],dict(start=p.start,end=p.end))
                self.assertEqual(c.calls[:2],[("SET LOCAL statement_timeout = '3s'",None),("SET LOCAL lock_timeout = '500ms'",None)])

    def test_closing_zero_still_has_unverified_activity(self):
        case=next(x for x in ORACLE['expected'] if x['key']=='A_with_closing_apr');p=d.Period(date(2026,4,1),date(2026,4,30));report=d.read(Connection(oracle_records(case)),p)
        self.assertEqual((report.income,report.expense,report.canonical_difference),(0,0,0));self.assertTrue(report.has_activity);self.assertGreater(report.activity_lines,0);self.assertIsNone(report.verified_profit)
        html=ui.result(p,report);self.assertNotIn('Tidak ada mutasi pendapatan atau beban',html);self.assertIn('NET0',html)

    def test_inactive_and_zero_net_accounts_not_suppressed(self):
        case=next(x for x in ORACLE['expected'] if x['key']=='A_apr');report=d.read(Connection(oracle_records(case)),d.Period(date(2026,4,1),date(2026,4,30)))
        rows={r.code:r for r in report.rows};self.assertFalse(rows['OPER'].active);self.assertEqual(rows['NET0'].amount,0);self.assertEqual(rows['NET0'].activity_lines,2)
        self.assertEqual(rows['KP'].amount,-12000);self.assertEqual(rows['KB'].amount,-4000)

    def test_parent_direct_activity_is_added_once_and_large_numbers_exact(self):
        n=2**63+777;c=Connection([('P','Parent','pendapatan',True,None,0,n,1),('C','Child','pendapatan',True,'P',1,101,2),('E','Expense','beban',False,None,500,700,2)])
        report=d.read(c,d.Period(date(2026,1,1),date(2026,1,1)));self.assertEqual(report.income,n+100);self.assertEqual(report.expense,-200);self.assertEqual(report.canonical_difference,n+300)

    def test_empty_is_not_verified(self):
        report=d.read(Connection([]),d.Period(date(2026,1,1),date(2026,1,1)));self.assertEqual((report.income,report.expense,report.activity_lines),(0,0,0));self.assertFalse(report.has_activity);self.assertIsNone(report.verified_profit)

    def test_fractional_nonfinite_or_negative_corruption_fails_closed(self):
        valid=('R','Revenue','pendapatan',True,None,0,1,1)
        for index,value in [(5,-1),(6,Decimal('0.01')),(6,float(1)),(6,True),(6,Decimal('NaN')),(7,0),(2,'aset')]:
            row=list(valid);row[index]=value
            with self.subTest(index=index,value=value),self.assertRaises(ValueError):d.read(Connection([tuple(row)]),d.Period(date(2026,1,1),date(2026,1,1)))
        with self.assertRaises(ValueError):d.read(Connection([valid,valid]),d.Period(date(2026,1,1),date(2026,1,1)))

    def test_current_month_calendar_default_and_single_day(self):
        self.assertEqual(d.period({},date(2026,4,12)),d.Period(date(2026,4,1),date(2026,4,12)))
        self.assertEqual(d.period({'awal':'2026-02-28','akhir':'2026-02-28'},date(2026,4,1)),d.Period(date(2026,2,28),date(2026,2,28)))
        for value in ({'awal':'2026-02-29','akhir':'2026-03-01'},{'awal':'','akhir':'2026-01-01'},{'awal':'2026-2-01','akhir':'2026-02-28'},{'awal':'2026-02-28','akhir':'2026-02-01'}):
            with self.subTest(value=value),self.assertRaises(d.InvalidRange):d.period(value,date(2026,4,1))
        with self.assertRaises(ValueError):d.read(Connection([]),d.Period('2026-01-01','2026-01-31'))

class Rendering(unittest.TestCase):
    def test_skeleton_has_labels_without_false_zero_or_completed_totals(self):
        html=ui.result(d.Period(date(2026,4,1),date(2026,4,30)));self.assertIn('Pendapatan dari jurnal',html);self.assertNotIn('Rp0,00',html);self.assertNotIn('<tfoot>',html);self.assertIn('—',html)

    def test_report_escapes_signed_amount_inactive_and_long_name(self):
        report=d.Report((d.Row('<code>','<script>unsafe</script>','pendapatan',False,None,12001,0,1),),-12001,0,1)
        html=ui.result(d.Period(date(2026,4,1),date(2026,4,30)),report)
        self.assertNotIn('<script>',html);self.assertIn('&lt;script&gt;',html);self.assertIn('&lt;code&gt;',html);self.assertIn('−Rp120,01',html);self.assertIn('(nonaktif)',html);self.assertIn('01-04-2026',html)
        self.assertIn('tabindex="0"',html);self.assertIn('scope="row"',html)

    def test_empty_and_status_copy_are_honest(self):
        self.assertIn('Tidak ada mutasi pendapatan atau beban',ui.result(d.Period(date(2026,4,1),date(2026,4,30)),d.Report((),0,0,0)))
        self.assertIn('Belum diverifikasi terhadap penutupan',ui.status());self.assertIn('jurnal penutup',ui.status());self.assertNotIn('terverifikasi</strong>',ui.status())

class Entry(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.s=(uuid4(),uuid4(),'csrf');self.page=lambda title,body,session:HTMLResponse('<main>'+body+'</main>')
        self.req=lambda query='':SimpleNamespace(query_params=QueryParams(query),url=SimpleNamespace(path=ui.BASE,query=query),cookies={'lajur_session':'x'*43})

    async def test_shell_filter_status_and_scaffold_before_read(self):
        calls=[]
        @contextmanager
        def principal(*a,**kw):calls.append(kw);yield object()
        with patch.object(web,'_posting_enabled',return_value=True),patch.object(web,'_session',return_value=self.s),patch.object(web,'_page',side_effect=self.page),patch.object(web,'_principal',side_effect=principal),patch.object(d,'read',return_value=d.Report((),0,0,0)) as read:
            response=ui.profit_loss(self.req('awal=2026-04-01&akhir=2026-04-30'));first=await anext(response.body_iterator)
            self.assertIn('Filter Laba Rugi',first);self.assertIn('Belum diverifikasi',first);self.assertIn('Memuat data',first);self.assertNotIn('Rp0,00',first);read.assert_not_called()
            last=await anext(response.body_iterator);self.assertIn('Tidak ada mutasi',last);self.assertEqual(calls,[{'read_snapshot':True},{}]);read.assert_called_once()

    async def test_bad_filters_do_not_read_and_preserve_dates(self):
        for q in ['awal=2026-04-30&akhir=2026-04-01','awal=2026-04-01&akhir=2026-04-30&awal=2026-01-01','awal=2026-04-01&akhir=2026-04-30&tenant=other','awal=2026-04-01&akhir=2026-04-30&company='+str(uuid4())]:
            with self.subTest(q=q),patch.object(web,'_posting_enabled',return_value=True),patch.object(web,'_session',return_value=self.s),patch.object(web,'_page',side_effect=self.page),patch.object(d,'read') as read:
                response=ui.profit_loss(self.req(q));self.assertEqual(response.status_code,422);read.assert_not_called();self.assertIn(str(self.s[1]),response.body.decode())

    async def test_failed_query_keeps_retry_and_no_false_zero(self):
        with patch.object(web,'_posting_enabled',return_value=True),patch.object(web,'_session',return_value=self.s),patch.object(web,'_page',side_effect=self.page),patch.object(web,'_principal',side_effect=RuntimeError('secret db error')):
            response=ui.profit_loss(self.req('awal=2026-04-01&akhir=2026-04-30'));first=await anext(response.body_iterator);last=await anext(response.body_iterator)
            self.assertIn('Coba lagi',last);self.assertIn('awal=2026-04-01&amp;akhir=2026-04-30',last);self.assertNotIn('secret db error',last);self.assertNotIn('Rp0,00',first+last)

    async def test_default_retry_keeps_applied_month_after_clock_change(self):
        from datetime import datetime
        clock=SimpleNamespace(now=lambda tz:datetime(2026,4,30,23,59,tzinfo=tz))
        with patch.object(ui,'datetime',clock),patch.object(web,'_posting_enabled',return_value=True),patch.object(web,'_session',return_value=self.s),patch.object(web,'_page',side_effect=self.page),patch.object(web,'_principal',side_effect=RuntimeError('query failed')):
            response=ui.profit_loss(self.req());first=await anext(response.body_iterator)
            clock.now=lambda tz:datetime(2026,5,1,0,1,tzinfo=tz)
            last=await anext(response.body_iterator)
            self.assertIn('01-04-2026 s.d. 30-04-2026',first)
            self.assertIn('awal=2026-04-01&amp;akhir=2026-04-30',last)
            self.assertNotIn('sedang disiapkan',first+last)
            self.assertNotIn('awal=2026-05-01',last)

    async def test_company_change_and_role_revocation_discard_results(self):
        report=d.Report((d.Row('SECRET','Old company','pendapatan',True,None,0,777,1),),777,0,1)
        @contextmanager
        def principal(*a,**kw):yield object()
        other=(self.s[0],uuid4(),'new')
        for states in ([self.s,other],[self.s,self.s,other]):
            with self.subTest(states=len(states)),patch.object(web,'_posting_enabled',return_value=True),patch.object(web,'_session',side_effect=states),patch.object(web,'_page',side_effect=self.page),patch.object(web,'_principal',side_effect=principal),patch.object(d,'read',return_value=report):
                response=ui.profit_loss(self.req('awal=2026-04-01&akhir=2026-04-30'));await anext(response.body_iterator);last=await anext(response.body_iterator);self.assertNotIn('SECRET',last);self.assertNotIn('Old company',last);self.assertIn('Coba lagi',last)
        @contextmanager
        def revoked(*a,**kw):
            if not kw:raise HTTPException(403,'revoked')
            yield object()
        with patch.object(web,'_posting_enabled',return_value=True),patch.object(web,'_session',return_value=self.s),patch.object(web,'_page',side_effect=self.page),patch.object(web,'_principal',side_effect=revoked),patch.object(d,'read',return_value=report):
            response=ui.profit_loss(self.req('awal=2026-04-01&akhir=2026-04-30'));await anext(response.body_iterator);last=await anext(response.body_iterator);self.assertNotIn('SECRET',last);self.assertIn('Coba lagi',last)

    async def test_disabled_and_bad_cookie_before_database(self):
        with patch.object(web,'_posting_enabled',return_value=False),patch.object(web,'_session') as session:
            with self.assertRaises(HTTPException) as error:ui.profit_loss(self.req())
            self.assertEqual(error.exception.status_code,404);session.assert_not_called()
        request=self.req();request.cookies={}
        with patch.object(web,'_posting_enabled',return_value=True),patch.object(web.db,'identitas') as connection:
            with self.assertRaises(HTTPException) as error:ui.profit_loss(request)
            self.assertEqual(error.exception.status_code,401);connection.assert_not_called()

if __name__=='__main__':unittest.main()
