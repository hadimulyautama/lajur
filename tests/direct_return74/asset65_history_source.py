"""New genuine-role purchase65 source for historical schedule QA; no seed/journal SQL.
All asset/recognition facts are produced by the public purchase and register APIs.
"""
from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION';o=Q/'ASSET74-HISTORY-SOURCE.json';assert not o.exists()
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''from pathlib import Path
import json,sys,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
root=Path('/var/lib/postgresql/return74-bootstrap');out=root/'asset65-history-source.json';assert not out.exists();a=json.loads((root/'auth.private.json').read_text());day='2026-10-01'
ids={n:str(uuid.uuid4())for n in ['supplier','document','order_event','order_request','item','receipt','receipt_request','unit_a','unit_b','recognition','recognition_request']}
r=dict(status='INTENT_NEW_ASSET65_HISTORICAL_SOURCE',ids=ids,steps={},current=None,intents=[],business_day=day,full_ci=False,beta_touched=False,seed_metadata=False)
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
c=psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',user='lajur_pilot_b',password=a['db_passwords']['lajur_pilot_b'],dbname='postgres',sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',autocommit=True)
def call(label,q,args=(),write=False):
 assert label not in r['steps'];r['current']=label
 if write:r['intents'].append(dict(label=label,state='BEFORE_ONE_CALL',query=q,args=[x.obj if isinstance(x,Jsonb)else x for x in args]))
 save()
 try:v=c.execute(q,args).fetchone()[0]
 except BaseException as e:r.update(status='STOP_READBACK_SOURCE_REQUIRED',error_type=type(e).__name__,error=str(e));save();raise
 r['steps'][label]=v;r['current']=None
 if write:r['intents'][-1].update(state='COMMIT_ACK_OBSERVED',result=v)
 save();return v
