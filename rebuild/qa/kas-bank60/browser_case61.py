"""Prepare evidence for an already-existing canonical journal, never creates GL."""
import sys,json
from pathlib import Path
from uuid import uuid4
sys.path[:0]=['/candidate/rebuild','/candidate/rebuild/qa/kas-bank-des7']
from pg59_fixture import connect
from matching_pg59 import snapshot
from app import rekonsiliasi_bank_api as api
OUT=Path('/tmp/kasbank60/browser-case');OUT.mkdir(exist_ok=False)
with connect()as admin,connect('lajur_pilot_a')as c:
 before=snapshot(admin)
 jid,ordinal,date,amount=c.execute("SELECT j.id,b.urutan,j.tanggal,b.debit-b.kredit FROM lajur.jurnal_manual m JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(m.perusahaan_id,m.jurnal_id)JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)WHERE m.nomor='P1 out150'AND b.akun='1130'").fetchone()
 assert amount==-15000
 assert c.execute('SELECT count(*)FROM lajur.kas_bank_alokasi WHERE jurnal_id=%s',(jid,)).fetchone()==(0,)
 plan=dict(journal=str(jid),ordinal=ordinal,date=str(date),account='1130',minor=amount,parts=[-7500,-7500],fee_minor=-500)
 (OUT/'intent.json').write_text(json.dumps(plan))
 rows=[]
 for label,value in[('BROWSER-SPLIT-1',-7500),('BROWSER-SPLIT-2',-7500),('BROWSER-FEE-NO-GL',-500)]:
  rev=c.execute("SELECT revisi FROM lajur.kas_bank_revisi WHERE akun='1130'").fetchone()[0]
  p=dict(akun='1130',tanggal=str(date),jumlah_minor=value,referensi=label,deskripsi='Fixture dua baris bank'if value==-7500 else'Fee belum dibukukan',konfirmasi_sumber='rekening_koran_bank')
  rows.append(api.write(c,'manual',uuid4(),rev,p))
 assert snapshot(admin)==before
 plan['rows']=rows;plan['canonical_unchanged']=True
 (OUT/'case.json').write_text(json.dumps(plan,indent=2)+'\n');print('BROWSER_EXISTING_JOURNAL_TWO_ROWS_AND_UNPOSTED_FEE_READY')
