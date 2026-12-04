"""Explicit local synthetic PostgreSQL regression. Never auto-started by unit CI."""
import argparse,json,sys,hashlib,asyncio,time,copy
from pathlib import Path
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
import psycopg
from psycopg.types.json import Jsonb

def main():
 p=argparse.ArgumentParser();p.add_argument('--fixture',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--resume-preflight',action='store_true');a=p.parse_args();lab=a.fixture.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
 owner=json.loads((lab/'OWNER.json').read_text());assert owner['task']=='nomor-jurnal37' and owner['local_only'] is True
 cfg=json.loads((lab/'connection.json').read_text());assert cfg['hostaddr']=='127.0.0.1' and cfg['sslmode']=='verify-full' and 1024<int(cfg['port'])<65536
 kw={k:cfg[k] for k in ('host','hostaddr','port','dbname','sslmode','sslrootcert','connect_timeout')};sys.path.insert(0,str(Path(__file__).resolve().parents[1]));from app import nomor_jurnal_gate as gate,nomor_jurnal,jurnal_umum;__import__("os").environ["LAJUR_NOMOR_JURNAL_ENABLED"]="1"
 def connect(tenant='A',admin=False):return psycopg.connect(**kw,user='postgres' if admin else cfg['tenants'][tenant]['role'],password=cfg['admin_password'] if admin else cfg['passwords'][1 if tenant=='A' else 2])
 checks=[];objects={}
 if a.resume_preflight:
  assert (out/'INTENT.json').exists() and not(out/'PROGRESS.json').exists()
  with connect(admin=True) as c:assert c.execute('SELECT count(*) FROM lajur.jurnal').fetchone()==(691,)
  with(out/'RESUME-PREFLIGHT-INTENT.json').open('x') as f:json.dump(dict(reason='First attempt stopped at forbidden period SELECT, before any writer call; no permissions changed'),f)
 else:
  with(out/'INTENT.json').open('x') as f:json.dump(dict(task='number37 synthetic SQL',hosted=False,fixture=str(lab)),f)
 def mark(label):checks.append(label);(out/'PROGRESS.json').write_text(json.dumps(dict(checks=checks,objects=objects),default=str,indent=2))
 def counts(c):return c.execute('SELECT (SELECT count(*) FROM lajur.jurnal),(SELECT count(*) FROM lajur.baris_jurnal),(SELECT count(*) FROM lajur.draf),(SELECT count(*) FROM lajur.jurnal_manual),(SELECT count(*) FROM lajur.nomor_jurnal37)').fetchone()
 def counters():
  with connect(admin=True) as c:return c.execute('SELECT sum(terakhir) FROM lajur.urut_nomor_jurnal37').fetchone()
 def pending():
  with connect(admin=True) as c:return c.execute('SELECT count(*) FROM lajur.antrean_nomor_jurnal37').fetchone()
 with connect() as c:
  assert gate.ready(c);today=c.execute("SELECT (clock_timestamp() AT TIME ZONE 'Asia/Jakarta')::date").fetchone()[0]
  accounts=[r[0] for r in c.execute('SELECT kode FROM lajur.rekening r WHERE aktif AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE ch.induk_kode=r.kode AND ch.aktif) ORDER BY kode LIMIT 2')];base=counts(c)
 def payload(day=today,amount=12345,number=''):
  return dict(tanggal=day.isoformat(),nomor=number,referensi='Pemeriksaan penomoran',baris=[dict(akun=accounts[0],deskripsi='Debit',debit=amount,kredit=0),dict(akun=accounts[1],deskripsi='Kredit',debit=0,kredit=amount)])
 def manual(root,key,rev=0,action='buat',data=None,tenant='A',before=None,after=None):
  if data is None and tenant!='A':
   with connect(tenant) as r:codes=[x[0] for x in r.execute('SELECT kode FROM lajur.rekening r WHERE aktif AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE ch.induk_kode=r.kode AND ch.aktif) ORDER BY kode LIMIT 2')]
   data=payload();data['baris'][0]['akun']=codes[0];data['baris'][1]['akun']=codes[1]
  with connect(tenant) as c:
   c.execute("SET LOCAL lock_timeout='3s'");c.execute("SET LOCAL statement_timeout='10s'")
   if before:c.execute(before)
   event=c.execute('SELECT lajur.simpan_jurnal_manual35(%s,%s,%s,%s,%s)',(root,rev,key,action,Jsonb(data or payload()))).fetchone()[0]
   if after:c.execute(after)
   return event
 def identity(c,j):return c.execute('SELECT nomor,mesin,kaki,asal_jurnal,backfill FROM lajur.nomor_jurnal37 WHERE jurnal_id=%s',(j,)).fetchone()
 root,key=uuid4(),uuid4();objects['manual_root']=str(root);objects['manual_key']=str(key);mark('baseline_coverage_and_gate')
 event=manual(root,key)
 with connect() as c:
  j=c.execute('SELECT jurnal_id,nomor FROM lajur.jurnal_manual WHERE id=%s',(event,)).fetchone();journal,doc_number=j;original=identity(c,journal);assert original[1:]==('JU','catat',None,False);assert original[0].startswith('LJ-JU-'+str(today.year)+'-');b=counts(c);counter=counters()
 assert manual(root,key)==event
 with connect() as c:assert counts(c)==b and identity(c,journal)==original and counters()==counter
 mark('manual_commit_has_one_number_replay_no_allocation')
 for before in ('SET CONSTRAINTS ALL IMMEDIATE','SET CONSTRAINTS lajur.nomor_jurnal37_selesai IMMEDIATE'):
  r,k=uuid4(),uuid4();ev=manual(r,k,before=before,after='SET CONSTRAINTS ALL IMMEDIATE')
  with connect() as c:
   j2=c.execute('SELECT jurnal_id FROM lajur.jurnal_manual WHERE id=%s',(ev,)).fetchone()[0];assert identity(c,j2)[1]=='JU';assert pending()==(0,)
 mark('ALL_and_named_IMMEDIATE_before_after_writer_preserve_source')
 # Ubah has a separate reversal and replacement; Hapus adds a third immutable identity.
 changed=payload(amount=23456,number=doc_number);e2=manual(root,uuid4(),1,'ubah',changed)
 with connect() as c:
  new_j,rev_j=c.execute('SELECT jurnal_id,pembalik_id FROM lajur.jurnal_manual WHERE id=%s',(e2,)).fetchone();ids=[identity(c,x) for x in (journal,new_j,rev_j)];assert len({x[0] for x in ids})==3 and ids[2][1:4]==('JU','koreksi',journal);assert identity(c,journal)==original
 e3=manual(root,uuid4(),2,'hapus',changed)
 with connect() as c:
  h=c.execute('SELECT pembalik_id FROM lajur.jurnal_manual WHERE id=%s',(e3,)).fetchone()[0];assert identity(c,h)[1:4]==('JU','hapus',new_j);assert c.execute('SELECT sum(debit-kredit) FROM lajur.baris_jurnal WHERE jurnal_id=ANY(%s)',([journal,new_j,rev_j,h],)).fetchone()==(0,)
 mark('manual_change_delete_distinct_numbers_origin_links_original_intact')
 # A pending queue/counter/journal is rolled back together without committing.
 r,k=uuid4(),uuid4()
 with connect() as c:
  old_counts=counts(c);old_counter=counters();c.execute('SELECT lajur.simpan_jurnal_manual35(%s,0,%s,%s,%s)',(r,k,'buat',Jsonb(payload())));c.execute('SET CONSTRAINTS lajur.nomor_jurnal37_selesai IMMEDIATE');assert counts(c)[0]==old_counts[0]+1;c.rollback()
 with connect() as c:assert counts(c)==old_counts and counters()==old_counter
 mark('explicit_rollback_reverts_journal_queue_counter_and_number')
 # Deferred COMMIT failure must never leave a successful journal/receipt behind.
 with connect(admin=True) as c:
  prior=c.execute('SELECT terakhir FROM lajur.urut_nomor_jurnal37 WHERE(perusahaan_id,mesin,tahun)=(%s,%s,%s)',(cfg['tenants']['A']['company'],'JU',today.year)).fetchone()[0]
  c.execute('UPDATE lajur.urut_nomor_jurnal37 SET terakhir=9223372036854775807 WHERE(perusahaan_id,mesin,tahun)=(%s,%s,%s)',(cfg['tenants']['A']['company'],'JU',today.year))
 try:
  with connect() as c:before=counts(c)
  try:manual(uuid4(),uuid4())
  except psycopg.errors.NumericValueOutOfRange:pass
  else:raise AssertionError('COMMIT should fail at counter overflow')
  with connect() as c:assert counts(c)==before
 finally:
  with connect(admin=True) as c:c.execute('UPDATE lajur.urut_nomor_jurnal37 SET terakhir=%s WHERE(perusahaan_id,mesin,tahun)=(%s,%s,%s)',(prior,cfg['tenants']['A']['company'],'JU',today.year))
 mark('deferred_COMMIT_failure_rolls_back_all_business_and_queue')
 # B is a real separate login, not a user-supplied company setting.
 r,k=uuid4(),uuid4();ev=manual(r,k,tenant='B')
 with connect('B') as c:
  bj=c.execute('SELECT jurnal_id FROM lajur.jurnal_manual WHERE id=%s',(ev,)).fetchone()[0];assert identity(c,bj);assert identity(c,journal) is None
 with connect() as c:assert identity(c,bj) is None
 mark('separate_real_DB_principals_cannot_read_other_company_number')
 for signature in ('lajur._antre_nomor_jurnal37(uuid)','lajur._alokasi_nomor_jurnal37(uuid,uuid,boolean)','lajur._posting_draf_inti16_37(uuid,integer,date,uuid)','lajur._jalankan_berulang_inti36_37(uuid,integer,integer,uuid)'):
  with connect() as c:assert c.execute('SELECT has_function_privilege(current_user,%s,%s)',(signature,'EXECUTE')).fetchone()==(False,)
 for table in ('nomor_jurnal37','urut_nomor_jurnal37','antrean_nomor_jurnal37'):
  with connect() as c:assert c.execute('SELECT has_table_privilege(current_user,%s,%s)',('lajur.'+table,'INSERT,UPDATE,DELETE,TRUNCATE')).fetchone()==(False,)
 mark('private_cores_allocators_queue_and_registry_DML_denied')
 # Two same-company writers and the same delivery key race under real transactions.
 race_root,race_key=uuid4(),uuid4()
 with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(lambda _:manual(race_root,race_key),range(2)))
 assert results[0]==results[1]
 with connect() as c:assert c.execute('SELECT count(*) FROM lajur.jurnal_manual WHERE akar_id=%s',(race_root,)).fetchone()==(1,)
 def many(_):return manual(uuid4(),uuid4())
 with ThreadPoolExecutor(max_workers=4) as pool:events=list(pool.map(many,range(8)))
 with connect() as c:
  js=[r[0] for r in c.execute('SELECT jurnal_id FROM lajur.jurnal_manual WHERE id=ANY(%s)',(events,))];numbers=[identity(c,j)[0] for j in js];assert len(numbers)==len(set(numbers))==8
 mark('same_key_race_exactly_once_and_eight_parallel_numbers_unique')
 # Recurring success and replay, followed by manual-family correction/delete, stay JUB.
 schedule,key=uuid4(),uuid4();template=dict(mulai=today.isoformat(),interval_bulan=1,selesai=today.isoformat(),tanpa_akhir=False,nomor='',referensi='Jadwal pemeriksaan nomor',baris=payload()['baris'])
 with connect() as c:c.execute('SELECT lajur.simpan_jurnal_berulang36(%s,0,%s,%s,%s)',(schedule,key,'buat',Jsonb(template)))
 delivery=uuid4()
 def run_repeat():
  with connect() as c:return c.execute('SELECT lajur.jalankan_jurnal_berulang36(%s,1,1,%s)',(schedule,delivery)).fetchone()[0]
 receipt=run_repeat();assert receipt['jenis']=='berhasil';assert run_repeat()==receipt
 with connect() as c:
  mr=c.execute('SELECT akar_id,jurnal_id,nomor FROM lajur.jurnal_manual WHERE akar_id=%s',(receipt['jurnal'],)).fetchone();assert identity(c,mr[1])[1]=='JUB'
 data=payload(number=mr[2],amount=34567);corrected=manual(mr[0],uuid4(),1,'ubah',data)
 with connect() as c:
  jn,jb=c.execute('SELECT jurnal_id,pembalik_id FROM lajur.jurnal_manual WHERE id=%s',(corrected,)).fetchone();assert identity(c,jn)[1]==identity(c,jb)[1]=='JUB'
 manual(mr[0],uuid4(),2,'hapus',data);assert run_repeat()==receipt
 with connect() as c:
  allj=[r[0] for r in c.execute('SELECT jurnal_id FROM lajur.jurnal_manual WHERE akar_id=%s AND jurnal_id IS NOT NULL UNION SELECT pembalik_id FROM lajur.jurnal_manual WHERE akar_id=%s AND pembalik_id IS NOT NULL',(mr[0],mr[0]))];assert all(identity(c,j)[1]=='JUB' for j in allj)
 mark('recurring_success_replay_entire_changed_deleted_root_family_JUB')
 with connect() as c:
  assert c.execute('SELECT count(*) FROM lajur.jurnal j LEFT JOIN lajur.nomor_jurnal37 n ON(n.perusahaan_id,n.jurnal_id)=(j.perusahaan_id,j.id) WHERE n.jurnal_id IS NULL').fetchone()==(0,);assert pending()==(0,);assert gate.ready(c)
  old=counts(c);oldcounter=counters();rows=jurnal_umum.general_listing(c);assert rows and all(r.get('nomor_jurnal') for r in rows);assert counts(c)==old and counters()==oldcounter
 mark('all_canonical_covered_queue_empty_GET_number_read_never_allocates')
 result=dict(status='PASS_SYNTHETIC_NUMBER37_CORE',checks=checks,objects=objects,full_ci='NOT RUN',hosted=False);(out/'RESULT.json').write_text(json.dumps(result,default=str,indent=2));print(json.dumps(dict(status=result['status'],checks=len(checks),hosted=False)))
if __name__=='__main__':main()
