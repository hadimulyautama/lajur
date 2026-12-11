"""Compile/proof-hook rollback before any fixture installation of asset writes.
All fragments are candidate-only; this never renders a hosted installer.
"""
from pathlib import Path
import argparse,hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';p=argparse.ArgumentParser();p.add_argument('--attempt',type=int,required=True);p.add_argument('--install',action='store_true');a=p.parse_args();assert 1<=a.attempt<=99
mfile=Q/'FIXTURE74-SOURCE73-asset1.json';m=json.loads(mfile.read_text());assert m['status']=='ACTIVE_INACTIVE_ASSET74_PREVIEW_WRITER_HELD';d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
paths=[W/'backend/migrations'/n for n in ['0074_purchase_return_asset_effect.sql','0074_purchase_return_asset_apply.sql','0074_purchase_return_asset_guards.sql','0074_purchase_return_asset_read_model.sql']];raw='BEGIN;\n'+''.join(p.read_text()+'\n'for p in paths)
checks="""SET LOCAL ROLE postgres;
SELECT jsonb_build_object('private_helpers',NOT EXISTS(
 SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
 CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))acl
 WHERE n.nspname='lajur'AND p.proname IN('_aset_diretur74','_request_retur_aset74','_stop_retur_aset74','_bukti_retur_aset74')AND acl.grantee<>p.proowner),
 'projection_expected_acl',NOT EXISTS(
 SELECT FROM pg_class c CROSS JOIN LATERAL aclexplode(coalesce(c.relacl,acldefault('r',c.relowner)))acl
 WHERE c.oid='lajur.retur_aset_efektif74'::regclass AND acl.grantee<>c.relowner
 AND(acl.grantee NOT IN('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole)OR acl.privilege_type<>'SELECT'OR acl.is_grantable)),
 'posting_tested',false);
"""
# SQL privacy checks also run BEFORE COMMIT; Python receipts are never the
# authority for a transaction that has already committed.
value_query=checks.split('SET LOCAL ROLE postgres;\n',1)[1].strip()
assert value_query.endswith(';')
checks="SET LOCAL ROLE postgres;\nDO $privacy74$DECLARE proof jsonb;BEGIN "+value_query[:-1]+" INTO proof; IF proof->'private_helpers'IS DISTINCT FROM 'true'::jsonb OR proof->'projection_expected_acl'IS DISTINCT FROM 'true'::jsonb THEN RAISE EXCEPTION 'Asset privacy boundary failed before commit';END IF;END $privacy74$;\n"+value_query+'\n'
snapshot="SELECT jsonb_build_object('functions',(SELECT md5(jsonb_agg(jsonb_build_array(p.oid::regprocedure::text,p.prosrc,to_jsonb(p)-'prosrc')ORDER BY p.oid::regprocedure::text)::text)FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'),'views',(SELECT jsonb_object_agg(c.relname,pg_get_viewdef(c.oid,true))FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname IN('dokumen_fisik_stok','peristiwa_stok')),'journal',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'markers',(SELECT count(*)FROM lajur.migrasi_modul));"
def run(s):return subprocess.run(d+['exec','-i','-u','postgres',m['container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=s,text=True,capture_output=True,timeout=60)
def observe():
 x=run('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert x.returncode==0,x.stderr;return json.loads(x.stdout)
o=Q/f'ASSET74-APPLY-{"INSTALL"if a.install else"REHEARSAL"}-v{a.attempt}.json';assert not o.exists();sha=hashlib.sha256(raw.encode()).hexdigest()
if a.install:
 previous=json.loads((Q/f'ASSET74-APPLY-REHEARSAL-v{a.attempt}.json').read_text());assert previous['status']=='PASS_ASSET_EFFECT_COMPILE_ROLLBACK'and previous['source_sha256']==sha
r=dict(status='INTENT_OWNED_ASSET_EFFECT_INSTALL'if a.install else'INTENT_ROLLBACK_ASSET_EFFECT_COMPILE',source_sha256=sha,before=observe(),pins={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in paths},full_ci=False,beta_touched=False,release_approved=False)
def save():o.write_text(json.dumps(r,indent=2)+'\n')
save()
try:
 x=run(raw+checks+('COMMIT;'if a.install else'ROLLBACK;'))
 o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
 r.update(exit=x.returncode,after=observe())
 r['journal_unchanged']=r['before']['journal']==r['after']['journal']
 r['rollback_unchanged']=r['before']==r['after']
 r['result']=json.loads(x.stdout)if x.returncode==0 else None
 assert x.returncode==0,x.stderr[:2400]
 assert r['journal_unchanged']
 if not a.install:assert r['rollback_unchanged']
 assert r['result']['private_helpers']is True and r['result']['projection_expected_acl']is True,'Privacy assertions are gates, not informational output'
except Exception as exc:
 r.update(status='FAIL_STOP_RECONCILE_ASSET_EFFECT',error=str(exc));save();raise
r['status']='PASS_INACTIVE_ASSET_EFFECT_INSTALLED'if a.install else'PASS_ASSET_EFFECT_COMPILE_ROLLBACK'
save();print(json.dumps({k:v for k,v in r.items()if k not in['before','after']}))
if a.install:
 m['status']='ACTIVE_INACTIVE_ASSET74_EFFECT_SQL_QA_ONLY';m['effect_install_receipt']=str(o);mfile.write_text(json.dumps(m,indent=2)+'\n')
