"""One-shot synthetic FIFO oracle setup through existing public writers.
This is test configuration only, never an HMU policy decision or hosted write.
Every identity/intent is persisted before its sole invocation; no auto retry.
"""
import json,uuid
from lot72_client import Client
from native_client import ROOT,literal
F=ROOT/'docs/qa/paket-pemasok-lot71'
def main():
    prior=json.loads((F/'LOT72-SOURCE-SEED-V2.json').read_text());assert prior['current']=='create_new_raw_product' and 'produk_kategori_check'in prior['error']
    out=F/'LOT72-SOURCE-SEED-V3.json';assert not out.exists(),'Read existing receipt; never replay seed'
    c=Client();day=c.identity['today']
    ids=prior['ids']
    raw=ids['raw'];g='39f77301-3a3c-4d31-8172-19023901a794';supplier='ab897c74-f20c-49d2-bb33-dd726747dd7f'
    s=dict(status='INTENT_PUBLIC_SYNTHETIC_LOT72_SEED',database=c.manifest['database'],module=c.manifest['module'],identity=c.identity,ids=ids,raw=raw,warehouse=g,supplier=supplier,intents=[],results={},current=None,policy_scope='Synthetic FIFO test only; no user accounting policy changed')
    def save():out.write_text(json.dumps(s,indent=2)+'\n')
    def j(x):return literal(json.dumps(x))+'::jsonb'
    def u(x):return literal(x)+'::uuid'
    def read(q):return c.sql(q)
    def step(name,q,write=False):
        s['current']=name
        if write:s['intents'].append(dict(name=name,state='SAVED_BEFORE_SOLE_PUBLIC_CALL'))
        save();v=read(q);s['results'][name]=v
        if write:s['intents'][-1].update(state='COMMIT_ACK_OBSERVED',result=v)
        s['current']=None;save();return v
    try:
        save()
        before=step('before',"SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'stock_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.peristiwa_stok z));")
        assert before['journals']==72
        assert before==prior['results']['before']
        assert step('reconcile_prior_failed_product','SELECT to_jsonb(count(*))FROM lajur.produk WHERE id='+u(raw)+';')==0
        step('create_new_raw_product','SELECT to_jsonb(lajur.simpan_produk('+u(raw)+",0,"+literal('QA72-RAW-'+raw[:8])+",'Bahan lot sintetis','barang','Bahan baku','','kg',false,true,NULL,NULL,NULL,'5100',true,'[]'::jsonb));",True)
        step('create_raw_profile','SELECT to_jsonb(lajur.simpan_profil_persediaan('+u(raw)+",0,'1300','5100',true));",True)
        prod=dict(sku='QA72-'+ids['product'][:8],nama='Hasil konversi lot sintetis',kategori='Hasil produksi',deskripsi='Fixture lot A/B; bukan produk usaha',dasar='kg',dijual=False,dibeli=False,jual=None,beli=None,akun_jual=None,akun_beli=None,aktif=True,konversi=[])
        formula=dict(jumlah_hasil=None,satuan_hasil='kg',bahan=[dict(produk=raw,satuan='kg',jumlah=None)],hasil_samping=[],biaya=[],catatan='Tanpa acuan rendemen; hasil aktual di transaksi')
        step('create_manufacturing_master','SELECT to_jsonb(lajur.simpan_produk_manufaktur('+','.join((u(ids['product']),u(ids['product_request']),'0','0',j(prod),j(formula)))+'));',True)
        step('create_inventory_profile','SELECT to_jsonb(lajur.simpan_profil_persediaan('+u(ids['product'])+",0,'1300','5100',true));",True)
        assert step('masters_do_not_post','SELECT to_jsonb(count(*))FROM lajur.jurnal;')==72
        args=u(ids['policy'])+",'FIFO',"+literal(day)+'::date'
        p=step('preview_test_fifo',"SELECT jsonb_build_object('snapshot',z,'fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_kebijakan_biaya29("+args+')z)x;')
        step('activate_test_fifo','SELECT to_jsonb(lajur.simpan_kebijakan_biaya29('+u(ids['policy'])+','+u(ids['policy_request'])+','+literal(p['fingerprint'])+",'FIFO',"+literal(day)+'::date));',True)
        for name,value in(('a',3000000),('b',3250000)):
            items=[dict(produk=raw,satuan='kg',jumlah='5',nilai=value)]
            args=','.join((u(ids['purchase_'+name]),u(g),u(supplier),literal(day)+'::date',literal(day)+'::date','NULL::date',literal('QA72-'+name+'-'+ids['purchase_'+name][:8]),"'2100'",literal('Batch '+name.upper()+' harga '+('6000'if name=='a'else'6500')+' per kg'),j(items)))
            p=step('preview_purchase_'+name,"SELECT jsonb_build_object('snapshot',z,'fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_pembelian_barang("+args+')z)x;')
            tail=args[len(u(ids['purchase_'+name]))+1:]
            step('purchase_'+name,'SELECT to_jsonb(lajur.simpan_pembelian_barang('+u(ids['purchase_'+name])+','+u(ids['request_'+name])+','+literal(p['fingerprint'])+','+tail+'));',True)
        lots=c.read_lot('lots',warehouse_id=g,product_id=raw);s['results']['lots']=lots;save()
        assert len(lots['items'])==2
        assert {x['origin']['document_id']for x in lots['items']}=={ids['purchase_a'],ids['purchase_b']}
        assert sorted((x['available_quantity_base'],x['operational_cost_minor'])for x in lots['items'])==[('5','3000000'),('5','3250000')]
        assert step('journals_after_seed','SELECT to_jsonb(count(*))FROM lajur.jurnal;')==74
        s.update(status='PASS_PUBLIC_LOT72_A_B_SEED',current=None,limitations=['No conversion posting yet','FIFO synthetic fixture only']);save()
        print(json.dumps(dict(status=s['status'],ids=ids,lots=lots)))
    except Exception as e:
        s.update(status='STOP_READBACK_BEFORE_ANY_RETRY',error=str(e));save();raise
if __name__=='__main__':main()
