"""Real nativePG18.7 targeted P1 proof; isolated source0060 ->0061 only."""
import sys,json,hashlib
from pathlib import Path
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
sys.path[:0]=['/candidate/rebuild','/candidate/rebuild/qa/kas-bank-des7']
from pg59_fixture import connect
from matching_pg59 import snapshot
from psycopg.types.json import Jsonb
import psycopg
from app import rekonsiliasi_bank as reader,rekonsiliasi_bank_api as api,rekonsiliasi_bank_tampilan as view
OUT=Path('/tmp/kasbank60/lifecycle-qa');OUT.mkdir(exist_ok='--resume-seed-reviewed'in sys.argv);checks=[]
if '--resume-seed-reviewed'in sys.argv:
 with connect()as c:assert c.execute('SELECT count(*)FROM lajur.kas_bank_baris_bank').fetchone()==(0,), 'Seed-only continuation requires no statement writes yet'
def ok(v,label):
 assert v,label
 checks.append(label);(OUT/'progress.json').write_text(json.dumps(dict(checks=checks),indent=2))
def rev(c,account='1130'):
 row=c.execute('SELECT revisi FROM lajur.kas_bank_revisi WHERE akun=%s',(account,)).fetchone();return row[0]if row else 0
def payload(n=10000,account='1130',ref='SYNTHETIC',date='2026-12-07'):return dict(akun=account,tanggal=date,jumlah_minor=n,referensi=ref,deskripsi='Fixture lifecycle',konfirmasi_sumber='rekening_koran_bank')
def manual(c,n=10000,account='1130',key=None,r=None):return api.write(c,'manual',key or uuid4(),rev(c,account)if r is None else r,payload(n,account))
def change(c,old,new=None,account='1130',key=None,r=None):return api.write(c,'bukti_ubah',key or uuid4(),rev(c,account)if r is None else r,dict(akun=account,asal_id=old['id'],alasan='Koreksi bukti sintetis',pengganti=new))
def read(c,**kw):
 with c.transaction():
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');return reader.read(c,'1130',size=100,**kw)
def journal(c,label,amount=10000,dr='1130',cr='3100'):
 existing=c.execute("SELECT jurnal_id FROM lajur.jurnal_manual WHERE nomor=%s AND aksi='buat'",(label,)).fetchall()
 if existing:
  assert len(existing)==1
  return existing[0][0]
 root=uuid4();p=dict(tanggal='2026-12-07',nomor=label,referensi='SYNTHETIC',baris=[dict(akun=dr,deskripsi=label,debit=amount,kredit=0),dict(akun=cr,deskripsi=label,debit=0,kredit=amount)])
 c.execute("SELECT lajur.simpan_jurnal_manual35(%s,0,%s,'buat',%s)",(root,uuid4(),Jsonb(p)))
 return c.execute('SELECT jurnal_id FROM lajur.jurnal_manual WHERE akar_id=%s',(root,)).fetchone()[0]
def pair(bank,journal,n=10000,ordinal=1):return dict(baris_bank=bank['id'],jurnal=str(journal),urutan=ordinal,jumlah_minor=n)
def match(c,pairs,account='1130',key=None,r=None):return api.write(c,'cocok',key or uuid4(),rev(c,account)if r is None else r,dict(akun=account,alokasi=pairs,catatan='SYNTHETIC'))
def cancel(c,group,account='1130'):return api.write(c,'batal',uuid4(),rev(c,account),dict(akun=account,cocok_id=group['id'],alasan='Perbaikan eksplisit'))
def reject(c,call,label):
 try:
  with c.transaction():call()
 except(psycopg.Error,ValueError):ok(True,label)
 else:raise AssertionError(label)
def banksnapshot(c):
 return c.execute("SELECT encode(sha256(convert_to(jsonb_build_object('revision',(SELECT jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text)FROM lajur.kas_bank_revisi x),'number',(SELECT jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text)FROM lajur.kas_bank_nomor x),'rows',(SELECT jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text)FROM lajur.kas_bank_baris_bank x),'events',(SELECT jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text)FROM lajur.kas_bank_bukti_peristiwa x),'receipts',(SELECT jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text)FROM lajur.kas_bank_permintaan x))::text,'UTF8')),'hex')").fetchone()[0]
