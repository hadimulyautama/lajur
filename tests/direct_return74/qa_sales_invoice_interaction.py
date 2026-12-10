"""Independent actual SQL QA: public dispatcher, one owned synthetic fixture.
No DDL, grants, role switch, direct financial SQL, clock change or unknown retry.
"""
from pathlib import Path
import json,hashlib,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';OUT=Q/'QA-INVOICE-UNBILLED74.json';assert not OUT.exists(),'Inspect existing receipt; never rerun uncertain or acknowledged writes'
m=json.loads((Q/'FIXTURE74-SOURCE73-unbilled1.json').read_text());assert m['status']=='ACTIVE_UNBILLED74_BASIC_LIFECYCLE_QA_DONE'and m['operation']=='15cb4712898f4c779f108700f5ffe64e';CID='63e654b0065c5fa0da5776ac89ab597a589f8f5a4f3a479e642216010abf0576';assert m['container']==CID
seal=json.loads((Q/'UNBILLED74-HISTORY-FIXTURE-SEAL.json').read_text());assert seal['status']=='PASS_INDEPENDENT_REVIEWED_CONSTANT_LOT_MAP_FIXTURE_ONLY'and seal['constant_body_sha256']=='97383a97800a9daaef5d9161495599eba70c20340f8c08f8e6b213e58d8a9c24'
D=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(D+['inspect',CID]))[0];assert meta['State']['Running']and meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
# Load the application's unchanged pure input normalizer in memory inside the
# lab, with its real source dependencies. No business response is fabricated.
names=['tampilan_tanggal','isian_tanggal','penawaran','penjualan_kontrak47'];sources={n:(W/'rebuild/app'/(n+'.py')).read_text()for n in names}
child=r'''from pathlib import Path
import json,sys,hashlib,uuid,types,copy
from decimal import Decimal
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
p=json.load(sys.stdin);root=Path('/var/lib/postgresql/return74-bootstrap');out=root/'qa-invoice-unbilled74.json';assert not out.exists()
pkg=types.ModuleType('qa_normalizer');pkg.__path__=[];sys.modules['qa_normalizer']=pkg
for name,source in p['normalizers'].items():
 mod=types.ModuleType('qa_normalizer.'+name);mod.__package__='qa_normalizer';sys.modules[mod.__name__]=mod;exec(compile(source,'reviewed-source/'+name+'.py','exec'),mod.__dict__)
normal=sys.modules['qa_normalizer.penjualan_kontrak47']
auth=json.loads((root/'auth.private.json').read_text());src=json.loads((root/'unbilled-source-journey.json').read_text());assert src['status']=='PASS_NATIVE_UNBILLED_SOURCE_JOURNEY_ONLY';ids=src['ids'];sj=src['steps']['proof']['source'];company=src['steps']['identity']['company'];ref=dict(kind='unbilled_delivery',document_id=ids['shipment'],version_id=sj['version'],revision=1)
r=dict(status='INTENT_INDEPENDENT_INVOICE_UNBILLED_QA',operation=p['operation'],steps={},intents=[],checks=[],normalizer_source_pins={k:hashlib.sha256(v.encode()).hexdigest()for k,v in p['normalizers'].items()},full_ci=False,beta_touched=False,http_browser_tested=False,limits=['Invoice AR and unbilled account both1200; distinct-account reclassification not tested','Synthetic same-day/no-tax/no-DP source; not DB baseline parity','No concurrent race, cutoff or final release seal'])
def save():
 out.write_text(json.dumps(r,indent=2,default=str)+'\n');print(json.dumps(r,default=str),flush=True)
def actor(who='a'):
 return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_'+who,password=auth['db_passwords']['lajur_pilot_'+who],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,autocommit=True)
def admin():return psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)
def facts():
 with admin()as c:
  c.execute('BEGIN READ ONLY');tables={}
  for(name,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
   rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall();tables[name]=dict(count=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
  journals={str(k):v for k,v in c.execute('SELECT jurnal_id,md5(jsonb_agg(to_jsonb(b)ORDER BY urutan)::text)FROM lajur.baris_jurnal b GROUP BY jurnal_id')}
  ledger={k:int(v)for k,v in c.execute('SELECT akun,sum(debit-kredit)FROM lajur.baris_jurnal WHERE perusahaan_id=%s GROUP BY akun HAVING sum(debit-kredit)<>0',(company,))}
  stock=c.execute('SELECT coalesce(sum(perubahan_jumlah),0)::text,coalesce(sum(perubahan_nilai),0)::text FROM lajur.peristiwa_stok WHERE(perusahaan_id,produk_id)=(%s,%s)',(company,ids['product'])).fetchone()
  c.execute('SELECT lajur._kontrak_lot72()');pin=c.execute("SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid='lajur._pin_instalasi_lot72()'::regprocedure").fetchone()[0];assert pin==p['constant_sha']
  result=dict(tables=tables,journals=journals,ledger=ledger,stock=stock,sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall(),functions=c.execute("SELECT md5(jsonb_agg(to_jsonb(p)ORDER BY p.oid)::text)FROM pg_proc p WHERE pronamespace='lajur'::regnamespace").fetchone()[0],registry=c.execute('SELECT lajur.registri_koreksi_pembayaran73()').fetchone()[0],lot_constant_sha=pin);c.execute('ROLLBACK');return result
def call(label,op,body,write=False):
 assert label not in r['steps'];r['current']=label
 if write:r['intents'].append(dict(label=label,operation=op,request=body['key'],command=body,status='INTENT_BEFORE_SOLE_PUBLIC_CALL'))
 save()
 try:
  with actor()as c:
   who=c.execute('SELECT session_user,current_user,k.perusahaan_id::text,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())FROM lajur.konteks()k').fetchone();assert who==('lajur_pilot_a','lajur_pilot_a',company,True)
   value=c.execute('SELECT lajur.permintaan_penjualan56(%s,%s)',(op,Jsonb(body))).fetchone()[0]
 except BaseException as e:
  r.update(status='STOP_OUTCOME_READBACK_NO_RETRY',error_type=type(e).__name__,error=str(e));save();raise
 r['steps'][label]=value;r['current']=None
 if write:assert value['kind']=='event';r['intents'][-1].update(status='COMMIT_ACK_OBSERVED',event=value['data'])
 save();return value
def reject(label,op,body,expected,write=False,who='a'):
 before=facts();r['current']=label
 if write:r['intents'].append(dict(label=label,operation=op,request=body['key'],command=body,status='INTENT_BEFORE_EXPECTED_REJECTION'))
 save()
 try:
  with actor(who)as c:c.execute('SELECT lajur.permintaan_penjualan56(%s,%s)',(op,Jsonb(body))).fetchone()
  raise AssertionError('Unexpected accepted request: '+label)
 except psycopg.Error as e:
  if e.sqlstate!=expected:r.update(status='STOP_UNEXPECTED_SQLSTATE_NO_RETRY',error_type=type(e).__name__,error=str(e));save();raise
  r['steps'][label]=dict(sqlstate=e.sqlstate,message=e.diag.message_primary)
  if write:r['intents'][-1].update(status='DEFINITE_SERVER_REJECTION',sqlstate=e.sqlstate)
 after=facts();assert before['tables']==after['tables']and before['functions']==after['functions']and before['registry']==after['registry'];r['steps'][label].update(all_business_rows_unchanged=True,before_sequences=before['sequences'],after_sequences=after['sequences']);r['current']=None;save()
def position(label,q,stockq,stockv):
 with actor()as c:
  if Decimal(q)>0:
   result=c.execute("SELECT lajur.permintaan_penjualan56('rincian_sumber_tagihan53',%s)",(Jsonb(dict(ids=[sj['version']])),)).fetchone()[0];row,=result['data']['pengiriman'];assert Decimal(row['jumlah_tersisa'])==Decimal(q)and row['neto_tersisa_minor']==int(Decimal(q)*20000)and row['ppn_tersisa_minor']==0
  else:
   try:c.execute("SELECT lajur.permintaan_penjualan56('rincian_sumber_tagihan53',%s)",(Jsonb(dict(ids=[sj['version']])),)).fetchone();raise AssertionError('Exhausted source remains billable')
   except psycopg.Error as e:assert e.sqlstate=='P0003';result=dict(unavailable=e.sqlstate,message=e.diag.message_primary)
  stock=c.execute('SELECT coalesce(sum(perubahan_jumlah),0)::text,coalesce(sum(perubahan_nilai),0)::text FROM lajur.peristiwa_stok WHERE(perusahaan_id,produk_id)=(%s,%s)',(company,ids['product'])).fetchone();assert Decimal(stock[0])==Decimal(stockq)and int(stock[1])==stockv
 r['steps'][label]=dict(remaining=q,stock=stock,public_source=result);save()
def acknowledged_replay(label,op,command,ack):
 before=facts();replay=call(label,op,command,True);assert replay==ack;assert facts()==before;r['checks'].append(label+'-no-new-rows-or-sequence');save()
def invoice_position(label,rootid,remaining):
 result=call(label,'posisi_tagihan47',dict(akar=rootid));v=result['data'];assert(v['total_minor'],v['sisa_minor'],v['kredit_minor'])==(120000,remaining,0);assert len(v['item'])==1 and Decimal(v['item'][0]['jumlah'])==6;return v
def preview_oracle(label,op,body,net,cost):
 x=call(label,op,body);s=x['data']['snapshot'];assert s['total_minor']==net and s['total_hpp_minor']==cost;assert sum(int(v['debit'])-int(v['kredit'])for v in s['expected_jurnal']['catat'])==0;return x
save()
try:
 with actor()as c:
  day=c.execute("SELECT(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date::text").fetchone()[0]
  for sig in['lajur.pratinjau_retur47(uuid,uuid,jsonb)','lajur.pratinjau_retur_sumber74(jsonb,uuid,jsonb)','lajur.simpan_retur_sumber74(jsonb,uuid,uuid,jsonb,text)']:
   assert c.execute('SELECT has_function_privilege(current_user,%s,\'EXECUTE\')',(sig,)).fetchone()==(False,)
 r['before']=facts();baseline=r['before'];save();position('initial',10,0,0)
 raw=normal.normalize_return(dict(tanggal=day,alasan='Retur pembanding interaksi tagihan',akun_kredit='',referensi_pajak='',tanggal_pajak='',dokumen_pajak_sah=False,item=[dict(sumber=sj['registered_source'],jumlah='4',gudang=ids['warehouse'],kondisi='layak_jual')]))
 ret=dict(source=ref,akar=str(uuid.uuid4()),raw=raw);pv=preview_oracle('unbilled_create_preview','pratinjau_retur_sumber74',ret,80000,52000);ret.update(key=str(uuid.uuid4()),fp=pv['data']['fingerprint']);created=call('unbilled_create','simpan_retur_sumber74',ret,True);position('after_unbilled4',6,4,52000);acknowledged_replay('unbilled_create_replay','simpan_retur_sumber74',ret,created)
 # Same shape and source snapshots as values_from_shipments, then the actual
 # unchanged normalize_invoice. No fabricated source price, ratio or tax.
 sources=call('invoice_source','rincian_sumber_tagihan53',dict(ids=[sj['version']]))['data'];source,=sources['pengiriman'];order=sources['pesanan']['snapshot']['isian'];row=copy.deepcopy(source['isian_item']);iid=str(uuid.uuid4());row.update(id=iid,jumlah='6');tax=(source['snapshot'].get('pajak47')or{}).get('pajak')or{};row['versi_ppn']=tax.get('versi_id','')
 invoice_raw={k:copy.deepcopy(order[k])for k in normal.commercial.HEADER if k!='item'};invoice_raw.update(mode='dari_pengiriman',gudang='',tanggal=max(day,source['tanggal']),jatuh_tempo=max(day,source['jatuh_tempo']),akun_piutang='1200',item=[row],akun_pendapatan=[dict(item=iid,akun=source['akun_pendapatan'])],sumber=[dict(item=iid,pengiriman=source['id'],jumlah='6')],alokasi_dp=[],tanggal_pajak='',kejadian_pajak='',alasan_penyesuaian='');invoice_raw=normal.normalize_invoice(invoice_raw)
 invoice=dict(akar=str(uuid.uuid4()),revisi=0,raw=invoice_raw);ipv=call('invoice6_preview','pratinjau_tagihan47',invoice);isnap=ipv['data']['snapshot'];assert isnap['neto_minor']==isnap['total_minor']==120000 and isnap['total_hpp_minor']==0;assert isnap['gerakan_biaya']==[] and isnap['expected_jurnal']['catat']==[] and isnap['expected_jurnal']['harga']==[]
 before_invoice=facts();invoice.update(key=str(uuid.uuid4()),fp=ipv['data']['fingerprint']);iack=call('invoice6','simpan_tagihan47',invoice,True);after_invoice=facts();assert after_invoice['stock']==before_invoice['stock']and after_invoice['ledger']==before_invoice['ledger']and after_invoice['tables']['baris_jurnal']==before_invoice['tables']['baris_jurnal'];r['checks'].append('invoice6-reclassification-netzero-no-second-stock-hpp-revenue');r['invoice_id']=invoice['akar'];save();position('after_invoice6',0,4,52000);invoice_position('invoice_position_initial',invoice['akar'],120000);acknowledged_replay('invoice6_replay','simpan_tagihan47',invoice,iack)
 invalid_raw=copy.deepcopy(raw);invalid_raw['item'][0]['jumlah']='5';bad=dict(source=ref,akar=ret['akar'],revisi=1,aksi='ubah',raw=invalid_raw);reject('increase_return5_preview_rejected','pratinjau_koreksi_retur_sumber74',bad,'P0003');bad.update(key=str(uuid.uuid4()),fp=pv['data']['fingerprint']);reject('increase_return5_writer_rejected','simpan_koreksi_retur_sumber74',bad,'P0003',True)
 edit_raw=copy.deepcopy(raw);edit_raw['item'][0]['jumlah']='2';edit_raw['alasan']='Perbaikan dua unit pada retur interaksi';edit=dict(source=ref,akar=ret['akar'],revisi=1,aksi='ubah',raw=edit_raw);epv=preview_oracle('unbilled_edit2_preview','pratinjau_koreksi_retur_sumber74',edit,40000,26000);edit.update(key=str(uuid.uuid4()),fp=epv['data']['fingerprint']);eack=call('unbilled_edit2','simpan_koreksi_retur_sumber74',edit,True);position('after_unbilled_edit2',2,2,26000);invoice_position('invoice_after_unbilled_edit',invoice['akar'],120000);acknowledged_replay('unbilled_edit_replay','simpan_koreksi_retur_sumber74',edit,eack)
 deletion=dict(source=ref,akar=ret['akar'],revisi=2,aksi='hapus',raw=dict(edit_raw,alasan='Dokumen retur interaksi salah catat'));dpv=preview_oracle('unbilled_delete_preview','pratinjau_koreksi_retur_sumber74',deletion,0,0);deletion.update(key=str(uuid.uuid4()),fp=dpv['data']['fingerprint']);dack=call('unbilled_delete','simpan_koreksi_retur_sumber74',deletion,True);position('after_unbilled_delete',4,0,0);invoice_position('invoice_after_unbilled_delete',invoice['akar'],120000);acknowledged_replay('unbilled_delete_replay','simpan_koreksi_retur_sumber74',deletion,dack)
 r['after_typed_cycle']=facts();assert r['after_typed_cycle']['ledger']==baseline['ledger'];save()
 # Positive legacy dispatcher/wrapper path on the new native invoice.
 invoice_return=dict(tagihan=invoice['akar'],akar=str(uuid.uuid4()),raw=dict(raw,alasan='Retur satu kg dari tagihan',item=[dict(raw['item'][0],jumlah='1')]))
 lpv=preview_oracle('invoice_return1_preview','pratinjau_retur47',invoice_return,20000,13000);invoice_return.update(key=str(uuid.uuid4()),fp=lpv['data']['fingerprint']);lack=call('invoice_return1','simpan_retur47',invoice_return,True);position('after_invoice_return1',4,1,13000);invoice_position('invoice_position_return1',invoice['akar'],100000);acknowledged_replay('invoice_return1_replay','simpan_retur47',invoice_return,lack)
 legacy_edit=dict(tagihan=invoice['akar'],akar=invoice_return['akar'],revisi=1,aksi='ubah',raw=dict(invoice_return['raw'],alasan='Perbaikan setengah kg',item=[dict(raw['item'][0],jumlah='0.5')]));lpv2=preview_oracle('invoice_return_half_preview','pratinjau_koreksi_retur47',legacy_edit,10000,6500);legacy_edit.update(key=str(uuid.uuid4()),fp=lpv2['data']['fingerprint']);leack=call('invoice_return_half','simpan_koreksi_retur47',legacy_edit,True);position('after_invoice_return_half',4,'0.5',6500);invoice_position('invoice_position_half',invoice['akar'],110000)
 legacy_delete=dict(tagihan=invoice['akar'],akar=invoice_return['akar'],revisi=2,aksi='hapus',raw=dict(legacy_edit['raw'],alasan='Retur tagihan uji dibatalkan'));ldpv=preview_oracle('invoice_return_delete_preview','pratinjau_koreksi_retur47',legacy_delete,0,0);legacy_delete.update(key=str(uuid.uuid4()),fp=ldpv['data']['fingerprint']);ldack=call('invoice_return_delete','simpan_koreksi_retur47',legacy_delete,True);position('after_invoice_return_delete',4,0,0);invoice_position('invoice_position_final',invoice['akar'],120000);acknowledged_replay('invoice_return_delete_replay','simpan_koreksi_retur47',legacy_delete,ldack)
 reject('other_tenant_invoice_preview_denied','pratinjau_retur47',dict(tagihan=invoice['akar'],akar=str(uuid.uuid4()),raw=invoice_return['raw']),'P0002',False,'b')
 with admin()as c:
  c.execute('BEGIN READ ONLY');events=c.execute('SELECT id,akar_id,jenis,revisi,aksi FROM lajur.peristiwa_penjualan47 WHERE akar_id=ANY(%s::uuid[])ORDER BY akar_id,revisi',([ret['akar'],invoice['akar'],invoice_return['akar']],)).fetchall();assert len(events)==7
  for e in events:
   if str(e[1])==invoice_return['akar']:
    h=c.execute('SELECT pengiriman46_versi_id,akun_belum_tagih,kurang_belum_tagih_minor FROM lajur.retur_penjualan47 WHERE peristiwa_id=%s',(e[0],)).fetchone();assert h==(None,None,0)
    assert c.execute('SELECT NOT EXISTS(SELECT FROM lajur.item_retur_penjualan47 WHERE peristiwa_id=%s AND(pengiriman46_versi_id IS NOT NULL OR kurang_belum_tagih_minor<>0))',(e[0],)).fetchone()==(True,)
  assert c.execute('SELECT NOT EXISTS(SELECT FROM lajur.baris_jurnal b JOIN lajur.kaki_jurnal_penjualan47 k ON(k.perusahaan_id,k.jurnal_id)=(b.perusahaan_id,b.jurnal_id)WHERE k.peristiwa_id=ANY(%s::uuid[])GROUP BY b.jurnal_id HAVING sum(b.debit-b.kredit)<>0)',([x[0]for x in events],)).fetchone()==(True,);r['events']=[[str(v)for v in x]for x in events];c.execute('ROLLBACK')
 final=facts();assert all(final['journals'][k]==v for k,v in baseline['journals'].items());assert final['ledger']==baseline['ledger']and final['stock']==baseline['stock'];assert final['functions']==baseline['functions']and final['registry']==baseline['registry'];r['after']=final;r['checks']+=['quota10-return4-invoice6-zero','increase5-preview-and-writer-denied-no-row-mutation','return-edit2-opens2-delete-opens4-invoice6-unchanged','invoice-return1-half-delete-positive-old-wrappers-new-fields-default','all-old-journal-rows-immutable-new-journals-balanced','final-netGL-stock-restored-invoiceAR120000-unbilled80000','helpers-private-cross-tenant-denied'];r['status']='PASS_ACTUAL_SQL_INVOICE_UNBILLED_INTERACTION_AND_INVOICE_WRAPPER_LIFECYCLE';save()
except BaseException as e:
 r.update(status='FAIL_STOP_INDEPENDENT_INTERACTION_NO_RETRY',error_type=type(e).__name__,error=str(e));save()
 try:r['failure_readback']=facts();save()
 except BaseException as x:r['failure_readback_error']=str(x);save()
 raise
'''
OUT.write_text(json.dumps(dict(status='INTENT_BEFORE_OWNED_INDEPENDENT_QA',operation=m['operation'],full_ci=False,beta_touched=False),indent=2)+'\n')
payload=dict(operation=m['operation'],constant_sha=seal['constant_body_sha256'],normalizers=sources)
with OUT.with_suffix('.stderr.log').open('w')as err,OUT.with_suffix('.stdout.log').open('w')as log:
 process=subprocess.Popen(D+['exec','-i','-u','postgres',CID,'/usr/local/bin/python','-B','-c',child],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,text=True)
 process.stdin.write(json.dumps(payload));process.stdin.close()
 for line in process.stdout:
  log.write(line);log.flush();report=json.loads(line);OUT.write_text(json.dumps(report,indent=2,default=str)+'\n')
 result=process.wait()
r=json.loads(OUT.read_text());print(json.dumps(dict(status=r['status'],operation=r['operation'],steps=len(r.get('steps',{})),error_type=r.get('error_type'),error=r.get('error'))));raise SystemExit(result)