def ledger(label):return call(label,"SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'gl',(SELECT jsonb_object_agg(akun,n::text)FROM(SELECT akun,sum(debit::numeric-kredit::numeric)n FROM lajur.baris_jurnal GROUP BY akun)x),'balanced',NOT EXISTS(SELECT FROM lajur.baris_jurnal GROUP BY jurnal_id HAVING sum(debit)<>sum(kredit)))")
save()
try:
 identity=call('identity',"SELECT jsonb_build_object('company',k.perusahaan_id,'actor',k.pengguna_id,'session',session_user,'current',current_user,'tls',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()))FROM lajur.konteks()k");assert identity['session']==identity['current']=='lajur_pilot_b'and identity['tls']is True
 before=ledger('before');assert before['balanced'];r['company']=identity['company'];r['actor']=identity['actor'];save()
 existing=call('account_preflight',"SELECT coalesce(jsonb_agg(kode),'[]')FROM lajur.rekening WHERE kode=ANY(ARRAY['1400','1700','1790','2100','6100','4900'])");assert existing==[]
 for code,name,kind,normal in [('1400','Uang muka pemasok','aset','debit'),('1700','Aset tetap','aset','debit'),('1790','Akumulasi penyusutan','aset','kredit'),('2100','Utang pemasok','liabilitas','kredit'),('6100','Beban penyusutan','beban','debit'),('4900','Laba pelepasan aset','pendapatan','kredit')]:
  call('account_'+code,'SELECT to_jsonb(lajur.buat_rekening(%s,%s,%s,%s,NULL))',(code,name,kind,normal),True)
 call('supplier','SELECT to_jsonb(lajur.simpan_kontak('+','.join(['%s']*11)+'))',(ids['supplier'],0,['pemasok'],'Pemasok aset pengujian','Perusahaan sintetis','aset@fixture.invalid','','Lokasi contoh',Jsonb({}),'',True),True)
 raw=dict(pemasok=ids['supplier'],tanggal=day,berlaku_sampai='',nomor_pemasok='',termin='',referensi='Sumber65 pengujian historis',pesan='',item=[dict(id=ids['item'],produk='',nama='Mesin pengujian historis',jenis='Mesin',merek='',model='',spesifikasi='',deskripsi='',jumlah='2',satuan='unit',harga='100000000')])
 call('order','SELECT to_jsonb(lajur.simpan_dokumen_pembelian65(%s,%s,%s,0,\'buat\',\'pesanan\',%s,NULL,\'\'))',(ids['document'],ids['order_event'],ids['order_request'],Jsonb(raw)),True)
 receipt=dict(tanggal=day,tanggal_penguasaan=day,nomor_bukti='TERIMA-'+ids['receipt'][:12],referensi='Penerimaan65 sintetis',penguasaan='terverifikasi',unit=[dict(id=ids[n],item=ids['item'],jumlah='1',serial='HIST-'+n,lokasi='Lokasi uji')for n in ['unit_a','unit_b']])
 call('receipt','SELECT to_jsonb(lajur.simpan_penerimaan_pembelian65(%s,%s,%s,1,0,\'catat\',%s))',(ids['document'],ids['receipt'],ids['receipt_request'],Jsonb(receipt)),True)
 assert ledger('before_recognition')==before
 data=dict(tanggal=day,tanggal_tagihan=day,nomor_tagihan='INV-'+ids['document'][:12],penerimaan=ids['receipt'],scope_pajak='tanpa_ppn_biaya_bunga',biaya='0',bunga='0',akun_utang='2100',akun_dp='1400',item=[dict(id=ids['item'],harga='100000000',akun_aset='1700')],bukti='Pengakuan65 untuk fixture historis '+ids['recognition'][:8])
 preview=call('recognition_preview',"SELECT jsonb_build_object('fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'))FROM(SELECT lajur.pratinjau_keuangan_pembelian65(%s,%s,'akui',%s,NULL)s)x",(ids['document'],ids['recognition'],Jsonb(data)))
 call('recognition','SELECT to_jsonb(lajur.simpan_keuangan_pembelian65(%s,%s,%s,\'akui\',%s,NULL,%s))',(ids['document'],ids['recognition'],ids['recognition_request'],Jsonb(data),preview['fingerprint']),True)
 assets=call('units',"SELECT jsonb_agg(jsonb_build_object('asset_id',i.aset_id,'acquisition_id',i.perolehan_id,'unit_id',i.unit_id,'recognition_id',u.pengakuan_anak,'value_minor',u.basis,'asset',to_jsonb(a))ORDER BY i.unit_id)FROM lajur.identitas_unit_pembelian65 i JOIN lajur.pengakuan_unit_pembelian65 u ON(u.perusahaan_id,u.dokumen_id,u.unit_id)=(i.perusahaan_id,i.dokumen_id,i.unit_id)JOIN lajur.aset_register a ON(a.perusahaan_id,a.id)=(i.perusahaan_id,i.aset_id)WHERE i.dokumen_id=%s",(ids['document'],))
 assert len(assets)==2 and all(x['value_minor']==10000000000 for x in assets);r['assets']=assets;save()
 for index,item in enumerate(assets):
  asset=item['asset_id'];profile=dict(akun_aset='1700',akun_dp='1400',akun_utang='2100',akun_beban='6100',akun_akumulasi='1790',referensi='Akun penyusutan fixture historis')
  call('profile_'+str(index),'SELECT to_jsonb(lajur.simpan_profil_akun_aset62(%s,%s,1,%s))',(asset,str(uuid.uuid4()),Jsonb(profile)),True)
  row=call('asset_before_'+str(index),'SELECT to_jsonb(a)FROM lajur.aset_register a WHERE id=%s',(asset,));info={k:row[k]for k in ['nomor','nama','kategori','catatan']};info['mode']='dengan'
  call('mode_'+str(index),'SELECT to_jsonb(lajur.simpan_aset_register62(%s,%s,%s,\'ubah_info\',%s))',(asset,row['revisi'],str(uuid.uuid4()),Jsonb(info)),True)
  row=call('asset_after_mode_'+str(index),'SELECT to_jsonb(a)FROM lajur.aset_register a WHERE id=%s',(asset,))
  call('ready_'+str(index),'SELECT to_jsonb(lajur.simpan_aset_register62(%s,%s,%s,\'catat_siap\',%s))',(asset,row['revisi'],str(uuid.uuid4()),Jsonb(dict(tanggal=day))),True)
 after=ledger('after');assert after['journals']==before['journals']+2 and after['stock']==before['stock']and after['balanced'];assert int(after['gl']['1700'])==20000000000 and int(after['gl']['2100'])==-20000000000
 r.update(status='PASS_NEW_PUBLIC_ASSET65_TWO_UNITS_READY_FOR_METADATA_FIXTURE',current=None,source_day=day,ready_day=day,basis_minor=10000000000,residual_minor=400000000,months=96,accounts=dict(asset='1700',accumulation='1790',expense='6100',gain='4900',payable='2100',advance='1400'),limits=['Historical schedule not seeded','No depreciation or return yet','No hosted data']);save();print(json.dumps(r,default=str))
except BaseException as e:r.update(status='FAIL_STOP_RECONCILE_ASSET65_SOURCE',error_type=type(e).__name__,error=str(e));save();raise
finally:c.close()
'''
o.write_text(json.dumps(dict(status='INTENT_PUBLIC_ASSET65_SOURCE',operation=m['operation']),indent=2)+'\n');x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],capture_output=True,text=True,timeout=115);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
z=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/asset65-history-source.json'],capture_output=True,text=True,timeout=10);r=json.loads(z.stdout)if z.returncode==0 else dict(status='STOP_READBACK_REQUIRED',error=x.stderr[-1600:]);r.update(operation=m['operation'],exit=x.returncode);o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['steps','intents','assets']}));raise SystemExit(x.returncode)
