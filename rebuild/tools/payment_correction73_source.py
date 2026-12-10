"""Pure source assembly. Unsealed probe can ONLY be used in fixture ROLLBACK."""
from pathlib import Path
import hashlib,json
import physical72_source as prior
from migrasi_penanggung_biaya_dimuka import literal
ROOT=Path(__file__).resolve().parents[2]
VERSION='0073_koreksi_pembayaran_tunggal'
PRIOR_SHA='12cb15cffbc9618109742d7a35491b84011f7e48bbb08a735bb84839a73aa0fc'
NAMES=('core','write','read','bridge','numbers','facade','identity')
PIN_PATH=ROOT/'docs/qa/payment_correction73/PIN-SEALED.json'
def base():
 _,module,paths,rows=prior.assembled()
 if module!=[prior.VERSION,PRIOR_SHA]:raise ValueError('Exact final12 schema72 source required')
 before=rows+[module]
 if len(before)!=69:raise ValueError('Exact69 preceding module markers required')
 raw='\n'.join((ROOT/'backend/migrations'/('0073_payment_correction_'+n+'.sql')).read_text()for n in NAMES)
 return raw,paths,before

def registry(before,shared):
 if len(before)!=69 or len(shared)!=64 or any(c not in'0123456789abcdef'for c in shared):raise ValueError('Closed predecessor/shared pin required')
 pins=json.loads(prior.PIN_PATH.read_text())['pins'];pins=dict(pins,_shared=shared)
 values=','.join('('+literal(v)+','+literal(h)+')'for v,h in before)
 return """
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur.registri_koreksi_pembayaran73()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0073_koreksi_pembayaran_tunggal'AND(SELECT count(*)FROM lajur.migrasi_modul)=70
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES """+values+"""),
 observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0073_koreksi_pembayaran_tunggal')
 SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL(TABLE observed EXCEPT TABLE expected))x)
$$;
REVOKE ALL ON FUNCTION lajur.registri_koreksi_pembayaran73()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_koreksi_pembayaran73()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur.registri_lot_fisik72()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT CASE WHEN lajur.registri_koreksi_pembayaran73()~'^[0-9a-f]{64}$'THEN '"""+PRIOR_SHA+"""'::text END
$$;
-- The nine stock-writer pins remain exact72. Only registry/global identity
-- catalogue metadata changes; recalibrate in a rolled-back native fixture.
CREATE OR REPLACE FUNCTION lajur._pin_instalasi_lot72()RETURNS jsonb LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT """+literal(json.dumps(pins,sort_keys=True,separators=(',',':')))+"""::jsonb
$$;
"""
def probe_source():
 raw,paths,before=base();source=raw+'\n'+registry(before,'0'*64)
 return source,hashlib.sha256(source.encode()).hexdigest(),paths,before

def assembled():
 raw,input_sha,paths,before=probe_source();receipt=json.loads(PIN_PATH.read_text())
 if receipt.get('status')!='PASS_REVIEWED_ROLLBACK_CATALOGUE73'or receipt.get('source_input_sha256')!=input_sha:raise ValueError('Missing/stale reviewed73 shared metadata receipt')
 shared=receipt.get('shared72_after','')
 if len(shared)!=64 or any(c not in'0123456789abcdef'for c in shared):raise ValueError('Invalid reviewed73 shared hash')
 raw,paths,before=base();source=raw+'\n'+registry(before,shared)
 return source,[VERSION,hashlib.sha256(source.encode()).hexdigest()],paths,before
