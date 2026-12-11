"""Only the formatter delta regression on the legacy invoice-return entry point.
New source IDs/requests; no existing transaction is corrected or deleted.
"""
from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-api1.json').read_text());o=Q/'API74-LEGACY-REFERENCE-DELTA.json';assert not o.exists();life=json.loads((Q/'API74-LIFECYCLE-CONTINUE2.json').read_text());assert life['status']=='PASS_ACTUAL_TYPED_API_LIFECYCLE_EXACT_STATUS_AND_REPLAY'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''from pathlib import Path
import sys,json,uuid,hashlib,copy
from decimal import Decimal
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
p=json.load(sys.stdin);base=Path('/var/lib/postgresql/return74-bootstrap');out=base/'api-legacy-reference.json';assert not out.exists();auth=json.loads((base/'auth.private.json').read_text());r=dict(status='INTENT_LEGACY_REFERENCE_DELTA',steps={},intents=[],current=None,full_ci=False,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def connect():return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_a',password=auth['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',autocommit=True)
def facts():
 with connect()as c:
  c.execute('BEGIN READ ONLY');j={str(k):v for k,v in c.execute('SELECT jurnal_id,md5(jsonb_agg(to_jsonb(b)ORDER BY urutan)::text)FROM lajur.baris_jurnal b GROUP BY jurnal_id')};stock=c.execute('SELECT coalesce(sum(perubahan_jumlah),0)::text,coalesce(sum(perubahan_nilai),0)::text FROM lajur.peristiwa_stok WHERE produk_id=%s',(p['product'],)).fetchone();ledger={k:str(v)for k,v in c.execute('SELECT akun,sum(debit-kredit)FROM lajur.baris_jurnal GROUP BY akun HAVING sum(debit-kredit)<>0')};c.execute('ROLLBACK');return dict(journals=j,stock=stock,ledger=ledger)
def call(label,op,body,write=False):
 r['current']=label
 if write:r['intents'].append(dict(label=label,operation=op,command=body,status='INTENT_BEFORE_SOLE_CALL'))
 save()
 with connect()as c:
  c.execute('BEGIN ISOLATION LEVEL READ COMMITTED READ WRITE'if write else'BEGIN READ ONLY');v=c.execute('SELECT lajur.permintaan_penjualan56(%s,%s)',(op,Jsonb(body))).fetchone()[0];c.execute('COMMIT')
 r['steps'][label]=v['data'];r['current']=None
 if write:r['intents'][-1].update(status='COMMIT_ACK_OBSERVED',event=v['data'])
 save();return v['data']
save()
try:
 before=facts()
 with connect()as c:
  c.execute('BEGIN READ ONLY');invoice=c.execute("SELECT e.akar_id::text FROM lajur.peristiwa_penjualan47 e WHERE e.jenis='tagihan'ORDER BY e.ordinal DESC LIMIT 1").fetchone()[0];c.execute('ROLLBACK')
 sources=call('invoice_sources','sumber_retur_tagihan53',dict(tagihan=invoice));source=sources[0]
 raw=dict(tanggal=p['date'],alasan='Retur invoice\ndua baris',akun_kredit='',referensi_pajak='',tanggal_pajak='',dokumen_pajak_sah=False,item=[dict(sumber=source['value'],jumlah='0.25',gudang=p['warehouse'],kondisi='layak_jual')]);root=str(uuid.uuid4());key=str(uuid.uuid4())
 create=dict(tagihan=invoice,akar=root,raw=raw);pre=call('preview','pratinjau_retur47',create);create.update(key=key,fp=pre['fingerprint']);event=call('create','simpan_retur47',create,True)
 with connect()as c:
  c.execute('BEGIN READ ONLY');value=c.execute("SELECT h.referensi,e.snapshot#>>'{isian,alasan}',h.pengiriman46_versi_id,h.kurang_belum_tagih_minor FROM lajur.retur_penjualan47 h JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(h.perusahaan_id,h.peristiwa_id)WHERE e.id=%s",(event,)).fetchone();assert value==('Retur invoice dua baris',raw['alasan'],None,0);c.execute('ROLLBACK')
 delete=dict(tagihan=invoice,akar=root,revisi=1,aksi='hapus',raw=copy.deepcopy(raw));delete['raw']['alasan']='Hapus percobaan\nretur invoice';pre=call('delete_preview','pratinjau_koreksi_retur47',delete);delete.update(key=str(uuid.uuid4()),fp=pre['fingerprint']);call('delete','simpan_koreksi_retur47',delete,True)
 after=facts();assert all(Decimal(a)==Decimal(b)for a,b in zip(before['stock'],after['stock']))and before['ledger']==after['ledger']and len(after['journals'])==len(before['journals'])+2 and all(after['journals'][k]==v for k,v in before['journals'].items())
 r.update(status='PASS_LEGACY_INVOICE_RETURN_MULTILINE_REFERENCE_DELTA',before=before,after=after,full_reason_preserved=True,header_single_line=True,new_columns_default_null_zero=True,current=None);save();print(json.dumps({k:v for k,v in r.items()if k not in ['steps','intents','before','after']}))
except BaseException as e:r.update(status='STOP_RECONCILE_LEGACY_REFERENCE_DELTA_NO_RETRY',error_type=type(e).__name__,error=str(e));save();raise
'''
src=json.loads((Q/'UNBILLED74-SOURCE-JOURNEY-v3.json').read_text());payload=dict(product=src['ids']['product'],warehouse=src['ids']['warehouse'],date=life['edit_command']['input']['returned_on'])
o.write_text(json.dumps(dict(status='INTENT_LEGACY_REFERENCE_DELTA',operation=m['operation']),indent=2)+'\n');x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(payload),capture_output=True,text=True,timeout=100);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr);read=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/api-legacy-reference.json'],capture_output=True,text=True,timeout=10);r=json.loads(read.stdout);r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['steps','intents','before','after']}));raise SystemExit(x.returncode)
