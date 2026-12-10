"""S01/S04 public source runtime, only authorized source-only synthetic DB."""
import json
from native_client import ROOT,literal
from lot72_sources_support import Run,u,j,G,observer
def main():
    r=Run('OPENING-SALE',('raw','opening','opening_request','replacement','replacement_request','sale','sale_request'))
    p=r.product('raw');doc,_=r.opening('opening',p,'10',1000000)
    first=r.facts();r.s['after_opening']=first;r.save()
    assert len([e for e in first['aux']['events']if e['modul_kanonis']=='opening'and e['event_kanonis']==doc])==1
    history=json.loads((ROOT/'docs/qa/paket-pemasok-lot71/LOT72-SOURCES-PREPARE-6c41cdbdb4f3.json').read_text())
    oldlots=r.lots(history['ids']['history_product']);r.s['historical_unidentified_reader']=oldlots;r.save()
    assert len(oldlots['items'])==1 and oldlots['items'][0]['operational_cost_minor']is None
    repl,_=r.opening('replacement',p,'12',1200000,doc)
    after=r.facts();r.s['after_opening_correction']=after;r.save()
    ev=[e for e in after['aux']['events']if e['modul_kanonis']=='opening'and e['event_kanonis']==repl]
    assert len(ev)==2 and{e['jenis_kaki']for e in ev}=={'masuk','balik'}
    items=[dict(produk=p,satuan='kg',jumlah='2',harga='20000',pendapatan='4100')]
    cust=history['ids']['customer'];tail=','.join((u(G),u(cust),literal(r.day)+'::date',literal(r.day)+'::date',"'1201'","'QA72 direct sale'",j(items)))
    preview=r.step('sale_preview',"SELECT jsonb_build_object('snapshot',z,'fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_faktur_barang31("+u(r.ids['sale'])+','+tail+')z)x;')
    sql='SELECT to_jsonb(lajur.simpan_faktur_barang31('+u(r.ids['sale'])+','+u(r.ids['sale_request'])+','+literal(preview['fingerprint'])+','+tail+'));'
    r.step('sale',sql,True);before=r.facts();r.s['after_sale']=before;r.save()
    r.step('sale_exact_replay',sql,True);assert before==r.facts()
    saleev=[e for e in before['aux']['events']if e['modul_kanonis']=='sale'and e['event_kanonis']==r.ids['sale']]
    assert len(saleev)==1 and saleev[0]['sumber'][0]['source_item_key']=='sale31:1'
    rows=[x for x in before['aux']['rows']if x['event_id']==saleev[0]['id']]
    assert sum(x['perubahan_jumlah']for x in rows)==-2
    r.finish(dict(cases=['S01 opening known + inverse/replacement ordinal0','S04 sale31 + exact replay','activation historical unknown public-reader proof'],limits=['No salesreturn/shipment/receipt tested by this receipt']))
if __name__=='__main__':main()