with connect()as admin,connect('lajur_pilot_a')as a,connect('lajur_pilot_b')as b:
 for c in(a,b):
  if c.execute('SELECT count(*)FROM lajur.rekening').fetchone()==(0,):c.execute('SELECT lajur.siapkan_akun_awal()')
 ja=journal(a,'P1 in1000',100000);j2=journal(a,'P1 second',200000);jout=journal(a,'P1 out150',15000,'5600','1130');transfer=journal(a,'P1 transfer',25000,'1110','1130');jb=journal(b,'B source',100000)
 before=snapshot(admin)
 sa=manual(a);sb=manual(b);ok(sa['nomor']==sb['nomor']=='BB-2026-000001','Tenant year number starts independently; same references are external only')
 first=manual(a);r0=rev(a);key=uuid4();new=payload(9000,ref='Corrected reference');changed=change(a,first,new,key=key,r=r0)
 ok(changed['nomor']=='BB-2026-000003','Replacement atomically receives next internal number')
 ok(change(a,first,new,key=key,r=r0)==changed,'Correction replay returns same number/id without new row')
 rows=read(a)['rows'];old=next(x for x in rows if str(x['id'])==first['id']);replacement=next(x for x in rows if str(x['id'])==changed['id'])
 ok(old['status']=='diganti'and not old['bukti_aktif']and old['sisa']==0 and old['bukti_jejak']['pengganti']==changed['id'],'Original immutable retired projection points to replacement; no active remainder')
 ok(replacement['bukti_aktif']and replacement['bukti_jejak']['asal']==first['id'],'Replacement has reverse provenance link')
 ok(view.render(read(a),prototype=False).count('BB-2026-')>=3,'Numbers and lifecycle links rendered')
 reject(a,lambda:match(a,[pair(first,ja)]),'Cannot match retired original evidence')
 reject(a,lambda:change(a,first,new),'Cannot replace original twice under another key')
 reject(b,lambda:change(b,sa,None),'Foreign tenant cannot cancel evidence with same account code')
 good=manual(a,6000);group=match(a,[pair(good,ja,2000)]);ok(group['nomor'].startswith('RC-2026-'),'Matching group receives operator number separate from statement number')
 snap=banksnapshot(admin)
 reject(a,lambda:change(a,good,None),'Partial active allocation blocks statement cancellation')
 reject(a,lambda:change(a,good,payload(7000)),'Partial active allocation blocks replacement')
 ok(banksnapshot(admin)==snap,'Rejected lifecycle leaves counter/revision/receipt/rows unchanged')
 cancel(a,group);replaced=change(a,good,payload(7000));ok(replaced['id']!=good['id'],'Explicit group cancel then replacement; historical edges preserved')
 ok(admin.execute('SELECT count(*)FROM lajur.kas_bank_alokasi WHERE baris_bank_id=%s',(good['id'],)).fetchone()==(1,),'Historical allocation edge retained after statement replacement')
 third=manual(a);rev0=rev(a);key=uuid4();cancelled=change(a,third,None,key=key,r=rev0)
 ok(change(a,third,None,key=key,r=rev0)==cancelled,'Cancellation uncertain-result retry is exact no-op')
 reject(a,lambda:change(a,third,payload(1),key=key,r=rev0),'Same lifecycle key altered payload rejected')
 ok(any(str(x['id'])==third['id']for x in read(a,status='dibatalkan')['rows']),'Server cancellation filter derives explicit evidence')
 unallocated=manual(a);state=banksnapshot(admin)
 reject(a,lambda:change(a,unallocated,payload(0)),'Zero replacement rejected atomically')
 reject(a,lambda:change(a,unallocated,payload(100,date='2025-12-07')),'Missing/locked replacement period rejected atomically')
 ok(banksnapshot(admin)==state,'Failed replacement does not retire old evidence or consume number')
 with a.transaction(force_rollback=True):
  change(a,unallocated,payload(100));a.execute('SET CONSTRAINTS ALL IMMEDIATE')
 ok(banksnapshot(admin)==state,'Explicit rollback restores old row active, numbers, revisions and receipts')
 # Same key simultaneously: receipt lock before account lock; one row and one number.
 samekey=uuid4();sameversion=rev(a);barrier=Barrier(2)
 def concurrent_retry():
  with connect('lajur_pilot_a')as c:barrier.wait();return manual(c,123,key=samekey,r=sameversion)
 with ThreadPoolExecutor(2)as pool:results=list(pool.map(lambda _:concurrent_retry(),range(2)))
 ok(results[0]==results[1],'Concurrent manual retry returns single immutable number and receipt')
 # Different accounts allocate from same tenant-year counter, not MAX or per-account numbering.
 barrier=Barrier(2);versions={code:rev(a,code)for code in('1110','1130')}
 def account_create(code):
  with connect('lajur_pilot_a')as c:barrier.wait();return manual(c,321,code,r=versions[code])
 with ThreadPoolExecutor(2)as pool:results=list(pool.map(account_create,('1110','1130')))
 ok(len({r['nomor']for r in results})==2,'Concurrent different accounts get distinct tenant-year numbers')
 # One account lock/revision serializes cancel versus matching and over-allocation.
 racing=manual(a,8000);vr=rev(a);barrier=Barrier(2)
 def race(action):
  with connect('lajur_pilot_a')as c:
   barrier.wait()
   try:return ('ok',change(c,racing,None,r=vr)if action=='cancel'else match(c,[pair(racing,j2,8000)],r=vr))
   except psycopg.Error as e:return ('rejected',e.sqlstate)
 with ThreadPoolExecutor(2)as pool:race_results=list(pool.map(race,('cancel','match')))
 ok(sorted(x[0]for x in race_results)==['ok','rejected'],'Concurrent cancellation versus match yields one valid result, other stale')
 ok(admin.execute("SELECT NOT EXISTS(SELECT FROM lajur.kas_bank_bukti_peristiwa e JOIN lajur.kas_bank_alokasi x ON(x.perusahaan_id,x.baris_bank_id)=(e.perusahaan_id,e.asal_id)WHERE NOT EXISTS(SELECT FROM lajur.kas_bank_peristiwa z WHERE(z.perusahaan_id,z.cocok_id,z.aksi)=(x.perusahaan_id,x.cocok_id,'batal')))").fetchone()==(True,),'No retired statement can have active allocation after race')
 # Split one canonical journal against two statement rows; fee does not produce GL.
 s1=manual(a,50000);s2=manual(a,50000);fee=manual(a,-500)
 split=match(a,[pair(s1,j2,50000),pair(s2,j2,50000)])
 with a.transaction():
  a.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY')
  allocation_review=api.review(a,'1130',rev(a),[pair(replaced,j2,1000)])
  ok(allocation_review[0]['bank_sisa_sebelum']==7000 and allocation_review[0]['bank_sisa_sesudah']==6000,'Confirmation contains residual before and after')
 ok(any(str(x['id'])==fee['id']and x['status']=='belum_cocok'for x in read(a)['rows']),'Unrecorded fee stays unmatched without automatic GL')
 # Transfer legs independent: match debit cash leg, source other bank credit remains unverified.
 cash_statement=manual(a,25000,'1110');g=match(a,[pair(cash_statement,transfer,25000)],'1110')
 bankleg=next(x for x in read(a,side='jurnal')['rows']if x['id']==transfer)
 ok(bankleg['status']=='belum_diverifikasi','Matching one transfer leg does not mark opposite account matched')
 cancel(a,g,'1110')
 ok(snapshot(admin)==before,'Every evidence/number/match/cancel operation leaves canonical GL and sequences identical')
 # Rights and metadata proof without exposing migration registry SELECT.
 sha=hashlib.sha256(Path('/candidate/rebuild/migrations/0061_rekonsiliasi_bank_manual.sql').read_bytes()).hexdigest()
 for role in('lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b'):
  with connect(role)as c:
   ok(c.execute('SELECT lajur.registri_rekonsiliasi_bank61()').fetchone()==(sha,),'Metadata registry proof callable by '+role)
   ok(c.execute("SELECT has_table_privilege(current_user,'lajur.migrasi_modul','SELECT')").fetchone()==(False,),'Registry data remains private '+role)
 with admin.transaction(force_rollback=True):
  admin.execute("UPDATE lajur.migrasi_modul SET sha256=repeat('a',64)WHERE versi='0060_ppn_pembelian'")
  with connect('lajur_pilot_identity')as identity:pass
  # Uncommitted mutation visible to admin only; pure function must fail exact registry.
  ok(admin.execute('SELECT lajur.registri_rekonsiliasi_bank61()').fetchone()==(None,),'Registry61 rejects changed predecessor row without widening ACL')
 for role in('lajur_pilot_identity','lajur_automation_executor'):
  ok(admin.execute('SELECT has_function_privilege(%s,%s,%s)',(role,'lajur.kas_bank_bukti_ubah7(uuid,integer,jsonb)','EXECUTE')).fetchone()==(False,),'No lifecycle write grant '+role)
 for helper in('_kas_bank_nomor7(uuid,date,text)','_kas_bank_tulis_bukti7(jsonb)'):
  ok(admin.execute('SELECT has_function_privilege(%s,%s,%s)',('lajur_pilot_a','lajur.'+helper,'EXECUTE')).fetchone()==(False,),'Helper private '+helper)
 ok(admin.execute('SELECT count(*)FROM(SELECT perusahaan_id,nomor FROM lajur.kas_bank_baris_bank GROUP BY perusahaan_id,nomor HAVING count(*)>1)s').fetchone()==(0,),'No duplicate internal statement number')
 ok(admin.execute('SELECT count(*)FROM(SELECT jurnal_id FROM lajur.baris_jurnal GROUP BY jurnal_id HAVING sum(debit)<>sum(kredit))s').fetchone()==(0,),'Canonical journal balance invariants')
 result=dict(status='PASS_LIFECYCLE_NATIVE0060_TO0061',checks=checks,count=len(checks),sql_sha256=sha,fixture='lajur-kas-bank61-lifecycle-qa',postgres='180007',old_GL_and_sequences_preserved=True,hosted=False,full_ci=False)
 (OUT/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
