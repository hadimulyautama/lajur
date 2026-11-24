"""Stub processes only: never start PostgreSQL or access a target volume."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class BetaBootstrapTests(unittest.TestCase):
    def run_stub(self,allow):
        candidate=Path('/usr/local/bin/lajur-socket-bootstrap')
        if not candidate.is_file():candidate=Path(__file__).resolve().parent.parent/'db-bootstrap.sh'
        source=candidate.read_text()
        with tempfile.TemporaryDirectory(prefix='beta-bootstrap-stub-') as directory:
            root=Path(directory)
            def stub(name,body):
                p=root/name;p.write_text('#!/bin/sh\n'+body+'\n');p.chmod(0o700);return str(p)
            stub('id','printf 0')
            guard=stub('guard','exit '+('0' if allow else '1'))
            entry=stub('entry','printf "ENTRYPOINT %s\\n" "$*"')
            source=source.replace('PATH=/usr/lib/postgresql/18/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin','PATH='+str(root)+':/usr/bin:/bin')
            source=source.replace('/usr/local/bin/python3',guard).replace('/usr/local/bin/docker-entrypoint.sh',entry)
            return subprocess.run(['/bin/bash','-c',source],env={'PATH':'/usr/bin:/bin'},
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=5)

    def test_guard_denial_never_starts_postgres(self):
        result=self.run_stub(False)
        self.assertNotEqual(result.returncode,0)
        self.assertNotIn('ENTRYPOINT',result.stdout)

    def test_allowed_stub_executes_official_socket_only_arguments(self):
        result=self.run_stub(True)
        self.assertEqual(result.returncode,0)
        self.assertEqual(result.stdout,'ENTRYPOINT postgres -c listen_addresses= -c unix_socket_permissions=0770\n')


if __name__=='__main__':unittest.main()
