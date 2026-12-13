"""Private fresh75→revised76 source composition; no install on import.
Preserves original119 source/proof and writer guard114 unchanged. The extra AP
reader is bound by a new closed full metadata reference, never an old hash waiver.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib,json
import month_preview_successor110 as predecessor,ap_improvement_read_bridge110 as bridge
CONVENTION=predecessor.predecessor.CONVENTION
def sha(v):return hashlib.sha256(v).hexdigest()
def once(s,a,b):
 if s.count(a)!=1:raise ValueError('Ambiguous exact source119 transition')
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
 if(old.registry_sha256,old.rendered_sha256)!=(bridge.SOURCE76,'f055203ab855956df6777d6324cdae64e02ed343a7363e686bf51dfe30d8ca54'):raise ValueError('Immutable source119 differs')
 manifest=bridge.manifest()
 if manifest['sql_sha256']!='98a12d42191811fa7fdf5954f1c48f7f6a3fbf010a5a431a2ccd43b17669c3e0':raise ValueError('Reviewed AP read bridge differs')
 descriptor=dict(convention=CONVENTION,module=old.module,base=old.descriptor['base'],revision='canonical-month-and-ap-read-v3',parent119_descriptor=old.registry_sha256,parent119_sql_sha256=old.rendered_sha256,ap_read_manifest=manifest,ap_proof=dict(candidate='4a7a9aeb1bb79f9a27d23471d78af4f90bc9655b',run=49161663455,job=151231754105,checks=4,scope='READ_CORRECTION_AND_EXACT_RESTORE_NOT_SOURCE_REFERENCE'),builder_sha256=sha(Path(__file__).read_bytes()))
 contract=sha(json.dumps(descriptor,sort_keys=True,separators=(',',':')).encode())
 registry=once(old.bridge_sql,old.registry_sha256,contract);body=registry.split('$next110_registry$',2)[1];md5=hashlib.md5(body.encode()).hexdigest();registry=once(registry,old.registry75_body_md5,md5)
 final="DO $ap_finalize76$BEGIN IF(SELECT count(*)FROM lajur.migrasi_modul WHERE versi='"+old.module+"'AND sha256='"+old.registry_sha256+"')<>1 THEN RAISE EXCEPTION 'Not a fresh source119 composition';END IF;UPDATE lajur.migrasi_modul SET sha256='"+contract+"'WHERE versi='"+old.module+"'AND sha256='"+old.registry_sha256+"';END $ap_finalize76$;\n"
 raw=old.source_sql+'\n'+bridge.compose()+'\n'+registry+'\n'+final
 return Plan(old.module,contract,raw,sha(raw.encode()),descriptor,registry,md5)
