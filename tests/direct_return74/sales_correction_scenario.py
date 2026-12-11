"""Genuine typed Ubah/Hapus and atomic failure, one owned synthetic fixture.
The sole fault is reversible COST metadata drift of an exact private helper;
checker, ACL, roles and all business rules remain enabled. Never a Beta test.
"""
from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';o=Q/'UNBILLED74-CORRECTION-SCENARIO.json';assert not o.exists()
mp=Q/'FIXTURE74-SOURCE73-unbilled1.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_UNBILLED74_HISTORY_REVIEWED_READY'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''from pathlib import Path
import sys,json,hashlib,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
root=Path('/var/lib/postgresql/return74-bootstrap');out=root/'unbilled-correction-scenario.json';assert not out.exists();auth=json.loads((root/'auth.private.json').read_text())
source=json.loads((root/'unbilled-source-journey.json').read_text());created=json.loads((root/'unbilled-native-create-sealed-resume.json').read_text());assert created['status']=='PASS_TYPED_NATIVE_RETURN_CREATE_AFTER_REVIEWED_SEAL_SQL_ONLY'
ids=source['ids'];sj=source['steps']['proof']['source'];ref=created['command']['source'];doc=created['command']['akar'];r=dict(status='INTENT_TYPED_CORRECTION_SCENARIO',source=ref,document_id=doc,steps={},intents=[],checks=[],full_ci=False,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def admin():return psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)
def actor(who='a'):return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_'+who,password=auth['db_passwords']['lajur_pilot_'+who],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,autocommit=True)
def facts(c):
 tables={}
 for(name,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  values=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall();tables[name]=hashlib.sha256(json.dumps(values,separators=(',',':')).encode()).hexdigest()
 return dict(tables=tables,sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall())
def call(label,op,body,write=False,who='a'):
 assert label not in r['steps'];r['current']=label
 if write:r['intents'].append(dict(label=label,status='INTENT_BEFORE_SOLE_PUBLIC_CALL',key=body['key']))
 save()
 try:
  with actor(who)as c:value=c.execute('SELECT lajur.permintaan_penjualan56(%s,%s)',(op,Jsonb(body))).fetchone()[0]
 except BaseException as e:r.update(status='STOP_READBACK_BEFORE_ANY_WRITE_RETRY',error_type=type(e).__name__,error=str(e));save();raise
 r['steps'][label]=value;r['current']=None
 if write:r['intents'][-1].update(status='COMMIT_ACK_OBSERVED',event=value['data'])
 save();return value

def position(label,quantity,value,available,net):
 with actor()as c:
  stock=c.execute('SELECT sum(perubahan_jumlah)::text,sum(perubahan_nilai)::text FROM lajur.peristiwa_stok WHERE produk_id=%s',(ids['product'],)).fetchone()
  detail=c.execute("SELECT lajur.permintaan_penjualan56('rincian_sumber_tagihan53',%s)",(Jsonb(dict(ids=[sj['version']])),)).fetchone()[0];item,=detail['data']['pengiriman']
  assert float(stock[0])==quantity and int(stock[1])==value
  assert(item['jumlah_tersisa'],item['neto_tersisa_minor'],item['ppn_tersisa_minor'])==(str(available),net,0)
 r['steps'][label]=dict(stock=stock,quantity_available=available,net_available=net);save()

save()
try:
 with admin()as c:
  c.execute('BEGIN READ ONLY');before=facts(c);old_journals={str(k):v for k,v in c.execute("SELECT jurnal_id,md5(jsonb_agg(to_jsonb(b)ORDER BY urutan)::text)FROM lajur.baris_jurnal b GROUP BY jurnal_id")};old_frontier=c.execute('SELECT lajur._frontier_pesanan54(%s,%s)',(source['steps']['identity']['company'],ids['order'])).fetchone()[0];c.execute('ROLLBACK');r['before']=before;save()
 raw=dict(created['command']['raw'],alasan='Perbaikan jumlah kembali',item=[dict(created['command']['raw']['item'][0],jumlah='2')])
 edit=dict(source=ref,akar=doc,revisi=1,aksi='ubah',raw=raw)
 preview=call('edit_preview','pratinjau_koreksi_retur_sumber74',edit);snap=preview['data']['snapshot'];assert(snap['total_minor'],snap['total_hpp_minor'],snap['kurang_belum_tagih_minor'])==(40000,26000,40000)
 edit.update(key=str(uuid.uuid4()),fp=preview['data']['fingerprint']);r['edit_command']=edit;save()
 # Deliberately drift only COST in this owned fixture to exercise a failure
 # after inverse+replacement are staged. No trigger/check or privilege is off.
 sig='lajur._snapshot_koreksi_retur_inti74(uuid,uuid,uuid,integer,text,jsonb,uuid,bigint,bigint,bigint,text)';changed=False
 with admin()as c:
  attrs=c.execute('SELECT to_jsonb(p)FROM pg_proc p WHERE oid=to_regprocedure(%s)',(sig,)).fetchone()[0];assert attrs['procost']==100 and attrs['prosecdef']is False
  negative_before=facts(c);r['fault_metadata']=dict(signature=sig,from_cost=100,to_cost=101);r['status']='BEFORE_CONTROLLED_COST_DRIFT';save()
  try:
   c.execute('ALTER FUNCTION '+sig+' COST 101');changed=True
   r['intents'].append(dict(label='edit_deferred_fault',status='INTENT_BEFORE_SOLE_PUBLIC_CALL',key=edit['key']));save()
   try:
    with actor()as a:a.execute("SELECT lajur.permintaan_penjualan56('simpan_koreksi_retur_sumber74',%s)",(Jsonb(edit),)).fetchone()
    raise AssertionError('Source pin drift did not reject the correction')
   except psycopg.Error as e:
    assert e.sqlstate=='23514'and 'Pin sumber lot'in e.diag.message_primary,(e.sqlstate,e.diag.message_primary)
    r['intents'][-1].update(status='DEFINITE_DEFERRED_PIN_REJECTION',sqlstate=e.sqlstate);save()
  finally:
   if changed:
    now=c.execute('SELECT to_jsonb(p)FROM pg_proc p WHERE oid=to_regprocedure(%s)',(sig,)).fetchone()[0];assert now==dict(attrs,procost=101)
    c.execute('ALTER FUNCTION '+sig+' COST 100');assert c.execute('SELECT to_jsonb(p)FROM pg_proc p WHERE oid=to_regprocedure(%s)',(sig,)).fetchone()[0]==attrs
    r['fault_metadata']['restored_exact']=True;save()
  negative_after=facts(c);assert negative_before['tables']==negative_after['tables'];assert c.execute('SELECT count(*)FROM lajur.peristiwa_penjualan47 WHERE permintaan_id=%s',(edit['key'],)).fetchone()==(0,)
  c.execute('SELECT lajur._kontrak_lot72()');r['deferred_rejection']=dict(all_business_rows_unchanged=True,no_event=True,before_sequences=negative_before['sequences'],after_sequences=negative_after['sequences']);r['checks'].append('deferred-failure-rolls-back-inverse-replacement-stock-lots-audit-no-sequence-reset');save()
 # The rejection was definite and read back. Resume that key exactly once.
 ack=call('edit','simpan_koreksi_retur_sumber74',edit,True);assert ack['kind']=='event'
 position('after_edit',2,26000,8,160000)
 replay=call('edit_replay','simpan_koreksi_retur_sumber74',edit,True);assert replay==ack
 with admin()as c:
  new_frontier=c.execute('SELECT lajur._frontier_pesanan54(%s,%s)',(source['steps']['identity']['company'],ids['order'])).fetchone()[0];assert new_frontier>old_frontier;r['edit_frontier']=new_frontier
  safe_before=facts(c)
 try:
  with actor()as c:c.execute("SELECT lajur.permintaan_penjualan56('simpan_koreksi_retur_sumber74',%s)",(Jsonb(dict(edit,key=str(uuid.uuid4()))),))
  raise AssertionError('Stale revision accepted')
 except psycopg.Error as e:assert e.sqlstate=='P0003'
 with admin()as c:assert facts(c)==safe_before
 delete=dict(source=ref,akar=doc,revisi=2,aksi='hapus',raw=dict(raw,alasan='Transaksi kembali ternyata salah catat'))
 p=call('delete_preview','pratinjau_koreksi_retur_sumber74',delete);assert p['data']['snapshot']['item']==[]and p['data']['snapshot']['kurang_belum_tagih_minor']==0
 delete.update(key=str(uuid.uuid4()),fp=p['data']['fingerprint']);r['delete_command']=delete;save()
 deleted=call('delete','simpan_koreksi_retur_sumber74',delete,True);assert deleted['kind']=='event'
 position('after_delete',0,0,10,200000)
 assert call('delete_replay','simpan_koreksi_retur_sumber74',delete,True)==deleted
 assert call('old_edit_replay_after_delete','simpan_koreksi_retur_sumber74',edit,True)==ack
 assert call('old_create_replay_after_delete','simpan_retur_sumber74',created['command'],True)['data']==created['event']
 with admin()as c:
  c.execute('BEGIN READ ONLY');actual={str(k):v for k,v in c.execute("SELECT jurnal_id,md5(jsonb_agg(to_jsonb(b)ORDER BY urutan)::text)FROM lajur.baris_jurnal b GROUP BY jurnal_id")};assert all(actual[k]==v for k,v in old_journals.items())and len(actual)==len(old_journals)+3
  events=c.execute('SELECT id,revisi,aksi,ordinal FROM lajur.peristiwa_penjualan47 WHERE akar_id=%s ORDER BY revisi',(doc,)).fetchall();assert[tuple(x[1:3])for x in events]==[(1,'buat'),(2,'ubah'),(3,'hapus')]
  h=c.execute('SELECT pengiriman46_versi_id,neto_minor,ppn_minor,total_minor,hpp_minor,kurang_belum_tagih_minor,kurang_piutang_minor,kredit_pelanggan_minor FROM lajur.retur_penjualan47 WHERE peristiwa_id=%s',(deleted['data'],)).fetchone();assert str(h[0])==sj['version']and all(v==0 for v in h[1:])
  assert c.execute('SELECT count(*)FROM lajur.item_retur_penjualan47 WHERE peristiwa_id=%s',(deleted['data'],)).fetchone()==(0,)
  final_frontier=c.execute('SELECT lajur._frontier_pesanan54(%s,%s)',(source['steps']['identity']['company'],ids['order'])).fetchone()[0];assert final_frontier>new_frontier
  assert c.execute('SELECT NOT EXISTS(SELECT FROM lajur.baris_jurnal b JOIN lajur.kaki_jurnal_penjualan47 k ON(k.perusahaan_id,k.jurnal_id)=(b.perusahaan_id,b.jurnal_id)WHERE k.peristiwa_id=ANY(%s::uuid[])GROUP BY b.jurnal_id HAVING sum(b.debit-b.kredit)<>0)',([x[0]for x in events],)).fetchone()==(True,)
  r['events']=[list(map(str,x))for x in events];r['final_frontier']=final_frontier;r['after']=facts(c);c.execute('ROLLBACK')
 r.update(status='PASS_TYPED_UNBILLED_CORRECTION_DELETE_REPLAY_AND_DEFERRED_ROLLBACK_SQL_ONLY',checks=r['checks']+['edit-4-to-2-cost-and-current-capacity','delete-tombstone-retains-source-zero-items','frontier-includes-edit-delete','all-old-journals-intact-three-new-balanced-journals','stale-revision-no-mutation','old-create-edit-replay-after-delete-no-new-event'],limitations=['No HTTP/browser UI or Beta','No concurrent race or cutoff test yet','No actual invoice-capacity interaction or legacy parity yet','No tax-DP graph or final74 seal']);save();print(json.dumps(r,default=str))
except BaseException as e:r.update(status='FAIL_STOP_CORRECTION_READBACK_NO_RETRY',error_type=type(e).__name__,error=str(e));save();raise
'''
o.write_text(json.dumps(dict(status='INTENT_TYPED_CORRECTION_QA',operation=m['operation']),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],capture_output=True,text=True,timeout=120)
o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
if x.returncode:
 y=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/unbilled-correction-scenario.json'],capture_output=True,text=True,timeout=15);r=json.loads(y.stdout)if y.returncode==0 else dict(status='FAIL_STOP_READBACK_UNAVAILABLE',error=x.stderr[-2400:])
else:r=json.loads(x.stdout)
r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ('before','after','steps','edit_command','delete_command')}))
if r['status']=='PASS_TYPED_UNBILLED_CORRECTION_DELETE_REPLAY_AND_DEFERRED_ROLLBACK_SQL_ONLY':m.update(status='ACTIVE_UNBILLED74_BASIC_LIFECYCLE_QA_DONE',correction_receipt=o.name);mp.write_text(json.dumps(m,indent=2)+'\n')
raise SystemExit(x.returncode)
