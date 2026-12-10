"""One supplier+physical-lot candidate, source only; no execution on import.
Probe mode is intentionally unsealed and must only be installed in a rolled-
back synthetic transaction. A reviewed pin receipt is required for assembly.
"""
from pathlib import Path
import hashlib,json
import purchasing71_source as prior
from migrasi_penanggung_biaya_dimuka import literal
ROOT=Path(__file__).resolve().parents[2]
VERSION='0072_lot_fisik'
PRIOR_SHA='e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6'
NAMES=('core','plan','sources','activation','mirror','documents','input','correction','choices','preview','write','read','hooks','guards','integrity')
MODULES=('opening','purchase','receiving','transfer','conversion','sale','shipment','sales_return','purchase_return')
PIN_PATH=ROOT/'docs/qa/paket-pemasok-lot71/LOT72-PINS-SEALED.json'

def base_source():
    _,module,paths,rows=prior.assembled()
    if module!=[prior.VERSION,PRIOR_SHA]:raise ValueError('Exact reviewed71 source required')
    raw='\n'.join((ROOT/'backend/migrations'/('0072_physical_lots_'+n+'.sql')).read_text()for n in NAMES)
    return raw,paths,rows+[module]

def registry(before,pins):
    if len(before)!=68:raise ValueError('Exact68 preceding markers required')
    values=','.join('('+literal(v)+','+literal(h)+')'for v,h in before)
    return """
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._pin_instalasi_lot72()RETURNS jsonb LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT """+literal(json.dumps(pins,sort_keys=True,separators=(',',':')))+"""::jsonb
$$;
REVOKE ALL ON FUNCTION lajur._pin_instalasi_lot72()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur.registri_lot_fisik72()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0072_lot_fisik'AND(SELECT count(*)FROM lajur.migrasi_modul)=69
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES """+values+"""),
 observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0072_lot_fisik')
 SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL(TABLE observed EXCEPT TABLE expected))x)
$$;
REVOKE ALL ON FUNCTION lajur.registri_lot_fisik72()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_lot_fisik72()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur.registri_uang_pemasok71()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT CASE WHEN lajur.registri_lot_fisik72()~'^[0-9a-f]{64}$'THEN '"""+PRIOR_SHA+"""'::text END
$$;
-- Human façades only. No app EXECUTE on private helper/tail or table privilege.
GRANT EXECUTE ON FUNCTION lajur.pratinjau_konversi_lot72(jsonb),lajur.simpan_konversi_lot72(jsonb),
 lajur.batalkan_permintaan_konversi_lot72(jsonb),lajur.baca_konversi_lot72(text,jsonb)TO lajur_pilot_a,lajur_pilot_b;
"""

def probe_source():
    raw,paths,before=base_source();source=raw+'\n'+registry(before,{})
    return source,hashlib.sha256(source.encode()).hexdigest(),paths,before

def assembled():
    receipt=json.loads(PIN_PATH.read_text());raw,input_sha,paths,before=probe_source()
    if receipt.get('status')!='PASS_REVIEWED_SYNTHETIC_CATALOGUES' or receipt.get('source_input_sha256')!=input_sha:
        raise ValueError('Lot72 metadata receipt missing/stale; no source may be promoted')
    pins=receipt.get('pins',{})
    if set(pins)!=set(MODULES)|{'_shared'}or any(not isinstance(x,str)or len(x)!=64 or any(c not in'0123456789abcdef'for c in x)for x in pins.values()):
        raise ValueError('Complete closed lot72 catalogue pin map required')
    base,paths,before=base_source();source=base+'\n'+registry(before,pins)
    return source,[VERSION,hashlib.sha256(source.encode()).hexdigest()],paths,before
