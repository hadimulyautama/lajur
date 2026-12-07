"""Targeted report contract tests; no hosted connection or writer."""
import sys
import unittest
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi.responses import HTMLResponse
from starlette.datastructures import QueryParams

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import neraca_saldo as domain, neraca_saldo_web as ui, web


class Contract(unittest.TestCase):
    def test_default_and_inclusive_single_day(self):
        self.assertEqual(domain.period({},date(2026,2,28)),domain.Period(date(2026,1,1),date(2026,2,28)))
        self.assertEqual(domain.period({'awal':'2026-02-28','akhir':'2026-02-28','nol':'1'},date(2026,3,1)),domain.Period(date(2026,2,28),date(2026,2,28),True))

    def test_calendar_validation_and_required_dates(self):
        for values in ({'awal':'','akhir':'2026-02-28'},{'awal':'2026-02-29','akhir':'2026-03-01'},{'awal':'2026-2-01','akhir':'2026-03-01'},{'awal':'2026-03-01','akhir':'2026-02-28'},{'awal':'2026-01-01','akhir':'2026-02-28','nol':'yes'}):
            with self.subTest(values=values),self.assertRaises(domain.InvalidRange):
                domain.period(values,date(2026,3,1))

    def test_dmy_reuses_shared_calendar_parser_without_locale_guess(self):
        self.assertEqual(domain.period({'awal':'03-04-2026','akhir':'30-04-2026','nol':'1'},date(2026,5,1)),domain.Period(date(2026,4,3),date(2026,4,30),True))
        for value in ['31-04-2026','29-02-2026','3-4-2026','03/04/2026']:
            with self.subTest(value=value),self.assertRaises(domain.InvalidRange):domain.period({'awal':value,'akhir':'30-04-2026'},date(2026,5,1))

    def test_pending_and_result_ids_are_distinct(self):
        from html.parser import HTMLParser
        class IDs(HTMLParser):
            def __init__(self):super().__init__();self.values=[]
            def handle_starttag(self,tag,attrs):
                for key,value in attrs:
                    if key=='id':self.values.append(value)
        period=domain.Period(date(2026,4,1),date(2026,4,30));pending=ui.table(period);actual=ui.table(period,domain.Report((),(0,0,0,0,0,0)))
        parser=IDs();parser.feed(pending+actual);self.assertEqual(len(parser.values),len(set(parser.values)));self.assertIn('aria-labelledby="ns-pending-heading"',pending);self.assertIn('aria-labelledby="ns-heading"',actual)

    def test_minor_has_no_float_or_fractional_truncation(self):
        self.assertEqual(domain.minor(Decimal('9999999999999999999999')),9999999999999999999999)
        for value in (True,1.5,Decimal('1.01'),Decimal('NaN'),Decimal('Infinity')):
            with self.subTest(value=value),self.assertRaises(ValueError):domain.minor(value)

    def test_credit_normal_and_negative_balances_use_actual_side(self):
        row=domain.Row('contra','Contra',True,None,-2000,500,0,-1500)
        self.assertEqual(row.columns,(0,2000,500,0,0,1500))

    def test_transaction_local_timeout_and_balanced_totals(self):
        calls=[]
        class C:
            def execute(self,q,params=None):calls.append((q,params));return self
            def fetchall(self):return [('C','Cash',True,None,Decimal(100),Decimal(1),Decimal(0),Decimal(101)),('E','Equity',False,None,Decimal(-100),Decimal(0),Decimal(1),Decimal(-101))]
        p=domain.Period(date(2026,2,1),date(2026,2,28))
        r=domain.read(C(),p)
        self.assertEqual(r.totals,(100,100,1,1,101,101))
        self.assertEqual(calls[:2],[("SET LOCAL statement_timeout = '3s'",None),("SET LOCAL lock_timeout = '500ms'",None)])
        self.assertEqual(calls[-1][1],dict(start=p.start,end=p.end,zero=False))

    def test_unbalanced_or_inconsistent_data_fails_closed(self):
        class C:
            def execute(self,*args):return self
            def fetchall(self):return self.rows
        for rows in ([('C','Cash',True,None,0,1,0,1)],[('C','Cash',True,None,0,1,0,2)]):
            c=C();c.rows=rows
            with self.assertRaises(ValueError):domain.read(c,domain.Period(date(2026,1,1),date(2026,1,2)))

    def test_empty_result_has_explicit_zero_totals(self):
        class C:
            def execute(self,*args):return self
            def fetchall(self):return []
        r=domain.read(C(),domain.Period(date(2026,1,1),date(2026,1,2)))
        self.assertEqual(r.totals,(0,0,0,0,0,0));self.assertEqual(r.rows,())

    def test_render_preserves_large_amounts_escapes_accounts(self):
        selected=domain.Period(date(2026,1,1),date(2026,1,31))
        n=9999999999999999999999
        report=domain.Report((domain.Row('<code>','<script>unsafe</script>',False,None,n,0,0,n),),(n,n,0,0,n,n))
        html=ui.table(selected,report)
        self.assertNotIn('<script>',html);self.assertIn('&lt;script&gt;',html)
        self.assertIn('(nonaktif)',html);self.assertIn('01-01-2026',html)
        self.assertIn('Rp99.999.999.999.999.999.999,99',html)
        self.assertIn('scope="colgroup"',html);self.assertIn('Total seluruh akun',html)

    def test_skeleton_does_not_claim_zero_or_success(self):
        html=ui.table(domain.Period(date(2026,1,1),date(2026,1,2)))
        self.assertNotIn('Rp0,00',html);self.assertNotIn('<tfoot>',html)
        self.assertIn('<tbody></tbody>',html)


