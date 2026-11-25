"""Fresh final SQL18 twice from archived17; immutable data and metadata read fence."""
import hashlib,json,os,pathlib,runpy,subprocess,sys
from unittest.mock import patch
from fastapi.testclient import TestClient
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real,origin
from koreksi_dokumen_pg import all_rows
from app import dokumen_biaya_hapus_gate as gate,dokumen_biaya_parsial_gate as partial,main


def checks():
 assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15442'
 pointer=pathlib.Path('/private/tmp/lajur-hapus-0018-fresh-current.json');state=json.loads(pointer.read_text());cid=state['target_id'];folder=pathlib.Path(state['base'])
 assert cid=='38e088a8ec742322a3ab6a545e9b5e2dd8668a5438b8b69364ffedc706bc86d2' and state['stage']=='0017-restored-synthetic'
 root=pathlib.Path(__file__).resolve().parents[1]
 rendered=subprocess.check_output([sys.executable,'-B',str(root/'tools/migrasi_hapus_biaya.py'),'--sql'])
 def seq(c):return {n:c.execute('SELECT last_value,is_called FROM lajur.'+n).fetchone() for n, in c.execute("SELECT sequencename FROM pg_sequences WHERE schemaname='lajur'")}
 with settings(),patch.dict(os.environ,{'LAJUR_HAPUS_BIAYA_ENABLED':'0'}),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
  assert not gate.installed(a) and partial.ready(a)
  assert TestClient(main.app,base_url=origin).get('/health').status_code==200
  before=all_rows(admin);sequences=seq(admin)
  for turn in (1,2):
   r=subprocess.run(['docker','exec','-i',cid,'psql','-X','-qAtw','-v','ON_ERROR_STOP=1','-U','postgres','-d','postgres'],input=rendered,capture_output=True)
   (folder/f'fresh-apply18-{turn}.log').write_bytes(r.stdout+r.stderr)
   assert r.returncode==0 and b'LAJUR_MIGRATION_0018_HAPUS_BIAYA_OK' in r.stdout,(r.stdout+r.stderr).decode()
   assert gate.ready(a) and gate.ready(b) and partial.ready(a)
  after=all_rows(admin);assert all(after[k]==v for k,v in before.items() if k!='migrasi_modul') and seq(admin)==sequences
  old=runpy.run_path('/private/tmp/lajur-direct0017-independent-qa-tg3nvufh/source/rebuild/app/dokumen_biaya_parsial_gate.py')
  assert old['ready'](a) is False
  assert TestClient(main.app,base_url=origin).get('/health').status_code==200
  state.update(stage='0018-installed-synthetic',payload_sha256=hashlib.sha256((root/'migrations/0018_hapus_biaya.sql').read_bytes()).hexdigest(),renderer_sha256=hashlib.sha256(rendered).hexdigest(),fresh_apply_twice=True,old_data_tables=len(before),sequence_state_unchanged=True,reader17_gate=False,reader18_health=True)
  pointer.write_text(json.dumps(state,indent=2));(folder/'fresh-migration-proof.json').write_text(json.dumps(state,indent=2))
 print('PASS final18 fresh-apply twice from17 without repair; all old data except marker and sequence last_value/is_called unchanged; A/B readiness, reader18 health before/after and old17 metadata fence',flush=True)

if __name__=='__main__':checks()
