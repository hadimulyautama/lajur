"""One-time QA18 examples; five native Hapus operations, no reset or repeated seed."""
import json,os,pathlib
from datetime import timedelta
from uuid import uuid4
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited,fid
from koreksi_dokumen_pg import DAY,ap
from test_dokumen_biaya import item


def checks():
 assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15442'
 state=json.loads(pathlib.Path('/private/tmp/lajur-hapus-0018-fresh-current.json').read_text());path=pathlib.Path(state['base'])/'qa-source18.json'
 assert state['fresh_apply_twice'] and not path.exists(),'Inspect receipts before repeating setup'
 result=dict(target_id=state['target_id'],port=15442,day=DAY.isoformat(),budget='Exactly five native Hapus: cash390, partial1366, paid390, reversed1366, draft390; same-key retries allowed, no new Save/PAY/REV/master writes. Other navigation/confirm/Cancel/roleB reads only.',sources={})
 def record():path.write_text(json.dumps(result,indent=2,default=str));path.chmod(0o600)
 with settings(),limited('a') as a:
  people=[fid('pemasok-a')]+[a.execute('SELECT id FROM lajur.kontak WHERE nama=%s',(f'Penerima sintetis0017 {i}',)).fetchone()[0] for i in (2,3)]
  version=a.execute("SELECT v.id FROM lajur.versi_pajak v JOIN lajur.pajak p ON (p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id) WHERE p.nama='PPN0017 sintetis11'").fetchone()[0]
  a.execute("SELECT lajur.buat_rekening('H18LONG',%s,'aset','debit','1100')",('Z'*40,))
  def create(label,rows,posted=True,number=''):
   doc=uuid4();a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,%s,%s,%s,%s)",(doc,uuid4(),number,DAY,'QA-HAPUS18-'+label,Jsonb(rows)))
   journal=a.execute('SELECT lajur.posting_multibaris_biaya(%s,1,%s)',(doc,uuid4())).fetchone()[0] if posted else None
   logical=a.execute('SELECT nomor FROM lajur.draf_dokumen_biaya WHERE id=%s',(doc,)).fetchone()[0]
   result['sources'][label]=dict(doc=str(doc),journal=str(journal) if journal else None,number=logical,originals=[str(journal)] if journal else []);record();return doc
  rows=[item(people[0],jumlah='100000',akun_kas='H18LONG',mode_pajak='belum_termasuk',versi_pajak=str(version),kredit_ppn='masukan'),item(people[1],jumlah='75000',akun_kas='1132',akun_beban='5500')]
  create('cash',rows,number=('H18'+uuid4().hex.upper()+'N'*29))
  partial=create('partial',[ap(111000),ap(111000)])
  p=a.execute("SELECT lajur.bayar_item_biaya(%s,1::smallint,%s,%s,'1131',3000000)",(partial,uuid4(),DAY+timedelta(days=1))).fetchone()[0];result['sources']['partial']['originals'].append(str(p));record()
  paid=create('paid',[ap(111000)]);p=a.execute("SELECT lajur.bayar_item_biaya(%s,1::smallint,%s,%s,'1132',11100000)",(paid,uuid4(),DAY+timedelta(days=1))).fetchone()[0];result['sources']['paid']['originals'].append(str(p));record()
  rev=create('reversed',[ap(111000)]);p=a.execute("SELECT lajur.bayar_item_biaya(%s,1::smallint,%s,%s,'1131',3000000)",(rev,uuid4(),DAY+timedelta(days=1))).fetchone()[0]
  r=a.execute('SELECT lajur.balik_pembayaran_item_biaya(%s,%s,%s,%s,%s)',(rev,p,uuid4(),DAY+timedelta(days=2),'Pembayaran contoh sebelum Hapus')).fetchone()[0];result['sources']['reversed']['originals']+=list(map(str,(p,r)));record()
  create('draft',[ap(100)],False);result['stage']='QA18_READY';record()
 print('PASS five QA18 fixtures persisted with IDs, originals and explicit native delete budget; no hosted data',flush=True)

if __name__=='__main__':checks()
