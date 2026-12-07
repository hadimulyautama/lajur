"""New readonly-source P1 proof on exact71 +pre-lifecycle draft; no new foundation."""
import sys,json,hashlib
from pathlib import Path
from uuid import uuid4
sys.path[:0]=['/candidate/rebuild']
import psycopg
from psycopg.types.json import Jsonb
from app import rekonsiliasi_bank as r,rekonsiliasi_bank_tampilan as view,rekonsiliasi_bank_sumber as source
OUT=Path('/tmp/kasbank60/source-review');OUT.mkdir(exist_ok=False)
def conn(user='lajur_pilot_a'):return psycopg.connect(host='/var/run/postgresql',dbname='postgres',user=user)
def read(account='1130',status='semua',who='lajur_pilot_a'):
 with conn(who)as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');return r.read(c,account,side='jurnal',status=status,size=100)
def bankfacts():
 with conn('postgres')as c:return c.execute("SELECT jsonb_build_object('alloc',(SELECT jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text)FROM lajur.kas_bank_alokasi x),'events',(SELECT jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text)FROM lajur.kas_bank_peristiwa x),'rows',(SELECT jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text)FROM lajur.kas_bank_baris_bank x))").fetchone()[0]
checks=[]
def ok(v,label):assert v,label;checks.append(label)
root=uuid4();key=uuid4();statement_key=uuid4();match_key=uuid4()
(OUT/'intent.json').write_text(json.dumps(dict(root=str(root),key=str(key),manual_key=str(statement_key),match_key=str(match_key))))
p=dict(tanggal='2026-12-07',nomor='QA-SOURCE61',referensi='Fixture terisolasi',baris=[dict(akun='5600',deskripsi='Beban sintetis',debit=10000000,kredit=0),dict(akun='1130',deskripsi='Bank sintetis',debit=0,kredit=10000000)])
with conn()as c:

 if c.execute('SELECT count(*)FROM lajur.rekening').fetchone()==(0,):c.execute('SELECT lajur.siapkan_akun_awal()')
 c.execute("SELECT lajur.simpan_jurnal_manual35(%s,0,%s,'buat',%s)",(root,key,Jsonb(p)))
 j=c.execute('SELECT jurnal_id FROM lajur.jurnal_manual WHERE akar_id=%s',(root,)).fetchone()[0]
 payload=dict(akun='1130',tanggal='2026-12-07',jumlah_minor=-10000000,referensi='STATEMENT-SOURCE61',deskripsi='Bukti sintetis',konfirmasi_sumber='rekening_koran_bank')
 version=c.execute("SELECT coalesce((SELECT revisi FROM lajur.kas_bank_revisi WHERE akun='1130'),0)").fetchone()[0]
 statement=c.execute('SELECT lajur.kas_bank_manual7(%s,%s,%s)',(statement_key,version,Jsonb(payload))).fetchone()[0]
 allocation=dict(akun='1130',alokasi=[dict(baris_bank=statement['id'],jurnal=str(j),urutan=2,jumlah_minor=10000000)],catatan='P1 sumber')
 group=c.execute('SELECT lajur.kas_bank_cocok7(%s,%s,%s)',(match_key,version+1,Jsonb(allocation))).fetchone()[0]
before=bankfacts();data=read();original=next(x for x in data['rows']if x['id']==j);ok(original['status']=='cocok','Source100000 fully matched before correction')
p['baris'][0]['debit']=9000000;p['baris'][1]['kredit']=9000000
with conn()as c:
 c.execute("SELECT lajur.simpan_jurnal_manual35(%s,1,%s,'ubah',%s)",(root,uuid4(),Jsonb(p)))
 replacement,reverse=c.execute('SELECT jurnal_id,pembalik_id FROM lajur.jurnal_manual WHERE akar_id=%s AND versi=2',(root,)).fetchone()
ok(bankfacts()==before,'Source correction leaves every statement/allocation/match event unchanged')
data=read();original=next(x for x in data['rows']if x['id']==j)
ok(original['status']=='perlu_tinjau'and original['status_alokasi']=='cocok'and original['teralokasi']==10000000,'Separate source-review flag preserves matched amount/status')
edge=original['relasi_sumber'][0];ok(edge['asal']==str(j)and edge['pembalik']==str(reverse)and edge['pengganti']==str(replacement),'Canonical original reversal replacement links exact')
ok({x['id']for x in read(status='perlu_tinjau')['rows']}=={j},'Server filter source-review before pagination')
with conn()as c:
 c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY')
 bankrows=r.read(c,'1130',side='bank',status='perlu_tinjau',size=100)['rows'];ok(any(str(x['id'])==statement['id']and x['status_alokasi']=='cocok'for x in bankrows),'Bank side/filter propagates corrected-source warning via active allocations')
 detail=r.statement(c,'1130',statement['id']);ok(detail['perlu_tinjau'],'Statement detail propagates source review')
 history=r.history(c,'1130',size=100);ok(any(x['nomor']==group['nomor']and any(p.get('relasi_sumber')for p in x['pasangan'])for x in history),'History keeps RC operator number and canonical source links')
html=view.render(data,prototype=False);ok('Perlu tinjau sumber'in html and 'Alokasi historis'in html and '/jurnal/'+str(replacement)in html,'UI shows review warning and replacement link')
with conn('lajur_pilot_b')as c:

 if c.execute('SELECT count(*)FROM lajur.rekening').fetchone()==(0,):c.execute('SELECT lajur.siapkan_akun_awal()')
ok(not({j,reverse,replacement}&{x['id']for x in read(who='lajur_pilot_b')['rows']}),'Second tenant cannot see original reversal replacement or allocation')
with conn('postgres')as c:
 ok(c.execute('SELECT count(*)FROM(SELECT jurnal_id FROM lajur.baris_jurnal GROUP BY jurnal_id HAVING sum(debit)<>sum(kredit))s').fetchone()==(0,),'All canonical journals balanced')
result=dict(status='PASS_NEW_SOURCE_P1_EXACT71_LIFECYCLE61',checks=checks,source_journal=str(j),reverse=str(reverse),replacement=str(replacement),match=str(group['id']),no_automatic_unmatch=True,no_auto_bank_journal=True,hosted=False,full_ci=False)
(OUT/'result.json').write_text(json.dumps(result,indent=2)+'\n');(OUT/'source-review.html').write_text(html);print(json.dumps(result))
