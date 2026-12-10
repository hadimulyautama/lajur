"""Only the root-approved, separate source coverage DB; never default lot72."""
import json, subprocess
from native_client import Client as NativeClient, ROOT, DOCKER

DB = 'lajur_lot72_sources_6c41cdbdb4f3'
CID = '541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
MODULE = '6c41cdbdb4f33681a77713bc8cce4cb865c609a2fed5b1146c0ec9461d403698'
MANIFEST = ROOT / 'docs/qa/paket-pemasok-lot71/LOT72-SOURCES-SETUP-6c41cdbdb4f3.json'

class Client(NativeClient):
    def __init__(self):
        m = json.loads(MANIFEST.read_text())
        assert m['database'] == DB and m['container'] == CID
        assert m['status'] in ('RESTORED_PRE72_READY', 'PASS_SEPARATE_SOURCE_FIXTURE')
        assert subprocess.check_output(DOCKER + ['inspect', '--format', '{{.HostConfig.NetworkMode}}', CID]).strip() == b'none'
        self.manifest = m
        raw = subprocess.check_output(DOCKER + ['exec', CID, 'cat', '/tmp/lajur-native68/runtime71/auth.private.json'])
        self._auth = json.loads(raw)
        raw = None
        self.identity = self.sql("SELECT jsonb_build_object('database',current_database(),'session',session_user,'effective',current_user,'company',k.perusahaan_id,'actor',k.pengguna_id,'tls',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()),'today',(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date)FROM lajur.konteks()k;")
        assert self.identity['database'] == DB and self.identity['session'] == self.identity['effective'] == 'lajur_pilot_a'
        assert self.identity['tls'] is True
