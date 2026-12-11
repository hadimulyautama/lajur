"""Final book oracle, archive proof, and remove the completed owned runtime."""
from pathlib import Path
import json,subprocess,hashlib,tarfile,os
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';mp=Q/'FIXTURE74-SOURCE73-catalogue1.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION';o=Q/'DIRECT74-INTEGRATION-CLEANUP.json';assert not o.exists()
d=['/usr/local/bin/docker','--context','desktop-linux'];cid=m['container'];meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0];labels=meta['Config']['Labels'];assert labels['lajur.owner']=='root'and labels['lajur.operation']==m['operation']and labels['lajur.fixture']=='synthetic'and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
rounding=json.loads((Q/'DIRECT74-ROUNDING-SCENARIO-v2.json').read_text());refund=json.loads((Q/'DIRECT74-REFUND-SCENARIO-v2.json').read_text());race=json.loads((Q/'DIRECT74-REFUND-CONCURRENCY.json').read_text());assert rounding['status'].startswith('PASS_')and refund['status'].startswith('PASS_')and race['status'].startswith('PASS_');ids=rounding['ids']
returns=[ids['return'+str(i)]for i in range(1,4)];refunds=[refund['steps']['refund']['document_id'],next(x['result']['document_id']for x in race['results']if x['status']=='ACK')];docs=returns+refunds
for name in ['direct-rounding-scenario.json','direct-rounding-scenario-rejected-tax-code.json','direct-refund-scenario.json','direct-refund-scenario-v2.json','refund-concurrency.json']:
 p=Q/('CHILD-'+name);raw=subprocess.check_output(d+['exec',cid,'cat','/var/lib/postgresql/return74-bootstrap/'+name]);assert not p.exists()or p.read_bytes()==raw;p.write_bytes(raw)
