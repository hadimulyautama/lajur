"""Continue after a definite missing-chart assertion; never repeat policy ACK."""
from pathlib import Path
import ast,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION'
o=Q/'INTEGRATED74-SOURCE-B-RESUME.json';assert not o.exists();previous=json.loads((Q/'INTEGRATED74-SOURCE-B.json').read_text());assert previous['status']=='FAIL_STOP_READBACK_NATIVE_SOURCE'and previous['exit']==1 and 'line 30' in previous['error']
s=ast.parse((W/'tests/direct_return74/seed_integrated_sales_source_b.py').read_text());child=next(n.value.value for n in s.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='child'for t in n.targets))
a=child.index('ids={');b=child.index('def save():');child=child[:a]+"r=json.loads(out.read_text());ids=r['ids'];assert r['current']is None and r['steps']['masters']['accounts']is None and len(r['intents'])==1 and r['intents'][0]['label']=='policy'and r['intents'][0]['status']=='COMMIT_ACK_OBSERVED'\n"+child[b:]
a=child.index('assert not out.exists()');b=child.index("call('new_unbilled_account'",a)
resume=r'''assert out.exists()
identity=call('resume_identity',"SELECT jsonb_build_object('company',k.perusahaan_id,'actor',k.pengguna_id,'today',(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date,'session',session_user,'effective',current_user,'ssl',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()),'policy',(SELECT metode FROM lajur.kebijakan_biaya_stok))FROM lajur.konteks()k")
assert identity['session']==identity['effective']=='lajur_pilot_b'and identity['ssl']is True and identity['policy']=='FIFO'
t=identity['company'];day=identity['today']
readback=call('resume_readback',"SELECT jsonb_build_object('policy',(SELECT id FROM lajur.kebijakan_biaya_stok),'account_count',(SELECT count(*)FROM lajur.rekening),'journals',(SELECT count(*)FROM lajur.jurnal),'order',(SELECT count(*)FROM lajur.pemesanan44 WHERE id=%s),'shipment',(SELECT count(*)FROM lajur.pengiriman46 WHERE id=%s))",(ids['order'],ids['shipment']))
assert readback['policy']==ids['policy']and readback['account_count']==readback['journals']==readback['order']==readback['shipment']==0
for code,name,kind,normal in [('1200','Piutang','aset','debit'),('1300','Persediaan','aset','debit'),('3200','Saldo awal','ekuitas','kredit'),('4100','Penjualan','pendapatan','kredit'),('5100','Harga pokok penjualan','beban','debit'),('1100','Kas','aset','debit')]:
 call('chart_'+code,'SELECT to_jsonb(lajur.buat_rekening(%s,%s,%s,%s,NULL))',(code,name,kind,normal),True)
masters=call('masters_after_setup',"SELECT jsonb_build_object('unbilled_code','12002'::text,'accounts',(SELECT jsonb_agg(kode ORDER BY kode)FROM lajur.rekening WHERE aktif AND kode IN('1200','1300','3200','4100','5100')))")
assert masters['accounts']==['1200','1300','3200','4100','5100']
'''
child=child[:a]+resume+child[b:]
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
o.write_text(json.dumps(dict(status='INTENT_CONTINUE_SOURCE_B_WITHOUT_POLICY_REPLAY',operation=m['operation']),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],capture_output=True,text=True,timeout=100);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
z=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/integrated74-source-b.json'],capture_output=True,text=True,timeout=10);r=json.loads(z.stdout)if z.returncode==0 else dict(status='STOP_READBACK_REQUIRED');r['operation']=m['operation'];r['resume_exit']=x.returncode
if x.returncode:r['resume_error']=x.stderr[-2000:]
o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['steps','intents','ids']}));raise SystemExit(x.returncode)
