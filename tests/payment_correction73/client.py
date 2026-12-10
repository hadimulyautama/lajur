"""Genuine application-principal client, disposable correction73 clone only."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OLD=ROOT.parent/'lajur-pemasok-lot-des9'
sys.path.insert(0,str(OLD/'tests/supplier_money71'))
from lot72_client import Client as Base
from native_client import DOCKER,literal
class Client(Base):
 def __init__(self):
  super().__init__()
  directory=ROOT/'docs/qa/payment_correction73';path=directory/'FIXTURE-CURRENT.json';m=json.loads((path if path.exists()else directory/'FIXTURE.json').read_text())
  assert m['status']=='PASS_DISPOSABLE_CLONE_EXACT72'and m['database'].startswith('uji_lajur_payment73_')and m['network']=='none'
  assert m['container']==self.manifest['container']
  self.manifest=dict(self.manifest,database=m['database'])
  self.identity=self.sql("SELECT jsonb_build_object('database',current_database(),'session',session_user,'effective',current_user,'company',k.perusahaan_id,'actor',k.pengguna_id,'today',(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date,'tls',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()))FROM lajur.konteks()k;")
  assert self.identity['database']==m['database']and self.identity['session']==self.identity['effective']=='lajur_pilot_a'and self.identity['tls']is True
 def correction(self,operation,body,who='a'):
  names=dict(preview='pratinjau_uang_pemasok71',apply='simpan_uang_pemasok71',cancel='batalkan_permintaan_uang_pemasok71')
  return self.sql('SELECT lajur.'+names[operation]+'('+literal(json.dumps(body))+'::jsonb);',who)
 def image(self):return self.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'payments',(SELECT count(*)FROM lajur.pembayaran_pembelian),'lines',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x));")