def lit(s):return"'"+s.replace("'","''")+"'"
sql="""BEGIN READ ONLY;
WITH journals AS(SELECT jurnal_id id FROM lajur.pembelian_barang_stok WHERE id=PURCHASE::uuid
 UNION ALL SELECT jurnal_id FROM lajur.leg_penyelesaian69 WHERE dokumen_id=ANY(ARRAY[DOCS]::uuid[]))
SELECT jsonb_build_object('journal_count',(SELECT count(*)FROM journals),'balanced',NOT EXISTS(SELECT FROM lajur.baris_jurnal WHERE jurnal_id IN(SELECT id FROM journals)GROUP BY jurnal_id HAVING sum(debit::numeric)<>sum(kredit::numeric)),
 'gl',(SELECT jsonb_object_agg(akun,n::text)FROM(SELECT akun,sum(debit::numeric-kredit::numeric)n FROM lajur.baris_jurnal WHERE jurnal_id IN(SELECT id FROM journals)GROUP BY akun)x),
 'legacy_journal_hash',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x WHERE jurnal_id NOT IN(SELECT id FROM journals)),
 'other_clients',(SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()),'prepared',(SELECT count(*)FROM pg_prepared_xacts),
 'stock_quantity',(SELECT sum(perubahan_jumlah)::text FROM lajur.peristiwa_stok WHERE produk_id=PRODUCT::uuid),
 'stock_value',(SELECT sum(perubahan_nilai)::text FROM lajur.peristiwa_stok WHERE produk_id=PRODUCT::uuid),
 'refund_ordinals',(SELECT count(*)FROM lajur.leg_penyelesaian69 WHERE dokumen_id=ANY(ARRAY[REFUNDS]::uuid[])AND ordinal_stok IS NOT NULL),
 'registry',lajur.registri_inti_keuangan74());ROLLBACK;
""".replace('PURCHASE',lit(ids['purchase'])).replace('PRODUCT',lit(ids['product'])).replace('DOCS',','.join(lit(x)for x in docs)).replace('REFUNDS',','.join(lit(x)for x in refunds))
p=subprocess.run(d+['exec','-i','-u','postgres',cid,'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=sql,text=True,capture_output=True,check=True,timeout=25);check=json.loads(p.stdout)
assert check['journal_count']==6 and check['balanced']and check['other_clients']==check['prepared']==check['refund_ordinals']==0
# The stock view deliberately filters via lajur.konteks(), even for postgres.
# Observe it through the genuine app session; never bypass its tenant filter.
stock_probe="""from pathlib import Path
import sys,json
sys.path.insert(0,'/tmp/qa-deps');import psycopg
r=Path('/var/lib/postgresql/return74-bootstrap');a=json.loads((r/'auth.private.json').read_text());seed=json.loads((r/'direct-rounding-scenario.json').read_text())
with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_a',password=a['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3)as c:
 c.execute('SET TRANSACTION READ ONLY');row=c.execute('SELECT session_user,current_user,k.perusahaan_id::text FROM lajur.konteks()k').fetchone();assert row[0]==row[1]=='lajur_pilot_a'and row[2]==seed['steps']['identity']['company']
 q,v=c.execute('SELECT sum(perubahan_jumlah)::text,sum(perubahan_nilai)::text FROM lajur.peristiwa_stok WHERE produk_id=%s',(seed['ids']['product'],)).fetchone();print(json.dumps(dict(quantity=q,value=v)))
"""
stock=json.loads(subprocess.check_output(d+['exec','-u','postgres',cid,'/usr/local/bin/python','-B','-c',stock_probe]));check['stock_quantity']=stock['quantity'];check['stock_value']=stock['value'];check['stock_observer']='genuine_lajur_pilot_a_tls_verify_full'
assert float(check['stock_quantity'])==0 and int(check['stock_value'])==0
assert check['legacy_journal_hash']==json.loads((Q/'CATALOGUE74-SEALED-FIXTURE.json').read_text())['before_facts']['journal']
tax_code=rounding['steps']['masters']['tax_code'];cash=refund['steps']['cash_choices']['items'][0]['value'];credit=rounding['steps']['credit_choices']['items'][0]['value'];expected={'1300':0,tax_code:0,'2100':-112,cash:35,credit:77};assert all(int(check['gl'][k])==v for k,v in expected.items())and sum(int(v)for v in check['gl'].values())==0
r=dict(status='INTENT_ARCHIVE_FINISHED_DIRECT_INTEGRATION',container=cid,operation=m['operation'],book_oracle=check,full_ci=False,beta_touched=False,release_approved=False)
def save():o.write_text(json.dumps(r,indent=2)+'\n')
save();archive=W.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives/shared-core74-direct-integration1-proof.tar';assert not archive.exists();files=[p for p in sorted(Q.iterdir())if p.is_file()and p!=o];assert not any(p.suffix in('.key','.pem')or'auth.private'in p.name for p in files);pins={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in files}
with archive.open('xb')as stream:
 os.chmod(archive,0o600)
 with tarfile.open(fileobj=stream,mode='w')as tf:
  for p in files:tf.add(p,arcname=p.name,recursive=False)
with tarfile.open(archive)as tf:
 for member in tf:assert member.isfile()and hashlib.sha256(tf.extractfile(member).read()).hexdigest()==pins[member.name]
r.update(status='ARCHIVE_VERIFIED_BEFORE_CLEANUP',archive=str(archive),archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),archive_bytes=archive.stat().st_size,files=pins);save()
subprocess.run(d+['stop','--time','10',cid],capture_output=True,check=True,timeout=20);subprocess.run(d+['rm',cid],capture_output=True,check=True,timeout=15);assert subprocess.run(d+['inspect',cid],capture_output=True).returncode!=0
r.update(status='PASS_FINISHED_DIRECT_INTEGRATION_FIXTURE_REMOVED',removed=True);save();m.update(status='CLOSED_AFTER_DIRECT_RETURN_REFUND_INTEGRATION',removed=True,cleanup_receipt=str(o));mp.write_text(json.dumps(m,indent=2)+'\n');print(json.dumps({k:r[k]for k in ['status','archive_sha256','archive_bytes','book_oracle']}))
