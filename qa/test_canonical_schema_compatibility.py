"""Block treating the skeletal report fixture as a 0.27 migration."""
from pathlib import Path
import re
import sys
import unittest
import sqlglot
from sqlglot import exp
ROOT=Path(__file__).resolve().parent.parent
RUNTIME=(ROOT/'runtime') if (ROOT/'runtime').is_dir() else ROOT
sys.path.insert(0,str(RUNTIME))
from lajur.postgres_store import schema_snapshot

class CanonicalCompatibility(unittest.TestCase):
    def test_report_fixture_omits_required_canonical_columns(self):
        specs,_,_=schema_snapshot()
        fixture=(ROOT/'qa/fixture_report_ledger.sql').read_text()
        expected_missing={
            'journal_entries':{'document_id','description','reversal_of','created_at'},
            'journal_lines':{'description'},
        }
        for table,expected in expected_missing.items():
            statement=re.search(r'CREATE TABLE ledger\.'+table+r'\s*\(.*?\);',fixture)
            self.assertIsNotNone(statement)
            parsed=sqlglot.parse_one(statement.group(),read='postgres')
            present={node.this.name for node in parsed.find_all(exp.ColumnDef)}
            canonical={column['name'] for column in specs[table].columns}
            self.assertEqual(canonical-present,expected)
    def test_nonposting_draft_insert_targets_identity_table(self):
        import ast
        code=ast.parse((ROOT/'hosted_profile/draft_store.py').read_text())
        create=next(node for node in code.body if isinstance(node,ast.FunctionDef) and node.name=='create')
        commands=[]
        for call in (node for node in ast.walk(create) if isinstance(node,ast.Call)):
            if isinstance(call.func,ast.Attribute) and call.func.attr=='execute' and call.args and isinstance(call.args[0],ast.Constant) and isinstance(call.args[0].value,str):
                commands.append(' '.join(call.args[0].value.split()))
        self.assertEqual(len(commands),1)
        self.assertTrue(commands[0].startswith('INSERT INTO lajur_identity.django_runtime_manualjournaldraft '))
        self.assertNotIn('journal_entries',commands[0])
        self.assertNotIn('journal_lines',commands[0])

    def test_canonical_company_context_does_not_supply_reader_actor(self):
        source=(RUNTIME/'lajur/postgres_store.py').read_text()
        reader=(ROOT/'hosted_profile/trial_balance_reader.py').read_text()
        statement=re.search(r'CREATE TABLE IF NOT EXISTS lajur_private\.connection_contexts\s*\(.*?\)',source,re.S)
        self.assertIsNotNone(statement)
        sql=sqlglot.parse_one(statement.group(),read='postgres')
        fields={column.this.name for column in sql.find_all(exp.ColumnDef)}
        self.assertEqual(fields,{'backend_pid','backend_start','company_id'})
        self.assertNotIn('lajur_private.current_actor()',source)
        self.assertIn('lajur_private.current_actor()',reader)
        self.assertIn('lajur_private.current_company()',reader)

if __name__=='__main__':unittest.main()
