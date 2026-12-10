"""Resume AVG oracle AFTER acknowledged seed, without repeating those writes.

The v2 stop was a harness field-name assertion after successful readonly
preview. Seven seed writes are already ACKed; verify their current image,
then only create/replay/delete this oracle's own conversion document.
"""
import copy
from decimal import Decimal
import json

from lot72_client import Client
from native_client import ROOT, literal
from physical72_source import assembled

F=ROOT/'docs/qa/paket-pemasok-lot71'
FINAL='6c41cdbdb4f33681a77713bc8cce4cb865c609a2fed5b1146c0ec9461d403698'


def main():
    out=F/'LOT72-AVG-ORACLE-6c41cdbdb4f3-v3.json'
    if out.exists():raise ValueError('Receipt exists; read back before any retry')
    source_path=F/'LOT72-AVG-ORACLE-6c41cdbdb4f3-v2.json'
    source=json.loads(source_path.read_text())
    assert source['status']=='STOP_READBACK_BEFORE_ANY_RETRY' and source['current']is None
    assert len(source['intents'])==7 and all(x['state']=='COMMIT_ACK_OBSERVED'for x in source['intents'])
    assert 'create_apply'not in source['results'] and source['results']['conversion_preview']['policy']['method']=='AVERAGE'
    assert assembled()[1]==source['module'] and source['module'][1]==FINAL
    client=Client(F/'LOT72-AVG-FIXTURE-6c41cdbdb4f3.json')
    assert client.manifest['database']==source['database']=='lajur_lot72_avg_6c41cdbdb4f3'
    ids=source['ids'];raw=ids['raw'];product=ids['product'];warehouse=source['warehouse']
    state=dict(status='INTENT_AVG72_CONVERSION_CONTINUATION',database=source['database'],module=source['module'],
        seed_receipt=str(source_path),ids=ids,current=None,intents=[],results={},beta_changes=False)
    def save():out.write_text(json.dumps(state,indent=2)+'\n')
    def u(value):return literal(value)+'::uuid'
    def step(name,call,command=None):
        state['current']=name
        if command is not None:state['intents'].append(dict(name=name,state='SAVED_BEFORE_SOLE_PUBLIC_CALL',command=copy.deepcopy(command)))
        save();result=call();state['results'][name]=result
        if command is not None:state['intents'][-1].update(state='COMMIT_ACK_OBSERVED',result=result)
        state['current']=None;save();return result
    def image():
        return client.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'gl',(SELECT jsonb_object_agg(akun,n::text)FROM(SELECT akun,sum(debit::numeric-kredit::numeric)n FROM lajur.baris_jurnal GROUP BY akun)x),'stock_event_count',(SELECT count(*)FROM lajur.peristiwa_stok),'stock_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.peristiwa_stok z),'stock',(SELECT coalesce(jsonb_object_agg(p::text,jsonb_build_object('quantity',q::text,'value',v::text)),'{}')FROM(SELECT produk_id p,sum(perubahan_jumlah)q,sum(perubahan_nilai)v FROM lajur.peristiwa_stok WHERE gudang_id="+u(warehouse)+" GROUP BY produk_id)x));")
    def stock(snapshot,sku,qty,value):
        row=snapshot['stock'][sku]
        assert Decimal(row['quantity'])==Decimal(qty) and Decimal(row['value'])==Decimal(value),(sku,row)
    try:
        save();before=step('readback_acknowledged_seed',image)
        assert before==source['results']['before_conversion'] and before['journals']==74
        selected=next(x for x in source['results']['source_lots']['items']if x['origin']['document_id']==ids['purchase_b'])
        body=dict(company_id=client.identity['company'],request_id=ids['request'],event_id=ids['event'],document_id=ids['document'],revision=0,action='create',reason='',fingerprint=None,
            input=dict(warehouse_id=warehouse,date=source['day'],manufactured_product_id=product,formula_revision=1,reference='QA72 AVG pilih batch B',output=dict(quantity='1',unit='kg'),materials=[dict(product_id=raw,unit='kg',quantity='2',lots=[dict(lot_id=selected['lot_id'],revision=selected['revision'],quantity_base='2')])],process_costs=[],byproducts=[],book_allocation_basis='',operational_allocation=None))
        p=step('preview_current',lambda:client.lot_command('preview',body))
        assert p==source['results']['conversion_preview'] and p['policy']['method']=='AVERAGE'
        assert (p['book_total_minor'],p['operational_cost_minor'],p['difference_minor'])==('1250000','1300000','50000')
        assert p['journal']==[] and image()==before
        body['fingerprint']=p['fingerprint'];state['create_command']=copy.deepcopy(body);save()
        ack=step('create_apply',lambda:client.lot_command('apply',body),body)
        assert ack['revision']==1 and ack['document_id']==ids['document'] and ack['event_id']==ids['event']
        after=step('after_conversion',image)
        stock(after,raw,'8','5000000');stock(after,product,'1','1250000')
        assert after['journals']==before['journals'] and after['gl']==before['gl']
        assert sum(Decimal(x['value'])for x in after['stock'].values())==6250000
        detail=step('detail',lambda:client.read_lot('detail',id=ids['document']))
        assert detail['summary']['status']=='active' and detail['preview']==p
        replay=step('acknowledged_create_replay',lambda:client.lot_command('apply',body),body)
        assert replay['replayed']is True and replay['revision']==1 and image()==after
        delete=dict(company_id=client.identity['company'],request_id=ids['delete_request'],event_id=ids['delete_event'],document_id=ids['document'],revision=1,action='delete',reason='Selesai QA AVG; pembalik atas dokumen milik fixture',fingerprint=None,input=None)
        preview=step('delete_preview',lambda:client.lot_command('preview',delete));assert image()==after
        delete['fingerprint']=preview['fingerprint'];state['delete_command']=copy.deepcopy(delete);save()
        deleted=step('delete_apply',lambda:client.lot_command('apply',delete),delete)
        assert deleted['revision']==2
        final=step('after_delete',image)
        stock(final,raw,'10','6250000');stock(final,product,'0','0')
        assert final['journals']==before['journals'] and final['gl']==before['gl']
        lots=step('restored_lots',lambda:client.read_lot('lots',warehouse_id=warehouse,product_id=raw))['items']
        assert sorted((x['available_quantity_base'],x['operational_cost_minor'])for x in lots)==[('5','3000000'),('5','3250000')]
        replay=step('acknowledged_delete_replay',lambda:client.lot_command('apply',delete),delete)
        assert replay['replayed']is True and replay['revision']==2 and image()==final
        history=step('history',lambda:client.read_lot('history',id=ids['document']))
        assert [x['action']for x in history['items']]==['delete','create']
        assert assembled()[1][1]==FINAL
        state.update(status='PASS_REAL_PG_AVERAGE_BOOK_PHYSICAL_B_CREATE_REPLAY_DELETE',current=None,
            limitations=['Native public SQL synthetic oracle only, not HTTP/browser/hosted.',
                'Single main output with same inventory account; no variance journal.',
                'AVERAGE test configuration does not prescribe HMU accounting policy.'])
        save();print(json.dumps(dict(status=state['status'],database=state['database'],document_id=ids['document'],
            book_total_minor=p['book_total_minor'],operational_cost_minor=p['operational_cost_minor'],difference_minor=p['difference_minor'],journals=final['journals'])),flush=True)
    except Exception as error:
        state.update(status='STOP_READBACK_BEFORE_ANY_RETRY',error=str(error));save();raise


if __name__=='__main__':main()
