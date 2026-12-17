"""Immutable candidate76 renderer using the existing local-owner protocol.
No connection, flags, Railway mutation or installation on import/build.
A source contract does not waive activation/recovery/combined-release gates.
"""
from pathlib import Path
import hashlib,json
from migrasi_kontak import core_guard
from biaya69_bundle import registry_mismatch,check_condition
from migrasi_penanggung_biaya_dimuka import literal
from migrasi_indeks_buku_besar import BASE_CATALOG,INDEX_READY
import ap_improvement_successor110 as source,pajak_pasangan75_bundle as prior_bundle
from app import pajak_pasangan_startup as before,next110_startup as after,financial_startup74 as base
CORE_SHA='50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14'
CORE_AFTER='6b62cd67f339a9b2463d57e7df4033cd540bdb78c97dc36b9b53fc95de486e04'
SOURCE_SHA='7819e3f47cb87bbea4f5ff5c17376f0b49ab243682d81d961afc5becedaf1a4a'
RENDERED_SHA='96771f535dd15dfb163b2308cbaf236f29cded2a715a3264a6679f8a3e23e85e'
# Schema76's approved installer is immutable even when the application read
# query is optimized. Preserve its exact original guard SQL and checked bytes.
INSTALLER_REGISTRY_SQL=Path(__file__).with_name('next110_registry76_installer.sql').read_text()
INSTALLER_REGISTRY_SHA='1a6fdbb5b84aba51e4a6a311d560a4142b35756fb81c3f130f6a6c4a41bb06f3'
def plan():
 p=source.compose()
 if p.registry_sha256!=SOURCE_SHA or p.rendered_sha256!=RENDERED_SHA or not after.pinned():raise ValueError('Unsealed candidate76 source/readiness')
 return p
def rows():
 p=prior_bundle.plan()
 return [list(x)for x in p.predecessor_map]+[[before.VERSION,p.contract_sha256]]
def static_condition(query,params,expected):
 # The closed, native-verified metadata query contains PostgreSQL format's
 # literal %s INSIDE a quoted format string, not a psycopg bind parameter.
 # Do not change the global binder or accept arbitrary unbound SQL.
 if query==after.REGISTRY_SQL:
  if params is not None or expected!=after.REGISTRY_SHA or not after.pinned():raise ValueError('Unsealed metadata statement')
  if hashlib.sha256(INSTALLER_REGISTRY_SQL.encode()).hexdigest()!=INSTALLER_REGISTRY_SHA:raise ValueError('Unsealed immutable76 registry statement')
  query=INSTALLER_REGISTRY_SQL
  if query.count('%s')!=1 or query.count("format('%I.%I(%s)',")!=1:raise ValueError('Unexpected format literal')
  return '('+query+') IS DISTINCT FROM '+literal(expected)
 return check_condition(query,params,expected)
def conditions(spec,expected,core):
 return [registry_mismatch(expected)]+[static_condition(q,p,e)for q,p,e in spec.catalogue_checks()]+[check_condition(BASE_CATALOG,None,core),check_condition(INDEX_READY,None,True)]
def guard(phase,spec,expected,core):
 return ''.join("DO $next110_"+phase+"_"+str(i)+"$BEGIN IF("+c+")THEN RAISE EXCEPTION 'Combined76 metadata mismatch ["+phase+" "+str(i)+"]';END IF;END $next110_"+phase+"_"+str(i)+"$;\n"for i,c in enumerate(conditions(spec,expected,core)))
def fixture_migration():
 p=plan();old=rows();new=old+[[p.module,p.registry_sha256]]
 text=core_guard()+"\nSELECT pg_advisory_xact_lock(714602983771::bigint);\n"
 text+="SELECT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi="+literal(p.module)+")AS next110_present \\gset\n\\if :next110_present\n"
 text+=guard('existing',after,new,CORE_AFTER)
 text+="\\else\n"+guard('before',before,old,base.CORE_AFTER)
 text+="DO $next110_no_partial$BEGIN IF("+after.FOOTPRINT+")IS DISTINCT FROM false THEN RAISE EXCEPTION 'Partial combined76 installation';END IF;END $next110_no_partial$;\n"
 text+="SET LOCAL ROLE lajur_pilot_owner;\n"+p.source_sql+"\n"+guard('after',after,new,CORE_AFTER)
 return text+"\\endif\nCOMMIT;\n\\echo LAJUR_COMBINED76_VERIFIED_COMMITTED\n"
def build(out):
 if out.exists():raise FileExistsError('Never overwrite a prepared immutable candidate')
 p=plan();raw=fixture_migration().encode();old=rows()
 manifest=dict(version=1,sql_sha256=hashlib.sha256(raw).hexdigest(),core_sha256=CORE_SHA,
  source_rows=old,target_rows=old+[[p.module,p.registry_sha256]],
  source_conditions=conditions(before,old,base.CORE_AFTER),target_conditions=conditions(after,old+[[p.module,p.registry_sha256]],CORE_AFTER),
  module=p.module,registry_sha256=p.registry_sha256,convention=source.CONVENTION)
 data=(json.dumps(manifest,sort_keys=True,separators=(',',':'))+'\n').encode()
 out.mkdir(mode=0o755,parents=True)
 (out/'approved76.psql').write_bytes(raw);(out/'manifest.json').write_bytes(data)
 return dict(sql_sha256=manifest['sql_sha256'],manifest_sha256=hashlib.sha256(data).hexdigest(),source_checks=len(manifest['source_conditions']),target_checks=len(manifest['target_conditions']))
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);print(json.dumps(build(p.parse_args().out),sort_keys=True))
