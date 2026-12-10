"""Independent real PostgreSQL AVG book vs chosen physical-lot cost oracle.

One isolated DB only; all business changes use existing public writers under
genuine app identity/TLS. Every write intent is saved before its sole call.
Acknowledged replay is deliberate. Unknown outcomes stop without auto retry.
"""
import copy
from decimal import Decimal
import json

from lot72_client import Client
from native_client import ROOT, literal
from physical72_source import assembled

F = ROOT/'docs/qa/paket-pemasok-lot71'
FINAL = '6c41cdbdb4f33681a77713bc8cce4cb865c609a2fed5b1146c0ec9461d403698'


def main():
    if assembled()[1][1] != FINAL: raise ValueError('Immutable reviewed72 source required')
    output = F/'LOT72-AVG-ORACLE-6c41cdbdb4f3-v2.json'
    if output.exists(): raise ValueError('AVG oracle receipt exists; reconcile before any retry')
    prior_path=F/'LOT72-AVG-ORACLE-6c41cdbdb4f3.json'
    prior=json.loads(prior_path.read_text())
    if prior['status']!='STOP_READBACK_BEFORE_ANY_RETRY' or prior['intents']!=[]:
        raise ValueError('Only reconciled initial read failure with zero write intents may continue')
    client = Client(F/'LOT72-AVG-FIXTURE-6c41cdbdb4f3.json')
    if client.manifest['database'] != 'lajur_lot72_avg_6c41cdbdb4f3':
        raise ValueError('Only independent AVG DB allowed')
    ids = prior['ids']
    warehouse='39f77301-3a3c-4d31-8172-19023901a794'
    supplier='ab897c74-f20c-49d2-bb33-dd726747dd7f'
    day=client.identity['today'];raw=ids['raw'];product=ids['product']
    state=dict(status='INTENT_SYNTHETIC_AVG72_ORACLE',database=client.manifest['database'],module=client.manifest['module'],
        ids=ids,warehouse=warehouse,supplier=supplier,day=day,current=None,intents=[],results={},
        reconciled_previous_receipt=str(prior_path),
        policy_scope='AVERAGE selected only in this independent synthetic fixture; not HMU accounting policy',beta_changes=False)
    def save():output.write_text(json.dumps(state,indent=2)+'\n')
    def u(value):return literal(value)+'::uuid'
    def j(value):return literal(json.dumps(value))+'::jsonb'
    def step(name,call,intent=None):
        state['current']=name
        if intent is not None:state['intents'].append(dict(name=name,state='SAVED_BEFORE_SOLE_PUBLIC_CALL',payload=copy.deepcopy(intent)))
        save();result=call();state['results'][name]=result
        if intent is not None:state['intents'][-1].update(state='COMMIT_ACK_OBSERVED',result=result)
        state['current']=None;save();return result
    def write(name,query):return step(name,lambda:client.sql(query),dict(public_sql=query))
    def image():
        return client.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'gl',(SELECT jsonb_object_agg(akun,n::text)FROM(SELECT akun,sum(debit::numeric-kredit::numeric)n FROM lajur.baris_jurnal GROUP BY akun)x),'stock_event_count',(SELECT count(*)FROM lajur.peristiwa_stok),'stock_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.peristiwa_stok z),'stock',(SELECT coalesce(jsonb_object_agg(p::text,jsonb_build_object('quantity',q::text,'value',v::text)),'{}')FROM(SELECT produk_id p,sum(perubahan_jumlah)q,sum(perubahan_nilai)v FROM lajur.peristiwa_stok WHERE gudang_id="+u(warehouse)+" GROUP BY produk_id)x));")
    def stock(snapshot,sku,quantity,value):
        row=snapshot['stock'][sku]
        assert Decimal(row['quantity'])==Decimal(quantity) and Decimal(row['value'])==Decimal(value),(sku,row)
    try:
        save();initial=step('initial',image)
        assert initial==prior['results']['initial'] and initial['journals']==72
        assert all(Decimal(row['quantity'])==0 and Decimal(row['value'])==0 for row in initial['stock'].values())
        # The pre72 archive legitimately contains reversed stock history. Keep
        # it intact; test only newly created SKU balances, never assume no rows.
        preflight=u(ids['policy'])+",'AVERAGE',"+literal(day)+'::date'
        step('preflight_average_available',lambda:client.sql('SELECT lajur.snapshot_kebijakan_biaya29('+preflight+');'))
        q='SELECT to_jsonb(lajur.simpan_produk('+u(raw)+",0,"+literal('QA72-AVG-RAW-'+raw[:8])+",'Bahan lot AVERAGE sintetis','barang','Bahan baku','','kg',false,true,NULL,NULL,NULL,'5100',true,'[]'::jsonb));"
        write('create_raw',q)
        write('raw_profile','SELECT to_jsonb(lajur.simpan_profil_persediaan('+u(raw)+",0,'1300','5100',true));")
        prod=dict(sku='QA72-AVG-'+product[:8],nama='Hasil AVERAGE sintetis',kategori='Hasil produksi',deskripsi='Fixture AVG independen',dasar='kg',dijual=False,dibeli=False,jual=None,beli=None,akun_jual=None,akun_beli=None,aktif=True,konversi=[])
        formula=dict(jumlah_hasil=None,satuan_hasil='kg',bahan=[dict(produk=raw,satuan='kg',jumlah=None)],hasil_samping=[],biaya=[],catatan='Tanpa acuan; hasil aktual')
        write('manufacturing_master','SELECT to_jsonb(lajur.simpan_produk_manufaktur('+','.join((u(product),u(ids['product_request']),'0','0',j(prod),j(formula)))+'));')
        write('output_profile','SELECT to_jsonb(lajur.simpan_profil_persediaan('+u(product)+",0,'1300','5100',true));")
        assert image()==initial,'Master data must not post'
        args=u(ids['policy'])+",'AVERAGE',"+literal(day)+'::date'
        preview=step('preview_policy',lambda:client.sql("SELECT jsonb_build_object('snapshot',z,'fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_kebijakan_biaya29("+args+')z)x;'))
        write('activate_fixture_average','SELECT to_jsonb(lajur.simpan_kebijakan_biaya29('+u(ids['policy'])+','+u(ids['policy_request'])+','+literal(preview['fingerprint'])+",'AVERAGE',"+literal(day)+'::date));')
        for name,value in (('a',3000000),('b',3250000)):
            items=[dict(produk=raw,satuan='kg',jumlah='5',nilai=value)]
            args=','.join((u(ids['purchase_'+name]),u(warehouse),u(supplier),literal(day)+'::date',literal(day)+'::date','NULL::date',literal('QA72-AVG-'+name.upper()+'-'+ids['purchase_'+name][:8]),"'2100'",literal('Batch '+name.upper()+' AVG sintetis'),j(items)))
            p=step('preview_purchase_'+name,lambda args=args:client.sql("SELECT jsonb_build_object('snapshot',z,'fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_pembelian_barang("+args+')z)x;'))
            tail=args[len(u(ids['purchase_'+name]))+1:]
            write('purchase_'+name,'SELECT to_jsonb(lajur.simpan_pembelian_barang('+u(ids['purchase_'+name])+','+u(ids['request_'+name])+','+literal(p['fingerprint'])+','+tail+'));')
        before=step('before_conversion',image);assert before['journals']==74
        stock(before,raw,'10','6250000')
        lots=step('source_lots',lambda:client.read_lot('lots',warehouse_id=warehouse,product_id=raw))['items']
        assert len(lots)==2
        assert sorted((lot['available_quantity_base'],lot['operational_cost_minor'])for lot in lots)==[('5','3000000'),('5','3250000')]
        selected=next(lot for lot in lots if lot['origin']['document_id']==ids['purchase_b'])
        body=dict(company_id=client.identity['company'],request_id=ids['request'],event_id=ids['event'],document_id=ids['document'],revision=0,action='create',reason='',fingerprint=None,
            input=dict(warehouse_id=warehouse,date=day,manufactured_product_id=product,formula_revision=1,reference='QA72 AVG pilih batch B',output=dict(quantity='1',unit='kg'),materials=[dict(product_id=raw,unit='kg',quantity='2',lots=[dict(lot_id=selected['lot_id'],revision=selected['revision'],quantity_base='2')])],process_costs=[],byproducts=[],book_allocation_basis='',operational_allocation=None))
        p=step('conversion_preview',lambda:client.lot_command('preview',body))
        assert p['policy']['method']=='AVERAGE'
        assert (p['book_total_minor'],p['operational_cost_minor'],p['difference_minor'])==('1250000','1300000','50000')
        assert p['journal']==[] and image()==before,'Preview must not post or invent variance'
        body['fingerprint']=p['fingerprint'];state['create_command']=copy.deepcopy(body);save()
        ack=step('create_apply',lambda:client.lot_command('apply',body),body)
        assert ack['revision']==1 and ack['document_id']==ids['document'] and ack['event_id']==ids['event']
        after=step('after_conversion',image)
        stock(after,raw,'8','5000000');stock(after,product,'1','1250000')
        assert after['journals']==before['journals'] and after['gl']==before['gl'],'No variance journal is permitted'
        assert sum(Decimal(row['value'])for row in after['stock'].values())==Decimal(6250000)
        detail=step('detail',lambda:client.read_lot('detail',id=ids['document']))
        assert detail['preview']==p and detail['summary']['status']=='active'
        replay=step('deliberate_acknowledged_create_replay',lambda:client.lot_command('apply',body),body)
        assert replay['replayed']is True and replay['revision']==1 and image()==after
        delete=dict(company_id=client.identity['company'],request_id=ids['delete_request'],event_id=ids['delete_event'],document_id=ids['document'],revision=1,action='delete',reason='Selesai QA AVG; pembalik atas dokumen milik fixture',fingerprint=None,input=None)
        delete_preview=step('delete_preview',lambda:client.lot_command('preview',delete));assert image()==after
        delete['fingerprint']=delete_preview['fingerprint'];state['delete_command']=copy.deepcopy(delete);save()
        deleted=step('delete_apply',lambda:client.lot_command('apply',delete),delete)
        assert deleted['revision']==2
        final=step('after_delete',image)
        stock(final,raw,'10','6250000');stock(final,product,'0','0')
        assert final['journals']==before['journals'] and final['gl']==before['gl']
        restored=step('restored_lots',lambda:client.read_lot('lots',warehouse_id=warehouse,product_id=raw))['items']
        assert sorted((lot['available_quantity_base'],lot['operational_cost_minor'])for lot in restored)==[('5','3000000'),('5','3250000')]
        replay=step('deliberate_acknowledged_delete_replay',lambda:client.lot_command('apply',delete),delete)
        assert replay['replayed']is True and replay['revision']==2 and image()==final
        history=step('history',lambda:client.read_lot('history',id=ids['document']))
        assert [row['action']for row in history['items']]==['delete','create']
        assert assembled()[1][1]==FINAL
        state.update(status='PASS_REAL_PG_AVERAGE_BOOK_PHYSICAL_B_CREATE_REPLAY_DELETE',current=None,
            limitations=['Native public SQL fixture oracle, not HTTP/browser/hosted proof.',
                'Single main output and common inventory account; other accounting mappings covered separately.',
                'AVERAGE chosen only as synthetic test configuration.'])
        save();print(json.dumps(dict(status=state['status'],database=state['database'],document_id=ids['document'],
            book_total_minor=p['book_total_minor'],operational_cost_minor=p['operational_cost_minor'],difference_minor=p['difference_minor'],journals=final['journals'])),flush=True)
    except Exception as error:
        state.update(status='STOP_READBACK_BEFORE_ANY_RETRY',error=str(error));save();raise


if __name__=='__main__':main()
