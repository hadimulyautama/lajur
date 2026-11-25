"""Targeted release guards: namespace collisions, partial period lock and races."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import os
from threading import Barrier
from uuid import uuid4,UUID
import psycopg
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real
from koreksi_dokumen_pg import ap,DAY,all_rows,rejected
from app import dokumen_biaya_hapus_web as ui
CALL='SELECT lajur.hapus_dokumen_biaya(%s,1,%s,%s,%s)'


def checks():
 assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15441'
 with settings(),real(**base,autocommit=True) as admin,limited('a') as a:
  company,actor=a.execute('SELECT perusahaan_id,pengguna_id FROM lajur.konteks()').fetchone()
  def create():
   doc=uuid4();a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'GUARD18',%s)",(doc,uuid4(),DAY,Jsonb([ap(100)])));a.execute('SELECT lajur.posting_multibaris_biaya(%s,1,%s)',(doc,uuid4()));return doc
  reserved=admin.execute('SELECT permintaan_id FROM lajur.penghapusan_biaya WHERE perusahaan_id=%s UNION ALL SELECT permintaan_id FROM lajur.jurnal_penghapusan_biaya WHERE perusahaan_id=%s LIMIT 12',(company,company)).fetchall();assert reserved
  generic=uuid4();a.execute("INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(%s,%s,%s,'NAMESPACE18',%s)",(generic,company,actor,Jsonb([dict(akun='5600',debit=100,kredit=0),dict(akun='1131',debit=0,kredit=100)])))
  for key, in reserved:
   before=all_rows(admin)
   rejected(lambda:a.execute('SELECT lajur.posting_faktur_jasa(%s,1,%s)',(uuid4(),key)),allowed=('P0003',))
   rejected(lambda:a.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(generic,DAY,key)))
   assert all_rows(admin)==before
  doc=create();data=ui.plan(a,doc)
  invoice_key=admin.execute('SELECT permintaan_id FROM lajur.audit_faktur_jasa WHERE perusahaan_id=%s LIMIT 1',(company,)).fetchone();assert invoice_key
  before=all_rows(admin);rejected(lambda:a.execute(CALL,(doc,invoice_key[0],data['fingerprint'],'')),allowed=('P0003',));assert all_rows(admin)==before
  print('PASS Hapus parent/child keys denied by invoice/canonical writers; invoice→Hapus collision leaves all tables unchanged',flush=True)
  a.execute("SELECT lajur.bayar_item_biaya(%s,1::smallint,%s,%s,'1131',1000)",(doc,uuid4(),DAY+timedelta(days=20)));data=ui.plan(a,doc)
  period=admin.execute('SELECT id,awal,akhir,terbuka FROM lajur.periode WHERE perusahaan_id=%s AND %s BETWEEN awal AND akhir',(company,DAY)).fetchone();assert period and period[3]
  new_period=uuid4();before_split=all_rows(admin)
  try:
   admin.execute('UPDATE lajur.periode SET akhir=%s WHERE id=%s',(DAY+timedelta(days=1),period[0]))
   admin.execute('INSERT INTO lajur.periode(id,perusahaan_id,awal,akhir,terbuka) VALUES(%s,%s,%s,%s,false)',(new_period,company,DAY+timedelta(days=2),period[2]))
   before=all_rows(admin);rejected(lambda:a.execute(CALL,(doc,uuid4(),data['fingerprint'],'')));assert all_rows(admin)==before
  finally:
   admin.execute('DELETE FROM lajur.periode WHERE id=%s',(new_period,));admin.execute('UPDATE lajur.periode SET awal=%s,akhir=%s,terbuka=%s WHERE id=%s',(period[1],period[2],period[3],period[0]))
  assert all_rows(admin)==before_split
  print('PASS expense date open but PAY date closed: failure after expense mirror rolls back all mirrors/tombstone/receipt; periods restored exactly',flush=True)
  race=create();data=ui.plan(a,race);barrier=Barrier(2);key=uuid4()
  def run(_):
   with limited('a') as c:
    c.execute("SET statement_timeout='10s'");barrier.wait(timeout=5)
    return c.execute(CALL,(race,key,data['fingerprint'],'')).fetchone()[0]
  before=a.execute('SELECT count(*) FROM lajur.jurnal').fetchone()[0]
  with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(run,(0,1)))
  assert results[0]==results[1] and a.execute('SELECT count(*) FROM lajur.jurnal').fetchone()[0]==before+1
  print('PASS concurrent same-key Hapus yields one receipt and one mirror, no duplicate posting',flush=True)

if __name__=='__main__':checks()
