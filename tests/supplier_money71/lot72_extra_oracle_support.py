"""QA-only public-writer helpers for independent AVG edge-case namespaces."""
import copy
import hashlib
import json
import uuid
from decimal import Decimal

from lot72_client import Client
from native_client import ROOT, literal
from physical72_source import assembled

F=ROOT/'docs/qa/paket-pemasok-lot71'
FINAL='6c41cdbdb4f33681a77713bc8cce4cb865c609a2fed5b1146c0ec9461d403698'


def u(value):return literal(value)+'::uuid'
def j(value):return literal(json.dumps(value))+'::jsonb'


class Oracle:
    def __init__(self,name,keys):
        self.out=F/(name+'-6c41cdbdb4f3.json')
        if self.out.exists():raise ValueError('Receipt exists; readback required before any retry')
        assert assembled()[1][1]==FINAL
        self.client=Client(F/'LOT72-AVG-FIXTURE-6c41cdbdb4f3.json')
        assert self.client.manifest['database']=='lajur_lot72_avg_6c41cdbdb4f3'
        self.ids={key:str(uuid.uuid4())for key in keys}
        self.warehouse='39f77301-3a3c-4d31-8172-19023901a794'
        self.supplier='ab897c74-f20c-49d2-bb33-dd726747dd7f'
        self.day=self.client.identity['today']
        files=['rebuild/migrations/0028_produk_manufaktur.sql','rebuild/migrations/0029_konversi_produk.sql','rebuild/migrations/0030_konversi_hasil_samping.sql']
        self.state=dict(status='INTENT_PUBLIC_SYNTHETIC_EDGE72',module=self.client.manifest['module'],
            database=self.client.manifest['database'],ids=self.ids,warehouse=self.warehouse,day=self.day,
            source_sha256={path:hashlib.sha256((ROOT/path).read_bytes()).hexdigest()for path in files},
            current=None,intents=[],results={},beta_changes=False)
        self.save()

    def save(self):self.out.write_text(json.dumps(self.state,indent=2)+'\n')

    def step(self,name,call,command=None):
        self.state['current']=name
        if command is not None:self.state['intents'].append(dict(name=name,state='SAVED_BEFORE_SOLE_PUBLIC_CALL',command=copy.deepcopy(command)))
        self.save()
        try:result=call()
        except Exception as error:
            self.state.update(status='STOP_READBACK_BEFORE_ANY_RETRY',error=str(error));self.save();raise
        self.state['results'][name]=result
        if command is not None:self.state['intents'][-1].update(state='COMMIT_ACK_OBSERVED',result=result)
        self.state['current']=None;self.save();return result

    def write(self,name,query):return self.step(name,lambda:self.client.sql(query),dict(public_sql=query))

    def image(self):
        return self.client.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'gl',(SELECT jsonb_object_agg(akun,n::text)FROM(SELECT akun,sum(debit::numeric-kredit::numeric)n FROM lajur.baris_jurnal GROUP BY akun)x),'stock_count',(SELECT count(*)FROM lajur.peristiwa_stok),'stock_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.peristiwa_stok z),'stock',(SELECT coalesce(jsonb_object_agg(p::text,jsonb_build_object('quantity',q::text,'value',v::text)),'{}')FROM(SELECT produk_id p,sum(perubahan_jumlah)q,sum(perubahan_nilai)v FROM lajur.peristiwa_stok WHERE gudang_id="+u(self.warehouse)+" GROUP BY produk_id)x));")

    def profile(self,name,product):
        return self.write(name,'SELECT to_jsonb(lajur.simpan_profil_persediaan('+u(product)+",0,'1300','5100',true));")

    def manufactured(self,name,product,key,material,buyable=False):
        prod=dict(sku='QA72-'+name+'-'+product[:8],nama='QA72 '+name,kategori='Hasil produksi',deskripsi='Oracle sintetis independen',dasar='kg',dijual=False,dibeli=buyable,jual=None,beli=None,akun_jual=None,akun_beli='5100'if buyable else None,aktif=True,konversi=[])
        formula=dict(jumlah_hasil=None,satuan_hasil='kg',bahan=[dict(produk=material,satuan='kg',jumlah=None)],hasil_samping=[],biaya=[],catatan='Aktual; tanpa acuan rendemen')
        return self.write(name,'SELECT to_jsonb(lajur.simpan_produk_manufaktur('+','.join((u(product),u(key),'0','0',j(prod),j(formula)))+'));')

    def purchase(self,name,product,document,request,quantity,value):
        args=','.join((u(document),u(self.warehouse),u(self.supplier),literal(self.day)+'::date',literal(self.day)+'::date','NULL::date',literal('QA72-'+name+'-'+document[:8]),"'2100'",literal('Oracle '+name),j([dict(produk=product,satuan='kg',jumlah=quantity,nilai=value)])))
        p=self.step(name+'_preview',lambda:self.client.sql("SELECT jsonb_build_object('snapshot',z,'fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_pembelian_barang("+args+')z)x;'))
        return self.write(name,'SELECT to_jsonb(lajur.simpan_pembelian_barang('+u(document)+','+u(request)+','+literal(p['fingerprint'])+','+args[len(u(document))+1:]+'));')

    def command(self,product,material,lot,quantity,output,document,event,request):
        return dict(company_id=self.client.identity['company'],request_id=request,event_id=event,document_id=document,revision=0,action='create',reason='',fingerprint=None,
            input=dict(warehouse_id=self.warehouse,date=self.day,manufactured_product_id=product,formula_revision=1,reference='QA72 edge oracle',output=dict(quantity=output,unit='kg'),materials=[dict(product_id=material,unit='kg',quantity=quantity,lots=[dict(lot_id=lot['lot_id'],revision=lot['revision'],quantity_base=quantity)])],process_costs=[],byproducts=[],book_allocation_basis='',operational_allocation=None))

    def complete(self,status,limits):
        assert assembled()[1][1]==FINAL
        self.state.update(status=status,current=None,limitations=limits);self.save()


def stock(snapshot,product,quantity,value):
    row=snapshot['stock'][product]
    assert Decimal(row['quantity'])==Decimal(quantity) and Decimal(row['value'])==Decimal(value),(product,row)
