"""Self/circular material is legitimate; consume only the old physical lot."""
import copy
import json
import uuid
from lot72_extra_oracle_support import Oracle, stock


def main():
    q=Oracle('LOT72-SELF-ORACLE',('product','master_request','purchase','purchase_request','document','event','request'))
    ids=q.ids;c=q.client;product=ids['product']
    try:
        initial=q.step('initial',q.image)
        # Canonical28 deliberately permits circular recipes and inserts the
        # product before snapshotting its formula. Do not create a plain SKU
        # first, or change an existing product to manufacturing.
        q.manufactured('SELF',product,ids['master_request'],product,True)
        q.profile('self_profile',product)
        assert q.image()==initial
        formula=q.step('formula',lambda:c.read_lot('formula',id=product))
        assert formula['materials'][0]['product']['value']==product
        q.purchase('self_purchase',product,ids['purchase'],ids['purchase_request'],'5',3000000)
        before=q.step('before_conversion',q.image);stock(before,product,'5','3000000')
        old=q.step('old_lots',lambda:c.read_lot('lots',warehouse_id=q.warehouse,product_id=product))['items']
        assert len(old)==1 and old[0]['origin']['document_id']==ids['purchase']
        body=q.command(product,product,old[0],'1','0.8',ids['document'],ids['event'],ids['request'])
        preview=q.step('preview',lambda:c.lot_command('preview',body))
        assert preview['policy']['method']=='AVERAGE'
        assert (preview['book_total_minor'],preview['operational_cost_minor'],preview['difference_minor'])==('600000','600000','0')
        assert preview['journal']==[] and q.image()==before
        body['fingerprint']=preview['fingerprint']
        ack=q.step('apply',lambda:c.lot_command('apply',body),body);assert ack['revision']==1
        after=q.step('after_conversion',q.image);stock(after,product,'4.8','3000000')
        assert after['journals']==before['journals'] and after['gl']==before['gl']
        lots=q.step('after_lots',lambda:c.read_lot('lots',warehouse_id=q.warehouse,product_id=product))['items']
        assert len(lots)==2
        remaining=next(x for x in lots if x['lot_id']==old[0]['lot_id'])
        output=next(x for x in lots if x['lot_id']!=old[0]['lot_id'])
        assert (remaining['available_quantity_base'],remaining['operational_cost_minor'])==('4','2400000')
        assert (output['available_quantity_base'],output['operational_cost_minor'])==('0.8','600000')
        assert output['origin']['kind']=='conversion' and output['origin']['document_id']!=ids['purchase']
        assert output['origin']['document_id'] is not None and output['origin_quantity_base']=='0.8'
        assert output['origin']['detail_path']=='/manufaktur/konversi/dokumen/'+ids['document']
        eligible=q.step('correction_choices',lambda:c.read_lot('lots',id=ids['document'],document_revision=1,warehouse_id=q.warehouse,product_id=product))['items']
        assert output['lot_id']not in {x['lot_id']for x in eligible}
        # Allocation fits0.8 current output quantity; it must still fail because
        # that output belongs to the very conversion being corrected.
        bad=copy.deepcopy(body);bad.update(request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),revision=1,action='update',reason='Oracle rejects own active output',fingerprint=None)
        bad['input']['output']['quantity']='0.4'
        bad['input']['materials'][0].update(quantity='0.5',lots=[dict(lot_id=output['lot_id'],revision=output['revision'],quantity_base='0.5')])
        q.state['negative_preview_intent']=bad;q.save()
        try:c.lot_command('preview',bad)
        except RuntimeError as error:
            assert 'Lot tidak tersedia untuk bahan dan gudang ini'in str(error)
            q.state['results']['own_active_output_rejected']=str(error);q.save()
        else:raise AssertionError('Own active output accepted as its own input')
        assert q.image()==after
        replay=q.step('acknowledged_replay',lambda:c.lot_command('apply',body),body)
        assert replay['replayed']and replay['revision']==1 and q.image()==after
        q.complete('PASS_PUBLIC72_SELF_RECIPE_OLD_LOT_CHAIN_OWN_OUTPUT_DENIED',[
            'Synthetic public PostgreSQL oracle only; not HTTP/browser/hosted.',
            'Active conversion retained as auditable self/circular recipe example.'])
        print(json.dumps(dict(status=q.state['status'],database=q.state['database'],document_id=ids['document'],old_lot=remaining['lot_id'],output_lot=output['lot_id'])),flush=True)
    except Exception as error:
        q.state.update(status='STOP_READBACK_BEFORE_ANY_RETRY',error=str(error));q.save();raise


if __name__=='__main__':main()
