"""Source-only assembly for the combined package, never a runtime observer.
Unsealed catalogue probes are restricted to an isolated rollback rehearsal.
"""
from pathlib import Path
import hashlib,json
import payment_correction73_source as prior
from migrasi_penanggung_biaya_dimuka import literal
ROOT=Path(__file__).resolve().parents[2]
VERSION='0074_inti_keuangan_retur_ppn'
PRIOR_SHA='b2e300d9ed14e26147b02bff8231fc5073c444a301b02aa7a46699b31c6b04cf'
FRAGMENTS=('0074_financial_replay_core.sql','0074_financial_replay_bridge.sql',
 '0074_tax_components.sql','0074_dp_budget_bridge.sql','0074_purchase_return_sources.sql',
 '0074_purchase_return_stock.sql','0074_purchase_return_bridge.sql',
 '0074_purchase_return_assets.sql','0074_purchase_return_asset_plan.sql',
 '0074_purchase_return_asset_read.sql','0074_purchase_return_asset_preview.sql',
 '0074_purchase_return_asset_effect.sql','0074_purchase_return_asset_apply.sql',
 '0074_purchase_return_asset_guards.sql','0074_purchase_return_asset_read_model.sql',
 '0074_purchase_return_asset_read_extensions.sql',
 '0074_sales_unbilled_return_sources.sql',
 '0074_sales_return_reference.sql',
 '0074_sales_return_details.sql',
 '0074_sales_return_capacity.sql',
 '0074_sales_return_history.sql',
 '0074_sales_return_source_adapter.sql',
 '0074_sales_return_planner.sql',
 '0074_sales_return_preview_entry.sql',
 '0074_sales_return_write.sql',
 '0074_sales_return_correction.sql',
 '0074_sales_return_api_intent.sql',
 '0074_sales_return_api_source.sql',
 '0074_sales_return_api_read.sql',
 '0074_sales_return_api_preview.sql',
 '0074_sales_return_entry.sql',
 '0074_sales_return_lot_pin.sql')
MODULES=('opening','purchase','receiving','transfer','conversion','sale','shipment','sales_return','purchase_return')
# Old asset-only evidence remains immutable; this full composition needs its own review.
PIN_PATH=ROOT/'docs/qa/direct_return74/PIN-INTEGRATED74-FINAL.json'
RELEASE_PIN_PATH=ROOT/'docs/qa/direct_return74/RELEASE74-PIN.json'

def base():
 _,module,paths,before=prior.assembled()
 if module!=[prior.VERSION,PRIOR_SHA] or len(before)!=69:
  raise ValueError('Exact reviewed schema73 source required')
 raw='\n'.join((ROOT/'backend/migrations'/n).read_text()for n in FRAGMENTS)
 return raw,paths,before+[module]

def registry(before,pins):
 if len(before)!=70 or set(pins)!=set(MODULES)|{'_shared'}:
  raise ValueError('Closed source registry and complete lot pin map required')
 if any(type(v)is not str or len(v)!=64 or any(c not in'0123456789abcdef'for c in v)for v in pins.values()):
  raise ValueError('Invalid lot source catalogue hash')
 values=','.join('('+literal(v)+','+literal(h)+')'for v,h in before)
 return """
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur.registri_inti_keuangan74()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0074_inti_keuangan_retur_ppn'AND(SELECT count(*)FROM lajur.migrasi_modul)=71
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES """+values+"""),
 observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0074_inti_keuangan_retur_ppn')
 SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL(TABLE observed EXCEPT TABLE expected))x)
$$;
REVOKE ALL ON FUNCTION lajur.registri_inti_keuangan74()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_inti_keuangan74()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur.registri_koreksi_pembayaran73()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT CASE WHEN lajur.registri_inti_keuangan74()~'^[0-9a-f]{64}$'THEN '"""+PRIOR_SHA+"""'::text END
$$;
-- A composition-time sealed map; never measured or accepted from a request.
CREATE OR REPLACE FUNCTION lajur._pin_instalasi_lot72()RETURNS jsonb LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT """+literal(json.dumps(pins,sort_keys=True,separators=(',',':')))+"""::jsonb
$$;
"""

def probe_source():
 raw,paths,before=base();source=raw+'\n'+registry(before,{k:'0'*64 for k in MODULES+('_shared',)})
 return source,hashlib.sha256(source.encode()).hexdigest(),paths,before

def assembled(*,purpose):
 if purpose not in('fixture','beta'):raise ValueError('Explicit fixture or Beta purpose required')
 _,input_sha,paths,before=probe_source();receipt=json.loads(PIN_PATH.read_text())
 if receipt.get('status')!='PASS_INDEPENDENT_REVIEWED_ROLLBACK_CATALOGUE74' or receipt.get('scope')!='synthetic_integration_only' or receipt.get('source_input_sha256')!=input_sha:
  raise ValueError('Missing or stale independently reviewed catalogue74; no promotion')
 raw,paths,before=base();source=raw+'\n'+registry(before,receipt['pins'])
 module=[VERSION,hashlib.sha256(source.encode()).hexdigest()]
 if purpose=='beta':
  release=json.loads(RELEASE_PIN_PATH.read_text())
  expected={'schema_install','native_payments_expense','native_payments_purchase','native_payments_service','native_payments_sales','dp_budget','asset_return_worker','sales_return_race_period','browser'}
  artifacts={n:hashlib.sha256((ROOT/'backend/migrations'/n).read_bytes()).hexdigest()for n in FRAGMENTS}
  if(release.get('status')!='SEALED_DUMMY_BETA_AFTER_TARGETED_QA'
   or release.get('policy')!='dummy_beta_until_app_complete_20261211'
   or release.get('module')!=module or release.get('source_input_sha256')!=input_sha
   or release.get('migration_fragments')!=artifacts or set(release.get('proofs',{}))!=expected
   or any(not(v.get('status','').startswith('PASS_')and len(v.get('sha256',''))==64)for v in release['proofs'].values())):
   raise ValueError('Missing or stale targeted QA release receipt')
 return source,module,paths,before
