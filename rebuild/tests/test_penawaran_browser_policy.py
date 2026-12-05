"""Pure transport-policy regression: no browser, database or network is run."""
import copy
import hashlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from qa.penawaran.browser_pg import BLOCKED_BROWSER_ENDPOINTS,classify_blocked_browser_attempts


def blocked(method,authority,path,phase='application-context'):
 return dict(layer='proxy',method=method,authority=authority,path_without_query=path,
  phase=phase,disposition='BLOCKED_403_NO_DNS_OR_FORWARD',userinfo_present=False,
  fragment_present=False,absolute_http_target=method!='CONNECT',query_present=method=='GET',
  target_sha256=hashlib.sha256(authority.encode()).hexdigest())


class QuoteBrowserNetworkPolicy(unittest.TestCase):
 def classify(self,event):
  original=copy.deepcopy(event);result=classify_blocked_browser_attempts([event])
  self.assertEqual(event,original,'Classification must preserve the blocked evidence')
  return result

 def test_exact_eight_denied_endpoints_classified_without_forwarding(self):
  self.assertEqual(len(BLOCKED_BROWSER_ENDPOINTS),8)
  events=[blocked(*signature)for signature in sorted(BLOCKED_BROWSER_ENDPOINTS)]
  before=copy.deepcopy(events);result=classify_blocked_browser_attempts(events)
  self.assertEqual(events,before);self.assertEqual(result['known_blocked_attempts'],8)
  self.assertEqual(result['unknown_or_application_event_indices'],[])
  self.assertTrue(result['all_events_retained'])
  self.assertIn('403',result['network_policy'])

 def test_phase_claims_distinguish_precontext_from_later_observation(self):
  event=blocked('CONNECT','accounts.google.com:443','','bootstrap-no-context')
  self.assertEqual(self.classify(event)['known_observations'][0]['observation'],'before-any-application-context')
  event['phase']='application-context'
  self.assertEqual(self.classify(event)['known_observations'][0]['observation'],'after-context-start-outside-observed-application-context')

 def test_unknown_endpoint_method_port_and_path_fail_closed(self):
  examples=[('CONNECT','www.google.com.evil.invalid:443',''),
   ('CONNECT','www.google.com:444',''),('POST','clients2.google.com','/time/1/current'),
   ('GET','clients2.google.com','/time/1/current/extra'),
   ('CONNECT','content-autofill.googleapis.com:443','/other')]
  for signature in examples:
   with self.subTest(signature=signature):
    result=self.classify(blocked(*signature));self.assertEqual(result['known_blocked_attempts'],0)
    self.assertEqual(result['unknown_or_application_event_indices'],[0])

 def test_any_application_context_attempt_fails_even_known_endpoint(self):
  for layer in('browser','inner-http'):
   event=blocked('CONNECT','www.google.com:443','');event['layer']=layer
   with self.subTest(layer=layer):self.assertEqual(self.classify(event)['unknown_or_application_event_indices'],[0])

 def test_denial_and_raw_target_proof_cannot_be_missing_or_forged(self):
  changes=(('disposition','FORWARDED'),('disposition',None),('phase','before-browser'),
   ('target_sha256',hashlib.sha256(b'user@www.google.com:443').hexdigest()),
   ('userinfo_present',True),('fragment_present',True),('userinfo_present',None))
  for key,value in changes:
   event=blocked('CONNECT','www.google.com:443','');event[key]=value
   with self.subTest(key=key,value=value):self.assertEqual(self.classify(event)['unknown_or_application_event_indices'],[0])

 def test_network_time_requires_absolute_http_target_and_no_userinfo(self):
  for key,value in(('absolute_http_target',False),('absolute_http_target',None),('userinfo_present',True),('fragment_present',True)):
   event=blocked('GET','clients2.google.com','/time/1/current');event[key]=value
   with self.subTest(key=key,value=value):self.assertEqual(self.classify(event)['unknown_or_application_event_indices'],[0])

 def test_mixed_evidence_retains_unknown_indices_not_just_known_count(self):
  known=blocked('CONNECT','www.google.com:443','')
  unknown=blocked('CONNECT','unexpected.invalid:443','')
  result=classify_blocked_browser_attempts([known,unknown,known])
  self.assertEqual(result['known_blocked_attempts'],2)
  self.assertEqual(result['unknown_or_application_event_indices'],[1])
  self.assertEqual([row['event_index']for row in result['known_observations']],[0,2])


if __name__=='__main__':unittest.main()
