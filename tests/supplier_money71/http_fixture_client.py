"""Genuine-principal client for the isolated functional fixture only."""
import json,subprocess
from native_client import Client as NativeClient,ROOT,DOCKER
class Client(NativeClient):
 def __init__(self):
  current=json.loads((ROOT/'docs/qa/paket-pemasok-lot71/HTTP-FIXTURE-CURRENT.json').read_text());assert current['status']=='PASS_FUNCTIONAL_FIXTURE_SCHEMA_EXACT'
  assert current['container']=='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'and current['database'].startswith('lajur_supplier71_http_')
  self.manifest=dict(database=current['database'],container=current['container'],module=current['module'])
  assert subprocess.check_output(DOCKER+['inspect','--format','{{.HostConfig.NetworkMode}}',current['container']]).strip()==b'none'
  secret=subprocess.check_output(DOCKER+['exec',current['container'],'cat','/tmp/lajur-native68/runtime71/auth.private.json']);self._auth=json.loads(secret);secret=None
  self.identity=self.sql("SELECT jsonb_build_object('database',current_database(),'session',session_user,'effective',current_user,'company',k.perusahaan_id,'actor',k.pengguna_id,'module',lajur.registri_uang_pemasok71(),'tls',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()),'today',(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date)FROM lajur.konteks()k;")
  i=self.identity;assert i['database']==current['database']and i['session']==i['effective']=='lajur_pilot_a'and i['module']==current['module'][1]and i['tls']is True
