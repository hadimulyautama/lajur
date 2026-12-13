"""Private reference-bound adoption guard, not a final registry/release receipt.

Reference must be constructed from these exact closed inputs in the SAME owned
PG18.7 socket-only fixture, then rolled back. It is never populated from Beta,
unknown runtime metadata, a grant, a flag or a stub. Financial QA follows guard
construction; final successor startup/registry still needs independent review.
"""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[2]
BASE='1308f6f714f8dc7afa482610ac80d4ef99113ece'
FRAGMENTS=('pending_asset_event_adapter.sql','pending_asset_due_adapter.sql','pending_asset_worker_bridge.sql','pending_journal_source_bridge.sql','pending_asset_request_ports.sql','pending_asset_authority_ports.sql','pending_purchasing_improvement_source.sql','pending_asset_source_identity_bridge.sql','pending_purchasing_improvement_target.sql','pending_purchasing_improvement_owner.sql','pending_purchasing_improvement_reversal.sql','pending_purchasing_improvement_source37.sql','pending_purchasing_improvement_core.sql','pending_asset_legacy_fence.sql','pending_asset_attempt_store.sql','pending_asset_retry_bridge.sql','pending_purchasing_improvement_ready.sql','pending_asset_entry_bridge.sql','pending_closing_readiness_bridge.sql','pending_asset_source_readiness.sql','pending_asset_source_readiness_bridge.sql','pending_asset_post_visibility.sql','pending_period_public_facades.sql','pending_asset_catalogue_reader.sql')
TOKEN='asset-adjustment/prospective-components/v1'
REQUIRED=('function:lajur._fence_aset_lama108(uuid,uuid,text,date)','function:lajur._jalankan_susut_penyesuaian(uuid,uuid,integer,integer,uuid)','function:lajur._kewajiban_susut_penyesuaian(uuid,date,date,date)','function:lajur._snapshot_kontrol_periode(uuid,date,date,date)','function:lajur._validasi_sumber_penyesuaian_aset(uuid,jsonb)','function:lajur._sumber_nomor_jurnal37(uuid,uuid)','function:lajur.simpan_aset_register62(uuid,integer,uuid,text,jsonb)','function:lajur.snapshot_perolehan_aset62(uuid,uuid,text,jsonb,uuid)','relation:lajur.entry_susut_kandidat','relation:lajur.item_retur_aset74','relation:lajur.request_aset_kandidat','relation:lajur.alokasi_perbaikan_pembelian','relation:lajur.percobaan_komponen_penyesuaian108','relation:lajur.peristiwa_periode_buku')

def inputs():
 pin=json.loads((ROOT/'rebuild/qa/next108/ASSET-SOURCE-PIN.json').read_text());result={}
 for p,h in pin['pins'].items():
  if hashlib.sha256((ROOT/p).read_bytes()).hexdigest()!=h:raise ValueError('Native source pin differs')
  result[p]=h
 for n in FRAGMENTS:
  p='backend/migrations/'+n;result[p]=hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
 for p in ['backend/src/persistence/dao/closing_preview.sql','backend/migrations/pending_period_control.sql','rebuild/tools/period_control_source.py']:
  result[p]=hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
 return result

def source_key():return hashlib.sha256(json.dumps(inputs(),sort_keys=True,separators=(',',':')).encode()).hexdigest()
def reference(before,after,*,environment,base_sha,source_sha256):
 if environment!='OWNED_ACTIONS_SOCKET_ONLY_PG180007_REFERENCE_ROLLED_BACK'or base_sha!=BASE or source_sha256!=source_key():raise ValueError('Exact controlled reference proof required, not runtime observations')
 changed={k:v for k,v in after.items()if before.get(k)!=v}
 if set(before)-set(after)or not set(REQUIRED)<=set(changed):raise ValueError('Incomplete or destructive private component reference')
 if any(not k.startswith(('function:lajur.','relation:lajur.'))for k in changed):raise ValueError('Foreign namespace')
 # Shared original trigger tables are changed by explicit source-owned fences;
 # metadata must retain all existing data columns/constraints, never table copies.
 for k,v in changed.items():
  if v.get('owner')!='lajur_pilot_owner':raise ValueError('Unexpected reference owner')
 return dict(status='CONTROLLED_SOURCE_REFERENCE_NOT_FINANCIAL_OR_RELEASE_PROOF',base_sha=BASE,source_sha256=source_sha256,source_inputs=inputs(),objects=changed)

def guard(ref,*,catalogue_sha256):
 if ref.get('status')!='CONTROLLED_SOURCE_REFERENCE_NOT_FINANCIAL_OR_RELEASE_PROOF'or ref.get('base_sha')!=BASE or ref.get('source_sha256')!=source_key()or ref.get('source_inputs')!=inputs():raise ValueError('Stale reference; never accept a naked observed hash')
 names=sorted(ref['objects'])
 if not set(REQUIRED)<=set(names)or len(catalogue_sha256)!=64 or any(c not in'0123456789abcdef'for c in catalogue_sha256):raise ValueError('Closed reference catalogue required')
 # PostgreSQL canonical jsonb text hash is measured only on the controlled
 # independent reference object, not computed from a current candidate and
 # installed as its own expected state. The runner compares full JSON objects
 # independently again before any financial transaction.
 names_sql='ARRAY['+','.join("'"+n.replace("'","''")+"'"for n in names)+']::text[]'
 return """-- PRIVATE controlled-reference guard, no registry marker or activation.
CREATE FUNCTION lajur._kontrak_shared_penyesuaian_aset()RETURNS text
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE observed jsonb;BEGIN
 IF lajur.registri_inti_keuangan74()IS DISTINCT FROM'71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206'THEN RETURN NULL;END IF;
 observed:=lajur._metadata_penyesuaian108("""+names_sql+""");
 IF (SELECT count(*)FROM jsonb_object_keys(observed))<>"""+str(len(names))+""" OR encode(sha256(convert_to(observed::text,'UTF8')),'hex')IS DISTINCT FROM'"""+catalogue_sha256+"""'THEN RETURN NULL;END IF;
 RETURN '"""+TOKEN+"""';
END $$;
REVOKE ALL ON FUNCTION lajur._kontrak_shared_penyesuaian_aset()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
"""
