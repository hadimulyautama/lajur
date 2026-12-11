"""QA-only draft: source-coupled supplier/Sales DP budget checks.
Root must review before running. One owned synthetic integrated2 lab, genuine
public entry points, no private business call, grant, tax creation or write retry.
Missing B accounts/tax => read-only HOLD before any new order/DP is attempted.
"""
from pathlib import Path
import argparse,hashlib,json,subprocess,re
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74'
p=argparse.ArgumentParser();p.add_argument('--receipt-tag',default='1');args=p.parse_args()
assert re.fullmatch(r'[a-z0-9-]{1,24}',args.receipt_tag)
mp=Q/'FIXTURE74-SOURCE73-integrated2.json';m=json.loads(mp.read_text())
assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION'
source_path=Q/'INTEGRATED74-SOURCE-B-RESUME.json';source=json.loads(source_path.read_text())
assert source['status']=='PASS_NATIVE_UNBILLED_SOURCE_JOURNEY_ONLY'and source['operation']==m['operation']
final=json.loads((Q/'INTEGRATED74-FINAL-APPLY.json').read_text());assert final['status']=='PASS_OWNED_FINAL_DELTA_APPLY'and final['operation']==m['operation']
bridge=(W/'backend/migrations/0074_dp_budget_bridge.sql').read_text()
body_rows=json.loads(bridge.split('$payload_return74$')[1]);assert len(body_rows)==2
functions={r['signature']:hashlib.sha256(r['new'].encode()).hexdigest()for r in body_rows}
o=Q/('NATIVE74-DP-BUDGET-DELTA-'+args.receipt_tag+'.json');assert not o.exists(),'Read prior result; do not repeat uncertain operations'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0]
assert meta['Id']==m['container']and meta['Config']['Labels']['lajur.owner']=='root'and meta['Config']['Labels']['lajur.operation']==m['operation']
assert meta['Config']['Labels']['lajur.fixture']=='synthetic'and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
child=r'''from pathlib import Path
import copy,hashlib,json,sys,uuid
from decimal import Decimal
from fractions import Fraction
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
p=json.load(sys.stdin);root=Path('/var/lib/postgresql/return74-bootstrap');out=root/('native-dp-budget74-'+p['tag']+'.json');assert not out.exists()
auth=json.loads((root/'auth.private.json').read_text());source=p['source'];company_b=source['steps']['identity']['company']
r=dict(status='INTENT_NATIVE_DP_BUDGET_DELTA',steps={},intents=[],current=None,full_ci=False,beta_touched=False,http_browser_tested=False,operation=p['operation'],limitations=['No covered-DP allocation/refund lifecycle','No new concurrency proof','No tax cancellation/pending resolution','No tax policy set by this test'])
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def connect(who='a'):
 return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_'+who,password=auth['db_passwords']['lajur_pilot_'+who],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,autocommit=True)
def facts():
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
  c.execute('SET TRANSACTION READ ONLY');tables={}
  for(name,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
   data=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall();tables[name]=dict(rows=len(data),sha256=hashlib.sha256(json.dumps(data,separators=(',',':')).encode()).hexdigest())
  return dict(tables=tables,journals=dict((str(k),v)for k,v in c.execute('SELECT jurnal_id,md5(jsonb_agg(to_jsonb(b)ORDER BY urutan)::text)FROM lajur.baris_jurnal b GROUP BY jurnal_id')),sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall())
def call(name,query,values=(),who='b',write=False,read_only=True):
 assert name not in r['steps'];r['current']=name
 if write:r['intents'].append(dict(name=name,status='INTENT_BEFORE_SOLE_PUBLIC_CALL',query=query,values=[x.obj if isinstance(x,Jsonb)else x for x in values]))
 save()
 with connect(who)as c:
  if not write and read_only:c.execute('BEGIN READ ONLY')
  v=c.execute(query,values).fetchone()[0]
  if not write and read_only:c.execute('ROLLBACK')
 r['steps'][name]=v;r['current']=None
 if write:r['intents'][-1].update(status='COMMIT_ACK_OBSERVED',result=v)
 save();return v
save()
try:
 baseline=facts();r['before']=baseline;save()
 for who in ['a','b']:
  ident=call('identity_'+who,"SELECT jsonb_build_object('company',k.perusahaan_id,'actor',k.pengguna_id,'today',(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date,'session',session_user,'effective',current_user,'tls',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()),'registry',lajur.registri_inti_keuangan74())FROM lajur.konteks()k",who=who)
  assert ident['session']==ident['effective']=='lajur_pilot_'+who and ident['tls']is True and ident['registry']==p['module_sha']
  if who=='b':assert ident['company']==company_b
 assert r['steps']['identity_a']['company']!=company_b
 for signature,digest in p['functions'].items():
  observed=call('body_'+signature,"SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure(%s)",(signature,),'a');assert observed==digest
 t_a=r['steps']['identity_a']['company'];query=dict(company_id=t_a,id=None,supplier_id=None,document_kind=None,q='',page=1,per_page=20)
 advances=call('supplier_existing_advances',"SELECT lajur.baca_uang_pemasok71('advances',%s)",(Jsonb(query),),'a')
 goods=[x for x in advances['items']if x['source']['scope']=='goods_order'];assert len(goods)==1,'Expected the existing single goods DP; do not manufacture a replacement'
 entry=goods[0];amount=Decimal(entry['amount_minor']);allocated=Decimal(entry['allocated_minor']);refunded=Decimal(entry['refunded_minor']);remaining=Decimal(entry['remaining_minor'])
 assert amount>0 and allocated>=0 and refunded>=0 and remaining>=0 and amount-allocated-refunded==remaining
 r['supplier_oracle']=dict(source=entry['source'],amount_minor=str(amount),allocated_minor=str(allocated),refunded_minor=str(refunded),remaining_minor=str(remaining));assert facts()==baseline;r['supplier_read_immutable']=True;save()
 # B prerequisite inspection is read-only; this harness deliberately does not
 # create accounts/tax masters or replace a previous successful source/order.
 day=r['steps']['identity_b']['today']
 cash_page=call('b_cash_choices',"SELECT lajur.baca_uang_pemasok71('accounts',%s)",(Jsonb(dict(query,company_id=company_b)),))
 account_rows=call('b_advance_accounts',"SELECT coalesce(jsonb_agg(jsonb_build_object('code',r.kode,'label',r.nama)ORDER BY r.kode),'[]')FROM lajur.rekening r WHERE r.aktif AND r.kategori='liabilitas'AND r.saldo_normal='kredit'AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(r.perusahaan_id,r.kode)AND c.aktif)AND NOT EXISTS(SELECT FROM lajur.versi_pajak v JOIN lajur.pajak h ON(h.perusahaan_id,h.id)=(v.perusahaan_id,v.pajak_id)WHERE v.perusahaan_id=r.perusahaan_id AND h.arah='jual'AND v.akun=r.kode)")
 tax_rows=call('b_positive_effective_sales_tax',"SELECT coalesce(jsonb_agg(jsonb_build_object('version',v.id,'rate',v.tarif::text,'numerator',v.pembilang::text,'denominator',v.penyebut::text,'account',v.akun,'code',h.kode)ORDER BY h.kode,v.id),'[]')FROM lajur.pajak h JOIN lajur.versi_pajak v ON(v.perusahaan_id,v.pajak_id)=(h.perusahaan_id,h.id)JOIN lajur.rekening a ON(a.perusahaan_id,a.kode)=(v.perusahaan_id,v.akun)WHERE h.aktif AND h.arah='jual'AND v.perlakuan='terutang'AND v.tarif>0 AND v.metode IN('umum','nilai_lain')AND v.pembilang>0 AND v.penyebut>0 AND v.mulai<=%s::date AND(v.sampai IS NULL OR v.sampai>=%s::date)AND NOT EXISTS(SELECT FROM lajur.versi_pajak next WHERE(next.perusahaan_id,next.pajak_id)=(v.perusahaan_id,v.pajak_id)AND next.mulai>v.mulai AND next.mulai<=%s::date)AND a.aktif AND a.kategori='liabilitas'AND NOT EXISTS(SELECT FROM lajur.rekening child WHERE(child.perusahaan_id,child.induk_kode)=(a.perusahaan_id,a.kode)AND child.aktif)",(day,day,day))
 missing=[]
 if not cash_page['items']:missing.append('B active canonical cash leaf')
 if not account_rows:missing.append('B active non-tax advance-liability leaf')
 if not tax_rows:missing.append('B positive effective Sales tax version with valid account')
 assert facts()==baseline
 if missing:
  r.update(status='HOLD_MODERN_DP_PREREQUISITES_READ_ONLY',missing=missing,financial_write_attempts=0,read_only_preflight_immutable=True);save();print(json.dumps(r,default=str));raise SystemExit(0)
 stock_query="SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x"
 stock_before=call('b_stock_before',stock_query)
 cash=cash_page['items'][0]['value'];advance=next((x['code']for x in account_rows if x['code']=='2200'),account_rows[0]['code']);tax=tax_rows[0]
 assert cash!=advance and advance!=tax['account']
 ids={k:str(uuid.uuid4())for k in ['order','order_key','item','advance','advance_key','refund']};r['ids']=ids;save()
 # Independent arithmetic from the actual frozen catalogue. 3.33 rupiah is
 # 333 minor; no assumption that the company uses any particular tax rate.
 paid_minor=333;factor=Fraction(Decimal(tax['rate']))*Fraction(int(tax['numerator']),int(tax['denominator']))/100
 vat_fraction=Fraction(paid_minor)*factor/(1+factor);whole,remainder=divmod(vat_fraction.numerator,vat_fraction.denominator)
 expected_vat=whole+int(2*remainder>=vat_fraction.denominator);expected_net=paid_minor-expected_vat
 assert expected_net>0 and expected_vat>0,'Chosen fixture amount must yield positive net and VAT'
 raw=copy.deepcopy(source['steps']['order_preview']['snapshot']['isian']);row=copy.deepcopy(raw['item'][0]);row.update(id=ids['item'],jumlah='1',harga='3.33',versi_ppn=tax['version'])
 raw.update(tanggal=day,jatuh_tempo='',referensi='Anggaran DP berpajak per sumber',harga_termasuk_pajak=True,item=[row])
 order_preview=call('new_order_preview','SELECT lajur.pratinjau_pemesanan44(%s,0,%s,NULL)',(ids['order'],Jsonb(raw)),read_only=False)
 assert facts()==baseline
 assert order_preview['snapshot']['total_minor']==paid_minor and order_preview['snapshot']['neto_minor']==expected_net and order_preview['snapshot']['ppn_minor']==expected_vat
 order_ack=call('new_order','SELECT to_jsonb(lajur.simpan_pemesanan44(%s,0,%s,\'buat\',\'open\',%s,%s,NULL))',(ids['order'],ids['order_key'],Jsonb(raw),order_preview['fingerprint']),write=True)
 after_order=facts();assert after_order['journals']==baseline['journals']
 raw_dp=dict(tanggal=day,rekening=cash,akun_uang_muka=advance,jumlah='3.33',referensi='DP pembanding anggaran native',alokasi_item=[dict(item=ids['item'],jumlah='3.33')])
 command=dict(order=ids['order'],order_revisi=1,akar=ids['advance'],revisi=0,aksi='buat',raw=raw_dp)
 preview=call('modern_dp_preview',"SELECT lajur.permintaan_penjualan56('pratinjau_dp_penjualan47',%s)",(Jsonb(command),),read_only=False);assert preview['kind']=='preview';snap=preview['data']['snapshot']
 assert facts()==after_order
 assert(snap['total_minor'],snap['neto_minor'],snap['ppn_minor'])==(paid_minor,expected_net,expected_vat)
 command.update(key=ids['advance_key'],fp=preview['data']['fingerprint'])
 ack=call('modern_dp','SELECT lajur.permintaan_penjualan56(\'simpan_dp_penjualan47\',%s)',(Jsonb(command),),write=True);assert ack['kind']=='event';event=ack['data']
 after_dp=facts();assert len(after_dp['journals'])==len(baseline['journals'])+1 and all(after_dp['journals'].get(k)==v for k,v in baseline['journals'].items())
 journal=call('modern_dp_journal',"SELECT coalesce(jsonb_agg(jsonb_build_object('account',akun,'debit',debit::text,'credit',kredit::text)ORDER BY urutan),'[]')FROM lajur.baris_jurnal WHERE jurnal_id IN(SELECT jurnal_id FROM lajur.kaki_jurnal_penjualan47 WHERE peristiwa_id=%s)",(event,))
 vector={}
 for line in journal:vector[line['account']]=vector.get(line['account'],Decimal(0))+Decimal(line['debit'])-Decimal(line['credit'])
 assert len(journal)==3 and vector=={cash:Decimal(paid_minor),advance:Decimal(-expected_net),tax['account']:Decimal(-expected_vat)}and sum(vector.values())==0
 assert call('b_stock_after',stock_query)==stock_before
 funds=call('public_funds',"SELECT lajur.permintaan_penjualan56('daftar_dana_pesanan53',%s)",(Jsonb(dict(order=ids['order'],page=1,limit=20)),));assert funds['kind']=='rows';fund,=funds['data'];assert fund['peristiwa_id']==event and not fund['legacy']
 position=call('public_fund_position',"SELECT lajur.permintaan_penjualan56('posisi_dana_penjualan53',%s)",(Jsonb(dict(sumber=fund['id'],versi=event)),));assert position['kind']=='object';value=position['data']
 assert(value['total_minor'],value['neto_minor'],value['ppn_minor'],value['tersedia_minor'])==(paid_minor,expected_net,expected_vat,paid_minor)
 part,=value['item'];assert part['cakupan']==[]and Decimal(part['tersedia_minor'])==paid_minor
 assert facts()==after_dp;r['modern_source_reads_immutable']=True
 # A taxable uncovered refund must HOLD; this is a preview only. No refund
 # writer, cancellation event or artificial zero tax is introduced.
 refund=dict(akar=ids['refund'],revisi=0,aksi='buat',jenis='dp',raw=dict(tanggal=day,sumber=fund['id'],versi=event,rekening=cash,jumlah='0.01',referensi='Batas fiskal DP belum tercakup'))
 r['current']='uncovered_tax_refund_preview_hold';save()
 try:
  with connect('b')as c:
   c.execute('BEGIN');c.execute("SELECT lajur.permintaan_penjualan56('pratinjau_refund47',%s)",(Jsonb(refund),)).fetchone()
  raise AssertionError('Uncovered taxable DP refund preview unexpectedly accepted')
 except psycopg.Error as e:
  assert e.sqlstate=='P0003'and'kontrak pembatalan pajak eksternal yang belum didukung'in(e.diag.message_primary or'')
  r['steps']['uncovered_tax_refund_preview_hold']=dict(sqlstate=e.sqlstate,message=e.diag.message_primary)
 assert facts()==after_dp;r['current']=None
 r.update(status='PASS_NATIVE_COUPLED_DP_SOURCE_AND_UNCOVERED_HOLD_DELTA',oracle=dict(paid_minor=paid_minor,net_minor=expected_net,vat_minor=expected_vat,uncovered_vat_minor=expected_vat,carrying_minor=expected_net),new_financial_journals=1,after=after_dp);save();print(json.dumps(r,default=str))
except SystemExit:raise
except BaseException as e:
 r.update(status='STOP_OUTCOME_READBACK_REQUIRED_NO_RETRY',error_type=type(e).__name__,error=str(e));save();raise
'''
payload=dict(tag=args.receipt_tag,source=source,module_sha=final['module_sha256'],functions=functions,operation=m['operation'])
o.write_text(json.dumps(dict(status='INTENT_QA_ONLY_NATIVE_DP_BUDGET_DELTA',operation=m['operation'],harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),full_ci=False,beta_touched=False),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(payload),text=True,capture_output=True,timeout=100)
o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
z=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/native-dp-budget74-'+args.receipt_tag+'.json'],capture_output=True,text=True,timeout=10)
r=json.loads(z.stdout)if z.returncode==0 else dict(status='STOP_READBACK_REQUIRED',error=x.stderr[-1800:]);r['operation']=m['operation'];r['harness_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest();o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['before','after','steps','intents']}));raise SystemExit(x.returncode)
