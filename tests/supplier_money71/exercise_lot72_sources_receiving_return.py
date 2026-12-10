"""S03/S09 through official public65/68/69, source-only DB, one-shot intents."""
import copy,json
from decimal import Decimal
from native_client import literal
from lot72_sources_support import Run,u,j,G,SUPPLIER,observer
def main():
    r=Run('RECEIVING-RETURN',('raw','po','po_event','po_request','line1','line2','receipt1','receipt1_event','receipt1_request','receipt2','receipt2_event','receipt2_request','invoice','invoice_event','invoice_request','return','return_event','return_request','return_update_event','return_update_request','return_delete_event','return_delete_request'))
    def read68(kind,**kw):
        p=dict(company_id=r.t,id=None,order_id=None,q='',page=1,per_page=20,kind=None,selected=None)|kw
        return r.step('read68_'+kind,'SELECT lajur.baca_penerimaan_barang68('+literal(kind)+','+j(p)+');')
    def read69(kind,**kw):
        p=dict(company_id=r.t,id=None,document_kind=None,account_kind=None,selected=None,q='',page=1,per_page=20,as_of=None)|kw
        return r.step('read69_'+kind,'SELECT lajur.baca_penyelesaian_pembelian69('+literal(kind)+','+j(p)+');')
    unit=r.step('karung_exists',"SELECT to_jsonb(count(*))FROM lajur.satuan WHERE kode='karung';")
    if not unit:r.step('karung_create',"SELECT to_jsonb(lajur.tambah_satuan('karung','Karung sintetis','massa'));",True)
    credit=r.step('vendor_credit_exists',"SELECT to_jsonb(count(*))FROM lajur.rekening WHERE kode='1401';")
    if not credit:r.step('vendor_credit_create',"SELECT to_jsonb(lajur.buat_rekening('1401','Kredit pemasok sintetis72','aset','debit',NULL::text));",True)
    p=r.product('raw',25);before=r.facts();r.s['before_po']=before;r.save()
    rows=[]
    for key,q in(('line1','100'),('line2','2')):
        rows.append(dict(id=r.ids[key],produk=p,nama='Barang QA source72',jenis='',merek='',model='',spesifikasi='',deskripsi='',jumlah=q,satuan='karung',harga='10000',produk_revisi='1',mode_pajak='tanpa_pajak',pajak_id='',versi_pajak=''))
    raw=dict(tujuan='stok',pemasok=SUPPLIER,tanggal=r.day,berlaku_sampai='',nomor_pemasok='',termin='',referensi='QA72 two raw rows same SKU',pesan='',item=rows)
    pv=r.step('po_preview',"SELECT jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'))FROM(SELECT lajur.pratinjau_dokumen_pengadaan67("+u(r.ids['po'])+",0,'pesanan',"+j(raw)+',NULL::uuid)s)z;')
    raw['_pratinjau']=pv['fingerprint'];r.step('po_save','SELECT to_jsonb(lajur.simpan_dokumen_pembelian65('+','.join(u(r.ids[k])for k in('po','po_event','po_request'))+",0,'buat','pesanan',"+j(raw)+",NULL::uuid,''));",True)
    assert before==r.facts(),'PO unexpectedly posted'
    order=read68('order',id=r.ids['po']);r.s['order_original']=order;r.save()
    assert len(order['items'])==2 and{Decimal(x['ratio_base'])for x in order['items']}=={Decimal(25)}
    def receipt(key,q1,q2):
        quantities=[dict(order_item_id=r.ids['line1'],quantity=q1),dict(order_item_id=r.ids['line2'],quantity=q2)]
        body=dict(company_id=r.t,request_id=r.ids[key+'_request'],event_id=r.ids[key+'_event'],receipt_id=r.ids[key],revision=0,order_id=r.ids['po'],order_revision=order['summary']['revision'],action='receive',reason='',fingerprint=None,input=dict(warehouse_id=G,received_on=r.day,delivery_number='QA72-'+key,reference='Source coverage '+key,items=quantities,recognition=dict(control_on=r.day,grni_account='2199',evidence='Synthetic ownership/control proof',costs=[dict(order_item_id=x['order_item_id'],unit_cost_minor='1000000')for x in quantities])))
        p=r.step(key+'_preview','SELECT lajur.pratinjau_penerimaan_barang68('+j(body)+');');body['fingerprint']=p['fingerprint'];r.s[key+'_body']=copy.deepcopy(body);r.save()
        sql='SELECT lajur.simpan_penerimaan_barang68('+j(body)+');';r.step(key,sql,True)
        return sql
    sql1=receipt('receipt1','60','1');after1=r.facts();r.s['after_receipt1']=after1;r.save()
    r.step('receipt1_replay',sql1,True);assert after1==r.facts()
    ev1=[e for e in after1['aux']['events']if e['modul_kanonis']=='receiving'and e['dokumen_id']==r.ids['receipt1']]
    assert len(ev1)==1 and len(ev1[0]['sumber'])==2
    assert{a['source_item_key']for a in ev1[0]['sumber']}=={'receiving:'+r.ids['line1'],'receiving:'+r.ids['line2']}
    assert sorted(Decimal(a['quantity_base'])for a in ev1[0]['sumber'])==[Decimal(25),Decimal(1500)]
    assert len([x for x in after1['aux']['lots']if x['sumber_event']==ev1[0]['id']])==2
    r.product('raw',20,1)
    sql2=receipt('receipt2','40','1');after2=r.facts();r.s['after_receipt2']=after2;r.save()
    ev2=[e for e in after2['aux']['events']if e['modul_kanonis']=='receiving'and e['dokumen_id']==r.ids['receipt2']]
    assert len(ev2)==1 and sorted(Decimal(a['quantity_base'])for a in ev2[0]['sumber'])==[Decimal(25),Decimal(1000)]
    assert all(a['origin']['ratio_base']=='25'for a in ev2[0]['sumber'])
    src=read69('source',id=r.ids['receipt1'],document_kind='invoice')
    invoice=dict(company_id=r.t,request_id=r.ids['invoice_request'],event_id=r.ids['invoice_event'],document_id=r.ids['invoice'],revision=0,kind='invoice',action='create',reason='',fingerprint=None,source={k:src[k]for k in('kind','document_id','version_id','revision')},input=dict(kind='invoice',invoice_on=r.day,due_on=None,vendor_number='QA72-GRNI-INVOICE',payable_account='2100',reference='No new stock on billing',items=[dict(order_item_id=r.ids['line1'],quantity='60'),dict(order_item_id=r.ids['line2'],quantity='1')]))
    p=r.step('invoice_preview','SELECT lajur.pratinjau_penyelesaian_pembelian69('+j(invoice)+');');invoice['fingerprint']=p['fingerprint'];r.s['invoice_body']=invoice;r.save()
    r.step('invoice','SELECT lajur.simpan_penyelesaian_pembelian69('+j(invoice)+');',True)
    billed=r.facts();assert billed['aux']==after2['aux']|{'journal_digest':billed['aux']['journal_digest'],'line_digest':billed['aux']['line_digest']}
    assert billed['public']['stock']==after2['public']['stock'];r.s['after_invoice']=billed;r.save()
    src=read69('source',id=r.ids['invoice'],document_kind='return')
    source={k:src[k]for k in('kind','document_id','version_id','revision')}
    def return_cmd(action,revision,q,eventkey,requestkey):
        body=dict(company_id=r.t,request_id=r.ids[requestkey],event_id=r.ids[eventkey],document_id=r.ids['return'],revision=revision,kind='return',action=action,reason=''if action=='create'else'Synthetic correction source coverage',fingerprint=None,source=source,input=None if action=='delete'else dict(kind='return',returned_on=r.day,vendor_credit_account='1401',reference='QA72 return source',items=[dict(order_item_id=r.ids['line1'],quantity=q)]))
        p=r.step('return_'+action+'_preview','SELECT lajur.pratinjau_penyelesaian_pembelian69('+j(body)+');');body['fingerprint']=p['fingerprint'];r.s['return_'+action+'_body']=body;r.save()
        sql='SELECT lajur.simpan_penyelesaian_pembelian69('+j(body)+');';r.step('return_'+action,sql,True);return sql
    ret=return_cmd('create',0,'1','return_event','return_request');created=r.facts();r.s['return_created']=created;r.save()
    r.step('return_replay',ret,True);assert created==r.facts()
    return_cmd('update',1,'2','return_update_event','return_update_request');r.s['return_updated']=r.facts();r.save()
    return_cmd('delete',2,None,'return_delete_event','return_delete_request');deleted=r.facts();r.s['return_deleted']=deleted;r.save()
    def qty(f):return sum(Decimal(str(x['perubahan_jumlah']))for x in f['public']['stock']if x['produk_id']==r.ids['raw'])
    assert qty(deleted)==qty(billed)
    r.finish(dict(cases=['S03 raw receipt rows + saved ratio25 after master20 + exact replay','invoice69 zero stock/lot','S09 return69 create/replay/update/delete'],limits=['No receipt concurrency or closed-period case in this receipt']))
if __name__=='__main__':main()
