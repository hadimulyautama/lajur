"""Rollback-only compile/FK/private proof for the inactive asset source fragment."""
from pathlib import Path
import json,hashlib,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-asset1.json').read_text());assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74';o=Q/'ASSET74-SOURCE-SCHEMA.json';assert not o.exists()
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
paths=[W/'backend/migrations'/n for n in ['0074_tax_components.sql','0074_purchase_return_sources.sql','0074_purchase_return_assets.sql']]
snapshot="SELECT jsonb_build_object('tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'markers',(SELECT count(*)FROM lajur.migrasi_modul),'journal',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'asset_table_absent',to_regclass('lajur.item_retur_aset74')IS NULL);"
def run(sql):return subprocess.run(d+['exec','-i','-u','postgres',m['container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=sql,text=True,capture_output=True,timeout=30)
b=run('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert b.returncode==0,b.stderr;r=dict(status='INTENT_INACTIVE_ASSET_SCHEMA_ROLLBACK',pins={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in paths},before=json.loads(b.stdout),full_ci=False,beta_touched=False);o.write_text(json.dumps(r,indent=2)+'\n')
tests="""
SET LOCAL ROLE postgres;
DO $tests$
BEGIN
 IF lajur._bukti_jurnal_aset74(NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL)IS DISTINCT FROM false THEN RAISE EXCEPTION 'Malformed proof did not fail closed';END IF;
 BEGIN PERFORM lajur._sumber_retur_aset74(gen_random_uuid(),'{}'::jsonb);RAISE EXCEPTION 'Malformed source accepted';EXCEPTION WHEN SQLSTATE '22023'THEN NULL;END;
END $tests$;
SELECT jsonb_build_object('status','PASS_INACTIVE_ASSET_SOURCE_COMPILE_ONLY','foreign_keys',(SELECT count(*)FROM pg_constraint WHERE conrelid='lajur.item_retur_aset74'::regclass AND contype='f'),
 'rls',(SELECT relrowsecurity AND relforcerowsecurity FROM pg_class WHERE oid='lajur.item_retur_aset74'::regclass),
 'private',NOT EXISTS(SELECT FROM pg_roles r WHERE r.rolcanlogin AND NOT r.rolsuper AND(has_table_privilege(r.oid,'lajur.item_retur_aset74','SELECT,INSERT,UPDATE,DELETE,TRUNCATE')OR has_function_privilege(r.oid,'lajur._sumber_retur_aset74(uuid,jsonb)','EXECUTE'))),
 'posting_tested',false,'positive_asset_source_tested',false);
"""
p=run('BEGIN;\n'+''.join(x.read_text()+'\n'for x in paths)+tests+'ROLLBACK;');(Q/'ASSET74-SOURCE-SCHEMA.stdout.log').write_text(p.stdout);(Q/'ASSET74-SOURCE-SCHEMA.stderr.log').write_text(p.stderr);r.update(exit=p.returncode);o.write_text(json.dumps(r,indent=2)+'\n');a=run('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert a.returncode==0,a.stderr;r['after']=json.loads(a.stdout);r['rollback_unchanged']=r['before']==r['after'];assert r['rollback_unchanged']
if p.returncode:r['status']='FAIL_ASSET_SCHEMA_ROLLED_BACK';o.write_text(json.dumps(r,indent=2)+'\n');print(p.stderr[:2400]);raise SystemExit(p.returncode)
r.update(status='PASS_INACTIVE_ASSET_SCHEMA_COMPILE_AND_ROLLBACK',result=json.loads(p.stdout));o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['before','after']}))