class Route(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session=(uuid4(),uuid4(),'csrf')
        self.request=lambda query='':SimpleNamespace(query_params=QueryParams(query),url=SimpleNamespace(path=ui.BASE,query=query),cookies={'lajur_session':'x'*43})
        self.page=lambda title,content,session,**kwargs:HTMLResponse('<main>'+content+'</main>')
    async def test_filters_and_skeleton_precede_database_and_snapshot_is_read_only(self):
        calls=[]
        @contextmanager
        def principal(session,**kw):
            calls.append(kw);yield object()
        with patch.object(web,'_posting_enabled',return_value=True),patch.object(web,'_session',return_value=self.session),patch.object(web,'_page',side_effect=self.page),patch.object(web,'_principal',side_effect=principal),patch.object(domain,'read_page',return_value=domain.Report((),(0,0,0,0,0,0))) as read:
            response=ui.trial_balance(self.request('awal=2026-01-01&akhir=2026-01-31'))
            first=await anext(response.body_iterator)
            self.assertIn('Filter Neraca Saldo',first);self.assertIn('Memuat data',first)
            self.assertIn('Tanggal awal',first);self.assertNotIn('Total seluruh akun',first);read.assert_not_called()
            final=await anext(response.body_iterator)
            self.assertIn('Tidak ada saldo awal atau mutasi',final)
            self.assertEqual(calls,[{'read_snapshot':True},{}]);read.assert_called_once()

    async def test_failed_read_keeps_filters_retry_and_no_false_zero(self):
        with patch.object(web,'_posting_enabled',return_value=True),patch.object(web,'_session',return_value=self.session),patch.object(web,'_page',side_effect=self.page),patch.object(web,'_principal',side_effect=RuntimeError('db down')):
            response=ui.trial_balance(self.request('awal=2026-01-01&akhir=2026-01-31'))
            first=await anext(response.body_iterator);final=await anext(response.body_iterator)
            self.assertIn('Tanggal awal',first);self.assertIn('Coba lagi',final)
            self.assertIn('awal=2026-01-01&amp;akhir=2026-01-31',final)
            self.assertNotIn('Rp0,00',first+final);self.assertNotIn('db down',final)

    async def test_retry_keeps_effective_period_zero_and_company(self):
        with patch.object(web,'_posting_enabled',return_value=True),patch.object(web,'_session',return_value=self.session),patch.object(web,'_page',side_effect=self.page),patch.object(web,'_principal',side_effect=RuntimeError('controlled failure')):
            response=ui.trial_balance(self.request('awal=03-04-2026&akhir=30-04-2026&nol=1'));first=await anext(response.body_iterator);last=await anext(response.body_iterator)
            self.assertIn('value="03-04-2026"',first);self.assertIn('checked',first);self.assertIn('awal=2026-04-03&amp;akhir=2026-04-30',last);self.assertIn('company='+str(self.session[1])+'&amp;nol=1',last)

    async def test_default_retry_does_not_move_at_new_day_or_year(self):
        from datetime import datetime
        clock=SimpleNamespace(now=lambda tz:datetime(2026,12,31,23,59,tzinfo=tz))
        with patch.object(ui,'datetime',clock),patch.object(web,'_posting_enabled',return_value=True),patch.object(web,'_session',return_value=self.session),patch.object(web,'_page',side_effect=self.page),patch.object(web,'_principal',side_effect=RuntimeError('controlled failure')):
            response=ui.trial_balance(self.request());first=await anext(response.body_iterator);clock.now=lambda tz:datetime(2027,1,1,0,1,tzinfo=tz);last=await anext(response.body_iterator)
            self.assertIn('Rentang awal: 1 Januari',first);self.assertIn('awal=2026-01-01&amp;akhir=2026-12-31',last);self.assertNotIn('awal=2027-01-01',last)

    async def test_company_change_discards_report(self):
        other=(self.session[0],uuid4(),'new')
        @contextmanager
        def principal(*args,**kw):yield object()
        report=domain.Report((domain.Row('SECRET','Old tenant',True,None,100,0,0,100),),(100,100,0,0,100,100))
        with patch.object(web,'_posting_enabled',return_value=True),patch.object(web,'_session',side_effect=[self.session,self.session,other]),patch.object(web,'_page',side_effect=self.page),patch.object(web,'_principal',side_effect=principal),patch.object(domain,'read_page',return_value=report):
            response=ui.trial_balance(self.request('awal=2026-01-01&akhir=2026-01-31'))
            await anext(response.body_iterator);final=await anext(response.body_iterator)
            self.assertIn('Coba lagi',final);self.assertNotIn('SECRET',final);self.assertNotIn('Old tenant',final)

    async def test_invalid_duplicate_unknown_or_foreign_company_never_queries(self):
        for query in ('awal=2026-03-01&akhir=2026-02-28&nol=1','awal=2026-01-01&awal=2026-02-01&akhir=2026-02-28','awal=2026-01-01&akhir=2026-02-28&tenant=other','awal=2026-01-01&akhir=2026-02-28&company='+str(uuid4())):
            with self.subTest(query=query),patch.object(web,'_posting_enabled',return_value=True),patch.object(web,'_session',return_value=self.session),patch.object(web,'_page',side_effect=self.page),patch.object(domain,'read_page') as read:
                r=ui.trial_balance(self.request(query))
                self.assertEqual(r.status_code,422);read.assert_not_called()
                self.assertIn('Tampilkan',r.body.decode())

    async def test_flag_off_blocks_before_auth(self):
        with patch.object(web,'_posting_enabled',return_value=False),patch.object(web,'_session') as session:
            with self.assertRaises(Exception) as caught:ui.trial_balance(self.request())
            self.assertEqual(caught.exception.status_code,404);session.assert_not_called()


if __name__=='__main__':unittest.main()
