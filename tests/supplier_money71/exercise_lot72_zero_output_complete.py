"""Public PG regression for zero/nonzero byproducts; no hosted access."""
import copy,json,uuid
from decimal import Decimal
from lot72_client import Client
from native_client import ROOT,literal
F=ROOT/'docs/qa/paket-pemasok-lot71'
FINAL='7c4f1d842da107d8d7db0ef710750b6d88537874742509c9d2bf740f119b7a21'
def main():
 c=Client();assert c.manifest['module'][1]==FINAL
 out=F/('LOT72-P2-ZERO-OUTPUT-'+FINAL[:12]+'-resume-finish.json');prior=json.loads(out.read_text());assert prior['status']=='STOP_RECONCILE_NO_UNCERTAIN_RETRY'and prior['current']=='new_extra_product'and 'Barang internal harus mempunyai master manufaktur'in prior['error']and prior['results']['zero_delete_apply']['revision']==2;out=out.with_name(out.stem+'-complete.json');assert not out.exists()
 base=json.loads((F/'browser/qa-independent-lot72-existing-parent-delta5a-summary.json').read_text())['commands'][0]['input'];g=base['warehouse_id'];raw=base['materials'][0]['product_id'];side=base['byproducts'][0]['product_id']
 ids=prior['ids'];unused_names=('product','master','extra','create_zero','event_zero','request_zero','delete_zero','delete_event_zero','create_mixed','event_mixed','request_mixed','delete_mixed','delete_event_mixed')
 r=copy.deepcopy(prior);r.update(status='RESUME_MIXED_ONLY_AFTER_ZERO_COMPLETE_AND_MASTER_RESOLUTION_REJECTED',current=None);r.pop('error');r['intents'][-1]['status']='KNOWN_CONSTRAINT_REJECTION_ROLLED_BACK_PRODUCT_ABSENT'
 def save():out.write_text(json.dumps(r,indent=2)+'\n')
 def step(n,fn,body=None):
  r['current']=n
  if body is not None:r['intents'].append(dict(name=n,status='SAVED_BEFORE_SOLE_CALL',command=copy.deepcopy(body)))
  save();v=fn();r['results'][n]=v
  if body is not None:r['intents'][-1].update(status='ACK_OBSERVED',result=v)
  r['current']=None;save();return v
 def u(v):return literal(v)+'::uuid'
 def j(v):return literal(json.dumps(v))+'::jsonb'
 def write(n,q):return step(n,lambda:c.sql(q),dict(public_sql=q))
 def image():return c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'gl',(SELECT jsonb_object_agg(akun,n::text)FROM(SELECT akun,sum(debit::numeric-kredit::numeric)n FROM lajur.baris_jurnal GROUP BY akun)x),'stock',(SELECT coalesce(jsonb_object_agg(p::text,jsonb_build_object('quantity',trim_scale(q)::text,'value',trim_scale(v)::text)),'{}')FROM(SELECT produk_id p,sum(perubahan_jumlah)q,sum(perubahan_nilai)v FROM lajur.peristiwa_stok WHERE gudang_id="+u(g)+" GROUP BY produk_id HAVING sum(perubahan_jumlah)<>0 OR sum(perubahan_nilai)<>0)x));")
 try:
  before=r['results']['before'];assert image()==before and before['journals']==78
  assert c.sql('SELECT to_jsonb(count(*))FROM lajur.produk WHERE id='+u(ids['extra'])+';')==0
  for case in('mixed',):
   inp=copy.deepcopy(base);inp.update(date=c.identity['today'],reference='QA P2 hasil nol '+case)
   inp['byproducts'][0].update(quantity='0',book_value_minor='0')
   if case=='mixed':
    extra=ids['extra'];product=ids['product'];prod=dict(sku='QA72-P2-'+product[:8],nama='Hasil gabungan sintetis',kategori='Hasil produksi',deskripsi='Regresi hasil nol dan positif',dasar='kg',dijual=False,dibeli=False,jual=None,beli=None,akun_jual=None,akun_beli=None,aktif=True,konversi=[])
    write('new_extra_product',"SELECT to_jsonb(lajur.simpan_produk("+u(extra)+",0,"+literal('QA72-P2-'+extra[:8])+","+literal('Hasil samping tambahan sintetis')+",'barang','Hasil produksi','Regresi nol','kg',false,true,NULL,NULL,NULL,'5100',true,'[]'::jsonb));")
    write('extra_profile','SELECT to_jsonb(lajur.simpan_profil_persediaan('+u(extra)+",0,'1300','5100',true));")
    formula=dict(jumlah_hasil=None,satuan_hasil='kg',bahan=[dict(produk=raw,satuan='kg',jumlah=None)],hasil_samping=[dict(produk=side,satuan='kg',jumlah=None),dict(produk=extra,satuan='kg',jumlah=None)],biaya=[],catatan='Regresi hasil nol tanpa stok; hasil kedua positif')
    write('new_manufacturing','SELECT to_jsonb(lajur.simpan_produk_manufaktur('+','.join((u(product),u(ids['master']),'0','0',j(prod),j(formula)))+'));')
    write('output_profile','SELECT to_jsonb(lajur.simpan_profil_persediaan('+u(product)+",0,'1300','5100',true));")
    inp.update(manufactured_product_id=product,formula_revision=1)
    inp['byproducts'].append(dict(product_id=extra,unit='kg',quantity='0.1',book_value_minor='0'))
    inp['operational_allocation']['side_values'].append(dict(product_id=extra,amount_minor='0'))
   lots=step(case+'_lots_before',lambda:c.read_lot('lots',warehouse_id=g,product_id=raw))['items'];selected=max(lots,key=lambda v:Decimal(v['operational_cost_minor'])/Decimal(v['available_quantity_base']))
   inp['materials'][0].update(quantity='1',lots=[dict(lot_id=selected['lot_id'],revision=selected['revision'],quantity_base='1')])
   command=dict(company_id=c.identity['company'],request_id=ids['request_'+case],event_id=ids['event_'+case],document_id=ids['create_'+case],revision=0,action='create',reason='',fingerprint=None,input=inp)
   side_before=step(case+'_zero_lots_before',lambda:c.read_lot('lots',warehouse_id=g,product_id=side))
   preview=step(case+'_preview',lambda:c.lot_command('preview',command));assert image()==before
   assert len(preview['outputs'])==(2 if case=='zero'else 3)
   zero=next(v for v in preview['outputs']if v['product']['value']==side);assert Decimal(zero['quantity_base'])==0 and zero['book_value_minor']=='0'and zero['operational_cost_minor']=='0'
   command['fingerprint']=preview['fingerprint'];ack=step(case+'_apply',lambda:c.lot_command('apply',command),command);assert ack['revision']==1
   after=step(case+'_after',image);assert after['journals']==before['journals']and after['gl']==before['gl']
   assert sum(Decimal(v['value'])for v in after['stock'].values())==sum(Decimal(v['value'])for v in before['stock'].values())
   assert c.read_lot('lots',warehouse_id=g,product_id=side)==side_before,'Zero output must not create physical lot'
   replay=step(case+'_acknowledged_replay',lambda:c.lot_command('apply',command),command);assert replay['replayed']and image()==after
   delete=dict(company_id=c.identity['company'],request_id=ids['delete_'+case],event_id=ids['delete_event_'+case],document_id=command['document_id'],revision=1,action='delete',reason='Selesai regresi sintetis P2',fingerprint=None,input=None)
   dp=step(case+'_delete_preview',lambda:c.lot_command('preview',delete));delete['fingerprint']=dp['fingerprint'];da=step(case+'_delete_apply',lambda:c.lot_command('apply',delete),delete);assert da['revision']==2
   assert image()==before;assert c.read_lot('detail',id=command['document_id'])['summary']['status']=='deleted'
  r.update(status='PASS_PUBLIC_ZERO_AND_MIXED_OUTPUT_CREATE_REPLAY_INVERSE',after=image());save();print(json.dumps(dict(status=r['status'],module=FINAL,journals=before['journals'],cases=2,beta_changes=False)))
 except BaseException as e:r.update(status='STOP_RECONCILE_NO_UNCERTAIN_RETRY',error=str(e));save();raise
if __name__=='__main__':main()
