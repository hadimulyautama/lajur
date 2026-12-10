"""Seal the stopped functional fixture only after every pinned schema check.
No financial row, permission, old backup receipt or hosted service is changed.
"""
import json,subprocess
from native_client import ROOT,DOCKER,literal
from biaya69_bundle import bind
from app import supplier_money_startup71 as spec
F=ROOT/'docs/qa/paket-pemasok-lot71';out=F/'HTTP-FIXTURE-WIB-SEAL.json';assert not out.exists()
h=json.loads((F/'HTTP-FIXTURE-CURRENT.json').read_text());h['target_container']=h['container'];d=json.loads((F/'ASSET-DP-WIB-NATIVE-DELTA.json').read_text());assert d['status']=='PASS_REVIEWED_SYNTHETIC_SOURCE_DELTA'and spec.pinned()
assert json.loads((F/('FINANCIAL-SCHEMA-SEAL-'+spec.MIGRATION_SHA[:12]+'.json')).read_text())['status']=='PASS_FRESH_SOURCE_EQUALS_KNOWN_DELTA_FIXTURE'
assert json.loads((F/'HTTP-RUNTIME-STOP-WIB.json').read_text())['status']=='PASS_OWNED_FIXTURE_STOPPED'
checks=[dict(query='SELECT to_jsonb(('+bind(q,p).strip().removesuffix(';')+'))',expected=e)for q,p,e in spec.catalogue_checks()]
update="UPDATE lajur.migrasi_modul SET sha256="+literal(spec.MIGRATION_SHA)+" WHERE versi="+literal(spec.VERSION)+" AND sha256="+literal(d['base_module'])+";"
verify="DO $verify$DECLARE v jsonb;observed jsonb;n integer;BEGIN "+update+"GET DIAGNOSTICS n=ROW_COUNT;IF n<>1 THEN RAISE EXCEPTION 'Unexpected fixture marker';END IF;FOR v IN SELECT value FROM jsonb_array_elements("+literal(json.dumps(checks))+"::jsonb)LOOP EXECUTE v->>'query'INTO observed;IF observed IS DISTINCT FROM v->'expected'THEN RAISE EXCEPTION 'Unreviewed functional fixture schema';END IF;END LOOP;END $verify$;"
def call(q):
 r=subprocess.run(DOCKER+['exec','-i','-u','postgres',h['target_container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',h['database']],input=q,text=True,capture_output=True,timeout=45)
 if r.returncode:raise RuntimeError(r.stderr[-2000:])
 return r.stdout
probe="SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'lines',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x));"
before=json.loads(call(probe));assert before['journals']==92
s=dict(status='INTENT_STOPPED_SYNTHETIC_METADATA_SEAL',container=h['target_container'],database=h['database'],module=[spec.VERSION,spec.MIGRATION_SHA],before=before,financial_writes=False,beta_changes=False)
def save():out.write_text(json.dumps(s,indent=2)+'\n')
save();call('BEGIN;'+verify+'ROLLBACK;');s['dry_run']='PASS_ROLLED_BACK';save();call('BEGIN;'+verify+'COMMIT;');s['seal']='COMMIT_OBSERVED';save();after=json.loads(call(probe));assert before==after;s.update(status='PASS_FUNCTIONAL_FIXTURE_SCHEMA_EXACT',checks=len(checks),after=after);save();current=F/'HTTP-FIXTURE-CURRENT.json';old=current.read_bytes();import hashlib;archive=F/('HTTP-FIXTURE-CURRENT-HISTORY-'+hashlib.sha256(old).hexdigest()[:16]+'.json');assert not archive.exists();archive.write_bytes(old);current.write_text(json.dumps(s,indent=2)+'\n');print(json.dumps({k:v for k,v in s.items()if k not in['before','after']}))
