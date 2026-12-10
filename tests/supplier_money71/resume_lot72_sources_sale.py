"""Resume after preview-only invalid NULL due date; never repeat opening writes."""
import json
from native_client import ROOT,literal
from lot72_sources_support import Run,u,j,G
def main():
    r=Run.resume('OPENING-SALE','sale_preview_valid_due');assert 'akun kontrol piutang'in r.s['error']
    assert r.c.sql('SELECT to_jsonb(count(*))FROM lajur.faktur_barang_stok WHERE id='+u(r.ids['sale'])+';')==0
    r.s['resume_reason']='Preview fixture needs explicit due date and existing valid receivable1200. New account1201 without parent was not a valid receivable control; no sale write had been attempted.';r.save()
    h=json.loads((ROOT/'docs/qa/paket-pemasok-lot71/LOT72-SOURCES-PREPARE-6c41cdbdb4f3.json').read_text())
    items=[dict(produk=r.ids['raw'],satuan='kg',jumlah='2',harga='20000',pendapatan='4100')]
    tail=','.join((u(G),u(h['ids']['customer']),literal(r.day)+'::date',literal(r.day)+'::date',"'1200'","'QA72 direct sale'",j(items)))
    p=r.step('sale_preview_valid_due',"SELECT jsonb_build_object('snapshot',z,'fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_faktur_barang31("+u(r.ids['sale'])+','+tail+')z)x;')
    sql='SELECT to_jsonb(lajur.simpan_faktur_barang31('+u(r.ids['sale'])+','+u(r.ids['sale_request'])+','+literal(p['fingerprint'])+','+tail+'));'
    r.step('sale',sql,True);before=r.facts();r.s['after_sale']=before;r.save()
    r.step('sale_exact_replay',sql,True);assert before==r.facts()
    e=[e for e in before['aux']['events']if e['modul_kanonis']=='sale'and e['event_kanonis']==r.ids['sale']]
    assert len(e)==1 and e[0]['sumber'][0]['source_item_key']=='sale31:1'
    assert sum(x['perubahan_jumlah']for x in before['aux']['rows']if x['event_id']==e[0]['id'])==-2
    r.finish(dict(cases=['S01 opening known + inverse/replacement ordinal0','S04 sale31 + exact replay','activation historical unknown public-reader proof']))
if __name__=='__main__':main()
