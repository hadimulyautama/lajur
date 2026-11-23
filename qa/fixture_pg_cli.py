"""Fixed PostgreSQL 18.7 fixture CLI adapter. Empty pins deny execution."""
import hashlib
import os
from pathlib import Path
import re
import selectors
import stat
import subprocess
import time

BIN=Path('/usr/lib/postgresql/18/bin')
CLI_PINS=None  # Release/test owner must provide verified executable hashes.
ENV={'PATH':'/usr/bin:/bin','HOME':'/tmp','LANG':'C'}


class FixtureCLI:
    def __init__(self):
        names=('psql','pg_dump','pg_restore')
        if type(CLI_PINS) is not dict or set(CLI_PINS)!=set(names):raise ValueError('fixture binary pins unavailable')
        for name in names:
            p=BIN/name
            if p.is_symlink() or not p.is_file() or p.resolve()!=p or hashlib.sha256(p.read_bytes()).hexdigest()!=CLI_PINS[name]:
                raise ValueError('fixture binary unavailable')
            meta=p.stat()
            if meta.st_uid!=0 or stat.S_IMODE(meta.st_mode)&0o022 or not stat.S_IMODE(meta.st_mode)&0o111:
                raise ValueError('fixture binary unavailable')
            r=subprocess.run([str(p),'--version'],env=ENV,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL,timeout=5,check=True)
            if re.search(rb'(?:^|\s)18\.7(?:\s|$)',r.stdout) is None or len(r.stdout)>256:raise ValueError('fixture version unavailable')

    @staticmethod
    def _args(cluster,database):
        if database not in ('postgres','template1'):raise ValueError('fixture database unavailable')
        return ['-w','-h',str(cluster/'socket'),'-p','55431','-U','postgres','-d',database]

    def read_sql(self,cluster,database,sql):
        r=subprocess.run([str(BIN/'psql'),'-X','-qAt','-v','ON_ERROR_STOP=1',*self._args(cluster,database),'-f','-'],
            input=sql,env=ENV,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=10,check=True)
        if len(r.stdout)>128 or not r.stdout.endswith(b'\n') or r.stdout.count(b'\n')!=1:
            raise ValueError('fixture SQL output unavailable')
        return r.stdout[:-1].decode('ascii')

    def server_identity(self,cluster):
        sql=b"BEGIN READ ONLY; SELECT current_database(),session_user,inet_server_addr() IS NULL,current_setting('listen_addresses'),current_setting('server_version_num'),current_setting('data_directory'); ROLLBACK;"
        row=self.read_sql(cluster,'postgres',sql).split('|')
        if len(row)!=6 or row[2]!='t':raise ValueError('fixture identity unavailable')
        return (row[0],row[1],True,row[3],row[4],row[5])

    def dump_schema(self,cluster,database,maximum):
        args=[str(BIN/'pg_dump'),*self._args(cluster,database),'--format=custom','--schema-only',
              '--no-owner','--no-acl','--no-comments','--exclude-schema=public']
        proc=subprocess.Popen(args,env=ENV,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        selector=selectors.DefaultSelector();selector.register(proc.stdout,selectors.EVENT_READ)
        result=bytearray();deadline=time.monotonic()+20
        try:
            while True:
                remaining=deadline-time.monotonic()
                if remaining<=0:raise ValueError('fixture dump timeout')
                if not selector.select(remaining):raise ValueError('fixture dump timeout')
                chunk=os.read(proc.stdout.fileno(),65536)
                if not chunk:break
                result.extend(chunk)
                if len(result)>maximum:raise ValueError('fixture dump too large')
            if proc.wait(timeout=max(0.1,deadline-time.monotonic()))!=0:raise ValueError('fixture dump failed')
            return bytes(result)
        finally:
            selector.close();proc.stdout.close()
            if proc.poll() is None:proc.kill();proc.wait()

    def restore_schema(self,cluster,database,archive):
        subprocess.run([str(BIN/'pg_restore'),*self._args(cluster,database),'--exit-on-error','--no-owner','--no-acl'],
            input=archive,env=ENV,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20,check=True)
