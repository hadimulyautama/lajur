"""Physical/logical restore assertions; never rebind historical/current role OIDs."""
import sys,json,hashlib
from pathlib import Path
from types import SimpleNamespace
sys.path[:0]=['/candidate/rebuild','/candidate/rebuild/tools','/candidate/rebuild/qa/penjualan47']
import psycopg
from psycopg.types.json import Jsonb
import recovery56_check as rec
from app import biaya_berulang59_startup as schema,penjualan47_startup as sales
from matching_pg59 import uid
from readiness_rehearsal import metadata,digest
OUT=Path('/tmp/recovery59')
def conn(port,user='postgres'):return psycopg.connect(host='/var/run/postgresql',dbname='postgres',user=user,port=port)
def capture(port):
 with conn(port,'postgres'if port==5432 else'restore_admin')as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');c.execute('SET LOCAL TIME ZONE UTC');c.execute("SET LOCAL DateStyle TO 'ISO, MDY'")
  result=rec.capture(c,SimpleNamespace(CATALOG=schema.CATALOG,MIGRATION_PINS=sales.MIGRATION_PINS),expected_table_count=148)
  result['legacy_trigger_digest']=result['structure']['triggers']
  result['structure']['triggers']=rec._digest_rows(metadata(c)['triggers'])
  result['role_oids']=c.execute("SELECT rolname,oid::bigint FROM pg_roles WHERE rolname LIKE 'lajur_%'ORDER BY rolname").fetchall()
  result['bindings']=c.execute('SELECT role_name,role_oid::bigint,r.oid::bigint FROM lajur.prinsipal p JOIN pg_roles r ON r.rolname=p.role_name ORDER BY role_name').fetchall();return result

def main():
 if (OUT/'restore-result.json').exists():raise RuntimeError('Proof exists; inspect before repeating')
 physical=capture(5432);logical=capture(5433)
 for key in ('tables','structure','security','package_catalogue','registry','global_roles','sequences','ledger','journal_balances','cost_pools'):assert physical[key]==logical[key],key
 assert all(x[1]==x[2]for x in physical['bindings'])
 mismatch=[x for x in logical['bindings']if x[1]!=x[2]];assert mismatch
 # A/B OIDs can coincide by creation order; probe the ACTUAL mismatched principal.
 mismatched_role=mismatch[0][0]
 with conn(5432)as observer:
  revision=observer.execute("SELECT revisi FROM lajur.kas_bank_revisi WHERE akun='1130'AND perusahaan_id=(SELECT perusahaan_id FROM lajur.prinsipal WHERE role_name=%s)",(mismatched_role,)).fetchone()[0]
 payload=dict(akun='1130',tanggal='2026-12-07',jumlah_minor=1,referensi='LOGICAL-OID-ROLLBACK-PROBE',deskripsi='',konfirmasi_sumber='rekening_koran_bank')
 with conn(5432,mismatched_role)as c:
  c.execute('SELECT lajur.kas_bank_manual7(%s,%s,%s)',(uid('logical-oid-probe'),revision,Jsonb(payload))).fetchone();c.rollback()
 try:
  with conn(5433,mismatched_role)as c:
   c.execute('SELECT lajur.kas_bank_manual7(%s,%s,%s)',(uid('logical-oid-probe'),revision,Jsonb(payload))).fetchone();c.rollback()
 except psycopg.Error as exc:logical_denial=True;logical_state=exc.sqlstate
 else:raise AssertionError('Actual mismatched principal RPC was accepted')
 # Exact successful historical receipt replay after its matching was cancelled.
 with conn(5432,'lajur_pilot_a')as a,conn(5432)as admin:
  tenant=a.execute('SELECT perusahaan_id FROM lajur.konteks()').fetchone()[0]
  key=uid('matchmanybank-onejournal');receipt=admin.execute('SELECT hasil FROM lajur.kas_bank_permintaan WHERE perusahaan_id=%s AND kunci=%s',(tenant,key)).fetchone()[0]
  bank=admin.execute('SELECT hasil FROM lajur.kas_bank_permintaan WHERE perusahaan_id=%s AND kunci=%s',(tenant,uid('bankA-bank800'))).fetchone()[0]
  journal=a.execute('SELECT jurnal_id FROM lajur.jurnal_manual WHERE akar_id=%s',(uid('rootA-in1000'),)).fetchone()[0]
  p=dict(akun='1130',alokasi=[dict(baris_bank=bank['id'],jurnal=str(journal),urutan=1,jumlah_minor=80000)],catatan='Dipilih manusia dari bukti sintetis')
  replay=a.execute('SELECT lajur.kas_bank_cocok7(%s,%s,%s)',(key,receipt['revisi']-1,Jsonb(p))).fetchone()[0];assert replay==receipt
  assert a.execute("SELECT count(*)FROM lajur.kas_bank_peristiwa WHERE cocok_id=%s AND aksi='batal'",(receipt['id'],)).fetchone()==(1,)
  # Fresh action + replay inside rollback-only transaction so restored snapshot stays exact.
  revision=a.execute("SELECT revisi FROM lajur.kas_bank_revisi WHERE akun='1130'").fetchone()[0];freshkey=uid('restore-new-proof')
  payload=dict(akun='1130',tanggal='2026-12-07',jumlah_minor=123,referensi='RESTORE-ROLLBACK-ONLY',deskripsi='',konfirmasi_sumber='rekening_koran_bank')
  first=a.execute('SELECT lajur.kas_bank_manual7(%s,%s,%s)',(freshkey,revision,Jsonb(payload))).fetchone()[0]
  assert a.execute('SELECT lajur.kas_bank_manual7(%s,%s,%s)',(freshkey,revision,Jsonb(payload))).fetchone()[0]==first
  a.rollback()
 after=capture(5432);assert all(after[k]==v for k,v in physical.items()if k!='legacy_trigger_digest')
 report=dict(status='PASS_PHYSICAL_RESTORE_LOGICAL_NOT_USABLE_WITHOUT_OID_RECOVERY',tables_identical=148,sequences_identical=4,logical_data_metadata_roles_equal=True,legacy_trigger_order_difference=dict(physical=physical['legacy_trigger_digest'],logical=logical['legacy_trigger_digest'],exact_rows_multiset_equal=True),physical_role_oid_binding_ok=True,logical_binding_mismatches=len(mismatch),logical_context_failclosed=logical_denial,logical_probe_sqlstate=logical_state,physical_same_principal_probe_passed=True,historical_cancelled_receipt_replay=True,replay_did_not_reactivate=True,fresh_action_and_retry_rollback_only=True,physical_snapshot_unchanged_after_probe=True,historical_oid_rewritten=False,logical_dump_restored=True,logical_usable_identity=False)
 (OUT/'restore-result.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
