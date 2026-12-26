"""Atomic PPN75 installer renderer. No connection or apply on import.
The schema source uses a documented one-slot template SHA; the rendered SQL
SHA is recorded separately. Historical74 raw hashes remain unchanged.
"""
import hashlib,sys
from pathlib import Path
from migrasi_kontak import core_guard
from migrasi_penanggung_biaya_dimuka import literal
from biaya69_bundle import registry_mismatch,check_condition
from migrasi_indeks_buku_besar import BASE_CATALOG,INDEX_READY
import pajak_pasangan75_source as source
sys.path.insert(0,str(source.ROOT/'rebuild'))
from app import financial_startup74 as before,pajak_pasangan_startup as after
CONTRACT_SHA='8c13fc2bf552e9daf54c79d2bd7653fe604ea1a73db35cfcd1c03f3043686442'
SQL_SHA='eaefa3bd623b76640e86bd5dce574635cb5e62817e27f77897b63a99bd780871'

def plan():
 p=source.compose_bridge(source.VERSION,source.authorized_map())
 source.verify(p)
 if(p.contract_sha256!=CONTRACT_SHA or p.rendered_sha256!=SQL_SHA
  or after.VERSION!=source.VERSION or not before.pinned()or not after.pinned()):
  raise ValueError('Frozen75 source, predecessor and successor contracts required')
 return p
def guard(spec,rows,phase):
 checks=[registry_mismatch(rows)]+[check_condition(q,p,e)for q,p,e in spec.catalogue_checks()]
 checks += [check_condition(BASE_CATALOG,None,before.CORE_AFTER),check_condition(INDEX_READY,None,True)]
 return ''.join("DO $ppn75_"+phase+"_"+str(i)+"$BEGIN IF("+c+")THEN RAISE EXCEPTION 'PPN75 exact metadata mismatch ["+phase+" "+str(i)+"]';END IF;END $ppn75_"+phase+"_"+str(i)+"$;\n"for i,c in enumerate(checks))
def fixture_migration():
 p=plan();rows=[list(r)for r in p.predecessor_map];module=[source.VERSION,CONTRACT_SHA]
 sql=core_guard()+"\nSELECT pg_advisory_xact_lock(714602983771::bigint);\n"
 sql+="SELECT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi="+literal(module[0])+")AS ppn75_present \\gset\n\\if :ppn75_present\n"
 sql+=guard(after,rows+[module],'existing')
 sql+="\\else\n"+guard(before,rows,'before')
 sql+="DO $ppn75_no_partial$BEGIN IF("+after.FOOTPRINT+")IS DISTINCT FROM false OR to_regprocedure('lajur.registri_ppn_pasangan75()')IS NOT NULL THEN RAISE EXCEPTION 'Partial PPN75 installation';END IF;END $ppn75_no_partial$;\n"
 sql+=p.rendered_sql+"\nINSERT INTO lajur.migrasi_modul VALUES("+literal(module[0])+","+literal(module[1])+");\n"
 sql+=guard(after,rows+[module],'after')
 return sql+"\\endif\nCOMMIT;\n\\echo LAJUR_PPN75_VERIFIED_COMMITTED\n"
def beta_migration():
 # A candidate cannot turn itself into a release by setting a CLI option.
 if not after.RELEASE_SEALED:raise ValueError('Native release proof and release seal have not been promoted')
 return fixture_migration()
if __name__=='__main__':
 raise SystemExit('Render through the scoped75 migration operator after release gates')
