"""S06/S08 through official dispatcher56; no internal47 calls or rights changes."""
import json
from decimal import Decimal
from native_client import ROOT,literal
from lot72_sources_support import Run,u,j,G,SUPPLIER
def main():
    r=Run('PHYSICAL-RETURN',('raw','opening','opening_request','purchase','purchase_key','invoice','invoice_key','invoice_item','update_key','delete_key','return_invoice','return_invoice_key','return_invoice_item','ret1','ret1_key','ret2','ret2_key'))
    h=json.loads((ROOT/'docs/qa/paket-pemasok-lot71/LOT72-SOURCES-PREPARE-6c41cdbdb4f3.json').read_text());customer=h['ids']['customer']
    p=r.product('raw');r.opening('opening',p,'5',500000)
    args=','.join((u(r.ids['purchase']),u(G),u(SUPPLIER),literal(r.day)+'::date',literal(r.day)+'::date','NULL::date',literal('SRC72-'+r.ids['purchase'][:8]),"'2100'","'QA72 second physical lot'",j([dict(produk=p,satuan='kg',jumlah='5',nilai=1000000)])))
    pv=r.step('purchase_preview',"SELECT jsonb_build_object('snapshot',z,'fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_pembelian_barang("+args+')z)x;')
    tail=args[len(u(r.ids['purchase']))+1:];r.step('purchase','SELECT to_jsonb(lajur.simpan_pembelian_barang('+u(r.ids['purchase'])+','+u(r.ids['purchase_key'])+','+literal(pv['fingerprint'])+','+tail+'));',True)
    def dispatch(op,body,name,write=False):return r.step(name,'SELECT lajur.permintaan_penjualan56('+literal(op)+','+j(body)+');',write)['data']
    def input_for(item,qty):
        row=dict(id=item,produk=r.ids['raw'],produk_revisi='1',deskripsi='QA72 direct physical',jumlah=qty,satuan='kg',harga='20000',diskon_jenis='persen',diskon='0',versi_ppn='')
        return dict(pelanggan=customer,tanggal=r.day,jatuh_tempo=r.day,termin='Custom',referensi='QA72 direct physical source',harga_termasuk_pajak=False,pesan='',item=[row],mode='langsung',gudang=G,akun_piutang='1200',akun_pendapatan=[dict(item=item,akun='4100')],sumber=[],alokasi_dp=[],alasan_penyesuaian='',tanggal_pajak=r.day,kejadian_pajak='penyerahan')
    def invoice(name,item,key,qty):
        body=dict(akar=r.ids[name],revisi=0,raw=input_for(r.ids[item],qty));pv=dispatch('pratinjau_tagihan47',body,name+'_preview');body.update(key=r.ids[key],fp=pv['fingerprint']);r.s[name+'_body']=body;r.save()
        return dispatch('simpan_tagihan47',body,name,True)
    created=invoice('invoice','invoice_item','invoice_key','4');r.s['direct_created']=r.facts();r.save()
    body=dict(akar=r.ids['invoice'],revisi=1,raw=input_for(r.ids['invoice_item'],'3'),alasan='QA72 correction quantity')
    pv=dispatch('pratinjau_koreksi_tagihan47',body,'direct_update_preview');body.update(key=r.ids['update_key'],fp=pv['fingerprint']);r.s['update_body']=body;r.save();dispatch('simpan_koreksi_tagihan47',body,'direct_update',True)
    r.s['direct_updated']=r.facts();r.save()
    body=dict(akar=r.ids['invoice'],revisi=2,alasan='QA72 void source')
    pv=dispatch('pratinjau_hapus_tagihan47',body,'direct_delete_preview');body.update(key=r.ids['delete_key'],fp=pv['fingerprint']);r.s['delete_body']=body;r.save();dispatch('hapus_tagihan47',body,'direct_delete',True)
    deleted=r.facts();r.s['direct_deleted']=deleted;r.save()
    assert sum(Decimal(str(x['perubahan_jumlah']))for x in deleted['public']['stock']if x['produk_id']==r.ids['raw'])==10
    invoice('return_invoice','return_invoice_item','return_invoice_key','6');sold=r.facts();r.s['sold_multilot']=sold;r.save()
    sources=dispatch('sumber_retur_tagihan53',dict(tagihan=r.ids['return_invoice']),'return_sources')
    assert len(sources)==1 and sources[0]['jumlah_tersisa']=='6'
    def ret(name,key,qty):
        raw=dict(tanggal=r.day,alasan='QA72 partial ambiguous physical batch',akun_kredit='',item=[dict(sumber=sources[0]['value'],jumlah=qty,gudang=G,kondisi='layak_jual')],referensi_pajak='',tanggal_pajak='',dokumen_pajak_sah=False)
        body=dict(tagihan=r.ids['return_invoice'],akar=r.ids[name],raw=raw)
        pv=dispatch('pratinjau_retur47',body,name+'_preview');body.update(key=r.ids[key],fp=pv['fingerprint']);r.s[name+'_body']=body;r.save()
        return dispatch('simpan_retur47',body,name,True)
    e1=ret('ret1','ret1_key','2');f1=r.facts();r.s['after_return2']=f1;r.save()
    event1=[e for e in f1['aux']['events']if e['modul_kanonis']=='sales_return'and e['event_kanonis']==e1];assert len(event1)==1
    lots1=[x for x in f1['aux']['lots']if x['sumber_event']==event1[0]['id']]
    assert len(lots1)==1 and lots1[0]['biaya_batch_asal']is None and lots1[0]['nilai_buku_asal']is not None
    assert all(x['unknown_mapping']for x in event1[0]['payload']['return_origins'])
    e2=ret('ret2','ret2_key','4');f2=r.facts();r.s['after_return4']=f2;r.save()
    event2=[e for e in f2['aux']['events']if e['modul_kanonis']=='sales_return'and e['event_kanonis']==e2];assert len(event2)==1
    lots2=[x for x in f2['aux']['lots']if x['sumber_event']==event2[0]['id']]
    assert len(lots2)==1 and lots2[0]['biaya_batch_asal']is None and lots2[0]['id']!=lots1[0]['id']
    assert all(x['unknown_mapping']for x in event2[0]['payload']['return_origins'])
    assert sum(Decimal(str(x['perubahan_jumlah']))for x in f2['public']['stock']if x['produk_id']==r.ids['raw'])==10
    r.finish(dict(cases=['S06 direct physical51 create/update/delete','S08 partial2 ofmultilot6 then remainder4 remainunknown,no originlot doubleclaim'],limits=['No singlelot exactreturn or prefrontier return in this receipt','No return reversal after unknownmapping in this receipt']))
if __name__=='__main__':main()
