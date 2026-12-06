"""Strict browser/origin proof must not greedily pair early cancelled previews."""
from copy import deepcopy
from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from qa.penawaran.browser_pg import reconcile_requests
class Correlation(unittest.TestCase):
 def setUp(self):
  self.origin=dict(width=390,theme='light',method='POST',path='/penjualan/penawaran/simpan/1/pratinjau',url_sha256='same-preview',transport_id='origin-1',status=200)
  self.complete={**self.origin,'finished':True}
  self.cancel={k:v for k,v in self.origin.items()if k not in('status','transport_id')};self.cancel.update(finished=False,failure='net::ERR_ABORTED')
 def run_proof(self,browser,origin):
  report=dict(browser_requests=deepcopy(browser),http=deepcopy(origin));reconcile_requests(report);return report['request_reconciliation']
 def test_cancelled_before_http_does_not_steal_completed_same_url_response(self):
  result=self.run_proof([self.cancel,self.complete],[self.origin])
  self.assertEqual(result['completed_response_statuses_matched'],1);self.assertEqual(result['cancelled_previews_before_http'],1)
  self.assertEqual(result['unmatched_browser'],0);self.assertEqual(result['unmatched_business_http'],0)
 def test_cancelled_after_origin_still_consumes_one_distinct_extra_origin(self):
  result=self.run_proof([self.cancel,self.complete],[self.origin,{**self.origin,'transport_id':'origin-2'}])
  self.assertEqual(result['cancelled_previews_before_http'],0);self.assertEqual(result['unmatched_business_http'],0)
 def test_unknown_save_post_cannot_be_classified_as_cancelled_preview(self):
  event={**self.cancel,'path':'/penjualan/penawaran/simpan/1','url_sha256':'save'}
  for origins in([], [{**event,'status':200,'transport_id':'origin-save'}]):
   with self.subTest(origins=len(origins)),self.assertRaises(AssertionError):self.run_proof([event],origins)
 def test_missing_response_cannot_be_laundered_by_matching_origin(self):
  for change in(dict(failure=None),dict(finished=True)):
   with self.subTest(change=change),self.assertRaises(AssertionError):self.run_proof([{**self.cancel,**change}],[self.origin])
 def test_bad_response_status_or_transport_identity_remains_denied(self):
  for change in(dict(status=303),dict(transport_id='unknown'),dict(method='GET')):
   with self.subTest(change=change),self.assertRaises(AssertionError):self.run_proof([{**self.complete,**change}],[self.origin])
 def test_duplicate_origin_and_duplicate_completed_response_remain_denied(self):
  for browser,origin in(([self.complete],[self.origin,self.origin]),([self.complete,self.complete],[self.origin])):
   with self.subTest(browser=len(browser)),self.assertRaises(AssertionError):self.run_proof(browser,origin)
 def test_unmatched_business_origin_stays_denied(self):
  with self.assertRaises(AssertionError):self.run_proof([], [self.origin])
if __name__=='__main__':unittest.main()
