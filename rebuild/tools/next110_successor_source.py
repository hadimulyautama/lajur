"""Private deterministic successor composition; no connection/apply on import.
Uses only independently compiled/reapplied source references. Retains existing
public registry OIDs/ACL, SQL75 semantics, one registry and all historical facts.
Number76 is a candidate reservation, not a release activation or startup pin.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib,json,re
import next108_asset_catalogue as asset,period_control_source
import pajak_pasangan75_bundle as prior_bundle
ROOT=Path(__file__).resolve().parents[2]
MODULE='0076_laporan_periode_aset'
REF_SHA='52639dc0d9ff55370e222742ad8ad60b4b744393ab661ab8c905e021299f138c'
CONVENTION='closed-source-descriptor-sha256-v1'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def literal(s):return "'"+s.replace("'","''")+"'"
def once(s,a,b):
 if s.count(a)!=1:raise ValueError('Ambiguous predecessor source')
 return s.replace(a,b,1)
def reference():
 path=ROOT/'rebuild/contracts/next110_source_reference.json';raw=path.read_bytes()
 if sha(raw)!=REF_SHA:raise ValueError('Independent reference changed')
 ref=json.loads(raw)
 if ref['base']!=asset.BASE or ref['component_source_key']!=asset.source_key():raise ValueError('Stale source reference')
 for p,h in ref['source_inputs'].items():
  if sha((ROOT/p).read_bytes())!=h:raise ValueError('Closed input changed: '+p)
 if sha((ROOT/ref['guard_path']).read_bytes())!=ref['guard_sha256']:raise ValueError('Checking guard changed')
 if sha(json.dumps(ref['source_inputs'],sort_keys=True,separators=(',',':')).encode())!=ref['source_key']:raise ValueError('Input set changed')
 from app import pajak_pasangan_startup as old
 checks=list(old.catalogue_checks())
 if len(checks)!=len(ref['old75_query_expectations']):raise ValueError('Static metadata check set changed')
 for (q,p,e),x in zip(checks,ref['old75_query_expectations']):
  if sha(q.encode())!=x['query_sha256'] or json.loads(json.dumps(p))!=x['params'] or e!=x['baseline_expected']:raise ValueError('Static predecessor query changed')
 return ref
@dataclass(frozen=True)
class Plan:
 module:str
 registry_sha256:str
 source_sql:str
 rendered_sha256:str
 descriptor:dict
 bridge_sql:str
 registry75_body_md5:str
 promotable:bool=False
 native_verified:bool=False
def compose():
 ref=reference();prior=prior_bundle.plan()
 rows=[list(x)for x in prior.predecessor_map]+[['0075_ppn_pasangan',prior.contract_sha256]]
 if rows!=ref['source_registry_rows'] or len(rows)!=72:raise ValueError('Exact source75 required')
 values=','.join('('+literal(v)+','+literal(h)+')'for v,h in rows)
 # Return the same75 token. Only the exact additional76 row is admitted.
 # No new function, EXECUTE grant, roles, data clone or raw registry access.
 registry_template="""
CREATE OR REPLACE FUNCTION lajur.registri_ppn_pasangan75()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $next110_registry$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0075_ppn_pasangan'
 AND(SELECT count(*)FROM lajur.migrasi_modul)=73
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES """+values+""","""+"("+literal(MODULE)+",'@NEXT110_DESCRIPTOR@')"+"""),
 observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul)
 SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL(TABLE observed EXCEPT TABLE expected))x)
$next110_registry$;
"""
 bridge=prior.rendered_sql.split('CREATE OR REPLACE FUNCTION lajur.registri_inti_keuangan74()',1)
 if len(bridge)!=2:raise ValueError('Missing reviewed public74 bridge')
 old_bridge='CREATE OR REPLACE FUNCTION lajur.registri_inti_keuangan74()'+bridge[1]
 # Contract hashes the source descriptor; final rendered SQL gets its own hash.
 # This avoids a self-referential hash embedded in registry75's own definition.
 descriptor=dict(convention=CONVENTION,module=MODULE,base=ref['base'],source_inputs=ref['source_inputs'],reference_sha256=REF_SHA,
  guard_sha256=ref['guard_sha256'],source_registry_rows=rows,registry75_template_sha256=sha(registry_template.encode()),
  original_bridge_sha256=sha(old_bridge.encode()),builder_sha256=sha(Path(__file__).read_bytes()))
 contract=sha(json.dumps(descriptor,sort_keys=True,separators=(',',':')).encode())
 registry=once(registry_template,'@NEXT110_DESCRIPTOR@',contract)
 body=registry.split('$next110_registry$',2)[1];body_md5=hashlib.md5(body.encode()).hexdigest()
 bridge=once(old_bridge,"md5(p.prosrc)='"+prior.registry_body_md5+"'","md5(p.prosrc)='"+body_md5+"'")
 # Preserve the independent112-object component reference and its checking body.
 # Adding a read-only cash adapter never changes that input set or journal writer.
 pin=json.loads((ROOT/'rebuild/qa/next108/ASSET-SOURCE-PIN.json').read_text())
 payload='\n'.join((ROOT/p).read_text()for p in sorted(pin['pins']))
 payload+='\n'+period_control_source.assembled()
 payload+='\n'+'\n'.join((ROOT/'backend/migrations'/n).read_text()for n in asset.FRAGMENTS)
 payload+='\n'+(ROOT/ref['guard_path']).read_text()
 payload+='\n'+(ROOT/'backend/migrations/pending_cash_projection.sql').read_text()
 output=payload+'\n'+registry+'\n'+bridge+'\nINSERT INTO lajur.migrasi_modul VALUES('+literal(MODULE)+','+literal(contract)+');\n'
 return Plan(MODULE,contract,output,sha(output.encode()),descriptor,registry+'\n'+bridge,body_md5)
def verify(plan):
 if plan!=compose()or plan.promotable or plan.native_verified:raise ValueError('Unreviewed source/activation claim')
 return True
