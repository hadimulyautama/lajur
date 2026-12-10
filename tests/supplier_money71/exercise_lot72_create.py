"""Actual public PG oracle: choose batch B while canonical book method is FIFO.
No mocks/private-function calls, and no automatic retry of unknown writes.
"""
import copy,json,uuid
from lot72_client import Client
from native_client import ROOT,literal
F=ROOT/'docs/qa/paket-pemasok-lot71'
def main():
    seed=json.loads((F/'LOT72-ORACLE-CURRENT.json').read_text());assert seed['status']=='PASS_PUBLIC_LOT72_A_B_SEED'
    c=Client();previous=json.loads((F/('LOT72-CREATE-'+c.manifest['module'][1][:12]+'.json')).read_text());assert previous['intents']==[] and previous['current']=='before'
    out=F/('LOT72-CREATE-'+c.manifest['module'][1][:12]+'-v2.json');assert not out.exists()
    ids=seed['ids'];raw=seed['raw'];g=seed['warehouse'];day=c.identity['today']
    def u(x):return literal(x)+'::uuid'
    def image():
        return c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'gl',(SELECT jsonb_object_agg(akun,n::text)FROM(SELECT akun,sum(debit::numeric-kredit::numeric)n FROM lajur.baris_jurnal GROUP BY akun)x),'stock',(SELECT coalesce(jsonb_object_agg(p::text,jsonb_build_object('quantity',q::text,'value',v::text)),'{}')FROM(SELECT produk_id p,sum(perubahan_jumlah)q,sum(perubahan_nilai)v FROM lajur.peristiwa_stok WHERE gudang_id="+u(g)+" GROUP BY produk_id)x));")
    lots=c.read_lot('lots',warehouse_id=g,product_id=raw)['items'];b=next(x for x in lots if x['origin']['document_id']==ids['purchase_b'])
    body=dict(company_id=c.identity['company'],request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,action='create',reason='',fingerprint=None,input=dict(warehouse_id=g,date=day,manufactured_product_id=ids['product'],formula_revision=1,reference='QA72 actual batch B',output=dict(quantity='1',unit='kg'),materials=[dict(product_id=raw,unit='kg',quantity='2',lots=[dict(lot_id=b['lot_id'],revision=b['revision'],quantity_base='2')])],process_costs=[],byproducts=[],book_allocation_basis='',operational_allocation=None))
    s=dict(status='INTENT_PUBLIC_LOT72_CREATE',database=c.manifest['database'],module=c.manifest['module'],command=body,current=None,results={},intents=[])
    def save():out.write_text(json.dumps(s,indent=2)+'\n')
    def step(name,fn,write=False):
        s['current']=name
        if write:s['intents'].append(dict(name=name,state='SAVED_BEFORE_PUBLIC_CALL',command=copy.deepcopy(body)))
        save();r=fn();s['results'][name]=r
        if write:s['intents'][-1].update(state='COMMIT_ACK_OBSERVED',result=r)
        s['current']=None;save();return r
    try:
        save();before=step('before',image)
        assert before['journals']==74 and before['stock'][raw]==dict(quantity='10',value='6250000')
        p=step('preview',lambda:c.lot_command('preview',body))
        assert (p['book_total_minor'],p['operational_cost_minor'],p['difference_minor'])==('1200000','1300000','100000')
        assert p['materials'][0]['lots'][0]['lot_id']==b['lot_id'] and p['journal']==[]
        assert image()==before,'Preview wrote data'
        body['fingerprint']=p['fingerprint'];s['command']=body;save()
        ack=step('apply',lambda:c.lot_command('apply',body),True)
        assert ack['document_id']==body['document_id'] and ack['event_id']==body['event_id'] and ack['revision']==1
        detail=step('detail',lambda:c.read_lot('detail',id=body['document_id']))
        assert detail['summary']['status']=='active' and detail['preview']==p
        after=step('after',image)
        assert after['journals']==74 and after['gl']==before['gl'],'Same-account conversion must not invent variance journal'
        assert after['stock'][raw]==dict(quantity='8',value='5050000') and after['stock'][ids['product']]==dict(quantity='1',value='1200000')
        remaining=step('remaining_lots',lambda:c.read_lot('lots',warehouse_id=g,product_id=raw))
        assert next(x for x in remaining['items']if x['lot_id']==b['lot_id'])['available_quantity_base']=='3'
        replay=step('deliberate_acknowledged_replay',lambda:c.lot_command('apply',body),True)
        assert replay['document_id']==ack['document_id'] and replay['event_id']==ack['event_id'] and replay['replayed']is True
        assert image()==after
        s.update(status='PASS_REAL_PG_BATCH_B_FIFO_BOOK_CREATE_REPLAY',current=None,limits=['Not HTTP/browser or hosted proof','Synthetic FIFO only; no accounting policy set for HMU']);save()
        print(json.dumps(dict(status=s['status'],document_id=body['document_id'],preview_values={k:p[k]for k in('book_total_minor','operational_cost_minor','difference_minor')},after=after)))
    except Exception as e:
        s.update(status='STOP_READBACK_BEFORE_ANY_RETRY',error=str(e));save();raise
if __name__=='__main__':main()
