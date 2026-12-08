"""Health metadata reuse must preserve fresh request and exact-query boundaries."""
import sys,unittest
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.health_catalogue import HealthCatalogue

class HealthCatalogueBoundary(unittest.TestCase):
 def test_exact_query_parameters_reused_once_and_cursor_is_fresh(self):
  raw=Mock();raw.execute.return_value.fetchone.return_value=('pin',)
  c=HealthCatalogue(raw,[('SELECT catalogue(%s)',(['a'],),'pin')])
  first=c.execute('SELECT catalogue(%s)',(['a'],));self.assertEqual(first.fetchone(),('pin',));self.assertIsNone(first.fetchone())
  self.assertEqual(c.execute('SELECT catalogue(%s)',(['a'],)).fetchone(),('pin',));raw.execute.assert_called_once()
 def test_other_queries_parameters_and_options_are_never_reused(self):
  for query,params,kw in [('SELECT private',None,{}),('SELECT catalogue(%s)',(['b'],),{}),('SELECT catalogue(%s)',(['a'],),{'binary':True})]:
   with self.subTest(query=query,params=params,kwargs=kw):
    raw=Mock();c=HealthCatalogue(raw,[('SELECT catalogue(%s)',(['a'],),'pin')])
    c.execute(query,params,**kw);c.execute(query,params,**kw);self.assertEqual(raw.execute.call_count,2)
 def test_no_result_is_not_cached(self):
  raw=Mock();raw.execute.return_value.fetchone.side_effect=[None,('pin',)]
  c=HealthCatalogue(raw,[('SELECT catalogue',None,'pin')])
  self.assertIsNone(c.execute('SELECT catalogue').fetchone());self.assertEqual(c.execute('SELECT catalogue').fetchone(),('pin',));self.assertEqual(raw.execute.call_count,2)
 def test_error_propagates_and_is_not_cached(self):
  raw=Mock();raw.execute.side_effect=[RuntimeError('failed'),Mock(fetchone=Mock(return_value=('pin',)))]
  c=HealthCatalogue(raw,[('SELECT catalogue',None,'pin')])
  with self.assertRaises(RuntimeError):c.execute('SELECT catalogue')
  self.assertEqual(c.execute('SELECT catalogue').fetchone(),('pin',));self.assertEqual(raw.execute.call_count,2)
 def test_new_request_reads_again_even_for_same_connection(self):
  raw=Mock();raw.execute.return_value.fetchone.side_effect=[('good',),('drift',)]
  checks=[('SELECT catalogue',None,'good')]
  self.assertEqual(HealthCatalogue(raw,checks).execute('SELECT catalogue').fetchone(),('good',))
  self.assertEqual(HealthCatalogue(raw,checks).execute('SELECT catalogue').fetchone(),('drift',));self.assertEqual(raw.execute.call_count,2)
 def test_unserializable_params_passthrough(self):
  raw=Mock();c=HealthCatalogue(raw,[('SELECT catalogue',None,'pin')]);value=object()
  c.execute('SELECT catalogue',value);c.execute('SELECT catalogue',value);self.assertEqual(raw.execute.call_count,2)
 def test_health_opens_repeatable_read_readonly_before_any_gate(self):
  import ast
  source=(Path(__file__).resolve().parents[1]/'app/main.py').read_text();tree=ast.parse(source)
  health=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='health')
  withnode=next(n for n in next(n for n in health.body if isinstance(n,ast.Try)).body if isinstance(n,ast.With))
  statements=[ast.unparse(n)for n in withnode.body]
  setup=next(i for i,s in enumerate(statements)if 'SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY'in s)
  wrapper=next(i for i,s in enumerate(statements)if s.startswith('connection = HealthCatalogue'))
  first_gate=next(i for i,s in enumerate(statements)if 'numbering.configured()'in s)
  self.assertLess(setup,wrapper);self.assertLess(wrapper,first_gate)
if __name__=='__main__':unittest.main()
