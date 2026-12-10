"""S07 exact legacy31 return+inverse; S11 public preinstall-opening correction."""
import json
from native_client import ROOT,literal
from lot72_sources_support import Run,u,j,G
def main():
    r=Run('EXACT-HISTORICAL',('ret','ret_key','ret_delete_key','hist_replacement','hist_replacement_request'))
    prior=json.loads((ROOT/'docs/qa/paket-pemasok-lot71/LOT72-SOURCES-OPENING-SALE-6c41cdbdb4f3.json').read_text());assert prior['status']=='PASS_PUBLIC_SOURCE_CASE'
    sale=prior['ids']['sale'];product=prior['ids']['raw']
    def dispatch(op,body,name,write=False):return r.step(name,'SELECT lajur.permintaan_penjualan56('+literal(op)+','+j(body)+');',write)['data']
    before=r.facts();r.s['before_exact_return']=before;r.save()
    src=dispatch('sumber_retur_tagihan53',dict(tagihan=sale),'legacy31_return_sources');assert len(src)==1 and src[0]['jumlah_tersisa']=='2'
    raw=dict(tanggal=r.day,alasan='QA72 exact single physical lot',akun_kredit='',item=[dict(sumber=src[0]['value'],jumlah='1',gudang=G,kondisi='layak_jual')],referensi_pajak='',tanggal_pajak='',dokumen_pajak_sah=False)
    body=dict(tagihan=sale,akar=r.ids['ret'],raw=raw);pv=dispatch('pratinjau_retur47',body,'single_return_preview');body.update(key=r.ids['ret_key'],fp=pv['fingerprint']);r.s['return_body']=body;r.save();eid=dispatch('simpan_retur47',body,'single_return',True)
    returned=r.facts();r.s['after_single_return']=returned;r.save()
    e=[e for e in returned['aux']['events']if e['modul_kanonis']=='sales_return'and e['event_kanonis']==eid];assert len(e)==1
    assert all(not x['unknown_mapping']for x in e[0]['payload']['return_origins'])
    assert len(returned['aux']['lots'])==len(before['aux']['lots'])
    rb=[x for x in returned['aux']['rows']if x['event_id']==e[0]['id']];assert len(rb)==1 and rb[0]['perubahan_jumlah']==1 and rb[0]['perubahan_biaya_batch']==100000
    body=dict(tagihan=sale,akar=r.ids['ret'],revisi=1,aksi='hapus',raw=raw);pv=dispatch('pratinjau_koreksi_retur47',body,'single_return_delete_preview');body.update(key=r.ids['ret_delete_key'],fp=pv['fingerprint']);r.s['delete_body']=body;r.save();dispatch('simpan_koreksi_retur47',body,'single_return_delete',True)
    removed=r.facts();r.s['after_single_return_delete']=removed;r.save()
    def physical(rows):
        from decimal import Decimal
        out={}
        for x in rows:
            k=(x['lot_id'],x['gudang_id']);q,v=out.get(k,(Decimal(0),0));out[k]=(q+Decimal(str(x['perubahan_jumlah'])),None if v is None or x['perubahan_biaya_batch']is None else v+x['perubahan_biaya_batch'])
        return{k:v for k,v in out.items()if v[0]!=0 or(v[1]is not None and v[1]!=0)}
    assert physical(before['aux']['rows'])==physical(removed['aux']['rows'])
    r.s['single_return_case']='PASS_EXACT_RESTORE_AND_INVERSE';r.save()
    prep=json.loads((ROOT/'docs/qa/paket-pemasok-lot71/LOT72-SOURCES-PREPARE-6c41cdbdb4f3.json').read_text())
    original=prep['ids']['history_opening'];history_product=prep['ids']['history_product']
    r.opening('hist_replacement',history_product,'3',300000,original)
    final=r.facts();r.s['historical_final']=final;r.save()
    he=[e for e in final['aux']['events']if e['modul_kanonis']=='opening'and e['event_kanonis']==r.ids['hist_replacement']and e['jenis_kaki']=='balik']
    assert len(he)==1 and he[0]['jenis']=='historical_inverse'and he[0]['asal_id']is None and he[0]['payload']['canonical_original_leg_id']==original
    rr=[x for x in final['aux']['rows']if x['event_id']==he[0]['id']]
    assert len(rr)==1 and rr[0]['perubahan_jumlah']==-2 and rr[0]['perubahan_biaya_batch']is None
    r.finish(dict(cases=['S07 legacy31 tracked singlelot restore+returninverse','S11 preinstall legitimate publicopening historicalinverse'],limits=['No prefrontier sale-return or rawconversion bookNULL inverse in this receipt']))
if __name__=='__main__':main()
