"""Public pre72 historical seed, then exact reviewed source install, separate DB."""
import json,uuid,sys
from native_client import ROOT,literal
from lot72_sources_client import Client,DB,MODULE,MANIFEST
from setup_lot72_sources import pg
sys.path.insert(0,str(ROOT/'rebuild/tools'))
from physical72_source import assembled
OUT=ROOT/'docs/qa/paket-pemasok-lot71/LOT72-SOURCES-PREPARE-6c41cdbdb4f3.json'
G='39f77301-3a3c-4d31-8172-19023901a794'
def u(v):return 'NULL::uuid' if v is None else literal(str(v))+'::uuid'
def j(v):return literal(json.dumps(v))+'::jsonb'
def main():
    assert not OUT.exists(),'Readback saved operations before continuing; never repeat prepare'
    c=Client();m=json.loads(MANIFEST.read_text());assert m['status']=='RESTORED_PRE72_READY'
    source,module,_,_=assembled();assert module[1]==MODULE
    ids={k:str(uuid.uuid4())for k in('policy','policy_key','history_product','history_opening','history_key','customer')}
    s=dict(status='INTENT_PUBLIC_PRE72_SEED',database=DB,module=module,ids=ids,identity=c.identity,steps=[],current=None)
    def save():OUT.write_text(json.dumps(s,indent=2)+'\n')
    def step(name,sql,write=False):
        s['current']=name;s['steps'].append(dict(name=name,state='INTENT_PUBLIC_WRITE'if write else'READ_PENDING'));save()
        r=c.sql(sql);s['steps'][-1].update(state='COMMIT_ACK_OBSERVED'if write else'READ_OK',result=r);s['current']=None;save();return r
    day=c.identity['today'];save()
    try:
        for code,name,kind,normal in(('2199','GRNI fuente72','liabilitas','kredit'),('1201','Piutang fuente72','aset','debit')):
            exists=step('account_exists_'+code,'SELECT to_jsonb(count(*))FROM lajur.rekening WHERE kode='+literal(code)+';')
            if not exists:step('create_account_'+code,'SELECT to_jsonb(lajur.buat_rekening('+','.join(map(literal,(code,name,kind,normal)))+',NULL::text));',True)
        step('customer','SELECT to_jsonb(lajur.simpan_kontak('+u(ids['customer'])+",0,ARRAY['pelanggan']::text[],'Pelanggan QA sumber72','Sintetis','','','', '{}'::jsonb,'',true));",True)
        p=step('preview_policy',"SELECT jsonb_build_object('snapshot',z,'fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_kebijakan_biaya29("+u(ids['policy'])+",'FIFO',"+literal(day)+'::date)z)x;')
        step('policy','SELECT to_jsonb(lajur.simpan_kebijakan_biaya29('+u(ids['policy'])+','+u(ids['policy_key'])+','+literal(p['fingerprint'])+",'FIFO',"+literal(day)+'::date));',True)
        product=ids['history_product']
        step('historical_product','SELECT to_jsonb(lajur.simpan_produk('+u(product)+",0,"+literal('SRC72-H-'+product[:8])+",'Histori sintetis pra72','barang','Bahan baku','','kg',true,true,NULL,NULL,'4100','5100',true,'[]'::jsonb));",True)
        step('historical_profile','SELECT to_jsonb(lajur.simpan_profil_persediaan('+u(product)+",0,'1300','5100',true));",True)
        items=[dict(produk=product,satuan='kg',jumlah='2',nilai=200000)]
        args=','.join((u(ids['history_opening']),'NULL::uuid',u(G),literal(day)+'::date',"'3200'","'QA72 historical opening before install'",j(items)))
        p=step('preview_historical_opening',"SELECT jsonb_build_object('snapshot',z,'fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_saldo_awal("+args+')z)x;')
        step('historical_opening','SELECT to_jsonb(lajur.simpan_saldo_awal('+u(ids['history_opening'])+',NULL::uuid,'+u(ids['history_key'])+','+literal(p['fingerprint'])+','+','.join((u(G),literal(day)+'::date',"'3200'","'QA72 historical opening before install'",j(items)))+'));',True)
        s['before_install']=step('preinstall_controls',"SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'stock',(SELECT count(*)FROM lajur.peristiwa_stok),'opening',(SELECT jsonb_agg(to_jsonb(z))FROM lajur.saldo_awal_stok z));")
        s['current']='INSTALL_EXACT_72';save()
        pg(DB,'BEGIN;\n'+source+'\nINSERT INTO lajur.migrasi_modul VALUES('+literal(module[0])+','+literal(module[1])+');COMMIT;')
        s['install']='COMMIT_ACK_OBSERVED';save()
        installed=c.sql("SELECT jsonb_build_object('module',lajur.registri_lot_fisik72(),'journals',(SELECT count(*)FROM lajur.jurnal),'policy',(SELECT count(*)FROM lajur.kebijakan_lot72),'queue',(SELECT count(*)FROM lajur.antrean_lot72));")
        assert installed['module']==MODULE and installed['journals']==s['before_install']['journals'] and installed['policy']==0 and installed['queue']==0
        s.update(status='PASS_SEPARATE_SOURCE_PREPARE',current=None,installed=installed);save()
        m.update(status='PASS_SEPARATE_SOURCE_FIXTURE',source_prepare=str(OUT.relative_to(ROOT)),verification=installed);MANIFEST.write_text(json.dumps(m,indent=2)+'\n')
        print(json.dumps(dict(status=s['status'],database=DB,ids=ids,installed=installed)))
    except Exception as exc:
        s.update(status='STOP_RECONCILE_SOURCE_PREPARE',error=str(exc));save();raise
if __name__=='__main__':main()
