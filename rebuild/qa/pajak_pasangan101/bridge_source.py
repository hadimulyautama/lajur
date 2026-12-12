"""Uninstalled compatibility bridge prototype; no runtime enable/install path.

New private convention: sha256 of a template with exactly one typed self-seal
slot. Record the rendered SQL digest separately. Existing74 raw-source hashes
and payload bytes are immutable. This convention requires integrator review.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib,re,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import source_builder as base
sys.path.insert(0,str(base.ROOT/'rebuild'))
from app import pajak_pasangan_startup as extension
TOKEN='@PPN_BRIDGE_SOURCE_SHA@'
CONVENTION='private-template-sha256-v1'
SIGNATURE='lajur.registri_ppn_penerus_kandidat()'

@dataclass(frozen=True)
class BridgePlan:
    version:str
    template:str
    rendered_sql:str
    contract_sha256:str
    rendered_sha256:str
    registry_body_md5:str
    predecessor_map:tuple
    convention:str=CONVENTION
    bridge_complete:bool=True # source exists; does not mean PG/runtime proof
    native_verified:bool=False
    promotable:bool=False


def compose_bridge(version,before):
    core=base.compose(version,before)
    # Read the exact SQL registry body already assembled by the unchanged core.
    match=re.search(r'CREATE FUNCTION lajur\.registri_ppn_penerus_kandidat\(\)RETURNS text\s+LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS \$\$(.*?)\$\$;',core.source,re.S)
    if match is None:raise ValueError('Exact standalone registry source required')
    body_md5=hashlib.md5(match.group(1).encode()).hexdigest()
    literal=lambda x:"'"+x.replace("'","''")+"'"
    values=','.join('('+literal(v)+','+literal(h)+')'for v,h in core.predecessor_map)
    # Query definitions are fixed source. Never use observed hashes as expected.
    if extension.SCHEMA_SHA!=base.PAYLOAD or not extension.pinned():
        raise ValueError('Exact reviewed metadata source required')
    catalogue=extension.CATALOG
    if '$ppn_catalog$'in catalogue or TOKEN in core.source+catalogue:
        raise ValueError('Ambiguous source delimiter')
    bridge="""
-- PRIVATE bridge, no live install/feature activation is authorized by this file.
-- CREATE OR REPLACE keeps the old function signature, owner and existing ACL.
CREATE OR REPLACE FUNCTION lajur.registri_inti_keuangan74()RETURNS text
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $bridge$
DECLARE has_successor boolean; observed text; catalogue text;
BEGIN
 SELECT to_regclass('lajur.pajak_pasangan')IS NOT NULL
 OR to_regclass('lajur.versi_pajak_pasangan')IS NOT NULL
 OR to_regprocedure('"""+SIGNATURE+"""')IS NOT NULL
 OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi="""+literal(version)+""" )
 INTO has_successor;
 IF NOT has_successor THEN
  IF(SELECT count(*)FROM lajur.migrasi_modul)<>71 THEN RETURN NULL;END IF;
  IF EXISTS(WITH expected(versi,sha256)AS(VALUES """+values+"""),
   observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul)
   SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL(TABLE observed EXCEPT TABLE expected))x)
  THEN RETURN NULL;END IF;
  RETURN '"""+base.BASE74+"""';
 END IF;
 -- A lone marker/table/function is never accepted as intact baseline74.
 IF to_regclass('lajur.pajak_pasangan')IS NULL
 OR to_regclass('lajur.versi_pajak_pasangan')IS NULL
 OR to_regprocedure('"""+SIGNATURE+"""')IS NULL THEN RETURN NULL;END IF;
 -- The standalone successor must be the reviewed definer, body and closed ACL.
 IF NOT EXISTS(SELECT FROM pg_proc p WHERE p.oid=to_regprocedure('"""+SIGNATURE+"""')
 AND pg_get_userbyid(p.proowner)='lajur_pilot_owner'
 AND p.prosecdef AND p.provolatile='s'AND NOT p.proretset AND p.pronargs=0
 AND p.prorettype='text'::regtype
 AND p.prolang=(SELECT oid FROM pg_language WHERE lanname='sql')
 AND p.proconfig=ARRAY['search_path=pg_catalog']::text[]
 AND md5(p.prosrc)='"""+body_md5+"""'
 AND(SELECT count(*)FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))))=5
 AND NOT EXISTS(SELECT FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a
 LEFT JOIN pg_roles r ON r.oid=a.grantee
 WHERE r.rolname IS NULL OR r.rolname<>ALL(ARRAY['lajur_pilot_owner','lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity','lajur_automation_executor'])
 OR a.privilege_type<>'EXECUTE'OR a.is_grantable))THEN RETURN NULL;END IF;
 EXECUTE 'SELECT """+SIGNATURE+"""'INTO observed;
 IF observed IS DISTINCT FROM '"""+TOKEN+"""'THEN RETURN NULL;END IF;
 -- Same unchanged pair objects/writer as the handed-off native metadata proof.
 -- Final whole-schema/System seal must still be recalibrated after this bridge.
 EXECUTE $ppn_catalog$"""+catalogue+"""$ppn_catalog$ INTO catalogue;
 IF catalogue IS DISTINCT FROM '"""+extension.EXPECTED+"""'THEN RETURN NULL;END IF;
 RETURN '"""+base.BASE74+"""';
END $bridge$;
"""
    template='SET LOCAL ROLE lajur_pilot_owner;\n'+core.source+'\n'+bridge
    if template.count(TOKEN)!=1:raise ValueError('Exactly one self-seal slot required')
    contract=hashlib.sha256(template.encode()).hexdigest()
    rendered=template.replace(TOKEN,contract)
    if rendered.count(contract)!=1:raise ValueError('Ambiguous seal normalization')
    return BridgePlan(version,template,rendered,contract,hashlib.sha256(rendered.encode()).hexdigest(),body_md5,core.predecessor_map)


def verify(plan):
    expected=compose_bridge(plan.version,plan.predecessor_map)
    if plan!=expected:raise ValueError('Source/manifest changed after composition')
    if plan.native_verified or plan.promotable:raise ValueError('Native proof cannot be inferred from a source plan')
    return True


def rollback_requirements(plan):
    verify(plan)
    return dict(contract_sha256=plan.contract_sha256,rendered_sql_sha256=plan.rendered_sha256,
        preserve_registry74_bridge=True,preserve_pair_tables_versions_history=True,
        writer_new_configuration='disabled_by_reviewed_release_control',
        raw99_or_101_after_successor='not_a_verified_rollback',
        native_system_reader_restore_proof='required',promotable=False)


def release_source(plan):
    verify(plan)
    raise ValueError('Unsealed: review template-hash convention and prove native System41, reader, tenant, journal and rollback before promotion')
