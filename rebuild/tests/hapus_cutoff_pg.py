"""Independent numbers: compare all-account GL and AP control to pre-expense baseline."""
from datetime import timedelta
import os,json,pathlib,time
from uuid import uuid4,UUID
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited,fid
from kontak_pg import base,real
from koreksi_dokumen_pg import ap,DAY,rejected,all_rows
from app import dokumen_biaya_laporan as reports,dokumen_biaya_hapus_web as screen


def checks():
 assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15441'
 path=pathlib.Path(os.environ['LAJUR_HAPUS_TEST_BASE'])/('cutoff-cases-'+str(time.time_ns())+'.json');receipts=[]
 def record(x):receipts.append(x);path.write_text(json.dumps(receipts,indent=2,default=str))
 with settings(),real(**base,autocommit=True) as admin,limited('a') as a:
  cutoffs=[DAY+timedelta(days=n) for n in (0,6,11,21,31,50)]
  def balances(day):return {code:int(n) for code,n in a.execute('SELECT b.akun,sum(b.debit-b.kredit) FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON (j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id) WHERE j.tanggal<=%s GROUP BY b.akun HAVING sum(b.debit-b.kredit)<>0',(day,))}
  def controls(day):return {r[0]:tuple(int(x) for x in r[1:]) for r in reports.pengakuan(a,day)[1] if any(r[1:])}
  def baseline():return {day:(balances(day),controls(day)) for day in cutoffs}
  def create(rows):
   doc=uuid4();a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'CUTOFF-HAPUS18',%s)",(doc,uuid4(),DAY,Jsonb(rows)));a.execute('SELECT lajur.posting_multibaris_biaya(%s,1,%s)',(doc,uuid4()));record(dict(source=doc));return doc
  def pay(doc,no,amount,offset,bank):
   j=a.execute('SELECT lajur.bayar_item_biaya(%s,%s::smallint,%s,%s,%s,%s)',(doc,no,uuid4(),DAY+timedelta(days=offset),bank,amount)).fetchone()[0];record(dict(payment=j));return j
  def drop(doc,prior):
   data=screen.plan(a,doc);key=uuid4();record(dict(pending=doc,key=key,fingerprint=data['fingerprint']))
   result=a.execute('SELECT lajur.hapus_dokumen_biaya(%s,1,%s,%s,%s)',(doc,key,data['fingerprint'],'')).fetchone()[0];record(dict(completed=result))
   for day in cutoffs:
    assert balances(day)==prior[day][0],(day,'rawGL',balances(day),prior[day][0])
    assert controls(day)==prior[day][1],(day,'rincian/buku/control',controls(day),prior[day][1])
    assert not any(r[2]==doc for r in reports.pengakuan(a,day)[0])
   return result
  prior=baseline();doc=create([ap(111000),ap(111000)])
  p=pay(doc,1,10000000,10,'1131');pay(doc,1,1000000,5,'1132')
  a.execute('SELECT lajur.balik_pembayaran_item_biaya(%s,%s,%s,%s,%s)',(doc,p,uuid4(),DAY+timedelta(days=20),'Pembalikan timeline sintetis'))
  pay(doc,2,2000000,30,'1132')
  for offset,expected in ((6,21200000),(11,11200000),(21,21200000),(31,19200000)):
   rows=reports.pengakuan(a,DAY+timedelta(days=offset))[0];assert sum(r[-1] for r in rows if r[2]==doc)==expected,(offset,rows)
  result=drop(doc,prior)
  assert a.execute('SELECT count(*) FROM lajur.jurnal_penghapusan_biaya WHERE penghapusan_id=%s',(UUID(result['id']),)).fetchone()==(5,)
  print('PASS timeline/backdated/future PAY+REV: AP212/112/212/192k→0; every-account rawGL and rincian/buku/control equal pre-expense baseline at6cutoffs',flush=True)
  version=uuid4();tax=uuid4();a.execute("SELECT lajur.tambah_versi_pajak(%s,0,%s,'HapusVAT11','beli',%s,'2026-07-01',NULL,'terutang',11,'umum',1,1,'1291','https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021','Fixture sintetis',false)",(tax,'HAP-'+tax.hex[:8].upper(),version))
  cash=dict(ap(100000),mode_bayar='langsung',akun_kas='1131',jatuh_tempo='',mode_pajak='belum_termasuk',versi_pajak=str(version),kredit_ppn='masukan')
  prior=baseline();doc=create([cash,ap(75000)]);pay(doc,2,3000000,1,'1132')
  impact={code:int(delta) for code,_,delta in screen.plan(a,doc)['impact']}
  assert impact=={'1131':11100000,'1132':3000000,'1291':-1100000,'2100':4500000,'5600':-17500000},impact
  drop(doc,prior)
  print('PASS mixed PPN exact oracle bankA+111k/B+30k, VAT-11k, expense-175k, AP-45k; no source snapshot recalculation',flush=True)
  prior=baseline();direct=create([cash,dict(cash,akun_kas='1132',jumlah='50000')]);drop(direct,prior)
  print('PASS all-direct two-bank VAT expense deletion restores every account and AP control to baseline',flush=True)

if __name__=='__main__':checks()
