"""Probe the existing public single-output29 writer inside explicit ROLLBACK."""
import json,uuid,copy
from lot72_client import Client
from native_client import ROOT,literal
F=ROOT/'docs/qa/paket-pemasok-lot71'
def main():
 c=Client();assert c.manifest['module'][1]=='7c4f1d842da107d8d7db0ef710750b6d88537874742509c9d2bf740f119b7a21'
 out=F/'LOT72-LEGACY29-BEFORE-COMPAT.json';assert not out.exists()
 template=json.loads((F/'browser/qa-independent-lot72-existing-parent-delta5a-summary.json').read_text())['commands'][0]['input'];raw=template['materials'][0]['product_id'];g=template['warehouse_id'];ids={n:str(uuid.uuid4())for n in('product','master','document','request')}
 r=dict(status='BEFORE_LEGACY29_COMPAT_PROBE',module=c.manifest['module'],ids=ids,intents=[],results={})
 def save():out.write_text(json.dumps(r,indent=2)+'\n')
 def u(v):return literal(v)+'::uuid'
 def j(v):return literal(json.dumps(v))+'::jsonb'
 def write(n,q):
  r['current']=n;r['intents'].append(dict(name=n,sql=q,status='BEFORE_PUBLIC_MASTER_CALL'));save();v=c.sql(q);r['results'][n]=v;r['intents'][-1]['status']='ACK_OBSERVED';r['current']=None;save();return v
 def image():return c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.peristiwa_stok s),'lines',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.baris_jurnal s));")
 try:
  prod=dict(sku='QA72-LEG-'+ids['product'][:8],nama='Hasil satu produk legacy sintetis',kategori='Hasil produksi',deskripsi='Regresi public29',dasar='kg',dijual=False,dibeli=False,jual=None,beli=None,akun_jual=None,akun_beli=None,aktif=True,konversi=[])
  formula=dict(jumlah_hasil=None,satuan_hasil='kg',bahan=[dict(produk=raw,satuan='kg',jumlah=None)],hasil_samping=[],biaya=[],catatan='Hanya hasil utama; kompatibilitas29')
  write('manufacturing','SELECT to_jsonb(lajur.simpan_produk_manufaktur('+','.join((u(ids['product']),u(ids['master']),'0','0',j(prod),j(formula)))+'));')
  write('profile','SELECT to_jsonb(lajur.simpan_profil_persediaan('+u(ids['product'])+",0,'1300','5100',true));")
  args=','.join((u(ids['document']),u(g),literal(c.identity['today'])+'::date',u(ids['product']),'1',literal('QA legacy29 rollback only'),'0.67',"'kg'",j([dict(produk=raw,satuan='kg',jumlah='1')]),"'[]'::jsonb"))
  preview=c.sql("SELECT jsonb_build_object('snapshot',z,'fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_konversi29("+args+')z)x;');assert 'semua_hasil'not in preview['snapshot']and 'rincian_bahan'in preview['snapshot']
  sql='BEGIN;SELECT to_jsonb(lajur.simpan_konversi29('+u(ids['document'])+','+u(ids['request'])+','+literal(preview['fingerprint'])+','+args[len(u(ids['document']))+1:]+'));ROLLBACK;'
  r.update(before=image(),apply_sql_always_rollback=sql,preview=preview,current='LEGACY29_PUBLIC_ROLLBACK_PROBE');save()
  try:r['result']=c.sql(sql)
  except RuntimeError as e:r['rejection']=str(e)
  r['after']=image();assert r['after']==r['before'];assert 'rejection'in r
  r.update(status='CONFIRMED_LEGACY29_OUTPUT_REGRESSION_ROLLED_BACK',current=None);save();print(json.dumps(dict(status=r['status'],rejection=r['rejection'],financial_commit=False)))
 except BaseException as e:r.update(status='STOP_READBACK_BEFORE_ANY_RETRY',error=str(e));save();raise
if __name__=='__main__':main()
