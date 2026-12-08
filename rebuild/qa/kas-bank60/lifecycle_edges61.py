"""Period/role/account edge regressions on synthetic native final0061."""
import sys,json
from pathlib import Path
from uuid import uuid4
sys.path[:0]=['/candidate/rebuild','/candidate/rebuild/qa/kas-bank-des7']
from pg59_fixture import connect
from matching_pg59 import snapshot
from app import rekonsiliasi_bank_api as api,rekonsiliasi_bank as reader
import psycopg
OUT=Path('/tmp/kasbank60/edges61');OUT.mkdir(exist_ok=False);checks=[]
def ok(v,label):assert v,label;checks.append(label);(OUT/'progress.json').write_text(json.dumps(checks))
def reject(c,call,label):
 try:
  with c.transaction():call()
 except(psycopg.Error,ValueError):ok(True,label)
 else:raise AssertionError(label)
def markers(admin):return admin.execute('SELECT(SELECT count(*)FROM lajur.kas_bank_baris_bank),(SELECT count(*)FROM lajur.kas_bank_bukti_peristiwa),(SELECT count(*)FROM lajur.kas_bank_permintaan),(SELECT sum(revisi)FROM lajur.kas_bank_revisi),(SELECT sum(terakhir)FROM lajur.kas_bank_nomor)').fetchone()
with connect()as admin,connect('lajur_pilot_a')as a:
 before=snapshot(admin);(OUT/'before.private.json').write_text(json.dumps(before,default=str));company,actor=admin.execute("SELECT perusahaan_id,pengguna_id FROM lajur.prinsipal WHERE role_name='lajur_pilot_a'").fetchone()
 a.execute("SELECT lajur.buat_rekening('1139','Bank fixture arsip','aset','debit','1100')")
 p=dict(akun='1139',tanggal='2026-12-07',jumlah_minor=200,referensi='EDGE61',deskripsi='Synthetic',konfirmasi_sumber='rekening_koran_bank');key=uuid4();old=api.write(a,'manual',key,0,p)
 change=dict(akun='1139',asal_id=old['id'],alasan='Perbaikan sintetis',pengganti=None)
 a.execute("SELECT lajur.ubah_rekening('1139','Nama fixture baru','aset','debit','1100',false)")
 with a.transaction():
  a.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');detail=reader.statement(a,'1139',old['id']);ok(not detail['rekening_aktif']and detail['nomor_bukti']==old['nomor'],'Archive/rename preserves statement identity and deep read')
 reject(a,lambda:api.write(a,'manual',uuid4(),1,p),'Inactive account rejects fresh statement')
 reject(a,lambda:api.write(a,'bukti_ubah',uuid4(),1,dict(change,pengganti=p)),'Inactive account rejects replacement')
 reject(a,lambda:a.execute("SELECT lajur.ubah_rekening('1139','Nama fixture baru','aset','debit',NULL,false)"),'Used archived account cannot move parent')
 active=a.execute('SELECT aktif,nama FROM lajur.rekening WHERE kode=%s',('1139',)).fetchone();ok(active==(False,'Nama fixture baru'),'Rejected move preserves metadata')
 baseline=markers(admin)
 try:
  admin.execute("UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s AND DATE'2026-12-07'BETWEEN awal AND akhir",(company,))
  reject(a,lambda:api.write(a,'bukti_ubah',uuid4(),1,change),'Locked original period blocks evidence cancellation')
  ok(api.write(a,'manual',key,0,p)==old,'Exact receipt replay after archive/periodclose preserves original result')
  ok(markers(admin)==baseline,'Period rejection/replay changes no row revision receipt or number')
 finally:admin.execute("UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s AND DATE'2026-12-07'BETWEEN awal AND akhir",(company,))
 try:
  admin.execute("UPDATE lajur.keanggotaan SET peran='viewer'WHERE pengguna_id=%s AND perusahaan_id=%s",(actor,company))
  reject(a,lambda:api.write(a,'bukti_ubah',uuid4(),1,change),'Revoked writer cannot cancel evidence through direct RPC')
  reject(a,lambda:api.write(a,'manual',key,0,p),'Revoked context cannot replay prior authorized write')
  ok(markers(admin)==baseline,'Role rejection changes no evidence/counter/receipt')
 finally:admin.execute("UPDATE lajur.keanggotaan SET peran='admin'WHERE pengguna_id=%s AND perusahaan_id=%s",(actor,company))
 result=api.write(a,'bukti_ubah',uuid4(),1,change);ok(result['aksi']=='bukti_batal','Restored role and period can cancel historical evidence on inactive account')
 with a.transaction():
  a.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');d=reader.statement(a,'1139',old['id']);ok(not d['bukti_aktif']and d['sisa']==0,'Inactive-account cancellation leaves immutable source readable')
 after=snapshot(admin);ok({k:v for k,v in after.items()if k!='sequences'}=={k:v for k,v in before.items()if k!='sequences'},'All period/role/archive evidence tests preserve GL; metadata audit may advance its own sequence')
 result=dict(status='PASS_NATIVE61_PERIOD_ROLE_ARCHIVE',checks=checks,count=len(checks),hosted=False,full_ci=False)
 (OUT/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
