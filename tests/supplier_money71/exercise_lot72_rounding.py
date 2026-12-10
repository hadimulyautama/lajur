"""Three six-decimal withdrawals conserve one minor unit; real zero is known."""
import json
from decimal import Decimal
from lot72_extra_oracle_support import Oracle, stock, u, literal


def main():
    keys=['raw','product','master_request','purchase','purchase_request']
    keys += [name+'_'+str(i)for i in range(1,4)for name in ('document','event','request')]
    q=Oracle('LOT72-MICRO-ORACLE',keys);ids=q.ids;c=q.client;raw=ids['raw'];product=ids['product']
    try:
        initial=q.step('initial',q.image)
        q.write('raw_master','SELECT to_jsonb(lajur.simpan_produk('+u(raw)+",0,"+literal('QA72-MICRO-'+raw[:8])+",'Bahan mikro sintetis','barang','Bahan baku','','kg',false,true,NULL,NULL,NULL,'5100',true,'[]'::jsonb));")
        q.profile('raw_profile',raw)
        q.manufactured('MICRO',product,ids['master_request'],raw)
        q.profile('output_profile',product)
        assert q.image()==initial
        q.purchase('micro_purchase',raw,ids['purchase'],ids['purchase_request'],'0.000003',1)
        before=q.step('before_conversion',q.image);stock(before,raw,'0.000003','1')
        values=[];output_lots=[]
        for n in range(1,4):
            sources=q.step('source_lots_'+str(n),lambda:c.read_lot('lots',warehouse_id=q.warehouse,product_id=raw))['items']
            assert len(sources)==1
            body=q.command(product,raw,sources[0],'0.000001','0.000001',ids['document_'+str(n)],ids['event_'+str(n)],ids['request_'+str(n)])
            snapshot=q.image()
            p=q.step('preview_'+str(n),lambda:c.lot_command('preview',body))
            assert p['operational_cost_minor']is not None and p['difference_minor']=='0'
            assert p['book_total_minor']==p['operational_cost_minor'] and p['journal']==[]
            assert q.image()==snapshot
            value=int(p['operational_cost_minor']);values.append(value)
            body['fingerprint']=p['fingerprint']
            ack=q.step('apply_'+str(n),lambda:c.lot_command('apply',body),body)
            assert ack['revision']==1
            after=q.step('after_'+str(n),q.image)
            assert after['journals']==before['journals'] and after['gl']==before['gl']
            stock(after,raw,str(Decimal('0.000003')-Decimal('0.000001')*n),str(1-sum(values)))
            stock(after,product,str(Decimal('0.000001')*n),str(sum(values)))
            result=q.step('output_lots_'+str(n),lambda:c.read_lot('lots',warehouse_id=q.warehouse,product_id=product))['items']
            # Every output is born as a distinct physical lot. All carry an
            # explicit operational value, including real0 rather than NULL.
            assert len(result)==n and all(x['operational_cost_minor']is not None for x in result)
            assert sum(int(x['operational_cost_minor'])for x in result)==sum(values)
            output_lots=result
            replay=q.step('acknowledged_replay_'+str(n),lambda:c.lot_command('apply',body),body)
            assert replay['replayed']is True and q.image()==after
        assert values==[0,1,0] and sum(values)==1
        assert sorted(x['operational_cost_minor']for x in output_lots)==['0','0','1']
        empty=q.step('source_exhausted',lambda:c.read_lot('lots',warehouse_id=q.warehouse,product_id=raw))
        assert empty['items']==[]
        q.state['rounding_minor_sequence']=values;q.save()
        q.complete('PASS_PUBLIC72_MICRO_REMAINDER_0_1_0_KNOWN_ZERO',[
            'Synthetic native public PostgreSQL oracle only; not HTTP/browser/hosted.',
            'Canonical conversion accepts positive quantity with zero book value; transfer fallback unnecessary.',
            'Three distinct source/output events and acknowledged replays; not a concurrency benchmark.'])
        print(json.dumps(dict(status=q.state['status'],database=q.state['database'],rounding_minor_sequence=values,output_lots=len(output_lots))),flush=True)
    except Exception as error:
        q.state.update(status='STOP_READBACK_BEFORE_ANY_RETRY',error=str(error));q.save();raise


if __name__=='__main__':main()
