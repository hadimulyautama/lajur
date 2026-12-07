"""Cancellation of source-review evidence is scoped to selected matching group."""
import sys,json
from pathlib import Path
from uuid import uuid4,UUID
sys.path[:0]=['/candidate/rebuild','/candidate/rebuild/qa/kas-bank-des7']
from pg59_fixture import connect
from matching_pg59 import snapshot
from app import rekonsiliasi_bank as r,rekonsiliasi_bank_api as api
OUT=Path('/tmp/kasbank60/source-cancel61');OUT.mkdir(exist_ok=False);checks=[]
case=json.loads(Path('/tmp/kasbank60/source-review/result.json').read_text())
def ok(v,label):assert v,label;checks.append(label);(OUT/'progress.json').write_text(json.dumps(checks))
def rev(c):return c.execute("SELECT revisi FROM lajur.kas_bank_revisi WHERE akun='1130'").fetchone()[0]
def write(c,op,p):return api.write(c,op,uuid4(),rev(c),dict(akun='1130',**p))
def rows(c,status='semua'):
 with c.transaction():
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');return r.read(c,'1130',status=status,size=100)['rows']
with connect()as admin,connect('lajur_pilot_a')as a:
 before=snapshot(admin);oldgroup=case['match'];jid=case['source_journal'];newid=case['replacement']
 bank=a.execute('SELECT baris_bank_id FROM lajur.kas_bank_alokasi WHERE cocok_id=%s',(oldgroup,)).fetchone()[0]
 write(a,'batal',dict(cocok_id=oldgroup,alasan='Tinjau koreksi sumber'))
 ok(not any(x['id']==bank for x in rows(a,'perlu_tinjau')),'Cancelling corrected-source group removes current bank warning')
 bad=write(a,'cocok',dict(alokasi=[dict(baris_bank=str(bank),jurnal=jid,urutan=2,jumlah_minor=5000000)],catatan='Historical source selected explicitly in fixture'))
 good=write(a,'cocok',dict(alokasi=[dict(baris_bank=str(bank),jurnal=newid,urutan=2,jumlah_minor=5000000)],catatan='Unrelated healthy group'))
 ok(any(x['id']==bank for x in rows(a,'perlu_tinjau')),'Bank with mixed groups warns while old-source allocation is active')
 write(a,'batal',dict(cocok_id=bad['id'],alasan='Only source-affected group'))
 row=next(x for x in rows(a)if x['id']==bank)
 ok(row['status']=='sebagian'and row['teralokasi']==5000000,'Cancelling affected group preserves healthy allocation and partial status')
 with a.transaction():
  a.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');history=r.history(a,'1130',size=100)
  old=[x for x in history if str(x['id'])==oldgroup]
  ok(len(old)==2 and {x['aksi']for x in old}=={'cocok','batal'}and all(x['nomor'].startswith('RC-')and x['pasangan'][0]['relasi_sumber']for x in old),'Historical match/cancel retains same RC, endpoints and canonical source links')
 ok(snapshot(admin)==before,'Source review cancellations never change GL or canonical number sequences')
 result=dict(status='PASS_SOURCE_REVIEW_GROUP_CANCELLATION',checks=checks,count=len(checks),hosted=False,full_ci=False)
 (OUT/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
