"""Offline verification of diagnostic wrappers; no database connections."""
import importlib.util
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('route_worker_test',Path(__file__).with_name('route_pg_worker.py'))
worker=importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)

class CheckpointTests(unittest.TestCase):
    def test_return_and_failure_are_unmodified(self):
        value=object()
        self.assertIs(worker.observe('membership',lambda: value)(),value)
        self.assertEqual(worker.CHECKPOINT,'membership_passed')
        error=ValueError('private')
        def fail(): raise error
        with self.assertRaises(ValueError) as result:
            worker.observe('identity',fail)()
        self.assertIs(result.exception,error)
        self.assertEqual(worker.CHECKPOINT,'identity_entered')
        self.assertNotIn('private',worker.CHECKPOINT)
    def test_access_refusal_is_unmodified(self):
        result=worker.observe('access',lambda: (True,False))()
        self.assertEqual(result,(True,False))
        self.assertEqual(worker.CHECKPOINT,'access_denied')
        self.assertEqual(worker.observe('access',lambda: (True,True))(),(True,True))
        self.assertEqual(worker.CHECKPOINT,'access_passed')

if __name__=='__main__': unittest.main()
