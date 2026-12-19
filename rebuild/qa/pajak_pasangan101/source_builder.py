"""Private source-composition proof only. Never installs or enables a successor."""
from dataclasses import dataclass
from pathlib import Path
import hashlib,re,sys
ROOT=Path(__file__).resolve().parents[3]
BASE74='71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206'
PAYLOAD='7e454498852583e8429c052f7eccbd07b3df622e6d8e6e94c2f68ce40bf2b0c5'

@dataclass(frozen=True)
class Plan:
    version:str
    source:str
    source_sha256:str
    predecessor_map:tuple
    promotable:bool=False
    bridge_complete:bool=False
    native_verified:bool=False


def authorized_map():
    sys.path.insert(0,str(ROOT/'rebuild/tools'))
    import financial74_source as canonical
    raw,module,_,before=canonical.assembled(purpose='fixture')
    if module!=['0074_inti_keuangan_retur_ppn',BASE74]or hashlib.sha256(raw.encode()).hexdigest()!=BASE74:
        raise ValueError('Exact reviewed74 source required')
    result=tuple(tuple(row)for row in [*before,module])
    if len(result)!=71 or len({row[0]for row in result})!=71:
        raise ValueError('Closed canonical71-marker map required')
    return result


def compose(version,before):
    # A private label only, not a migration allocation or a browser-supplied value.
    if not isinstance(version,str)or re.fullmatch(r'draft_[a-z0-9_]{1,55}',version)is None:
        raise ValueError('An explicit private draft label is required')
    expected=authorized_map()
    if tuple(tuple(row)for row in before)!=expected:
        raise ValueError('Missing, duplicate, foreign or changed predecessor marker')
    payload=(ROOT/'rebuild/qa/pajak_pasangan99/schema-draft.sql').read_bytes()
    if hashlib.sha256(payload).hexdigest()!=PAYLOAD:
        raise ValueError('Reviewed tax payload changed')
    # The stored current-module hash is returned, then compared by a future
    # independently pinned application. No current-module hash literal occurs
    # inside this source, so hashing the full source is not self-referential.
    def literal(s):return "'"+s.replace("'","''")+"'"
    values=','.join('('+literal(v)+','+literal(h)+')'for v,h in expected)
    registry="""
-- PRIVATE UNSEALED COMPOSITION ONLY; not an installable migration.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur.registri_ppn_penerus_kandidat()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi="""+literal(version)+"""
 AND(SELECT count(*)FROM lajur.migrasi_modul)=72
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES """+values+"""),
 observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>"""+literal(version)+""" )
 SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL(TABLE observed EXCEPT TABLE expected))x)
$$;
REVOKE ALL ON FUNCTION lajur.registri_ppn_penerus_kandidat()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_ppn_penerus_kandidat()
 TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
"""
    source=payload.decode()+'\n'+registry
    return Plan(version,source,hashlib.sha256(source.encode()).hexdigest(),expected)


def release_source(plan):
    # No convenience flag/force path: the registry74 bridge, hosted source
    # convention and native catalogue/reader/rollback evidence are absent.
    raise ValueError('Unsealed: reviewed compatibility bridge and native System41/reader/rollback proof required')
