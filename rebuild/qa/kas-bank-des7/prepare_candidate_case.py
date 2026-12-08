"""Prepare three synthetic statement rows against ONE already-existing journal.
No journal is created or adjusted. Deterministic request keys permit safe replay.
"""
from candidate_app import socket,strict_ready
from readiness_rehearsal import OUT,snap,setup
from psycopg.types.json import Jsonb
from matching_pg59 import uid
import json

def oldfacts():
 with socket('postgres')as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');setup(c);v=snap(c,148);return {k:x for k,x in v['tables'].items()if not k.startswith('kas_bank_')},v['sequences']
def main():
 if(OUT/'browser-case.json').exists():raise RuntimeError('Case exists; use the recorded destination, no duplicate setup')
 strict_ready()
 with socket('lajur_pilot_a')as a:
  query="""WITH RECURSIVE cash(kode)AS(SELECT kode FROM lajur.rekening WHERE kode='1100'AND kategori='aset'UNION SELECT r.kode FROM lajur.rekening r JOIN cash s ON s.kode=r.induk_kode WHERE r.kategori='aset')
  SELECT j.id,b.urutan,b.akun,(b.debit-b.kredit)::bigint,j.tanggal,j.keterangan
  FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id)JOIN lajur.draf d ON(d.perusahaan_id,d.id)=(j.perusahaan_id,j.draf_id)JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)
  WHERE b.akun IN(SELECT kode FROM cash)AND b.akun<>'1100'AND r.aktif AND b.debit-b.kredit>=1000
  AND NOT EXISTS(SELECT FROM lajur.rekening sub WHERE sub.induk_kode=r.kode AND sub.aktif)
  AND lajur.periode_jurnal_manual35(j.tanggal) ORDER BY j.tanggal DESC,j.diposting_pada DESC,j.id,b.urutan LIMIT 1"""
  row=a.execute(query).fetchone()
  if not row:raise RuntimeError('No existing eligible synthetic journal; report without fabricating a source')
  journal,ordinal,account,amount,date,description=row
  plan=dict(scope='synthetic clone only',journal=str(journal),ordinal=ordinal,account=account,journal_minor=amount,date=str(date),journal_description=description,currency='IDR',parts=[amount//2,amount-amount//2],fee_minor=-min(500,max(1,amount//10)),new_journal_created=False)
 (OUT/'browser-case-intent.json').write_text(json.dumps(plan,indent=2))
 before=oldfacts();rows=[]
 with socket('lajur_pilot_a')as a:
  for label,minor in [('SPLIT-1',plan['parts'][0]),('SPLIT-2',plan['parts'][1]),('FEE-UNRECORDED',plan['fee_minor'])]:
   revision=a.execute('SELECT revisi FROM lajur.kas_bank_revisi WHERE akun=%s',(account,)).fetchone();revision=revision[0]if revision else 0
   p=dict(akun=account,tanggal=str(date),jumlah_minor=minor,referensi='CANDIDATE-'+label,deskripsi='Biaya bank belum dibukukan'if minor<0 else'Pasangan sintetis '+label,konfirmasi_sumber='rekening_koran_bank')
   result=a.execute('SELECT lajur.kas_bank_manual7(%s,%s,%s)',(uid('candidate-'+label),revision,Jsonb(p))).fetchone()[0];a.commit();rows.append(dict(label=label,id=result['id'],minor=minor))
 assert oldfacts()==before
 plan['rows']=rows;plan['old142_tables_4sequences_unchanged']=True
 (OUT/'browser-case.json').write_text(json.dumps(plan,indent=2)+'\n');print(json.dumps(plan))
if __name__=='__main__':main()
