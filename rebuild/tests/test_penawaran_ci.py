"""User CI restriction stays enforced on the quote integration workflow."""
from pathlib import Path
import re,unittest,yaml
ROOT=Path(__file__).resolve().parents[2]
class QuoteCIPolicy(unittest.TestCase):
 def test_quote_job_never_dispatches_full_ci_or_deploys(self):
  raw=(ROOT/'.github/workflows/lajur-penawaran.yml').read_text();d=yaml.load(raw,Loader=yaml.BaseLoader)
  self.assertEqual(set(d['on']),{'pull_request'});self.assertEqual(d['permissions'],{'contents':'read'})
  self.assertEqual(set(d['jobs']),{'quote-core'});job=d['jobs']['quote-core'];self.assertEqual(job['timeout-minutes'],'8')
  self.assertEqual(job['services']['postgres']['ports'],['127.0.0.1:5432:5432'])
  self.assertIn('@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86',job['services']['postgres']['image'])
  self.assertEqual(job['steps'][0]['with']['ref'],'${{ github.event.pull_request.head.sha }}')
  self.assertEqual(job['steps'][0]['with']['persist-credentials'],'false')
  commands='\n'.join(step.get('run','')for step in job['steps'])
  for forbidden in('unittest discover','lajur-full','workflow_dispatch','gh workflow','secrets.'):
   self.assertNotIn(forbidden,raw)
  self.assertNotRegex(commands,r'\brailway\s+(?:up|deploy|redeploy|ssh)\b')
  self.assertIn('rebuild/qa/penawaran/core_pg.py',commands)
  for step in job['steps']:self.assertNotIn('continue-on-error',step)
  artifact=job['steps'][-1]['with'];self.assertEqual(artifact['retention-days'],'3');self.assertNotIn('dump',artifact['path'])
if __name__=='__main__':unittest.main()
