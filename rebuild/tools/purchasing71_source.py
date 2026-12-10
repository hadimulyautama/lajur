"""Candidate supplier-money71 assembly; pure source, no DB/network on import.
This is the financial submodule of one combined supplier/lot release. It is
not a declaration that physical lots or the combined release are complete.
"""
from pathlib import Path
import hashlib
import purchasing70_source as prior
from migrasi_penanggung_biaya_dimuka import literal
ROOT=Path(__file__).resolve().parents[1]
VERSION='0071_uang_pemasok'
PRIOR_SHA='611eb2aec3fb8507c195f94301559b3dcd052b437e4bac1b755385105045872f'
NAMES=('0071_supplier_money.sql','0071_supplier_money_readers.sql','0071_supplier_money_guards.sql','0071_supplier_money_numbers.sql','0071_supplier_money_baca.sql')

def registry(rows):
    if len(rows)!=67:raise ValueError('Exact67 prior module markers required')
    values=','.join('('+literal(v)+','+literal(h)+')'for v,h in rows)
    return """
-- Only the four genuine-human, tenant-authorized façades become callable.
-- No private helper, table write, automation payment or role change is granted.
GRANT EXECUTE ON FUNCTION lajur.pratinjau_uang_pemasok71(jsonb),lajur.simpan_uang_pemasok71(jsonb),
 lajur.batalkan_permintaan_uang_pemasok71(jsonb),lajur.baca_uang_pemasok71(text,jsonb)TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.registri_uang_pemasok71()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0071_uang_pemasok'AND(SELECT count(*)FROM lajur.migrasi_modul)=68
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES """+values+"""),
 observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0071_uang_pemasok')
 SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL(TABLE observed EXCEPT TABLE expected))x)
$$;
REVOKE ALL ON FUNCTION lajur.registri_uang_pemasok71()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_uang_pemasok71()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur.registri_uang_muka70()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT CASE WHEN lajur.registri_uang_pemasok71()~'^[0-9a-f]{64}$'THEN '"""+PRIOR_SHA+"""'::text END
$$;
"""

def assembled():
    _,module,paths,rows=prior.assembled()
    if module!=[prior.VERSION,PRIOR_SHA]:raise ValueError('Exact70 source required')
    before=rows+[module]
    raw='\n'.join((ROOT.parent/'backend/migrations'/n).read_text()for n in NAMES)+'\n'+registry(before)
    return raw,[VERSION,hashlib.sha256(raw.encode()).hexdigest()],paths,before
