"""Explicit persistent READ-surface fixture installer after rollback proof.
No financial write. New SELECT is only on the tenant-filtered public view;
private helper/table privileges must stay owner-only, checked before commit.
"""
from pathlib import Path
import argparse,hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';p=argparse.ArgumentParser();p.add_argument('--commit',action='store_true');a=p.parse_args();m=json.loads((Q/'FIXTURE74-SOURCE73-asset1.json').read_text());assert m['status']=='ACTIVE_INACTIVE_ASSET74_EFFECT_SQL_QA_ONLY';d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
source=W/'backend/migrations/0074_purchase_return_asset_read_extensions.sql';proof=json.loads((Q/'ASSET74-READ-EXTENSION-ROLLBACK.json').read_text());assert proof['status']=='PASS_READ_EXTENSION_ROLLBACK'and proof['source_sha256']==hashlib.sha256(source.read_bytes()).hexdigest()
checks="""
GRANT SELECT ON lajur.retur_aset_efektif74 TO lajur_pilot_a,lajur_pilot_b;
DO $privacy_asset74$BEGIN
 IF EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))acl
  WHERE n.nspname='lajur'AND p.proname IN('_sumber_retur_aset74','_nilai_buku_retur_aset74','_valuasi_retur_aset74','_aset_diretur74','_request_retur_aset74','_stop_retur_aset74','_bukti_retur_aset74')AND acl.grantee<>p.proowner)
 OR EXISTS(SELECT FROM pg_class c CROSS JOIN LATERAL aclexplode(coalesce(c.relacl,acldefault('r',c.relowner)))acl WHERE c.oid='lajur.item_retur_aset74'::regclass AND acl.grantee<>c.relowner)
 OR EXISTS(SELECT FROM pg_class c CROSS JOIN LATERAL aclexplode(coalesce(c.relacl,acldefault('r',c.relowner)))acl WHERE c.oid='lajur.retur_aset_efektif74'::regclass AND acl.grantee<>c.relowner
  AND(acl.grantee NOT IN('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole)OR acl.privilege_type<>'SELECT'OR acl.is_grantable))
 OR NOT has_table_privilege('lajur_pilot_a','lajur.retur_aset_efektif74','SELECT')
 OR NOT has_table_privilege('lajur_pilot_b','lajur.retur_aset_efektif74','SELECT')THEN
 RAISE EXCEPTION 'Exact public READ projection ACL/private helper boundary required';END IF;
END $privacy_asset74$;
"""
raw='BEGIN;\n'+source.read_text()+'\n'+checks;sha=hashlib.sha256(raw.encode()).hexdigest();o=Q/('ASSET74-READ-SURFACE-COMMIT.json'if a.commit else'ASSET74-READ-SURFACE-ROLLBACK.json');assert not o.exists(),'Reconcile before repeat'
if a.commit:
 prior=json.loads((Q/'ASSET74-READ-SURFACE-ROLLBACK.json').read_text());assert prior['status']=='PASS_READ_SURFACE_ROLLBACK'and prior['source_sha256']==sha
snapshot="SELECT jsonb_build_object('journal',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'functions',(SELECT md5(jsonb_agg(jsonb_build_array(p.oid::regprocedure::text,to_jsonb(p))ORDER BY p.oid::regprocedure::text)::text)FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'),'acl',(SELECT relacl::text FROM pg_class WHERE oid='lajur.retur_aset_efektif74'::regclass));"
def run(s):return subprocess.run(d+['exec','-i','-u','postgres',m['container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=s,text=True,capture_output=True,timeout=45)
x=run('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert x.returncode==0;r=dict(status='INTENT_COMMIT_FIXTURE_READ_SURFACE'if a.commit else'INTENT_ROLLBACK_READ_SURFACE',before=json.loads(x.stdout),source_sha256=sha,full_ci=False,beta_touched=False,financial_write=False,commit=a.commit);o.write_text(json.dumps(r,indent=2)+'\n');x=run(raw+('COMMIT;'if a.commit else'ROLLBACK;'));o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr);v=run('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert v.returncode==0;r.update(exit=x.returncode,after=json.loads(v.stdout));r['journal_unchanged']=r['before']['journal']==r['after']['journal'];r['unchanged']=r['before']==r['after'];r['status']=('PASS_COMMITTED_FIXTURE_READ_SURFACE'if a.commit else'PASS_READ_SURFACE_ROLLBACK')if x.returncode==0 else'FAIL_STOP_RECONCILE_READ_SURFACE';o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));assert r['journal_unchanged'];assert a.commit or r['unchanged'];assert x.returncode==0,x.stderr[:1800]
