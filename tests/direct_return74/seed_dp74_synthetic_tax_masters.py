"""New PUBLIC synthetic masters only, adapted from approved direct-rounding fixture.
Not a real tax policy or mutation of source rules; no journal is posted.
"""
from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());o=Q/'DP74-SYNTHETIC-TAX-MASTERS.json';assert not o.exists();d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r"""from pathlib import Path
import sys,json,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
root=Path('/var/lib/postgresql/return74-bootstrap');out=root/'dp74-synthetic-tax-masters.json';assert not out.exists();a=json.loads((root/'auth.private.json').read_text());r=dict(status='INTENT_NEW_SYNTHETIC_PUBLIC_TAX_MASTERS',ids=dict(tax=str(uuid.uuid4()),version=str(uuid.uuid4())),steps={},current=None,full_ci=False,beta_touched=False,company_tax_policy_set=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
c=psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_b',password=a['db_passwords']['lajur_pilot_b'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',autocommit=True)
def call(name,q,args=()):
 r['current']=name;save();v=c.execute(q,args).fetchone()[0];r['steps'][name]=v;r['current']=None;save();return v
save()
try:
 identity=call('identity',"SELECT jsonb_build_object('company',k.perusahaan_id,'day',(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date,'journal_hash',(SELECT md5(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text)::text)FROM lajur.baris_jurnal x))FROM lajur.konteks()k");r['company']=identity['company'];save()
 assert call('empty_new_codes',"SELECT count(*)FROM lajur.rekening WHERE kode=ANY(ARRAY['2200','2300'])")==0
 for code,name in [('2200','Uang muka pelanggan pembanding'),('2300','PPN keluaran pembanding')]:call('account_'+code,'SELECT to_jsonb(lajur.buat_rekening(%s,%s,\'liabilitas\',\'kredit\',NULL))',(code,name))
 call('new_synthetic_tax_version','SELECT to_jsonb(lajur.tambah_versi_pajak('+','.join(['%s']*17)+'))',(r['ids']['tax'],0,'DP74-'+r['ids']['tax'][:8].upper(),'PPN sintetis oracle 11 persen','jual',r['ids']['version'],identity['day'],None,'terutang',11,'umum',1,1,'2300','https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021','Fixture perhitungan; bukan penetapan kebijakan perusahaan',False))
 assert call('journal_after',"SELECT md5(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text)::text)FROM lajur.baris_jurnal x")==identity['journal_hash']
 r.update(status='PASS_NEW_PUBLIC_SYNTHETIC_TAX_AND_ADVANCE_MASTERS_NO_JOURNAL');save();print(json.dumps(r))
except BaseException as e:r.update(status='STOP_RECONCILE_SYNTHETIC_MASTER_NO_RETRY',error_type=type(e).__name__,error=str(e));save();raise
finally:c.close()
"""
o.write_text(json.dumps(dict(status='INTENT_NEW_SYNTHETIC_PUBLIC_MASTERS',operation=m['operation']),indent=2)+'\n');x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],text=True,capture_output=True,timeout=50);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr);z=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/dp74-synthetic-tax-masters.json'],text=True,capture_output=True,timeout=10);r=json.loads(z.stdout)if z.returncode==0 else dict(status='STOP_READBACK_REQUIRED',error=x.stderr[-1200:]);r.update(operation=m['operation'],container=m['container']);o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k!='steps'}));raise SystemExit(x.returncode)
