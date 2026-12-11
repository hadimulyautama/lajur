"""Atomic renderer for candidate74. Beta requires the explicit QA release pin.
No DB access on import; routine dummy-Beta policy is recorded separately.
"""
import sys
from migrasi_kontak import ROOT,core_guard
from migrasi_penanggung_biaya_dimuka import literal
from migrasi_indeks_buku_besar import BASE_CATALOG,INDEX_READY
from biaya69_bundle import registry_mismatch,check_condition
import financial74_source as source

def guard(spec,rows,phase):
 conditions=[registry_mismatch(rows)]+[check_condition(q,p,e)for q,p,e in spec.catalogue_checks()]
 conditions.extend([check_condition(BASE_CATALOG,None,spec.CORE_AFTER),check_condition(INDEX_READY,None,True)])
 return ''.join("DO $financial74_"+phase+'_'+str(i)+"$BEGIN IF("+c+")THEN RAISE EXCEPTION 'Exact fixture74 metadata gate differs ["+phase+' '+str(i)+"]';END IF;END $financial74_"+phase+'_'+str(i)+"$;\n"for i,c in enumerate(conditions))

def fixture_migration():
 sys.path.insert(0,str(ROOT))
 from app import payment_correction_startup73 as before,financial_startup74 as after
 raw,module,_,rows=source.assembled(purpose='fixture')
 if not(before.pinned()and after.pinned()and module==[after.VERSION,after.MIGRATION_SHA]and len(rows)==70):
  raise ValueError('Exact source/readiness fixture74 contract required')
 return(core_guard()+guard(before,rows,'before')+raw+'\nINSERT INTO lajur.migrasi_modul VALUES('+literal(module[0])+','+literal(module[1])+');\n'+guard(after,rows+[module],'after')+"COMMIT;\n\\echo LAJUR_SYNTHETIC_CANDIDATE74_COMMITTED\n")


def beta_migration():
    # Reuse the already-tested atomic SQL byte for byte. Additional historical
    # backup/rehearsal is waived by the explicit dummy-data development policy.
    raw,module,_,_=source.assembled(purpose='beta')
    from app import financial_startup74 as after
    if module!=[after.VERSION,after.MIGRATION_SHA]:
        raise ValueError('Exact Beta schema74 source required')
    rendered=fixture_migration()
    anchor='SELECT pg_advisory_xact_lock(714602983772);'
    if rendered.count(anchor)!=1:raise ValueError('Canonical migration boundary differs')
    return rendered.replace(anchor,anchor+'\nSELECT pg_advisory_xact_lock(714602983771::bigint);',1)
