"""Command contracts only; no PostgreSQL program is launched."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import fixture_pg_cli as cli


class CommandTests(unittest.TestCase):
    def test_empty_cli_pins_reject(self):
        with self.assertRaises(ValueError):cli.FixtureCLI()

    def test_restore_uses_exact_stdin_and_exit_on_error(self):
        adapter=object.__new__(cli.FixtureCLI)
        with patch.object(cli.subprocess,'run',return_value=SimpleNamespace(returncode=0)) as run:
            adapter.restore_schema(Path('/tmp/fixture/two'),'postgres',b'synthetic-archive')
        args=run.call_args.args[0];kwargs=run.call_args.kwargs
        self.assertEqual(args[0],'/usr/lib/postgresql/18/bin/pg_restore')
        self.assertIn('--exit-on-error',args)
        self.assertEqual(kwargs['input'],b'synthetic-archive')
        self.assertEqual(kwargs['timeout'],20)
        self.assertNotIn('shell',kwargs)

    def test_psql_requires_single_exact_line(self):
        adapter=object.__new__(cli.FixtureCLI)
        with patch.object(cli.subprocess,'run',return_value=SimpleNamespace(stdout=b'1\n')) as run:
            self.assertEqual(adapter.read_sql(Path('/tmp/fixture/one'),'postgres',b'SELECT 1;'),'1')
        self.assertEqual(run.call_args.args[0][0],'/usr/lib/postgresql/18/bin/psql')
        self.assertIn('-X',run.call_args.args[0])
        with patch.object(cli.subprocess,'run',return_value=SimpleNamespace(stdout=b'1\nextra\n')),self.assertRaises(ValueError):
            adapter.read_sql(Path('/tmp/fixture/one'),'postgres',b'SELECT 1;')


if __name__=='__main__':unittest.main()
