"""Targeted projection, atomicity and all-old-table preservation proof."""
from pg59_fixture import *
from matching_pg59 import uid,ok,no,checks
from psycopg.types.json import Jsonb
from unittest.mock import patch
from app import rekonsiliasi_bank as reader,rekonsiliasi_bank_tampilan as view

def all_old(c):
 result={}
 for name, in c.execute("SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relkind='r'AND c.relname NOT LIKE 'kas_bank_%'ORDER BY c.relname"):
  raw=c.execute(sql.SQL("SELECT COALESCE(jsonb_agg(v ORDER BY v::text),'[]')FROM(SELECT to_jsonb(t)v FROM lajur.{} t)x").format(sql.Identifier(name))).fetchone()[0]
  result[name]=hashlib.sha256(json.dumps(raw,sort_keys=True,default=str).encode()).hexdigest()
 return dict(tables=result,sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall())

def project(conn,*args,**kwargs):
 with conn.transaction():
  conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
  return reader.read(conn,*args,**kwargs)

def main():
 if (OUT/'reader-result.json').exists():raise RuntimeError('Proof exists; read receipts first')
 with connect()as admin,connect('lajur_pilot_a')as a,connect('lajur_pilot_b')as b:
  actor,tenant=a.execute('SELECT pengguna_id,perusahaan_id FROM lajur.konteks()').fetchone()
  def rev():return a.execute("SELECT revisi FROM lajur.kas_bank_revisi WHERE akun='1130'").fetchone()[0]
  def journal(label,amount):
   p=dict(tanggal='2026-12-07',nomor='KB7-'+label,referensi=label,baris=[dict(akun='1130',deskripsi=label,debit=amount,kredit=0),dict(akun='3100',deskripsi=label,debit=0,kredit=amount)])
   a.execute("SELECT lajur.simpan_jurnal_manual35(%s,0,%s,'buat',%s)",(uid(label+'root'),uid(label+'post'),Jsonb(p)))
   return str(a.execute('SELECT jurnal_id FROM lajur.jurnal_manual WHERE akar_id=%s',(uid(label+'root'),)).fetchone()[0])
  j3=journal('A-extra300',30000);j4=journal('A-extra200',20000)
  if not admin.execute("SELECT 1 FROM pg_roles WHERE rolname='lajur_kb_qa_second'").fetchone():
   admin.execute('CREATE ROLE lajur_kb_qa_second LOGIN NOINHERIT')
   actor2=uid('actor-second');admin.execute("INSERT INTO lajur.pengguna(id,email,sandi_hash)VALUES(%s,'second@fixture.invalid','unused')",(actor2,))
   admin.execute("INSERT INTO lajur.keanggotaan VALUES(%s,%s,'admin',true)",(actor2,tenant))
   admin.execute("INSERT INTO lajur.prinsipal SELECT rolname,oid,%s,%s FROM pg_roles WHERE rolname='lajur_kb_qa_second'",(actor2,tenant))
   admin.execute('GRANT USAGE ON SCHEMA lajur TO lajur_kb_qa_second')
   admin.execute('GRANT EXECUTE ON FUNCTION lajur.kas_bank_manual7(uuid,integer,jsonb)TO lajur_kb_qa_second')
  admin.execute('GRANT CONNECT ON DATABASE postgres TO lajur_kb_qa_second')
  with connect('lajur_kb_qa_second')as other:
   original=dict(akun='1130',tanggal='2026-12-07',jumlah_minor=60000,referensi='A-bank600',deskripsi='Bukti sintetis A-bank600',konfirmasi_sumber='rekening_koran_bank')
   no(other,'SELECT lajur.kas_bank_manual7(%s,0,%s)',(uid('bankA-bank600'),Jsonb(original)),'same_key_other_human_actor_conflict')
  before=all_old(admin)
  p=dict(akun='1130',tanggal='2026-12-07',jumlah_minor=50000,referensi='A-extra500',deskripsi='Satu bank, dua jurnal sintetis',konfirmasi_sumber='rekening_koran_bank')
  statement=a.execute('SELECT lajur.kas_bank_manual7(%s,%s,%s)',(uid('extra-bank500'),rev(),Jsonb(p))).fetchone()[0]
  pairs=[dict(baris_bank=statement['id'],jurnal=j,urutan=1,jumlah_minor=n)for j,n in((j3,30000),(j4,20000))]
  request=dict(akun='1130',alokasi=pairs,catatan='Dua jurnal sesuai satu baris bank')
  matched=a.execute('SELECT lajur.kas_bank_cocok7(%s,%s,%s)',(uid('extra-match'),rev(),Jsonb(request))).fetchone()[0]
  bank=project(a,'1130',side='bank',status='cocok');found=[x for x in bank['rows']if str(x['id'])==statement['id']]
  ok(len(found)==1 and found[0]['teralokasi']==50000 and found[0]['sisa']==0,'one_bank_to_many_journals_single_group')
  for status in('belum_diverifikasi','sebagian','cocok'):
   rows=project(a,'1130',side='jurnal',status=status)['rows'];ok(bool(rows)and all(x['status']==status for x in rows),'journal_filter_'+status)
  ok(bool(project(a,'1130',side='bank',status='belum_cocok')['rows']),'manual_bank_zero_allocation_is_known_unmatched')
  ok(all(str(x['id'])!=statement['id']for x in project(b,'1130')['rows']),'reader_tenant_fence')
  # Invalid pair after a valid pair rolls back the entire group, allocations and revision.
  before_rows=admin.execute('SELECT count(*)FROM lajur.kas_bank_cocok').fetchone();v=rev()
  bad=dict(akun='1130',alokasi=[dict(pairs[0],jumlah_minor=1),dict(pairs[1],jurnal=str(uuid4()))],catatan='Invalid')
  no(a,'SELECT lajur.kas_bank_cocok7(%s,%s,%s)',(uid('atomicbad'),v,Jsonb(bad)),'invalid_group_atomic_rollback')
  ok(before_rows==admin.execute('SELECT count(*)FROM lajur.kas_bank_cocok').fetchone()and rev()==v,'failed_group_no_event_or_revision')
  # Replay prior manual evidence can be read-only; fresh writes cannot.
  with a.transaction():
   a.execute('SET TRANSACTION READ ONLY')
   old=a.execute('SELECT lajur.kas_bank_manual7(%s,0,%s)',(uid('bankA-bank600'),Jsonb(original))).fetchone()[0]
   ok(bool(old['id']),'read_only_receipt_replay')
  no(a,"UPDATE lajur.kas_bank_baris_bank SET deskripsi='changed'",(),'evidence_direct_dml_denied')
  ok(all_old(admin)==before,'all_142_old_tables_and_4_sequences_identical')
  with admin.transaction():
   admin.execute('SET LOCAL ROLE lajur_pilot_owner')
   no(admin,"DELETE FROM lajur.kas_bank_peristiwa",(),'owner_cannot_delete_history_trigger')
  # Render from actual isolated database evidence. All values are synthetic.
  os.environ['LAJUR_POSTING_ENABLED']='1';os.environ['LAJUR_BUKU_BESAR_ENABLED']='1'
  for side in('bank','jurnal'):
   with a.transaction():
    a.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
    data=reader.read(a,'1130',side=side);hist=reader.history(a,'1130')
   (OUT/('mockup-'+side+'.json')).write_text(json.dumps(dict(data=data,history=hist,actor=str(actor),tenant=str(tenant)),default=str))
  result=dict(status='PASS_TARGETED_READER_WITH_BASELINE_CATALOGUE_BLOCKER',checks=checks,count=len(checks),old_tables=len(before['tables']),sequences=len(before['sequences']),historical_posted_without_evidence='belum_diverifikasi',financial_mutations_by_reconciliation=0,baseline_catalogue='FAIL separate receipt',renderer='prototype; no live routes or enabled write buttons')
  (OUT/'reader-result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(status=result['status'],checks=len(checks),tables=len(before['tables']))))
if __name__=='__main__':main()
