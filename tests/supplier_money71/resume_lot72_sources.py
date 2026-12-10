"""Resume only the two not-committed purchases after reviewed SQL correction.
The successful product/profile/FIFO fixture setup is never replayed.
"""
import json
from lot72_client import Client
from native_client import ROOT,literal
F=ROOT/'docs/qa/paket-pemasok-lot71'
def main():
    c=Client();old=json.loads((F/'LOT72-SOURCE-SEED-V3.json').read_text())
    assert old['current']=='purchase_a' and 'column reference "x" is ambiguous'in old['error']
    out=F/('LOT72-SOURCE-RESUME-'+c.manifest['module'][1][:12]+'.json');assert not out.exists(),'Reconcile existing attempt before new write'
    ids=old['ids'];g=old['warehouse'];raw=old['raw'];day=c.identity['today'];supplier=old['supplier']
    def u(x):return literal(x)+'::uuid'
    def j(x):return literal(json.dumps(x))+'::jsonb'
    state=dict(status='INTENT_RESUME_UNCOMMITTED_LOT_SOURCES',module=c.manifest['module'],database=c.manifest['database'],ids=ids,raw=raw,warehouse=g,supplier=supplier,results={},intents=[],current=None)
    def save():out.write_text(json.dumps(state,indent=2)+'\n')
    def step(name,q,write=False):
        state['current']=name
        if write:state['intents'].append(dict(name=name,state='SAVED_BEFORE_SOLE_PUBLIC_CALL'))
        save();result=c.sql(q);state['results'][name]=result
        if write:state['intents'][-1].update(state='COMMIT_ACK_OBSERVED',result=result)
        state['current']=None;save();return result
    save()
    try:
        assert step('journals_before','SELECT to_jsonb(count(*))FROM lajur.jurnal;')==72
        for name in('a','b'):
            assert step('reconcile_purchase_'+name,'SELECT to_jsonb(count(*))FROM lajur.pembelian_barang_stok WHERE id='+u(ids['purchase_'+name])+' OR permintaan_id='+u(ids['request_'+name])+';')==0
        assert step('preserved_new_products','SELECT to_jsonb(count(*))FROM lajur.produk WHERE id=ANY(ARRAY['+u(ids['raw'])+','+u(ids['product'])+']);')==2
        for name,value in(('a',3000000),('b',3250000)):
            items=[dict(produk=raw,satuan='kg',jumlah='5',nilai=value)]
            args=','.join((u(ids['purchase_'+name]),u(g),u(supplier),literal(day)+'::date',literal(day)+'::date','NULL::date',literal('QA72-'+name+'-'+ids['purchase_'+name][:8]),"'2100'",literal('Batch '+name.upper()+' harga '+('6000'if name=='a'else'6500')+' per kg'),j(items)))
            p=step('preview_purchase_'+name,"SELECT jsonb_build_object('snapshot',z,'fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_pembelian_barang("+args+')z)x;')
            tail=args[len(u(ids['purchase_'+name]))+1:]
            step('purchase_'+name,'SELECT to_jsonb(lajur.simpan_pembelian_barang('+u(ids['purchase_'+name])+','+u(ids['request_'+name])+','+literal(p['fingerprint'])+','+tail+'));',True)
        lots=c.read_lot('lots',warehouse_id=g,product_id=raw);state['results']['lots']=lots;save()
        assert len(lots['items'])==2 and {x['origin']['document_id']for x in lots['items']}=={ids['purchase_a'],ids['purchase_b']}
        assert sorted((x['available_quantity_base'],x['operational_cost_minor'])for x in lots['items'])==[('5','3000000'),('5','3250000')]
        assert step('journals_after','SELECT to_jsonb(count(*))FROM lajur.jurnal;')==74
        state.update(status='PASS_PUBLIC_LOT72_A_B_SEED',current=None);save()
        (F/'LOT72-ORACLE-CURRENT.json').write_text(json.dumps(state,indent=2)+'\n')
        print(json.dumps(dict(status=state['status'],module=state['module'],lots=lots)))
    except Exception as e:
        state.update(status='STOP_READBACK_BEFORE_ANY_RETRY',error=str(e));save();raise
if __name__=='__main__':main()
