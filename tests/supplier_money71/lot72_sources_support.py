"""Source-only QA helpers. No work happens on import; no privilege changes."""
import json,uuid
from native_client import ROOT,literal
from lot72_sources_client import Client,DB,MODULE
from setup_lot72_sources import pg
G='39f77301-3a3c-4d31-8172-19023901a794'
SUPPLIER='ab897c74-f20c-49d2-bb33-dd726747dd7f'
def u(v):return 'NULL::uuid'if v is None else literal(str(v))+'::uuid'
def j(v):return literal(json.dumps(v))+'::jsonb'
def new():return str(uuid.uuid4())
def observer(q):return json.loads(pg(DB,'BEGIN READ ONLY;'+q+'ROLLBACK;'))
class Run:
    @classmethod
    def resume(cls,name,current):
        r=cls.__new__(cls);r.path=ROOT/'docs/qa/paket-pemasok-lot71'/('LOT72-SOURCES-'+name+'-6c41cdbdb4f3.json')
        r.s=json.loads(r.path.read_text());assert r.s['database']==DB and r.s['module']==MODULE and r.s['current']==current
        r.c=Client();r.day=r.c.identity['today'];r.t=r.c.identity['company'];r.ids=r.s['ids'];return r
    def __init__(self,name,keys):
        self.path=ROOT/'docs/qa/paket-pemasok-lot71'/('LOT72-SOURCES-'+name+'-6c41cdbdb4f3.json')
        assert not self.path.exists(),'Readback existing receipt, do not repeat successful writes'
        self.c=Client();assert self.c.manifest['status']=='PASS_SEPARATE_SOURCE_FIXTURE'
        assert self.c.sql('SELECT to_jsonb(lajur.registri_lot_fisik72());')==MODULE
        self.day=self.c.identity['today'];self.t=self.c.identity['company']
        self.s=dict(status='INTENT_SYNTHETIC_PUBLIC_SOURCE_CASE',database=DB,module=MODULE,identity=self.c.identity,ids={k:new()for k in keys},steps=[],current=None)
        self.ids=self.s['ids'];self.save()
    def save(self):self.path.write_text(json.dumps(self.s,indent=2)+'\n')
    def step(self,name,q,write=False,who='a'):
        self.s['current']=name;self.s['steps'].append(dict(name=name,state='INTENT_SAVED_BEFORE_SOLE_PUBLIC_CALL'if write else'READ_PENDING',principal=who));self.save()
        try:r=self.c.sql(q,who)
        except Exception as exc:
            self.s.update(status='STOP_READBACK_NO_RETRY',error=str(exc));self.save();raise
        self.s['steps'][-1].update(state='COMMIT_ACK_OBSERVED'if write else'READ_OK',result=r);self.s['current']=None;self.save();return r
    def product(self,key,ratio=None,rev=0):
        p=self.ids[key];ratios=[]if ratio is None else[dict(satuan='karung',qty_satuan=1,qty_dasar=ratio)]
        args=(u(p),str(rev),literal('SRC72-'+p[:8]),literal('Barang sintetis sumber72 '+key),"'barang'","'Bahan baku'","''","'kg'",'true','true','NULL','NULL',"'4100'","'5100'",'true',j(ratios))
        self.step(key+'_master_rev'+str(rev),'SELECT to_jsonb(lajur.simpan_produk('+','.join(args)+'));',True)
        if rev==0:self.step(key+'_profile','SELECT to_jsonb(lajur.simpan_profil_persediaan('+u(p)+",0,'1300','5100',true));",True)
        return p
    def opening(self,key,product,qty,value,original=None):
        doc=self.ids[key];keyid=self.ids[key+'_request'];items=[dict(produk=product,satuan='kg',jumlah=qty,nilai=value)]
        tail=','.join((u(G),literal(self.day)+'::date',"'3200'",literal('QA72 '+key),j(items)))
        p=self.step(key+'_preview',"SELECT jsonb_build_object('snapshot',z,'fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_saldo_awal("+u(doc)+','+u(original)+','+tail+')z)x;')
        sql='SELECT to_jsonb(lajur.simpan_saldo_awal('+u(doc)+','+u(original)+','+u(keyid)+','+literal(p['fingerprint'])+','+tail+'));'
        self.step(key,sql,True);return doc,sql
    def facts(self):
        public=self.c.sql("SELECT jsonb_build_object('stock',(SELECT coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')FROM lajur.peristiwa_stok z),'journals',(SELECT count(*)FROM lajur.jurnal),'stock_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.peristiwa_stok z));")
        aux=observer("SELECT jsonb_build_object('queue',(SELECT count(*)FROM lajur.antrean_lot72),'events',(SELECT coalesce(jsonb_agg(to_jsonb(z)ORDER BY z.id),'[]')FROM lajur.peristiwa_lot72 z),'lots',(SELECT coalesce(jsonb_agg(to_jsonb(z)ORDER BY z.id),'[]')FROM lajur.lot_fisik72 z),'rows',(SELECT coalesce(jsonb_agg(to_jsonb(z)ORDER BY z.event_id,z.ordinal),'[]')FROM lajur.baris_lot72 z),'journal_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.jurnal z),'line_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.baris_jurnal z));")
        assert aux['queue']==0
        def totals(rows,qty):
            from decimal import Decimal
            out={}
            for row in rows:
                if row['perusahaan_id']!=self.t:continue
                k=(row['gudang_id'],row['produk_id']);out[k]=out.get(k,Decimal(0))+Decimal(str(row[qty]))
            return{k:v for k,v in out.items()if v!=0}
        assert totals(public['stock'],'perubahan_jumlah')==totals(aux['rows'],'perubahan_jumlah')
        return dict(public=public,aux=aux)
    def lots(self,product):
        body=dict(company_id=self.t,id=None,document_revision=None,warehouse_id=G,product_id=product,q='',page=1,per_page=20)
        return self.c.sql("SELECT lajur.baca_konversi_lot72('lots',"+j(body)+');')
    def finish(self,extra=None):
        self.s.update(status='PASS_PUBLIC_SOURCE_CASE',current=None,final=self.facts(),**(extra or{}));self.save();print(json.dumps(dict(status=self.s['status'],receipt=str(self.path),ids=self.ids)))
