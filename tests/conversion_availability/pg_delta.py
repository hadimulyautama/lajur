"""Delta guards on the one owned Average fixture; unknown writes stop."""
from pathlib import Path
import subprocess,json
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/conversion-availability';D=['/usr/local/bin/docker','--context','desktop-linux']
m=json.loads((W/'docs/qa/direct_return74/FIXTURE74-SOURCE73-availability-des11.json').read_text());seed=json.loads((Q/'AVERAGE-SOURCE.json').read_text());assert seed['status']=='PASS_FRESH_AVERAGE_25_LOTS_DUPLICATE_SKU'
out=Q/'PG-DELTA.json';assert not out.exists();out.write_text(json.dumps(dict(status='INTENT_DELTA',operation=m['operation']))+'\n')
child=r'''from pathlib import Path
from decimal import Decimal
import sys,json,uuid,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
p=json.load(sys.stdin);s=p['seed'];ctx=s['context'];ids=s['ids'];company=s['company'];auth=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text());out=Path('/var/lib/postgresql/return74-bootstrap/availability-delta.json');assert not out.exists()
r=dict(status='STARTED',cases={},current=None,full_ci=False,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def conn():return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_b',password=auth['db_passwords']['lajur_pilot_b'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',autocommit=True)
def query(sql,args=()):
 with conn()as c:return c.execute(sql,args).fetchone()[0]
def facts():return query("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'balanced',NOT EXISTS(SELECT FROM lajur.baris_jurnal GROUP BY jurnal_id HAVING sum(debit)<>sum(kredit)),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'conversions',(lajur.baca_konversi_lot72('documents',jsonb_build_object('company_id',(SELECT perusahaan_id FROM lajur.konteks()),'q','','page',1,'per_page',20))->'pagination'->'total'),'value',(SELECT coalesce(sum(perubahan_nilai),0)::text FROM lajur.peristiwa_stok),'qty',(SELECT sum(perubahan_jumlah)::text FROM lajur.peristiwa_stok WHERE produk_id=%s))",(ids['raw'],))
def read(q):return query("SELECT lajur.baca_kesiapan_konversi('summary',%s)",(Jsonb(q),))
save();before=facts();assert before['balanced']
# Activation-bound historical date is rejected honestly, not replaced by today.
past={**ctx,'date':'2026-12-10'};v=read(past);assert all(x['state']=='blocked'and x['available_quantity_base']is None for x in v['materials']);r['cases']['historical']=v;save()
# Current form can choose a source on page two; grouped usage is not page-limited.
lots=query("SELECT lajur.baca_kesiapan_konversi('lots',%s)",(Jsonb({**ctx,'product_id':ids['raw'],'per_page':100}),))['items'];assert len(lots)==25
large=next(x for x in lots if Decimal(x['available_quantity_base'])==10000);small=next(x for x in lots if x['lot_id']!=large['lot_id'])
command=dict(company_id=company,request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,action='create',reason='',fingerprint=None,input=dict(warehouse_id=ids['warehouse'],date=s['day'],manufactured_product_id=ids['output'],formula_revision=1,reference='QA snapshot stok berubah',output=dict(quantity='6700',unit='kg'),materials=[dict(product_id=ids['raw'],unit='kg',quantity='10000',lots=[dict(lot_id=large['lot_id'],revision=large['revision'],quantity_base='10000')]),dict(product_id=ids['raw'],unit='g',quantity='0.001',lots=[dict(lot_id=small['lot_id'],revision=small['revision'],quantity_base='0.000001')])],process_costs=[],byproducts=[],book_allocation_basis='',operational_allocation=None))
preview=query('SELECT lajur.pratinjau_konversi_lot72(%s)',(Jsonb(command),));assert preview['policy']['method']=='AVERAGE';command['fingerprint']=preview['fingerprint'];r['cases']['six_decimal_preview']=preview;r['command']=command;save();assert facts()==before
# A genuine second connection commits a canonical receipt after the preview.
supplier=next(x['args'][0]for x in s['intents']if x['name']=='supplier');doc=str(uuid.uuid4());key=str(uuid.uuid4());items=Jsonb([dict(produk=ids['raw'],satuan='kg',jumlah='0.001',nilai=600)])
args=(doc,ids['warehouse'],supplier,s['day'],s['day'],None,'QA-SIAP-LATE','2100','QA perubahan stok sebelum Simpan',items)
pv=query("SELECT encode(sha256(convert_to(v::text,'UTF8')),'hex')FROM(SELECT lajur.snapshot_pembelian_barang("+','.join(['%s']*10)+')v)x',args)
r['current']='late_canonical_receipt';r['receipt_id']=doc;save();ack=query('SELECT to_jsonb(lajur.simpan_pembelian_barang('+','.join(['%s']*12)+'))',(doc,key,pv,*args[1:]));r['cases']['late_receipt_ack']=ack;r['current']=None;save()
changed=facts();assert Decimal(changed['qty'])==Decimal(before['qty'])+Decimal('0.001')and Decimal(changed['value'])==Decimal(before['value'])+600
try:
 r['current']='stale_apply';save();query('SELECT lajur.simpan_konversi_lot72(%s)',(Jsonb(command),))
except psycopg.Error as e:
 assert e.sqlstate=='P0003';r['cases']['stale_apply']='P0003: canonical locked recheck rejected old fingerprint';r['current']=None;save()
else:raise AssertionError('stale preview unexpectedly posted')
assert facts()==changed
new=read(ctx);assert all(x['available_quantity_base']=='10000.025'for x in new['materials']);r['cases']['after_concurrent_change']=new;save()
# Fixture-only period precondition. Real app principal performs the read.
# Always restore the same metadata row; no journal dates or business data move.
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as admin:
 n=admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s AND %s::date BETWEEN awal AND akhir AND terbuka',(company,s['day'])).rowcount;assert n==1
try:
 v=read(ctx);assert all(x['state']=='blocked'and x['available_quantity_base']is None and 'periode' in x['reason'].lower()for x in v['materials']);r['cases']['closed_period']=v;save()
finally:
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as admin:
  assert admin.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s AND %s::date BETWEEN awal AND akhir AND NOT terbuka',(company,s['day'])).rowcount==1
assert facts()==changed
r.update(status='PASS_HISTORICAL_PERIOD_AVERAGE_MICRO_STALE_APPLY',current=None,unchanged_after_failed_apply=True,final=changed,period_fixture_restored=True);save();print(json.dumps(r,default=str))
'''
p=subprocess.run(D+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(seed=seed)),capture_output=True,text=True,timeout=90)
if p.returncode:r=dict(status='STOP_READBACK_NO_RETRY',exit=p.returncode,error=p.stderr[-2300:])
else:r=json.loads(p.stdout)
r['operation']=m['operation'];out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['cases','command']}));raise SystemExit(p.returncode)
