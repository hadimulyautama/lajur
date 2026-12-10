"""S05 official order44/shipment46 and linked invoice56, synthetic DB only."""
import json
from decimal import Decimal
from native_client import ROOT,literal
from lot72_sources_support import Run,u,j,G
def main():
    r=Run.resume('SHIPMENT','master_account_1202')
    assert 'sudah memiliki jurnal tidak dapat menjadi induk'in r.s['error']
    assert r.c.sql("SELECT to_jsonb(count(*))FROM lajur.rekening WHERE kode IN('1202','1203');")==0
    r.s['resume_reason']='Public account guard correctly rejects creating child of used1200. No master/stock/order write yet; use valid existing1200 as unbilled and invoice control; no rule bypass.';r.save()
    prep=json.loads((ROOT/'docs/qa/paket-pemasok-lot71/LOT72-SOURCES-PREPARE-6c41cdbdb4f3.json').read_text());customer=prep['ids']['customer']
    p=r.product('raw',25);r.opening('opening',p,'2500',250000000)
    raw=dict(pelanggan=customer,tanggal=r.day,jatuh_tempo='',termin='Custom',referensi='QA72 order source',harga_termasuk_pajak=False,pesan='',item=[dict(id=r.ids['line'],produk=p,produk_revisi='1',deskripsi='Barang sumber',jumlah='100',satuan='karung',harga='400000',diskon_jenis='persen',diskon='0',versi_ppn='')])
    before=r.facts();porder=r.step('order_preview','SELECT lajur.pratinjau_pemesanan44('+u(r.ids['order'])+',0,'+j(raw)+',NULL::uuid);')
    r.step('order','SELECT to_jsonb(lajur.simpan_pemesanan44('+u(r.ids['order'])+',0,'+u(r.ids['order_key'])+",'buat','open',"+j(raw)+','+literal(porder['fingerprint'])+',NULL::uuid));',True);assert before==r.facts()
    def ship(root,rev,key,qty,action):
        raw=dict(tanggal=r.day,jatuh_tempo=r.day,gudang=G,item=r.ids['line'],jumlah=qty,akun_belum_tagih='1200',akun_pendapatan='4100',referensi='QA72 shipment',serah_terima='ya')
        args=','.join((u(r.ids['order']),'1',u(r.ids[root]),str(rev),literal(action),j(raw)))
        pv=r.step(root+'_'+action+'_preview','SELECT lajur.pratinjau_pengiriman46('+args+');')
        sql='SELECT to_jsonb(lajur.simpan_pengiriman46('+','.join((u(r.ids['order']),'1',u(r.ids[root]),str(rev),u(r.ids[key]),literal(action),j(raw),literal(pv['fingerprint'])))+'));'
        return r.step(root+'_'+action,sql,True),sql
    vtemp,_=ship('temp',0,'temp_key','60','buat');r.s['temp_created']=r.facts();r.save()
    vupdate,_=ship('temp',1,'temp_update_key','50','ubah');r.s['temp_updated']=r.facts();r.save()
    vdelete,_=ship('temp',2,'temp_delete_key','50','hapus');deleted=r.facts();r.s['temp_deleted']=deleted;r.save()
    assert sum(Decimal(str(x['perubahan_jumlah']))for x in deleted['public']['stock']if x['produk_id']==r.ids['raw'])==2500
    va,asql=ship('shipa',0,'shipa_key','60','buat');a=r.facts();r.step('shipa_replay',asql,True);assert a==r.facts()
    vb,_=ship('shipb',0,'shipb_key','40','buat');b=r.facts();r.s['after_shipments']=b;r.s['shipment_versions']=dict(temp=vtemp,updated=vupdate,deleted=vdelete,a=va,b=vb);r.save()
    assert sum(Decimal(str(x['perubahan_jumlah']))for x in b['public']['stock']if x['produk_id']==r.ids['raw'])==0
    item=dict(id=r.ids['invoice_line'],produk=r.ids['raw'],produk_revisi='1',deskripsi='Tagihan pengiriman source72',jumlah='60',satuan='karung',harga='400000',diskon_jenis='persen',diskon='0',versi_ppn='')
    rawinvoice=dict(pelanggan=customer,tanggal=r.day,jatuh_tempo=r.day,termin='Custom',referensi='QA72 linked billing no stock twice',harga_termasuk_pajak=False,pesan='',item=[item],mode='dari_pengiriman',gudang='',akun_piutang='1200',akun_pendapatan=[dict(item=item['id'],akun='4100')],sumber=[dict(item=item['id'],pengiriman=va,jumlah='60')],alokasi_dp=[],alasan_penyesuaian='',tanggal_pajak='',kejadian_pajak='')
    pp=dict(akar=r.ids['invoice'],revisi=0,raw=rawinvoice)
    pv=r.step('linked_invoice_preview',"SELECT lajur.permintaan_penjualan56('pratinjau_tagihan47',"+j(pp)+');')['data']
    pp.update(key=r.ids['invoice_key'],fp=pv['fingerprint']);r.s['invoice_command']=pp;r.save()
    r.step('linked_invoice',"SELECT lajur.permintaan_penjualan56('simpan_tagihan47',"+j(pp)+');',True)
    billed=r.facts();assert billed['public']['stock']==b['public']['stock']
    assert billed['aux']['events']==b['aux']['events']and billed['aux']['lots']==b['aux']['lots']and billed['aux']['rows']==b['aux']['rows']
    r.finish(dict(cases=['S05 shipment create/update/delete +60/40+replay','linked invoice56 does not duplicate stock or lots'],limits=['No race/period or directphysical51/retur proven here']))
if __name__=='__main__':main()
