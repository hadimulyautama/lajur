"""Public PG multi-output attribution, explicit zero-cost stock and transfer."""
import copy,json,uuid
from lot72_client import Client
from native_client import ROOT,literal
F=ROOT/'docs/qa/paket-pemasok-lot71'
def main():
 c=Client();seed=json.loads((F/'LOT72-ORACLE-CURRENT.json').read_text());ids=seed['ids'];raw=seed['raw'];g=seed['warehouse'];day=c.identity['today'];side='2037370a-ebca-45e7-aded-fb96eb24f0f3'
 prior=json.loads((F/('LOT72-CORRECTION-'+c.manifest['module'][1][:12]+'.json')).read_text());assert prior['status'].startswith('PASS_REAL_PG_')
 previous=F/('LOT72-MULTI-ZERO-'+c.manifest['module'][1][:12]+'.json');old=json.loads(previous.read_text());assert old['current']=='preview_zero_transfer' and 'syntax error'in old['error']
 out=F/('LOT72-MULTI-ZERO-'+c.manifest['module'][1][:12]+'-resume.json');assert not out.exists()
 identity=old['ids'];s=copy.deepcopy(old);s.update(status='RESUME_TRANSFER_ONLY_AFTER_READBACK',current=None,previous_receipt=str(previous.relative_to(ROOT)));s.pop('error',None)
 assert c.read_lot('detail',id=identity['document'])['summary']['revision']==1
 assert any(w['value']==identity['warehouse']for w in c.read_lot('warehouses')['items'])
 def save():out.write_text(json.dumps(s,indent=2)+'\n')
 def u(x):return literal(x)+'::uuid'
 def j(x):return literal(json.dumps(x))+'::jsonb'
 def step(name,fn,write=None):
  if name in s['results']:return s['results'][name]
  s['current']=name
  if write is not None:s['intents'].append(dict(name=name,state='SAVED_BEFORE_SOLE_PUBLIC_CALL',command=copy.deepcopy(write)))
  save();r=fn();s['results'][name]=r
  if write is not None:s['intents'][-1].update(state='COMMIT_ACK_OBSERVED',result=r)
  s['current']=None;save();return r
 def sql(q):return c.sql(q)
 def fp(q):return sql("SELECT jsonb_build_object('snapshot',z,'fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT "+q+'z)x;')
 def count():return sql('SELECT to_jsonb(count(*))FROM lajur.jurnal;')
 try:
  save();assert count()==74
  prod=dict(sku='QA72-'+ids['product'][:8],nama='Hasil konversi lot sintetis',kategori='Hasil produksi',deskripsi='Fixture lot A/B; bukan produk usaha',dasar='kg',dijual=False,dibeli=False,jual=None,beli=None,akun_jual=None,akun_beli=None,aktif=True,konversi=[])
  formula=dict(jumlah_hasil=None,satuan_hasil='kg',bahan=[dict(produk=raw,satuan='kg',jumlah=None)],hasil_samping=[dict(produk=side,satuan='kg',jumlah=None)],biaya=[],catatan='Fixture hasil samping aktual tanpa acuan')
  step('update_master_formula',lambda:sql('SELECT to_jsonb(lajur.simpan_produk_manufaktur('+u(ids['product'])+','+u(identity['master_request'])+',1,1,'+j(prod)+','+j(formula)+'));'),dict(product=prod,formula=formula))
  assert c.read_lot('formula',id=ids['product'])['revision']==2 and count()==74
  lots=c.read_lot('lots',warehouse_id=g,product_id=raw)['items'];b=next(x for x in lots if x['origin']['document_id']==ids['purchase_b'])
  body=dict(company_id=c.identity['company'],request_id=identity['request'],event_id=identity['event'],document_id=identity['document'],revision=0,action='create',reason='',fingerprint=None,input=dict(warehouse_id=g,date=day,manufactured_product_id=ids['product'],formula_revision=2,reference='QA72 zero byproduct',output=dict(quantity='1',unit='kg'),materials=[dict(product_id=raw,unit='kg',quantity='2',lots=[dict(lot_id=b['lot_id'],revision=b['revision'],quantity_base='2')])],process_costs=[],byproducts=[dict(product_id=side,unit='kg',quantity='1',book_value_minor='0')],book_allocation_basis='Biaya samping nol eksplisit pada fixture',operational_allocation=None))
  unknown=step('preview_without_operational_basis',lambda:c.lot_command('preview',body));assert unknown['operational_cost_minor']=='1300000'and all(o['operational_cost_minor']is None for o in unknown['outputs'])
  body['input']['operational_allocation']=dict(basis='Nilai samping operasional nol eksplisit',side_values=[dict(product_id=side,amount_minor='0')])
  p=step('preview_explicit_zero_side',lambda:c.lot_command('preview',body));assert p['book_total_minor']=='1200000'and p['operational_cost_minor']=='1300000'
  assert next(x for x in p['outputs']if x['product']['value']==side)['operational_cost_minor']=='0'
  body['fingerprint']=p['fingerprint'];step('apply_multi_output',lambda:c.lot_command('apply',body),body);assert count()==74
  side_lots=step('side_lot',lambda:c.read_lot('lots',warehouse_id=g,product_id=side));assert len(side_lots['items'])==1
  l=side_lots['items'][0];assert l['available_quantity_base']=='1'and l['operational_cost_minor']=='0'
  step('create_destination_warehouse',lambda:sql('SELECT to_jsonb(lajur.simpan_gudang('+u(identity['warehouse'])+",0,'QA72-ZERO','Gudang lot nol sintetis','Lokasi QA kedua','',true));"),dict(warehouse=identity['warehouse']))
  args=','.join((u(identity['transfer']),u(g),u(identity['warehouse']),u(side),literal(day)+'::date',"'QA72 pindah hasil samping nol'","'sebagian'",'1'))
  p=step('preview_zero_transfer',lambda:fp('lajur.snapshot_transfer_sebagian('+args+')'))
  tail=args[len(u(identity['transfer']))+1:]
  step('apply_zero_transfer',lambda:sql('SELECT to_jsonb(lajur.simpan_transfer_sebagian('+u(identity['transfer'])+','+u(identity['transfer_request'])+','+literal(p['fingerprint'])+','+tail+'));'),dict(transfer=identity['transfer'],snapshot=p))
  destination=step('destination_zero_lot',lambda:c.read_lot('lots',warehouse_id=identity['warehouse'],product_id=side));assert len(destination['items'])==1 and destination['items'][0]['lot_id']==l['lot_id']and destination['items'][0]['operational_cost_minor']=='0'
  args=','.join((u(identity['inverse']),u(identity['transfer']),u(g),u(identity['warehouse']),u(side),literal(day)+'::date',"'QA72 pembalik transfer nol'"))
  p=step('preview_inverse_transfer',lambda:fp('lajur.snapshot_transfer('+args+')'))
  call=','.join((u(identity['inverse']),u(identity['transfer']),u(identity['inverse_request']),literal(p['fingerprint']),u(g),u(identity['warehouse']),u(side),literal(day)+'::date',"'QA72 pembalik transfer nol'"))
  step('apply_inverse_transfer',lambda:sql('SELECT to_jsonb(lajur.simpan_transfer('+call+'));'),dict(inverse=identity['inverse'],snapshot=p))
  restored=step('restored_zero_lot',lambda:c.read_lot('lots',warehouse_id=g,product_id=side));assert restored['items'][0]['lot_id']==l['lot_id']and restored['items'][0]['operational_cost_minor']=='0'and restored['items'][0]['available_quantity_base']=='1'
  assert count()==74
  detail=step('detail_after_transfer_history',lambda:c.read_lot('detail',id=identity['document']));assert not detail['actions']['delete']['allowed']and detail['actions']['delete']['reason']
  s.update(status='PASS_REAL_PG_MULTI_OUTPUT_ZERO_LOT_TRANSFER_INVERSE',current=None,limits=['Conversion deletion remains blocked after subsequent stock activity, including traced transfer history','No browser/hosted proof']);save();print(json.dumps(dict(status=s['status'],document_id=identity['document'],zero_lot=l['lot_id'],journals=74)))
 except Exception as e:
  s.update(status='STOP_READBACK_BEFORE_ANY_RETRY',error=str(e));save();raise
if __name__=='__main__':main()
