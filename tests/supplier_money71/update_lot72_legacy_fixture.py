"""One reviewed mirror-only delta in the existing unpublished synthetic72 DB."""
import hashlib,json,re,sys,subprocess
from native_client import ROOT,DOCKER,literal
from lot72_client import Client
sys.path.insert(0,str(ROOT/'rebuild/tools'))
from physical72_source import assembled
F=ROOT/'docs/qa/paket-pemasok-lot71'
def main():
 source,module,_,_=assembled();c=Client();m=c.manifest
 assert m['module'][1]in('7c4f1d842da107d8d7db0ef710750b6d88537874742509c9d2bf740f119b7a21','8d3ceebe3f8fd9be9d6b3ec459daf3f4ae402bd513c182986b3cf34ea34db382')and module!=m['module']
 out=F/('LOT72-LEGACY-SOURCE-DELTA-'+module[1][:12]+'.json');assert not out.exists()
 def pg(q):
  r=subprocess.run(DOCKER+['exec','-i','-u','postgres',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',m['database']],input=q,text=True,capture_output=True,timeout=45)
  if r.returncode:raise RuntimeError(r.stderr[-3500:])
  return r.stdout
 image="SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'lines',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'products',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.produk x));"
 before=c.sql(image);pg('BEGIN;SET LOCAL ROLE lajur_pilot_owner;SELECT lajur._kontrak_lot72();ROLLBACK;')
 raw=(ROOT/'backend/migrations/0072_physical_lots_mirror.sql').read_text();delta=re.sub(r'^CREATE FUNCTION ','CREATE OR REPLACE FUNCTION ',raw,flags=re.M)
 getter=re.search(r'CREATE FUNCTION lajur\._pin_instalasi_lot72\(\).*?\$\$;',source,re.S).group().replace('CREATE FUNCTION ','CREATE OR REPLACE FUNCTION ',1)
 seal="UPDATE lajur.migrasi_modul SET sha256="+literal(module[1])+" WHERE versi='0072_lot_fisik'AND sha256="+literal(m['module'][1])+";"
 body=delta+'\n'+getter+'\n'+seal+'\nSELECT lajur._kontrak_lot72();'
 r=dict(status='INTENT_REVIEWED_MIRROR_DELTA_SYNTHETIC',database=m['database'],container=m['container'],before_module=m['module'],module=module,body_sha256=hashlib.sha256(body.encode()).hexdigest(),before=before,financial_writes=False,beta_changes=False)
 def save():out.write_text(json.dumps(r,indent=2)+'\n')
 save()
 try:
  pg('BEGIN;'+body+'ROLLBACK;');r['dry_run']='PASS_ROLLED_BACK';save()
  pg('BEGIN;'+body+'COMMIT;');r['commit']='ACK_OBSERVED';save()
  after=c.sql(image);assert before==after;r.update(status='PASS_REVIEWED_MIRROR_DELTA_SYNTHETIC',after=after);save()
  path=F/'LOT72-FIXTURE-CURRENT.json';old=path.read_bytes();archive=F/('LOT72-FIXTURE-HISTORY-'+hashlib.sha256(old).hexdigest()[:16]+'.json');assert not archive.exists();archive.write_bytes(old)
  m.update(module=module,source_delta=str(out.relative_to(ROOT)));path.write_text(json.dumps(m,indent=2)+'\n');print(json.dumps(dict(status=r['status'],module=module,journals=after['journals'])))
 except BaseException as e:r.update(status='STOP_RECONCILE_MIRROR_DELTA_NO_RETRY',error=str(e));save();raise
if __name__=='__main__':main()
