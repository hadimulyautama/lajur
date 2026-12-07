"""Final reviewed delta: conservative metadata guard, snapshot projection,
valid-first-allocation rollback and rendered evidence/audit data. No live APIs.
"""
from pg59_fixture import *
from matching_pg59 import uid,ok,no,checks
from reader_pg59 import all_old
from psycopg.types.json import Jsonb
import re
from app import rekonsiliasi_bank as reader

def main():
 if (OUT/'delta-result.json').exists():raise RuntimeError('Proof exists; inspect before retry')
 source=Path('/candidate/rebuild/qa/kas-bank-des7/draft_rekonsiliasi.sql').read_text()
 functions=list(re.finditer(r'CREATE FUNCTION lajur\.(\w+)\([\s\S]*?AS \$\$(.*?)\$\$;',source,re.S))
 with connect()as admin,connect('lajur_pilot_a')as a:
  for spec in functions:
   name=spec[1]
   if name=='kas_bank_jaga_induk7':continue
   actual=admin.execute("SELECT prosrc FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname=%s",(name,)).fetchone()[0]
   ok(actual==spec[2],'unchanged_function_'+name)
  guard=next(x.group(0)for x in functions if x[1]=='kas_bank_jaga_induk7').replace('CREATE FUNCTION','CREATE OR REPLACE FUNCTION',1)
  with admin.transaction():admin.execute('SET LOCAL ROLE lajur_pilot_owner');admin.execute(guard)
  (OUT/'draft-sha').write_text(hashlib.sha256(source.encode()).hexdigest())
  # Old inactive child activation must not make an evidence account nonleaf.
  a.execute("SELECT lajur.buat_rekening('1195','Parent sintetis','aset','debit','1100')")
  a.execute("SELECT lajur.buat_rekening('1196','Child sintetis','aset','debit','1195')")
  a.execute("SELECT lajur.ubah_rekening('1196','Child sintetis','aset','debit','1195',false)")
  a.execute('SELECT lajur.kas_bank_manual7(%s,0,%s)',(uid('activationbank'),Jsonb(dict(akun='1195',tanggal='2026-12-07',jumlah_minor=10,referensi='Aktivasi child',deskripsi='',konfirmasi_sumber='rekening_koran_bank'))))
  no(a,"SELECT lajur.ubah_rekening('1196','Child sintetis','aset','debit','1195',true)",(),'old_child_activation_under_statement_account_rejected')
  ok(a.execute("SELECT aktif FROM lajur.rekening WHERE kode='1196'").fetchone()==(False,),'child_remains_inactive_and_parent_eligible')
  try:reader.read(a,'1130')
  except ValueError:checks.append('reader_requires_readonly_repeatable_read')
  else:raise AssertionError('reader accepted inconsistent snapshot contract')
  def rev():return a.execute("SELECT revisi FROM lajur.kas_bank_revisi WHERE akun='1130'").fetchone()[0]
  # Canonical source is created before the preservation snapshot.
  label='atomic-fresh-source';p=dict(tanggal='2026-12-07',nomor='KB7-ATOMIC-FRESH',referensi=label,baris=[dict(akun='1130',deskripsi=label,debit=50000,kredit=0),dict(akun='3100',deskripsi=label,debit=0,kredit=50000)])
  a.execute("SELECT lajur.simpan_jurnal_manual35(%s,0,%s,'buat',%s)",(uid(label),uid(label+'post'),Jsonb(p)))
  journal=str(a.execute('SELECT jurnal_id FROM lajur.jurnal_manual WHERE akar_id=%s',(uid(label),)).fetchone()[0]);before=all_old(admin)
  bank=a.execute('SELECT lajur.kas_bank_manual7(%s,%s,%s)',(uid('atomicfreshbank'),rev(),Jsonb(dict(akun='1130',tanggal='2026-12-07',jumlah_minor=50000,referensi='Atomic fresh bank',deskripsi='',konfirmasi_sumber='rekening_koran_bank')))).fetchone()[0]
  pair=dict(baris_bank=bank['id'],jurnal=journal,urutan=1,jumlah_minor=10000)
  bad=dict(akun='1130',alokasi=[pair,dict(pair,jurnal=str(uuid4()),jumlah_minor=1)],catatan='Valid first, invalid second')
  counts=lambda:admin.execute('SELECT(SELECT count(*)FROM lajur.kas_bank_cocok),(SELECT count(*)FROM lajur.kas_bank_alokasi),(SELECT count(*)FROM lajur.kas_bank_peristiwa),(SELECT count(*)FROM lajur.kas_bank_permintaan)').fetchone()
  c_before=counts();v=rev()
  try:a.execute('SELECT lajur.kas_bank_cocok7(%s,%s,%s)',(uid('atomicvalidfirst'),v,Jsonb(bad)))
  except psycopg.Error as exc:ok(exc.diag.message_primary=='Baris jurnal tidak tersedia untuk akun/perusahaan ini','valid_first_pair_reaches_invalid_second_pair')
  else:raise AssertionError('invalid second accepted')
  ok(counts()==c_before and rev()==v,'rollback_all_group_edges_event_receipt_and_revision')
  ok(all_old(admin)==before,'delta_reconciliation_preserves_142_old_tables_and_4_sequences')
  for side in('bank','jurnal'):
   with a.transaction():
    a.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
    data=reader.read(a,'1130',side=side);hist=reader.history(a,'1130')
    ok(all('pasangan'in h and h['pengguna']and h['waktu']for h in hist),'audit_endpoints_actor_time_'+side)
   actor,tenant=a.execute('SELECT pengguna_id,perusahaan_id FROM lajur.konteks()').fetchone()
   (OUT/('mockup-'+side+'.json')).write_text(json.dumps(dict(data=data,history=hist,actor=str(actor),tenant=str(tenant)),default=str))
  result=dict(status='PASS_REVIEWED_DELTA_WITH_BASELINE_CATALOGUE_BLOCKER',checks=checks,count=len(checks),sql_sha256=hashlib.sha256(source.encode()).hexdigest(),baseline_catalogue='FAIL separate47check receipt; no expected edits',api_wiring='NOT DONE while baseline blocked')
  (OUT/'delta-result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(status=result['status'],checks=len(checks))))
if __name__=='__main__':main()
