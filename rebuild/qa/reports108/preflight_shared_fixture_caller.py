"""Offline callback/receipt preflight only. Never a native ledger assertion.

Usage: python this_file.py --receipt /path/to/integrator-receipt.json
No socket, seed, connection factory or producer is invoked.
"""
import argparse,ast,copy,importlib.util,json,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('shared_fixture_caller',HERE/'shared_fixture_caller.py')
callback=importlib.util.module_from_spec(spec);spec.loader.exec_module(callback)
RECEIPT=None

class OfflineContract(unittest.TestCase):
    def setUp(self):self.r=copy.deepcopy(RECEIPT)
    def header(self):return callback._header(self.r)
    def phase(self,key):
        company,_,start,end,_=self.header()
        # Only stage identity validation: no fake baseline/fingerprint/adaptation.
        rows=tuple(SimpleNamespace(journal=UUID(i['journal_id']))for p in self.r[key]for i in p['items'])
        return callback._phase(self.r,SimpleNamespace(rows=rows),company,start,end)
    def test_header_historical_period_and_scale(self):
        a,b,start,end,scale=self.header()
        self.assertNotEqual(a,b);self.assertEqual((str(start),str(end),scale),('2025-12-01','2025-12-31',100000))
    def test_normal_receipt_stage_only(self):self.assertEqual((self.phase('source_pages')[0],self.phase('source_pages')[2]),('normal',dict(opening=1000,closing=910,operating=-120,unmapped=30)))
    def test_reversal_receipt_stage_only(self):self.assertEqual((self.phase('reversal_pages')[0],self.phase('reversal_pages')[2]),('reversal',dict(opening=1000,closing=1030,operating=0,unmapped=30)))
    def test_full_oracle_status_rejected(self):
        self.r['status']='COMPLETE'
        with self.assertRaises(AssertionError):self.header()
    def test_full_oracle_amount_rejected(self):
        self.r['observed']['closing']=1080
        with self.assertRaises(AssertionError):self.phase('source_pages')
    def test_different_year_rejected(self):
        self.r['book_period']='2026-12'
        with self.assertRaises(AssertionError):self.header()
    def test_boolean_scale_rejected(self):
        self.r['minor_per_oracle_unit']=True
        with self.assertRaises(AssertionError):self.header()
    def test_same_tenant_rejected(self):
        self.r['other_company_id']=self.r['company_id']
        with self.assertRaises(AssertionError):self.header()
    def test_foreign_page_rejected(self):
        self.r['source_pages'][0]['company_id']=self.r['other_company_id']
        with self.assertRaises(AssertionError):self.phase('source_pages')
    def test_duplicate_source_journal_rejected(self):
        self.r['source_pages'][0]['items'].append(self.r['source_pages'][0]['items'][0])
        with self.assertRaises(AssertionError):self.phase('source_pages')
    def test_missing_stage_ids_rejected(self):
        a,_,start,end,_=self.header()
        with self.assertRaises(AssertionError):callback._phase(self.r,SimpleNamespace(rows=()),a,start,end)
    def test_both_callbacks_reject_outside_official_runner_before_factory(self):
        calls=[]
        def forbidden_factory(role):calls.append(role);raise AssertionError('factory must not be called')
        with patch.dict(callback.os.environ,{},clear=True):
            for fn in(callback.verify_schema75_readonly,callback.verify_projection_component):
                with self.assertRaisesRegex(AssertionError,'official owned native runner'):fn(forbidden_factory,self.r)
        self.assertEqual(calls,[])
    def test_summary_always_partial_draft(self):
        result=callback._summary({},'OFFLINE_RETURN_SHAPE_ONLY',['shape'])
        self.assertEqual((result['status'],result['coverage'],result['release_ready'],result['combined_successor_http_ready']),('DRAFT','PARTIAL',False,False))
    def test_exact_reversal_allocation_relationship_in_published_receipt(self):
        items=[i for p in self.r['reversal_pages']for i in p['items']if i['state']=='evidence']
        original=next(i for i in items if i['leg_kind']=='post');reverse=next(i for i in items if i['leg_kind']=='reverse')
        self.assertEqual(reverse['origin'],{k:original[k]for k in reverse['origin']})
        self.assertEqual(reverse['original_leg_id'],original['cash_leg_id'])
        self.assertEqual(reverse['allocations'][0]['origin_allocation_id'],original['allocations'][0]['allocation_id'])
        self.assertEqual(reverse['owner_event_id'],self.r['reversal_ack']['event_id'])
    def test_unknown_is_still_explicit_unavailable_in_both_receipt_stages(self):
        for key in('source_pages','reversal_pages'):
            unknown=[i for p in self.r[key]for i in p['items']if i['journal_id']==self.r['unattributed_journal_id']]
            self.assertEqual(len(unknown),1);self.assertEqual((unknown[0]['state'],unknown[0]['reason']),('unavailable','not_supported'))
    def test_callback_has_no_connection_seed_or_write_transport(self):
        tree=ast.parse((HERE/'shared_fixture_caller.py').read_text())
        constants=[n.value for n in ast.walk(tree)if isinstance(n,ast.Constant)and isinstance(n.value,str)]
        sql=[s for s in constants if s.lstrip().upper().startswith(('SELECT ','BEGIN ','COMMIT','ROLLBACK','INSERT ','UPDATE ','DELETE ','CREATE ','ALTER ','GRANT '))]
        self.assertEqual(sql,[callback.ROLE_QUERY])
        imported={n.module for n in ast.walk(tree)if isinstance(n,ast.ImportFrom)}
        self.assertFalse({'socket','subprocess','urllib.request'}&imported)
        fn_names={n.name for n in tree.body if isinstance(n,ast.FunctionDef)}
        self.assertTrue({'verify_schema75_readonly','verify_projection_component'}<=fn_names)
        for n in ast.walk(tree):
            if isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute):self.assertNotIn(n.func.attr,('connect','commit','rollback','close'))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--receipt',type=Path,required=True);args=parser.parse_args()
    RECEIPT=json.loads(args.receipt.read_text())
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(OfflineContract)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    print(json.dumps(dict(verification='OFFLINE_PREFLIGHT_ONLY',tests=result.testsRun,passed=result.wasSuccessful(),native_callbacks_executed=False,model51_rerun=False,fixture_created=False,release_ready=False)))
    raise SystemExit(0 if result.wasSuccessful()else 1)
