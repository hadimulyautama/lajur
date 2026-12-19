"""Revised, NOT installed source76 candidate while Beta remains source75.

Retains the immutable original76 constructor/artifact and its historical proof.
Read bridge alone adds no business rules/GRANT. Final expected metadata and
installer must be independently built from this source before runtime wiring.
Never upgrade an already-installed76 database with this constructor.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib,json
import next110_successor_source as predecessor,month_preview_bridge110 as bridge
ROOT=Path(__file__).resolve().parents[2]
GUARD_SHA='cc49fec81aa05d3c0c188cf78c7daa5955ea3789a8025ad41c1c8be90e0999e4'
def sha(v):return hashlib.sha256(v).hexdigest()
def once(s,a,b):
 if s.count(a)!=1:raise ValueError('Ambiguous reviewed predecessor transition')
 return s.replace(a,b,1)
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
 old=predecessor.compose()
 if(old.registry_sha256,old.rendered_sha256)!=(bridge.SOURCE76,'024f603b29a56f253db83e2782bf5005ed473d83a77d9639060eff110a22ef75'):raise ValueError('Immutable parent76 differs')
 guard=(ROOT/'backend/migrations/pending_month_preview_guard110.sql').read_bytes()
 if sha(guard)!=GUARD_SHA:raise ValueError('Independent monthly reference guard differs')
 read_bridge=bridge.compose();manifest=bridge.manifest()
 if manifest['bridge_sql_sha256']!='5f85af2657324a0cd17a47cafd156fe3cca33545a16dce1288ceae640b1bae73':raise ValueError('Reviewed monthly bridge differs')
 descriptor=dict(convention=predecessor.CONVENTION,module=old.module,base=old.descriptor['base'],revision='canonical-month-read-v2',
  parent76_descriptor=old.registry_sha256,parent76_sql_sha256=old.rendered_sha256,
  monthly_read_manifest=manifest,monthly_reference_guard_sha256=GUARD_SHA,
  independent_reference=dict(candidate='ee2385fa5d84858f7671f01076433ac0390629d6',run=49149078982,job=151191538958,controlled_objects=114,catalogue_sha256='7601b73c3617ae717d5c71efd220a18b2fd07106df94fc95778f5c2574a39ebd'),
  builder_sha256=sha(Path(__file__).read_bytes()))
 contract=sha(json.dumps(descriptor,sort_keys=True,separators=(',',':')).encode())
 registry=once(old.bridge_sql,old.registry_sha256,contract)
 body=registry.split('$next110_registry$',2)[1];new_md5=hashlib.md5(body.encode()).hexdigest()
 registry=once(registry,old.registry75_body_md5,new_md5)
 # This is one NEW75→revised76 transaction, never modification of an existing
 # committed76 installation. Parent marker is inserted then finalized before
 # COMMIT, so no client can observe an intermediate descriptor or mixed source.
 final="DO $month_finalize76$BEGIN IF(SELECT count(*)FROM lajur.migrasi_modul WHERE versi='"+old.module+"'AND sha256='"+old.registry_sha256+"')<>1 THEN RAISE EXCEPTION 'Not a fresh candidate76 composition';END IF;UPDATE lajur.migrasi_modul SET sha256='"+contract+"'WHERE versi='"+old.module+"'AND sha256='"+old.registry_sha256+"';END $month_finalize76$;\n"
 # pg_get_functiondef returns the verified guard without a trailing SQL
 # terminator. Keep its bytes/hash intact and terminate only the composition.
 guard_statement=guard.decode().rstrip()
 if not guard_statement.endswith('$function$'):raise ValueError('Unexpected reference guard terminator')
 raw=old.source_sql+'\n'+read_bridge+'\n'+guard_statement+';\n'+registry+'\n'+final
 return Plan(old.module,contract,raw,sha(raw.encode()),descriptor,registry,new_md5)
