"""Focused terminal expense removal acceptance on synthetic PostgreSQL18.7 only."""
from datetime import timedelta
import json,os,pathlib,time
from uuid import UUID,uuid4
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real
from koreksi_dokumen_pg import ap,DAY,lines,all_rows,rejected,CALL
from app import dokumen_biaya_hapus_gate as gate,dokumen_biaya_hapus_web as ui,dokumen_biaya_laporan as reports
HAPUS='SELECT lajur.hapus_dokumen_biaya(%s,1,%s,%s,%s)'


def checks():
 assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15441'
 receipt_path=pathlib.Path(os.environ['LAJUR_HAPUS_TEST_BASE'])/('sql-cases-'+str(time.time_ns())+'.json');receipts=[]
 def record(value):
  receipts.append(value);receipt_path.write_text(json.dumps(receipts,default=str,indent=2))
 with settings(),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
  assert gate.ready(a) and gate.ready(b)
  company=a.execute('SELECT perusahaan_id FROM lajur.konteks()').fetchone()[0]
  def create(rows,posted=True):
   doc=uuid4();a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'HAPUS0018',%s)",(doc,uuid4(),DAY,Jsonb(rows)))
   journal=a.execute('SELECT lajur.posting_multibaris_biaya(%s,1,%s)',(doc,uuid4())).fetchone()[0] if posted else None
   record(dict(stage='source',doc=doc,journal=journal));return doc,journal
  def pay(doc,n,amount,offset=1,bank='1131'):
   j=a.execute('SELECT lajur.bayar_item_biaya(%s,%s::smallint,%s,%s,%s,%s)',(doc,n,uuid4(),DAY+timedelta(days=offset),bank,amount)).fetchone()[0]
   record(dict(stage='payment',doc=doc,journal=j));return j
  def remove(doc,expected_count):
   data=ui.plan(a,doc);key=uuid4();original={UUID(x['id']):lines(a,UUID(x['id'])) for x in data['snapshot']['jurnal']}
   n=a.execute('SELECT count(*) FROM lajur.jurnal').fetchone()[0]
   before_original={t:admin.execute('SELECT md5(string_agg(to_jsonb(x)::text,\'\' ORDER BY to_jsonb(x)::text)) FROM lajur.'+t+' x').fetchone() for t in ('draf_dokumen_biaya','item_dokumen_biaya','pembayaran_item_biaya','koreksi_pembayaran_item','konteks_pembayaran_biaya')}
   record(dict(stage='pending-hapus',doc=doc,key=key,fingerprint=data['fingerprint']))
   result=a.execute(HAPUS,(doc,key,data['fingerprint'],'')).fetchone()[0];record(dict(stage='hapus-completed',receipt=result))
   children=a.execute('SELECT asal_id,jurnal_id,tanggal FROM lajur.jurnal_penghapusan_biaya WHERE penghapusan_id=%s',(UUID(result['id']),)).fetchall()
   assert len(children)==expected_count and a.execute('SELECT count(*) FROM lajur.jurnal').fetchone()[0]==n+expected_count
   for source,mirror,day in children:
    assert lines(a,source)==original[source] and lines(a,mirror)==[(code,c,d) for code,d,c in original[source]]
    assert a.execute('SELECT tanggal FROM lajur.jurnal WHERE id=%s',(mirror,)).fetchone()==a.execute('SELECT tanggal FROM lajur.jurnal WHERE id=%s',(source,)).fetchone()
   for t,value in before_original.items():assert admin.execute('SELECT md5(string_agg(to_jsonb(x)::text,\'\' ORDER BY to_jsonb(x)::text)) FROM lajur.'+t+' x').fetchone()==value,t
   after=all_rows(admin);assert a.execute(HAPUS,(doc,key,data['fingerprint'],'')).fetchone()[0]==result
   rejected(lambda:a.execute(HAPUS,(doc,key,data['fingerprint'],'berbeda')))
   rejected(lambda:a.execute(HAPUS,(doc,uuid4(),data['fingerprint'],'')))
   rejected(lambda:b.execute(HAPUS,(doc,uuid4(),data['fingerprint'],'')))
   assert b.execute('SELECT count(*) FROM lajur.penghapusan_biaya WHERE id=%s',(UUID(result['id']),)).fetchone()==(0,)
   assert all_rows(admin)==after
   return result,original
  # Unpaid, partial after correction, fully paid, reversed payment, mixed cash/AP.
  unpaid,_=create([ap(111000),ap(111000)]);remove(unpaid,1)
  partial,_=create([ap(111000),ap(111000)]);pay(partial,1,3000000)
  corrected=a.execute(CALL,(partial,1,uuid4(),'HAPUS0018',Jsonb([ap(50000),ap(111000)]),'Koreksi sebelum hapus sintetis')).fetchone()[0]
  leaf=UUID(corrected['pengganti']);remove(leaf,2)
  full,_=create([ap(111000),ap(111000)]);pay(full,1,10000000);pay(full,1,1100000,bank='1132');pay(full,2,11100000,bank='1132');remove(full,4)
  rev,_=create([ap(111000),ap(111000)]);p=pay(rev,1,3000000)
  a.execute('SELECT lajur.balik_pembayaran_item_biaya(%s,%s,%s,%s,%s)',(rev,p,uuid4(),DAY+timedelta(days=2),'Riwayat dibalik sebelum Hapus'));remove(rev,3)
  cash=dict(ap(111000),mode_bayar='langsung',akun_kas='1131',jatuh_tempo='')
  mixed,_=create([cash,ap(75000)]);pay(mixed,2,3000000,bank='1132');remove(mixed,2)
  for cutoff in (DAY,DAY+timedelta(days=1),DAY+timedelta(days=2),DAY+timedelta(days=50)):
   positions,control=reports.pengakuan(a,cutoff)
   assert not any(r[2] in (unpaid,leaf,full,rev,mixed) for r in positions)
   assert all(r[-1]==0 for r in control),control
  print('PASS unpaid/partial-corrected/paid/reversed/mixed removal; exact all-event mirrors, immutable originals, replay/conflict/tenant and report cutoff control',flush=True)
  draft,_=create([ap(100)],False);remove(draft,0)
  before=all_rows(admin);rejected(lambda:a.execute('SELECT lajur.posting_multibaris_biaya(%s,1,%s)',(draft,uuid4())))
  rejected(lambda:a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,1,%s,'',%s,'',%s)",(draft,uuid4(),DAY,Jsonb([ap(200)]))))
  assert all_rows(admin)==before
  stale,_=create([ap(100)]);data=ui.plan(a,stale);pay(stale,1,1000)
  before=all_rows(admin);rejected(lambda:a.execute(HAPUS,(stale,uuid4(),data['fingerprint'],'')));assert all_rows(admin)==before
  closed,_=create([ap(100)]);data=ui.plan(a,closed)
  periods=admin.execute('SELECT id,terbuka FROM lajur.periode WHERE perusahaan_id=%s',(company,)).fetchall()
  try:
   admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s',(company,));before=all_rows(admin)
   rejected(lambda:a.execute(HAPUS,(closed,uuid4(),data['fingerprint'],'')));assert all_rows(admin)==before
  finally:
   for ident,value in periods:admin.execute('UPDATE lajur.periode SET terbuka=%s WHERE id=%s',(value,ident))
  admin.execute("CREATE FUNCTION lajur.qa_fail_hapus() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Synthetic final phase failure'; END $$")
  admin.execute('CREATE TRIGGER qa_fail_hapus BEFORE INSERT ON lajur.penghapusan_biaya FOR EACH STATEMENT EXECUTE FUNCTION lajur.qa_fail_hapus()')
  try:
   before=all_rows(admin);rejected(lambda:a.execute(HAPUS,(closed,uuid4(),data['fingerprint'],'')));assert all_rows(admin)==before
  finally:
   admin.execute('DROP TRIGGER qa_fail_hapus ON lajur.penghapusan_biaya');admin.execute('DROP FUNCTION lajur.qa_fail_hapus()')
  print('PASS draft0GL terminal guard, stale confirmation rejects new payment, closed period and injected final failure roll back all tables',flush=True)

if __name__=='__main__':checks()
